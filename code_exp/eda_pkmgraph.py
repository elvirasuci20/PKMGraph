import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_DIR / "data"
DATA_CSV = DATA_DIR / "PKMGraph_Master_with_theme_sim.csv"
EDA_DIR = REPO_DIR / "eda"
FIG_DIR, TAB_DIR = EDA_DIR / "figures", EDA_DIR / "tables"
for d in (FIG_DIR, TAB_DIR):
    d.mkdir(parents=True, exist_ok=True)
SUMMARY = EDA_DIR / "eda_summary.txt"

TARGET = "pimnas_qualified"
TRAIN_YEARS, VAL_YEARS, TEST_YEARS = [2022, 2023, 2024], [2025], [2026]
C0, C1 = "#9aa5b1", "#d1495b"  # warna: tidak lolos, lolos PIMNAS
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False})

STOPWORDS = set("""yang dan di ke dari untuk dengan pada dalam melalui sebagai atau oleh serta the of
terhadap antara bagi secara agar guna dapat sebuah suatu ini itu para dalam menjadi""".split())

def log(*a):
    msg = " ".join(str(x) for x in a)
    print(msg)
    with open(SUMMARY, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def save_fig(fig, name):
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, bbox_inches="tight")
    plt.close(fig)


def save_tab(t, name):
    t.to_csv(TAB_DIR / name, encoding="utf-8-sig")


