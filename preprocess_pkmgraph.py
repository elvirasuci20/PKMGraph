import argparse
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.metrics import silhouette_score

REPO_DIR = Path(".")
MASTER_CSV = REPO_DIR / "PKMGraph_Master_with_theme_sim.csv"
PROJECT_EMB = REPO_DIR / "embeddings" / "project_title_embeddings.npz"
OUT_DIR = REPO_DIR / "processed"

SEED = 42
SPLIT = {2022: "train", 2023: "train", 2024: "train", 2025: "val", 2026: "test"}
TRAIN_YEARS = [y for y, s in SPLIT.items() if s == "train"]
SCHEMES = ["K", "KC", "KI", "PI", "PM", "RE", "RSH", "VGK"]
EMB_DIM = 384
SMOOTH_A = 5.0        
NEUTRAL_PRIOR = 0.5   
K_GRID = "10,15,20,30,40,50,60,70,80,90,100"      # K-Means: jumlah topik
MCS_GRID = "10,15,20,30,40,50,60,70,80,90,100"    # HDBSCAN: anggota minimal per topik
EXPECTED = {"n_projects": 12178, "n_finalists": 1969,
            "per_year": {2022: (1432, 321), 2023: (4854, 461), 2024: (3421, 456),
                         2025: (1470, 366), 2026: (1001, 365)}}
EXPECTED_INSTITUTIONS = {"institution_code": 539, "institution_code_source": 548}
STOPWORDS = set("""yang dan di ke dari untuk dengan pada dalam melalui sebagai atau oleh serta the of
terhadap antara bagi secara agar guna dapat sebuah suatu ini itu para menjadi and for""".split())

REPORT = []

def log(*a):
    msg = " ".join(str(x) for x in a)
    print(msg)
    REPORT.append(msg)

def normalize_title(s):
    """Untuk linkage/tokenisasi saja. funding_title asli tidak diubah (master mempertahankan judul terbit)."""
    s = unicodedata.normalize("NFKC", str(s) if pd.notna(s) else "")
    return re.sub(r"\s+", " ", s).strip().lower()

def load_master(path, inst_col):
    df = pd.read_csv(path, encoding="utf-8-sig",
                     dtype={"project_id": str, "institution_code": str, "institution_code_source": str})
    for c in ("institution_code", "institution_code_source"):
        df[c] = df[c].astype(str).str.strip().str.zfill(6)
    df = df.sort_values(["year", "project_id"]).reset_index(drop=True) 
    df["split"] = df["year"].map(SPLIT)

    assert len(df) == EXPECTED["n_projects"], f"jumlah proyek {len(df)}"
    assert df["project_id"].is_unique, "project_id duplikat"
    assert df["pimnas_qualified"].isin([0, 1]).all(), "label bukan biner"
    assert int(df["pimnas_qualified"].sum()) == EXPECTED["n_finalists"], "jumlah finalis"
    got = df.groupby("year")["pimnas_qualified"].agg(["size", "sum"])
    for y, (n, pos) in EXPECTED["per_year"].items():
        assert (got.loc[y, "size"], got.loc[y, "sum"]) == (n, pos), f"kohort {y}"
    assert df["institution_code"].str.len().eq(6).all(), "kode institusi bukan 6 karakter"
    assert df[inst_col].nunique() == EXPECTED_INSTITUTIONS[inst_col], f"jumlah institusi ({inst_col})"

    miss = df[["funding_title", "scheme", inst_col]].isna().sum()
    log(f"Missing value (judul/skema/institusi): {miss.to_dict()}")
    df.attrs["missing"] = miss.to_dict()      
    df["funding_title"] = df["funding_title"].fillna("")
    assert df["scheme"].notna().all() and df[inst_col].notna().all()

    df["title_norm"] = df["funding_title"].map(normalize_title)
    df["title_words"] = df["title_norm"].str.split().str.len().astype(float)
    df["scheme_code"] = (df["scheme"].astype(str).str.upper().str.strip()
                         .str.replace(r"^PKM[-_\s]*", "", regex=True))
    bad = sorted(set(df["scheme_code"]) - set(SCHEMES))
    assert not bad, f"skema tidak dikenal: {bad}"
    df["scheme_id"] = df["scheme_code"].map({s: i for i, s in enumerate(SCHEMES)}).astype(int)
    return df

