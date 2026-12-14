from pathlib import Path

import numpy as np
import pandas as pd

REPO_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_DIR / "data"
MASTER_CSV = DATA_DIR / "PKMGraph_Master_theme.csv"
THEME_CSV = DATA_DIR / "PKMGraph_Tema_PIMNAS_clean.csv"
EMB_DIR = DATA_DIR / "embeddings"
EMB_DIR.mkdir(parents=True, exist_ok=True)
THEME_EMB = EMB_DIR / "theme_embeddings.npz"
PROJECT_EMB = EMB_DIR / "project_title_embeddings.npz"
OUT_CSV = DATA_DIR / "PKMGraph_Master_with_theme_sim.csv"

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
BATCH_SIZE = 64


# text encoder


def get_encoder(model_name=MODEL_NAME, batch_size=BATCH_SIZE):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(model_name)

    def encode(texts):
        return model.encode(
            list(texts),
            batch_size=batch_size,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")

    return encode


# embedding cache


def embed_themes(th, encode, model_name=MODEL_NAME, path=THEME_EMB, force=False):
    th = th.dropna(subset=["pimnas_theme"]).sort_values("year")
    if path.exists() and not force:
        with np.load(path, allow_pickle=False) as cache:
            if (
                cache["model"].item() == model_name
                and np.array_equal(cache["years"], th.year.to_numpy())
                and np.array_equal(cache["texts"], th.pimnas_theme.to_numpy(dtype=str))
            ):
                return dict(zip(cache["years"].tolist(), cache["vectors"]))
    vecs = encode(th["pimnas_theme"].tolist())
    np.savez(
        path,
        years=th["year"].to_numpy(),
        vectors=vecs,
        texts=th["pimnas_theme"].to_numpy(dtype=str),
        model=model_name,
    )
    print(f"Embedding tema: {vecs.shape} -> {path}")
    return dict(zip(th["year"].tolist(), vecs))


def load_theme_embeddings(path=THEME_EMB):
    z = np.load(path, allow_pickle=False)
    return dict(zip(z["years"].tolist(), z["vectors"]))


def embed_projects(df, encode, model_name=MODEL_NAME, path=PROJECT_EMB, force=False):
    ids = df["project_id"].astype(str).to_numpy(dtype=str)
    if path.exists() and not force:
        z = np.load(path, allow_pickle=False)
        if str(z["model"]) == model_name and np.array_equal(z["project_ids"], ids):
            print("Embedding judul proyek: memakai cache", path)
            return z["vectors"]
        print("Cache tidak cocok (model/urutan/proyek berubah): embed ulang")
    vecs = encode(df["funding_title"].fillna("").astype(str).str.strip().tolist())
    np.savez(path, project_ids=ids, vectors=vecs, model=model_name)
    print(f"Embedding judul proyek: {vecs.shape} -> {path}")
    return vecs


# theme similarity


def theme_similarity(df, title_vecs, theme_vecs):
    assert len(df) == len(title_vecs), "jumlah proyek dan vektor tidak sama"
    out = df.copy()
    sim = np.full(len(out), np.nan, dtype="float32")
    for year, tvec in theme_vecs.items():
        idx = np.flatnonzero(out["year"].to_numpy() == year)
        sim[idx] = title_vecs[idx] @ tvec
    out["theme_cos_sim"] = sim
    g = out.groupby("year")["theme_cos_sim"]
    out["theme_cos_sim_z"] = (out["theme_cos_sim"] - g.transform("mean")) / g.transform("std")
    return out


# embedding pipeline


def run(encode=None, model_name=MODEL_NAME, force=False):
    def lazy_encode(texts):
        nonlocal encode
        if encode is None:
            encode = get_encoder(model_name)
        return encode(texts)

    df = pd.read_csv(
        MASTER_CSV,
        encoding="utf-8-sig",
        dtype={"project_id": str, "institution_code": str, "institution_code_source": str},
    )
    th = pd.read_csv(THEME_CSV, encoding="utf-8-sig")

    theme_vecs = embed_themes(th, lazy_encode, model_name, force=force)
    title_vecs = embed_projects(df, lazy_encode, model_name, force=force)
    out = theme_similarity(df, title_vecs, theme_vecs)

    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print("Tersimpan:", OUT_CSV, out.shape)
    print(out.groupby("year")["theme_cos_sim"].agg(["count", "mean", "std", "min", "max"]).round(3))
    print("\nRata-rata skor finalis vs non-finalis per tahun (untuk gambaran awal, bukan bukti kausal):")
    print(out.groupby(["year", "pimnas_qualified"])["theme_cos_sim"].mean().unstack().round(3))
    return out


if __name__ == "__main__":
    run()