def auc_rank(score, y):
    """AUC (Mann-Whitney) tanpa sklearn. Mengabaikan NaN."""
    s = pd.DataFrame({"s": score, "y": y}).dropna()
    n1, n0 = int((s["y"] == 1).sum()), int((s["y"] == 0).sum())
    if n1 == 0 or n0 == 0:
        return np.nan
    r = s["s"].rank(method="average")
    return float((r[s["y"] == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def tokens(title):
    return {w for w in re.findall(r"[a-z]{3,}", str(title).lower()) if w not in STOPWORDS}


# 1. load + ikthisar & kualitas data
def load():
    df = pd.read_csv(DATA_CSV, encoding="utf-8-sig",
                     dtype={"project_id": str, "institution_code": str, "institution_code_source": str})
    df["title_chars"] = df["funding_title"].str.len()
    df["title_words"] = df["funding_title"].str.split().str.len()
    return df


def overview(df):
    log("=" * 70, "\n1. IKHTISAR & KUALITAS DATA\n", "=" * 70)
    log(f"Baris x kolom: {df.shape} | project_id unik: {df['project_id'].is_unique}")
    miss = df.isna().sum()
    log("Missing value:", "tidak ada" if miss.sum() == 0 else miss[miss > 0].to_dict())
    log(f"Institusi (kode): {df['institution_code'].nunique()} | (nama): {df['institution_name'].nunique()}")
    log(f"Skema: {df['scheme'].nunique()} -> {sorted(df['scheme'].unique())}")

    # konsistensi kode vs nama institusi
    n_names_per_code = df.groupby("institution_code")["institution_name"].nunique()
    n_codes_per_name = df.groupby("institution_name")["institution_code"].nunique()
    log(f"Kode institusi dengan >1 nama: {(n_names_per_code > 1).sum()} | "
        f"nama dengan >1 kode: {(n_codes_per_name > 1).sum()}  (gunakan institution_code sebagai kunci)")
    mism = (df["institution_code"] != df["institution_code_source"]).sum()
    log(f"institution_code != institution_code_source: {mism} baris")
    dup_title = df["funding_title"].str.lower().str.replace(r"[^a-z0-9 ]", "", regex=True).str.strip().duplicated(keep=False)
    log(f"Judul identik (setelah dinormalisasi): {int(dup_title.sum())} baris")

    t = df.groupby("year")[TARGET].agg(n_proyek="size", n_finalis="sum", rate="mean").round(4)
    t["split"] = df.groupby("year")["split"].first()
    save_tab(t, "01_target_per_tahun.csv")
    log("\nTarget per tahun:\n" + t.to_string())

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(t.index.astype(str), t["n_proyek"], color=C0, label="Jumlah proyek")
    ax.bar(t.index.astype(str), t["n_finalis"], color=C1, label="Finalis PIMNAS")
    ax.set_ylabel("Jumlah proyek")
    ax2 = ax.twinx()
    ax2.plot(t.index.astype(str), t["rate"] * 100, "k-o", label="% finalis")
    ax2.set_ylabel("% finalis"); ax2.spines["right"].set_visible(True)
    for x, r in zip(t.index.astype(str), t["rate"] * 100):
        ax2.annotate(f"{r:.1f}%", (x, r), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.set_title("Proyek terdanai dan proporsi finalis per tahun")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)
    save_fig(fig, "01_proyek_dan_rate_per_tahun.png")

    log(f"\nPERHATIAN: proporsi finalis bergeser antar tahun ({t['rate'].min():.1%} s.d. {t['rate'].max():.1%}); "
        f"train={df.loc[df.split == 'train', TARGET].mean():.1%}, val={df.loc[df.split == 'val', TARGET].mean():.1%}, "
        f"test={df.loc[df.split == 'test', TARGET].mean():.1%}. Pakai metrik yang peka terhadap prevalensi "
        f"(PR-AUC, ROC-AUC, kalibrasi) dan jangan hanya accuracy.")


# 2. skema
def scheme_analysis(df):
    log("\n" + "=" * 70, "\n2. SKEMA PKM\n", "=" * 70)
    s = df.groupby("scheme")[TARGET].agg(n_proyek="size", n_finalis="sum", rate="mean").round(4).sort_values("rate", ascending=False)
    save_tab(s, "02_rate_per_skema.csv")
    log(s.to_string())

    yr = df.pivot_table(index="scheme", columns="year", values=TARGET, aggfunc="mean").loc[s.index]
    cnt = df.pivot_table(index="scheme", columns="year", values=TARGET, aggfunc="size").loc[s.index]
    save_tab(yr.round(4), "02_rate_skema_x_tahun.csv")
    save_tab(cnt, "02_n_skema_x_tahun.csv")

    fig, axs = plt.subplots(1, 2, figsize=(12, 4.5), gridspec_kw={"width_ratios": [1, 1.4]})
    axs[0].barh(s.index[::-1], s["rate"][::-1] * 100, color=C1)
    for i, (r, n) in enumerate(zip(s["rate"][::-1] * 100, s["n_proyek"][::-1])):
        axs[0].text(r + 0.3, i, f"{r:.1f}% (n={n})", va="center", fontsize=8)
    axs[0].set_xlabel("% finalis"); axs[0].set_title("Proporsi finalis per skema (semua tahun)")
    im = axs[1].imshow(yr.values * 100, cmap="Reds", aspect="auto")
    axs[1].set_xticks(range(yr.shape[1])); axs[1].set_xticklabels(yr.columns)
    axs[1].set_yticks(range(yr.shape[0])); axs[1].set_yticklabels(yr.index)
    for i in range(yr.shape[0]):
        for j in range(yr.shape[1]):
            axs[1].text(j, i, f"{yr.values[i, j] * 100:.0f}\n(n={cnt.values[i, j]})", ha="center", va="center",
                        fontsize=7, color="white" if yr.values[i, j] > 0.45 else "black")
    axs[1].set_title("% finalis: skema x tahun"); fig.colorbar(im, ax=axs[1], shrink=0.8)
    save_fig(fig, "02_rate_per_skema.png")

    mix = pd.crosstab(df["split"], df["scheme"], normalize="index").loc[["train", "val", "test"]]
    save_tab(mix.round(4), "02_komposisi_skema_per_split.csv")
    ax = (mix * 100).plot(kind="bar", stacked=True, figsize=(7, 4), colormap="tab20", width=0.7)
    ax.set_ylabel("% proyek"); ax.set_xlabel(""); ax.set_title("Komposisi skema per split")
    ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8); plt.xticks(rotation=0)
    save_fig(ax.figure, "03_komposisi_skema_per_split.png")


# 3. instituasi
def institution_analysis(df):
    log("\n" + "=" * 70, "\n3. INSTITUSI\n", "=" * 70)
    g = df.groupby("institution_code").agg(institution_name=("institution_name", "first"),
                                          n_proyek=(TARGET, "size"), n_finalis=(TARGET, "sum"),
                                          rate=(TARGET, "mean"), n_tahun=("year", "nunique"))
    g = g.sort_values("n_proyek", ascending=False)
    save_tab(g.round(4), "03_institusi.csv")
    log(f"Proyek per institusi: median={g['n_proyek'].median():.0f}, rata-rata={g['n_proyek'].mean():.1f}, maks={g['n_proyek'].max()}")
    log(f"Institusi dengan >=1 finalis: {(g['n_finalis'] > 0).sum()} dari {len(g)}; tanpa finalis sama sekali: {(g['n_finalis'] == 0).sum()}")

    tot = g["n_finalis"].sum()
    fin_sorted = g["n_finalis"].sort_values(ascending=False).cumsum() / tot
    for k in (10, 20, 50):
        log(f"Top-{k} institusi (berdasar jumlah finalis) menyumbang {fin_sorted.iloc[k - 1]:.1%} finalis")

    top_vol = g.head(15)
    top_rate = g[g["n_proyek"] >= 30].sort_values("rate", ascending=False).head(15)
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.5))
    axs[0].barh(top_vol["institution_name"].str[:38][::-1], top_vol["n_proyek"][::-1], color=C0, label="proyek")
    axs[0].barh(top_vol["institution_name"].str[:38][::-1], top_vol["n_finalis"][::-1], color=C1, label="finalis")
    axs[0].set_title("15 institusi dengan proyek terbanyak"); axs[0].legend(fontsize=8)
    axs[1].barh(top_rate["institution_name"].str[:38][::-1], top_rate["rate"][::-1] * 100, color=C1)
    axs[1].set_title("15 institusi dengan % finalis tertinggi (n proyek >= 30)"); axs[1].set_xlabel("% finalis")
    save_fig(fig, "04_institusi_top.png")

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(np.arange(1, len(fin_sorted) + 1), fin_sorted.values * 100, color=C1)
    ax.set_xlabel("Jumlah institusi (diurutkan dari finalis terbanyak)"); ax.set_ylabel("% kumulatif finalis")
    ax.set_title("Konsentrasi finalis pada institusi"); ax.grid(alpha=0.3)
    save_fig(fig, "05_konsentrasi_finalis.png")

    tr = df[df["split"] == "train"]
    gm = tr[TARGET].mean(); a = 5  # smoothing
    st = tr.groupby("institution_code")[TARGET].agg(["sum", "size"])
    prior = (st["sum"] + a * gm) / (st["size"] + a)
    log("\nPrior institusi (dari train saja, smoothing) -> kemampuan membedakan finalis di split lain:")
    rows = []
    for sp in ("val", "test"):
        d = df[df["split"] == sp]
        seen = d["institution_code"].isin(prior.index)
        sc = d["institution_code"].map(prior).fillna(gm)
        rows.append(dict(split=sp, n=len(d), persen_institusi_terlihat_di_train=round(seen.mean() * 100, 1),
                         auc_prior_institusi=round(auc_rank(sc, d[TARGET]), 3)))
    r = pd.DataFrame(rows).set_index("split"); save_tab(r, "03_prior_institusi_auc.csv"); log(r.to_string())
    log("AUC 0.5 = acak. Nilai jauh di atas 0.5 berarti identitas institusi sudah informatif (fitur penting untuk graf).")