def load_title_embeddings(path, df):
    z = np.load(path, allow_pickle=False)
    ids = z["project_ids"].astype(str)
    vec = z["vectors"].astype("float32")
    assert vec.shape[1] == EMB_DIM, f"dimensi embedding {vec.shape[1]} != {EMB_DIM}"
    pos = pd.Series(np.arange(len(ids)), index=ids)
    assert df["project_id"].isin(pos.index).all(), "ada project_id tanpa embedding"
    E = vec[pos.loc[df["project_id"]].to_numpy()]
    assert np.isfinite(E).all(), "embedding mengandung NaN/inf"
    E = E / np.clip(np.linalg.norm(E, axis=1, keepdims=True), 1e-12, None)
    return E.astype("float32"), str(z["model"])

def fit_scaler(a):
    a = np.asarray(a, dtype="float64").reshape(len(a), -1)
    mu, sd = a.mean(0), a.std(0)
    sd[sd == 0] = 1.0
    return mu, sd

def institution_history(df, inst_col, a=SMOOTH_A, neutral=NEUTRAL_PRIOR):
    """Per (tahun, institusi): jumlah proyek & finalis dari tahun < tahun tsb, lalu rate ter-smoothing.
    Institusi tanpa riwayat mendapat rate pooled siklus sebelumnya (shrinkage); siklus pertama pakai prior tetap."""
    years = sorted(df["year"].unique())
    insts = sorted(df[inst_col].unique())
    g = df.groupby([inst_col, "year"])["pimnas_qualified"].agg(["size", "sum"])
    n = g["size"].unstack(fill_value=0).reindex(index=insts, columns=years, fill_value=0)
    p = g["sum"].unstack(fill_value=0).reindex(index=insts, columns=years, fill_value=0)
    out = []
    for y in years:
        prev = [c for c in years if c < y]
        n_pr = n[prev].sum(axis=1) if prev else pd.Series(0, index=insts)
        p_pr = p[prev].sum(axis=1) if prev else pd.Series(0, index=insts)
        glob = p_pr.sum() / n_pr.sum() if n_pr.sum() > 0 else neutral
        out.append(pd.DataFrame({
            "year": y, inst_col: insts, "n_prior": n_pr.to_numpy(), "pos_prior": p_pr.to_numpy(),
            "global_prior": glob, "rate_smooth": ((p_pr + a * glob) / (n_pr + a)).to_numpy(),
            "n_current": n[y].to_numpy()}))   
    return pd.concat(out, ignore_index=True)

def check_no_future_labels(df, inst_col):
    """Uji kebocoran: balik semua label tahun >= Y, fitur institusi tahun Y harus tidak berubah."""
    ref = institution_history(df, inst_col)
    for y in sorted(df["year"].unique()):
        d2 = df.copy()
        m = d2["year"] >= y
        d2.loc[m, "pimnas_qualified"] = 1 - d2.loc[m, "pimnas_qualified"]
        alt = institution_history(d2, inst_col)
        a, b = ref[ref["year"] == y], alt[alt["year"] == y]
        assert np.allclose(a[["n_prior", "rate_smooth"]].to_numpy(), b[["n_prior", "rate_smooth"]].to_numpy()), \
            f"fitur institusi {y} berubah saat label tahun >= {y} diubah (kebocoran)"
    log("Uji kebocoran fitur institusi: OK (label tahun >= Y tidak mempengaruhi fitur tahun Y)")
    return True

def normalize_rows(C):
    C = np.asarray(C, dtype="float32")
    return C / np.clip(np.linalg.norm(C, axis=1, keepdims=True), 1e-12, None)

def assign_topics(E, C):
    S = E @ C.T
    return S.argmax(1), S.max(1)

def umap_reduce(E, n_components, min_dist, seed):
    import umap
    return umap.UMAP(n_components=n_components, n_neighbors=15, min_dist=min_dist,
                     metric="cosine", random_state=seed).fit_transform(E)

