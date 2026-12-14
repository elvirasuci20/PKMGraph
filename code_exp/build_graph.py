import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import HeteroData

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
PROC_DIR = DATA_DIR / "processed"
GRAPH_DIR = DATA_DIR / "graphs"
K_NN = 10
ROLE = {2022: "train", 2023: "train", 2024: "train", 2025: "val", 2026: "test"}

def load_snapshot(year, graph_dir=GRAPH_DIR):
    return torch.load(Path(graph_dir) / f"snapshot_{year}.pt", weights_only=False)

def load_processed(proc_dir):
    z = np.load(proc_dir / "project_features.npz", allow_pickle=False)
    P = {k: z[k] for k in z.files}
    P["year"] = P["year"].astype("int64")
    assert (np.diff(P["year"]) >= 0).all(), "proyek harus terurut menurut tahun (jalankan ulang preprocess)"
    zi = np.load(proc_dir / "institution_features.npz", allow_pickle=False)
    I = {k: zi[k] for k in zi.files}
    C = np.load(proc_dir / "topic_centroids.npy")
    cfg = json.loads((proc_dir / "preprocess_config.json").read_text(encoding="utf-8"))
    assert P["X"].shape[1] == cfg["n_project_features"] == 393
    return P, I, C, cfg

def knn_causal(E, year, k, chunk=1024):
    """Untuk tiap proyek i: k tetangga cosine tertinggi di antara proyek j != i dengan year_j <= year_i.
    E ter-L2-normalisasi, year terurut naik. Return src (tetangga), dst (i), sim.

    Deterministik: kemiripan dihitung di float64 dan dibulatkan (1e-5); bila seri (mis. judul kembar), yang indeksnya
    lebih kecil menang. Tanpa ini, tetangga ke-k bisa berbeda antar snapshot dan neighbourhood tidak konsisten."""
    n = len(E)
    end = np.searchsorted(year, year, side="right")          
    cols = np.arange(n, dtype="int64")[None, :]
    BIG = 1 << 20                                             
    NEG = np.iinfo(np.int64).min // 2
    E64 = E.astype("float64")
    src, dst, sim = [], [], []
    kk = min(k, n - 1)
    for s in range(0, n, chunk):
        e = min(s + chunk, n)
        S = E64[s:e] @ E64.T
        key = np.rint(S * 1e5).astype("int64") * BIG + (BIG - 1 - cols)   
        key[cols >= end[s:e, None]] = NEG                    
        key[np.arange(e - s), np.arange(s, e)] = NEG         
        idx = np.argpartition(-key, kk - 1, axis=1)[:, :kk]
        kv = np.take_along_axis(key, idx, 1)
        order = np.argsort(-kv, axis=1)
        idx, kv = np.take_along_axis(idx, order, 1), np.take_along_axis(kv, order, 1)
        ok = kv > NEG
        rows = np.repeat(np.arange(s, e), kk).reshape(e - s, kk)
        src.append(idx[ok]); dst.append(rows[ok])
        sim.append(np.take_along_axis(S, idx, 1)[ok])
    return np.concatenate(src), np.concatenate(dst), np.concatenate(sim).astype("float32")

def build_snapshot(Y, P, I, C, n_schemes, k):
    n = int(np.searchsorted(P["year"], Y, side="right"))     
    year = P["year"][:n]
    target = year == Y
    yi = int(np.where(I["years"] == Y)[0][0])
    t = lambda a, dt=None: torch.from_numpy(np.ascontiguousarray(a if dt is None else a.astype(dt)))
    ar = np.arange(n)

    d = HeteroData()
    d["project"].x = t(P["X"][:n], "float32")
    d["project"].y = t(np.where(target, P["y"][:n], -1), "float32")          
    d["project"].year = t(year)
    d["project"].target_mask = t(target)
    d["project"].global_idx = t(ar)
    d["project"].project_id = P["project_ids"][:n].tolist()

    d["institution"].x = t(I["X"][yi], "float32")
    d["institution"].node_id = t(np.arange(I["X"].shape[1]))
    d["institution"].active = t(np.isin(np.arange(I["X"].shape[1]), P["inst_idx"][:n]))

    d["topic"].x = t(C, "float32")
    d["topic"].node_id = t(np.arange(len(C)))
    d["scheme"].node_id = t(np.arange(n_schemes))

    def link(rel, src, dst):
        ei = torch.stack([t(src), t(dst)]).long()
        d[rel].edge_index = ei
        return ei

    ei = link(("project", "submitted_by", "institution"), ar, P["inst_idx"][:n])
    d["institution", "rev_submitted_by", "project"].edge_index = ei.flip(0)
    ei = link(("project", "belongs_to", "scheme"), ar, P["scheme_id"][:n])
    d["scheme", "rev_belongs_to", "project"].edge_index = ei.flip(0)
    ei = link(("project", "addresses", "topic"), ar, P["topic_id"][:n])
    d["topic", "rev_addresses", "project"].edge_index = ei.flip(0)

    s_, d_, sim = knn_causal(P["title_emb"][:n], year, k)
    d["project", "semantically_similar", "project"].edge_index = torch.stack([t(s_), t(d_)]).long()
    d["project", "semantically_similar", "project"].edge_attr = t(sim[:, None])

    d.snapshot_year = Y
    d.role = ROLE[Y]
    d.k_nn = k
    d.validate(raise_on_error=True)
    return d