# 4. judul projek
def title_analysis(df):
    log("\n" + "=" * 70, "\n4. JUDUL PROYEK\n", "=" * 70)
    d = df.groupby(TARGET)[["title_chars", "title_words"]].describe().T.round(1)
    save_tab(d, "04_panjang_judul.csv"); log(d.to_string())
    log(f"AUC panjang judul (kata) terhadap finalis: {auc_rank(df['title_words'], df[TARGET]):.3f}")

    df = df.assign(q_len=pd.qcut(df["title_words"], 4, duplicates="drop"))
    ql = df.groupby("q_len", observed=True)[TARGET].agg(["size", "mean"]).round(4)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    bins = np.arange(0, df["title_words"].max() + 2, 2)
    axs[0].hist(df.loc[df[TARGET] == 0, "title_words"], bins=bins, alpha=0.7, color=C0, density=True, label="tidak lolos")
    axs[0].hist(df.loc[df[TARGET] == 1, "title_words"], bins=bins, alpha=0.7, color=C1, density=True, label="finalis")
    axs[0].set_xlabel("Jumlah kata judul"); axs[0].set_title("Distribusi panjang judul"); axs[0].legend(fontsize=8)
    axs[1].bar([str(i) for i in ql.index], ql["mean"] * 100, color=C1)
    axs[1].set_ylabel("% finalis"); axs[1].set_title("% finalis per kuartil panjang judul")
    plt.setp(axs[1].get_xticklabels(), rotation=20, fontsize=8)
    save_fig(fig, "06_panjang_judul.png")

    toks = df["funding_title"].map(tokens)
    n1, n0 = int((df[TARGET] == 1).sum()), int((df[TARGET] == 0).sum())
    c1, c0 = {}, {}
    for t, y in zip(toks, df[TARGET]):
        tgt = c1 if y == 1 else c0
        for w in t:
            tgt[w] = tgt.get(w, 0) + 1
    vocab = [w for w in set(c1) | set(c0) if c1.get(w, 0) + c0.get(w, 0) >= 50]
    al = 0.5
    lo = pd.Series({w: np.log((c1.get(w, 0) + al) / (n1 - c1.get(w, 0) + al)) -
                       np.log((c0.get(w, 0) + al) / (n0 - c0.get(w, 0) + al)) for w in vocab}).sort_values()
    out = pd.DataFrame({"log_odds": lo.round(3), "n_judul_finalis": [c1.get(w, 0) for w in lo.index],
                        "n_judul_non": [c0.get(w, 0) for w in lo.index]})
    save_tab(out, "04_kata_pembeda_logodds.csv")
    log("\nKata lebih khas judul FINALIS:\n" + out.tail(15).iloc[::-1].to_string())
    log("\nKata lebih khas judul NON-FINALIS:\n" + out.head(15).to_string())
    log("Catatan: asosiasi kata bersifat deskriptif dan tercampur dengan efek skema/tahun; jangan dibaca sebagai sebab.")