def compare_topic_methods(E_train, ks, mcs_list, seed):
    """K-Means vs UMAP+HDBSCAN, train saja, tanpa label. Skor pemilihan = silhouette cosine di ruang 384-d
    setelah SEMUA judul ditempel ke centroid terdekat (persis seperti yang dipakai di graf)."""
    Z = umap_reduce(E_train, 10, 0.0, seed)
    rows, models = [], []

    def add(method, param, labels, C):
        full = assign_topics(E_train, C)[0]
        sil = (float(silhouette_score(E_train, full, metric="cosine"))
               if len(np.unique(full)) > 1 else np.nan)
        rows.append(dict(method=method, param=param, n_topics=len(C),
                         noise_pct=round(100 * float((labels < 0).mean()), 1), silhouette=sil))
        models.append((labels, C))
        log(f"  {method} {param}: topik={len(C)}, noise={rows[-1]['noise_pct']}%, silhouette={sil:.4f}")

    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(E_train)
        add("kmeans", k, km.labels_, normalize_rows(km.cluster_centers_))
    for m in mcs_list:
        labels = HDBSCAN(min_cluster_size=m, min_samples=10, copy=True).fit_predict(Z)
        ids = np.unique(labels[labels >= 0])
        if len(ids) < 2:
            log(f"  hdbscan {m}: kurang dari 2 klaster, dilewati")
            continue
        add("hdbscan", m, labels, normalize_rows([E_train[labels == c].mean(0) for c in ids]))
    return pd.DataFrame(rows), models