def snapshot_stats(d):
    rows = []
    Y = d.snapshot_year
    for et in d.edge_types:
        s, r, t_ = et
        ei = d[et].edge_index
        n_s, n_t = d[s].num_nodes, d[t_].num_nodes
        deg = torch.bincount(ei[1], minlength=n_t).numpy()
        deg = deg[deg > 0]                                   
        rows.append(dict(snapshot=Y, role=d.role, relation=f"{s}-{r}-{t_}", n_src=n_s, n_dst=n_t,
                         n_edges=ei.shape[1], density=ei.shape[1] / (n_s * n_t),
                         in_deg_mean=deg.mean(), in_deg_median=float(np.median(deg)),
                         in_deg_p90=float(np.percentile(deg, 90)), in_deg_max=int(deg.max())))
    return rows

def verify(snaps, P):
    ids = {Y: set(d["project"].project_id) for Y, d in snaps.items()}
    for Y, d in snaps.items():
        yr = d["project"].year.numpy()
        assert yr.max() == Y, f"snapshot {Y} memuat proyek tahun {yr.max()}"
        tm = d["project"].target_mask.numpy()
        assert (yr[tm] == Y).all() and tm.sum() == (P["year"] == Y).sum()
        y = d["project"].y.numpy()
        assert (y[~tm] == -1).all() and set(np.unique(y[tm])) <= {0.0, 1.0}, "label bocor ke proyek non-target"
        assert d["project"].x.shape[1] == 393
        ei = d["project", "semantically_similar", "project"].edge_index.numpy()
        assert (yr[ei[0]] <= yr[ei[1]]).all(), f"{Y}: ada edge semantik dari proyek yang lebih baru"
        assert (ei[0] != ei[1]).all(), "self-loop pada edge semantik"
        indeg = np.bincount(ei[1], minlength=len(yr))
        assert indeg.min() >= 1 and indeg.max() <= d.k_nn
    for Y in (2022, 2023, 2024):
        assert ids[Y].isdisjoint(set(P["project_ids"][P["year"] > 2024])), "proyek 2025/2026 ada di graf train"
    assert not (ids[2024] & set(P["project_ids"][P["year"] >= 2025])), "snapshot 2024 memuat proyek 2025/2026"
    # tiap proyek menjadi target tepat sekali di seluruh snapshot
    tgt = np.concatenate([np.asarray(d["project"].project_id)[d["project"].target_mask.numpy()] for d in snaps.values()])
    assert len(tgt) == len(set(tgt)) == len(P["project_ids"]), "target tidak unik / tidak lengkap"

    ys = sorted(snaps)
    for a, b in zip(ys[:-1], ys[1:]):
        ea = snaps[a]["project", "semantically_similar", "project"].edge_index.numpy()
        eb = snaps[b]["project", "semantically_similar", "project"].edge_index.numpy()
        assert set(map(tuple, ea.T.tolist())) <= set(map(tuple, eb.T.tolist())), f"edge {a} tidak ada di {b}"
    print("Uji konsistensi: OK (tanpa kebocoran waktu, label tersembunyi untuk non-target, target unik)")

def main():
    ap = argparse.ArgumentParser(description="Bangun graf heterogen PKMGraph (step 4)")
    ap.add_argument("--proc", type=Path, default=PROC_DIR)
    ap.add_argument("--out", type=Path, default=GRAPH_DIR)
    ap.add_argument("--k", type=int, default=K_NN, help="jumlah tetangga kNN untuk edge semantically_similar")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    P, I, C, cfg = load_processed(args.proc)
    print(f"Proyek {len(P['year'])} | institusi {I['X'].shape[1]} | topik {len(C)} | k-NN={args.k}")

    snaps, stats = {}, []
    for Y in sorted(ROLE):
        d = build_snapshot(Y, P, I, C, len(cfg["schemes"]), args.k)
        snaps[Y] = d
        stats += snapshot_stats(d)
        torch.save(d, args.out / f"snapshot_{Y}.pt")
        print(f"  snapshot {Y} [{d.role}]: {d['project'].num_nodes} proyek "
              f"({int(d['project'].target_mask.sum())} target), "
              f"{int(d['institution'].active.sum())} institusi aktif, "
              f"{d['project', 'semantically_similar', 'project'].edge_index.shape[1]} edge semantik")

    verify(snaps, P)
    st = pd.DataFrame(stats)
    st.to_csv(args.out / "graph_stats.csv", index=False)
    print("\nKepadatan & ukuran neighbourhood (in-degree) per snapshot (relasi forward; lengkap di graph_stats.csv):")
    print(st[~st["relation"].str.contains("rev_")].round(4).to_string(index=False))

    plan = dict(
        train=dict(snapshots=[2022, 2023, 2024], note="loss dihitung pada target_mask tiap snapshot"),
        val=dict(snapshots=[2025], note="pemilihan model, early stopping, threshold, kalibrasi"),
        test=dict(snapshots=[2026], note="evaluasi akhir; bobot/threshold/kalibrasi sudah dikunci"),
        n_targets={str(Y): int(d["project"].target_mask.sum()) for Y, d in snaps.items()},
        prevalence={str(Y): float(d["project"].y[d["project"].target_mask].mean()) for Y, d in snaps.items()},
        k_nn=args.k, seed=cfg["seed"])
    (args.out / "split_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"\nTersimpan di {args.out}/")

if __name__ == "__main__":
    main()