# 5. skor kemiripan tema
def theme_analysis(df):
    log("\n" + "=" * 70, "\n5. SKOR KEMIRIPAN TEMA PIMNAS (theme_cos_sim)\n", "=" * 70)
    d = df.dropna(subset=["theme_cos_sim"])
    log(f"Proyek dengan skor: {len(d)} dari {len(df)}")
    rows = []
    for y, g in d.groupby("year"):
        rows.append(dict(year=y, mean_finalis=g.loc[g[TARGET] == 1, "theme_cos_sim"].mean(),
                         mean_non=g.loc[g[TARGET] == 0, "theme_cos_sim"].mean(),
                         auc_dalam_tahun=auc_rank(g["theme_cos_sim"], g[TARGET])))
    t = pd.DataFrame(rows).set_index("year").round(4); save_tab(t, "05_theme_sim_per_tahun.csv")
    log(t.to_string())
    log(f"AUC gabungan skor mentah: {auc_rank(d['theme_cos_sim'], d[TARGET]):.3f} | "
        f"skor z dalam-tahun: {auc_rank(d['theme_cos_sim_z'], d[TARGET]):.3f}")
    log(f"Korelasi skor dengan panjang judul (kata): {d['theme_cos_sim'].corr(d['title_words']):.3f}")
    log("AUC ~0.5 berarti skor tema sendirian hampir tidak membedakan finalis; tetap bisa berguna bersama fitur lain.")

    years = sorted(d["year"].unique())
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    pos = np.arange(len(years))
    b0 = axs[0].boxplot([d.loc[(d.year == y) & (d[TARGET] == 0), "theme_cos_sim"] for y in years], positions=pos - 0.18,
                        widths=0.3, patch_artist=True, showfliers=False)
    b1 = axs[0].boxplot([d.loc[(d.year == y) & (d[TARGET] == 1), "theme_cos_sim"] for y in years], positions=pos + 0.18,
                        widths=0.3, patch_artist=True, showfliers=False)
    for b, c in ((b0, C0), (b1, C1)):
        for p in b["boxes"]:
            p.set_facecolor(c)
    axs[0].set_xticks(pos); axs[0].set_xticklabels(years); axs[0].set_ylabel("theme_cos_sim")
    axs[0].set_title("Skor kemiripan tema per tahun"); axs[0].legend([b0["boxes"][0], b1["boxes"][0]], ["tidak lolos", "finalis"], fontsize=8)

    d = d.assign(q=pd.qcut(d["theme_cos_sim_z"], 5, labels=["Q1\n(rendah)", "Q2", "Q3", "Q4", "Q5\n(tinggi)"]))
    qr = d.groupby("q", observed=True)[TARGET].mean() * 100
    axs[1].bar(qr.index.astype(str), qr.values, color=C1)
    axs[1].axhline(d[TARGET].mean() * 100, color="k", ls="--", lw=1, label="rata-rata keseluruhan")
    axs[1].set_ylabel("% finalis"); axs[1].set_title("% finalis per kuintil skor tema (z dalam tahun)"); axs[1].legend(fontsize=8)
    save_fig(fig, "07_theme_sim.png")