def plot_topics(E_train, res, models, chosen, path, seed):
    """Gambar UMAP 2D: setelan terbaik tiap metode. Hanya ilustrasi, bukan dasar pemilihan."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    Z2 = umap_reduce(E_train, 2, 0.1, seed)
    best = res.groupby("method")["silhouette"].idxmax().sort_values(ascending=False)
    fig, axes = plt.subplots(1, len(best), figsize=(7 * len(best), 6), squeeze=False)
    for ax, i in zip(axes[0], sorted(best)):
        r, labels = res.loc[i], models[i][0]
        noise = labels < 0
        ax.scatter(*Z2[noise].T, s=2, c="lightgray")
        ax.scatter(*Z2[~noise].T, s=2, c=labels[~noise] % 20, cmap="tab20", vmin=0, vmax=19)
        ax.set_title(f"{r.method} {r.param}: {r.n_topics} topik, noise {r.noise_pct:.0f}%, "
                     f"sil {r.silhouette:.3f}" + (" (terpilih)" if i == chosen else ""))
        ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    log(f"Gambar UMAP: {path}")

def topic_keywords(titles, topic_id, k, top=6):
    """Kata paling khas per topik (lift dokumen), hanya untuk interpretasi/visualisasi."""
    tok = titles.map(lambda t: set(re.findall(r"[a-z]{3,}", t)) - STOPWORDS)
    N = len(tok)
    df_all = pd.Series([w for s in tok for w in s]).value_counts()
    rows = []
    for t in range(k):
        sel = tok[topic_id == t]
        n_t = len(sel)
        if n_t == 0:
            rows.append(dict(topic_id=t, n_train=0, keywords=""))
            continue
        c = pd.Series([w for s in sel for w in s]).value_counts()
        c = c[c >= max(5, 0.05 * n_t)]
        lift = (c / n_t) / (df_all.reindex(c.index) / N)
        rows.append(dict(topic_id=t, n_train=n_t, keywords=", ".join(lift.sort_values(ascending=False).index[:top])))
    return pd.DataFrame(rows)

def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)

def write_report(path, df, cfg, X, ic, miss, coverage, sizes, kw, emb_model, args, leak_ok):
    """Laporan preprocessing dalam Markdown (dibuka di preview VS Code / GitHub)."""
    from datetime import date
    sp = df.groupby("split").agg(tahun=("year", lambda y: f"{y.min()}" if y.min() == y.max() else f"{y.min()}-{y.max()}"),
                                 proyek=("year", "size"), finalis=("pimnas_qualified", "sum"),
                                 rate=("pimnas_qualified", "mean")).loc[["train", "val", "test"]]
    L = [f"# Laporan Preprocessing PKMGraph", "", f"Dibuat otomatis oleh `preprocess_pkmgraph.py` pada {date.today():%d-%m-%Y}.", "",
         "## 1. Ringkasan data", "",
         md_table(["Split", "Tahun", "Proyek", "Finalis", "% Finalis"],
                  [[k, r.tahun, f"{r.proyek:,}", f"{int(r.finalis):,}", f"{r.rate:.1%}"] for k, r in sp.iterrows()]
                  + [["**total**", "2022-2026", f"**{len(df):,}**", f"**{int(df.pimnas_qualified.sum()):,}**",
                      f"**{df.pimnas_qualified.mean():.1%}**"]]), "",
         f"- Institusi unik (`{ic}`): **{df[ic].nunique()}**",
         f"- Model embedding judul: `{emb_model}` ({EMB_DIM}-d)",
         f"- Missing value: judul = {miss['funding_title']}, skema = {miss['scheme']}, institusi = {miss[ic]}", "",
         "## 2. Fitur proyek", "",
         md_table(["Blok fitur", "Dimensi", "Keterangan"],
                  [["Embedding judul (SBERT)", EMB_DIM, "L2-normalized, tidak di-scale"],
                   ["Panjang judul", 1, "jumlah kata, z-score dengan mean/std train"],
                   ["Skema (one-hot)", len(SCHEMES), ", ".join(SCHEMES)],
                   ["**Total**", f"**{X.shape[1]}**", f"{X.shape[0]:,} proyek"]]), "",
         "> `theme_cos_sim` **tidak** dipakai sebagai fitur: Buku Saku PIMNAS terbit setelah pengumuman pendanaan "
         "(melanggar information cutoff). Kolomnya hanya dibawa di `project_table.csv` untuk analisis tema terpisah.", "",
         "## 3. Fitur institusi (riwayat siklus sebelumnya)", "",
         md_table(["Parameter", "Nilai"],
                  [["Fitur", "`log1p(jumlah proyek)` dan rate lolos ter-smoothing, di-z-score (statistik train)"],
                   ["Smoothing (pseudo-count)", args.smooth], ["Prior siklus pertama (2022)", NEUTRAL_PRIOR],
                   ["Uji kebocoran label", "lolos" if leak_ok else "GAGAL"]]), "",
         md_table(["Split", "Proyek dari institusi yang punya riwayat"],
                  [[k, f"{v:.1%}"] for k, v in coverage.items()]), "",
         "## 4. Topik (dipelajari dari embedding judul train)", "",
         f"- Metode terpilih: {cfg['k_selection']}",
         f"- Jumlah topik **K = {args.n_topics}**, topik kosong di train: **{int((sizes['train'] == 0).sum())}**",
         f"- Ukuran topik di train (min / median / maks): **{sizes['train'].min()} / {int(sizes['train'].median())} / "
         f"{sizes['train'].max()}** proyek",
         "- Proyek val/test ditempel ke centroid hasil train (tidak ada refit)", "",
         "<details><summary>Kata kunci tiap topik</summary>", "",
         md_table(["Topik", "Proyek train", "Kata kunci"], [[r.topic_id, r.n_train, r.keywords] for r in kw.itertuples()]),
         "", "</details>", "",
         "## 5. File keluaran (`processed/`)", "",
         md_table(["File", "Isi"],
                  [["`project_features.npz`", "fitur 393-d, label, tahun, split, topik, indeks institusi/skema, embedding judul"],
                   ["`project_table.csv`", "tabel proyek lengkap (termasuk kolom tema untuk analisis terpisah)"],
                   ["`institution_features.npz`, `institution_history.csv`, `institution_index.csv`", "fitur & riwayat institusi per tahun"],
                   ["`topic_centroids.npy`, `topic_labels.csv`", "centroid topik dan kata kuncinya"],
                   ["`preprocess_config.json`", "parameter, scaler, nama fitur (untuk reproduksi)"]]), ""]
    Path(path).write_text("\n".join(L), encoding="utf-8")

def main():
    ap = argparse.ArgumentParser(description="Preprocessing PKMGraph (step 3)")
    ap.add_argument("--master", type=Path, default=MASTER_CSV)
    ap.add_argument("--embeddings", type=Path, default=PROJECT_EMB)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--institution-col", default="institution_code",
                    choices=["institution_code", "institution_code_source"],
                    help="institution_code = kode terekonsiliasi (utama); *_source = kode asli (analisis sensitivitas)")
    ap.add_argument("--smooth", type=float, default=SMOOTH_A)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--k-grid", default=K_GRID)
    ap.add_argument("--mcs-grid", default=MCS_GRID)
    ap.add_argument("--figure", type=Path, default=REPO_DIR / "eda" / "figures" / "08_umap_topik.png")
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    ic = args.institution_col

    df = load_master(args.master, ic)
    miss = df.attrs["missing"]
    E, emb_model = load_title_embeddings(args.embeddings, df)
    train = (df["split"] == "train").to_numpy()
    log(f"Proyek: {len(df)} | train/val/test = {train.sum()}/{(df.split == 'val').sum()}/{(df.split == 'test').sum()}")
    log(f"Embedding: {E.shape} model={emb_model} | institusi ({ic}): {df[ic].nunique()}")

    tl_mu, tl_sd = fit_scaler(df.loc[train, "title_words"].to_numpy())
    df["title_len_z"] = (df["title_words"] - tl_mu[0]) / tl_sd[0]

    log("Bandingkan metode topik (train saja):")
    res, models = compare_topic_methods(E[train], [int(v) for v in args.k_grid.split(",")],
                                        [int(v) for v in args.mcs_grid.split(",")], args.seed)
    res.to_csv(out / "topic_method_comparison.csv", index=False)
    chosen = int(res["silhouette"].idxmax())
    best = res.loc[chosen]
    C = models[chosen][1]
    args.n_topics = len(C)
    k_method = (f"{best.method} (parameter {best.param}), silhouette tertinggi = {best.silhouette:.4f}, "
                f"noise {best.noise_pct}%")
    log(f"Terpilih: {k_method} -> {args.n_topics} topik")
    plot_topics(E[train], res, models, chosen, args.figure, args.seed)
    topic_id, topic_sim = assign_topics(E, C)
    df["topic_id"], df["topic_sim"] = topic_id, topic_sim
    kw = topic_keywords(df.loc[train, "title_norm"].reset_index(drop=True), topic_id[train], args.n_topics)
    kw.to_csv(out / "topic_labels.csv", index=False, encoding="utf-8-sig")
    sizes = pd.crosstab(df["topic_id"], df["split"]).reindex(range(args.n_topics), fill_value=0)
    log(f"Topik: K={args.n_topics} | topik kosong di train: {(sizes.get('train', 0) == 0).sum()} | "
        f"ukuran train min/median/max = {sizes['train'].min()}/{int(sizes['train'].median())}/{sizes['train'].max()}")

    leak_ok = check_no_future_labels(df, ic)
    hist = institution_history(df, ic, a=args.smooth)
    hist["inst_log_n_prior"] = np.log1p(hist["n_prior"])
    fit_rows = hist[hist["year"].isin(TRAIN_YEARS) & (hist["n_current"] > 0)]  
    cols = ["inst_log_n_prior", "rate_smooth"]
    in_mu, in_sd = fit_scaler(fit_rows[cols].to_numpy())
    hist[["inst_log_n_prior_z", "rate_smooth_z"]] = (hist[cols].to_numpy() - in_mu) / in_sd
    hist.to_csv(out / "institution_history.csv", index=False, encoding="utf-8-sig")

    years = [int(y) for y in sorted(df["year"].unique())]
    insts = sorted(df[ic].unique())
    inst_index = {c: i for i, c in enumerate(insts)}
    inst_X = np.zeros((len(years), len(insts), 2), dtype="float32")
    inst_n_current = np.zeros((len(years), len(insts)), dtype="int64")
    for yi, y in enumerate(years):
        h = hist[hist["year"] == y].set_index(ic).loc[insts]
        inst_X[yi] = h[["inst_log_n_prior_z", "rate_smooth_z"]].to_numpy()
        inst_n_current[yi] = h["n_current"].to_numpy()
    names = df.groupby(ic)["institution_name"].first().reindex(insts)
    pd.DataFrame({"institution_idx": range(len(insts)), ic: insts, "institution_name": names.to_numpy()}) \
        .to_csv(out / "institution_index.csv", index=False, encoding="utf-8-sig")
    df["inst_idx"] = df[ic].map(inst_index).astype(int)
    proj_inst_X = inst_X[df["year"].map({y: i for i, y in enumerate(years)}).to_numpy(), df["inst_idx"].to_numpy()]

    onehot = np.eye(len(SCHEMES), dtype="float32")[df["scheme_id"].to_numpy()]
    X = np.hstack([E, df[["title_len_z"]].to_numpy("float32"), onehot]).astype("float32")
    feat_names = [f"sbert_{i:03d}" for i in range(EMB_DIM)] + ["title_len_z"] + [f"scheme_{s}" for s in SCHEMES]
    assert X.shape == (len(df), 393) and len(feat_names) == 393, f"dimensi fitur proyek {X.shape}"
    assert np.isfinite(X).all() and np.isfinite(proj_inst_X).all()
    assert not any("qualified" in n or "theme" in n for n in feat_names), "label/tema masuk fitur"
    assert abs(df.loc[train, "title_len_z"].mean()) < 1e-6 and abs(df.loc[train, "title_len_z"].std(ddof=0) - 1) < 1e-6

    coverage = {}
    for sp in ("val", "test"):
        d = df[df["split"] == sp]
        h = hist.set_index(["year", ic])
        coverage[sp] = float(np.mean([h.loc[(y, c), "n_prior"] > 0 for y, c in zip(d["year"], d[ic])]))
        log(f"{sp}: {coverage[sp]:.1%} proyek berasal dari institusi dengan riwayat siklus sebelumnya")
    log(f"Fitur proyek: {X.shape} | fitur institusi per proyek: {proj_inst_X.shape} | "
        f"prior siklus pertama={NEUTRAL_PRIOR} | smoothing a={args.smooth}")

    np.savez_compressed(out / "project_features.npz",
                        project_ids=df["project_id"].to_numpy(dtype=str), X=X, feature_names=np.array(feat_names),
                        y=df["pimnas_qualified"].to_numpy("int64"), year=df["year"].to_numpy("int64"),
                        split=df["split"].to_numpy(dtype=str), topic_id=df["topic_id"].to_numpy("int64"),
                        scheme_id=df["scheme_id"].to_numpy("int64"), inst_idx=df["inst_idx"].to_numpy("int64"),
                        inst_X=proj_inst_X.astype("float32"),
                        inst_feature_names=np.array(["inst_log_n_prior_z", "rate_smooth_z"]),
                        title_emb=E)
    np.savez_compressed(out / "institution_features.npz", years=np.array(years), institution_codes=np.array(insts),
                        X=inst_X, n_current=inst_n_current)
    np.save(out / "topic_centroids.npy", C)
    cols_keep = ["project_id", "year", "split", ic, "institution_name", "scheme", "scheme_code", "scheme_id",
                 "funding_title", "title_norm", "title_words", "topic_id", "topic_sim", "pimnas_qualified"]
    cols_keep += [c for c in ("theme_cos_sim", "theme_cos_sim_z") if c in df.columns]  # hanya untuk analisis tema
    df[cols_keep].to_csv(out / "project_table.csv", index=False, encoding="utf-8-sig")
    cfg = dict(seed=args.seed, institution_col=ic, n_topics=args.n_topics, k_selection=k_method, smooth_a=args.smooth,
               neutral_prior=NEUTRAL_PRIOR, embedding_model=emb_model, embedding_dim=EMB_DIM, schemes=SCHEMES,
               train_years=TRAIN_YEARS, split=SPLIT, years=years,
               scaler=dict(title_words=dict(mean=tl_mu.tolist(), std=tl_sd.tolist()),
                           inst=dict(features=cols, mean=in_mu.tolist(), std=in_sd.tolist())),
               n_project_features=int(X.shape[1]), n_institutions=len(insts),
               note="theme_cos_sim sengaja tidak dipakai sebagai fitur (Buku Saku terbit setelah pendanaan)")
    (out / "preprocess_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    write_report(out / "preprocess_report.md", df, cfg, X, ic, miss, coverage, sizes, kw, emb_model, args, leak_ok)
    log(f"Tersimpan di {out}/")

if __name__ == "__main__":
    main()