# 6. pergeseran distribusi dan kebocoran
def shift_checks(df):
    log("\n" + "=" * 70, "\n6. PEMERIKSAAN SPLIT / KEBOCORAN\n", "=" * 70)
    ok = (df["split"] == df["year"].map({**{y: "train" for y in TRAIN_YEARS},
                                        **{y: "val" for y in VAL_YEARS}, **{y: "test" for y in TEST_YEARS}})).all()
    log(f"Split konsisten dengan tahun (train 2022-24, val 2025, test 2026): {ok}")
    tr_inst = set(df.loc[df["split"] == "train", "institution_code"])
    for sp in ("val", "test"):
        d = df[df["split"] == sp]
        log(f"{sp}: {d['institution_code'].nunique()} institusi, {(~d['institution_code'].isin(tr_inst)).sum()} proyek "
            f"dari institusi yang tidak ada di train")
    norm = df["funding_title"].str.lower().str.replace(r"[^a-z0-9 ]", "", regex=True).str.strip()
    trt = set(norm[df["split"] == "train"])
    for sp in ("val", "test"):
        log(f"{sp}: {int(norm[df['split'] == sp].isin(trt).sum())} judul identik dengan judul di train")
    log("Pelajaran untuk modeling: jangan acak split; pakai pembagian waktu, dan hitung fitur institusi (mis. rate historis) hanya dari train.")


if __name__ == "__main__":
    SUMMARY.write_text("", encoding="utf-8")
    data = load()
    overview(data)
    scheme_analysis(data)
    institution_analysis(data)
    title_analysis(data)
    theme_analysis(data)
    shift_checks(data)
    log(f"\nSelesai. Grafik: {FIG_DIR} | Tabel: {TAB_DIR} | Ringkasan: {SUMMARY}")
