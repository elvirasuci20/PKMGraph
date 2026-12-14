import hashlib
import json
from datetime import date
from pathlib import Path

import pandas as pd

REPO_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_DIR / "data"
MASTER_CSV = DATA_DIR / "raw" / "PKMGraph_Master_2022_2026.csv"
THEME_CSV = DATA_DIR / "raw" / "Tema_PIMNAS.csv"
THEME_OUT_CSV = DATA_DIR / "PKMGraph_Tema_PIMNAS_clean.csv"
MASTER_OUT_CSV = DATA_DIR / "PKMGraph_Master_theme.csv"
GUIDE_DIR = DATA_DIR / "guidelines"

GUIDE_MANIFEST = GUIDE_DIR / "guidelines_manifest.json"

YEARS = [2022, 2023, 2024, 2025, 2026]
EXPECTED = {
    "n_projects": 12178,
    "n_finalists": 1969,
    "per_year": {
        2022: (1432, 321),
        2023: (4854, 461),
        2024: (3421, 456),
        2025: (1470, 366),
        2026: (1001, 365),
    },
    "n_institutions": 539,
}
SPLIT = {2022: "train", 2023: "train", 2024: "train", 2025: "val", 2026: "test"}


# master validation


def load_master(path=MASTER_CSV):
    df = pd.read_csv(
        path,
        encoding="utf-8-sig",
        dtype={
            "institution_code": str,
            "institution_code_source": str,
            "project_id": str,
            "scheme": str,
            "funding_title": str,
        },
    )
    df["institution_code"] = df["institution_code"].str.zfill(6)
    df["institution_code_source"] = df["institution_code_source"].str.zfill(6)
    df["split"] = df["year"].map(SPLIT)
    return df


def validate_master(df):
    assert len(df) == EXPECTED["n_projects"], f"jumlah proyek {len(df)}"
    assert df["project_id"].is_unique, "project_id duplikat"
    assert int(df["pimnas_qualified"].sum()) == EXPECTED["n_finalists"], "jumlah finalis"
    assert df["institution_code"].nunique() == EXPECTED["n_institutions"], "jumlah institusi"
    got = df.groupby("year")["pimnas_qualified"].agg(["size", "sum"])
    for y, (n, pos) in EXPECTED["per_year"].items():
        assert (got.loc[y, "size"], got.loc[y, "sum"]) == (n, pos), f"kohort {y}: {tuple(got.loc[y])}"
    assert df["pimnas_qualified"].isin([0, 1]).all()
    assert df["funding_title"].notna().all()
    print("Master OK:", len(df), "proyek |", int(df["pimnas_qualified"].sum()), "finalis")


# theme records


def load_themes(path=THEME_CSV):
    th = pd.read_csv(path, encoding="utf-8-sig")
    th.columns = [c.strip() for c in th.columns]
    th = th.rename(
        columns={
            "tahun": "year",
            "pimnas_ke": "pimnas_edition",
            "kementerian": "ministry",
            "tema": "pimnas_theme",
            "universitas_tuan_rumah": "pimnas_host",
            "teks_tema": "pimnas_theme_text",
            "halaman": "source_page",
            "bagian": "source_section",
            "nama_dokumen": "source_doc",
            "jenis_sumber": "source_type",
            "url": "source_url",
        }
    )
    for c in ["ministry", "pimnas_theme", "pimnas_host", "pimnas_theme_text"]:
        if c in th.columns:
            th[c] = th[c].str.strip()
    assert th["year"].is_unique, "tema harus maksimal 1 baris per tahun"
    assert set(th["year"]) <= set(YEARS), "ada tahun di luar 2022-2026"
    return th


def flag_themes(df, th):
    years_ok = set(th.loc[th["pimnas_theme"].notna(), "year"])
    out = df.copy()
    out["has_pimnas_theme"] = out["year"].isin(years_ok)
    return out


def attach_theme(df, th, cols=("pimnas_theme", "pimnas_theme_text")):
    keep = ["year"] + [c for c in cols if c in th.columns]
    out = df.merge(th[keep], on="year", how="left", validate="many_to_one")
    assert len(out) == len(df)
    return out


# guideline sources

GUIDELINES = [
    {
        "year": 2022,
        "issuing_body": "Belmawa Ditjen Diktiristek Kemendikbudristek",
        "doc_type": "pedoman_umum_pkm",
        "title": "Pedoman PKM 2022",
        "version": "2022",
        "url": "https://fikk.unesa.ac.id/downloadlink/2a483af1-fa23-44fa-ab09-59070a9234b3",
    },
    {
        "year": 2023,
        "issuing_body": "Belmawa Ditjen Diktiristek Kemendikbudristek",
        "doc_type": "pedoman_umum_pkm",
        "title": "Pedoman Umum PKM 2023",
        "version": "2023",
        "url": "https://pkm.untag-sby.ac.id/gudang/pengumuman/1_-Pedoman-Umum-PKM-2023-11.pdf",
    },
    {
        "year": 2024,
        "issuing_body": "Belmawa Ditjen Diktiristek Kemendikbudristek",
        "doc_type": "pedoman_umum_pkm",
        "title": "Penjelasan Umum PKM 2024",
        "version": "2024",
        "url": "https://unimal.ac.id/images/Dokumen/PKM-2024/1.Penjelasan-Umum-PKM-2024.pdf",
    },
    {
        "year": 2025,
        "issuing_body": "Direktorat Pembelajaran dan Kemahasiswaan Kemdiktisaintek",
        "doc_type": "pedoman_umum_pkm",
        "title": "Pedoman Umum PKM 2025",
        "version": "2025",
        "url": "https://simpkm.unm.ac.id/Pedoman-Umum-PKM-2025.pdf",
    },
    {
        "year": 2026,
        "issuing_body": "Direktorat Pembelajaran dan Kemahasiswaan Kemdiktisaintek",
        "doc_type": "pedoman_umum_pkm",
        "title": "Panduan PKM 2026 (versi full)",
        "version": "2026",
        "url": "https://simbelmawa.kemdiktisaintek.go.id/portal/wp-content/uploads/2026/03/PANDUAN-PKM-2026_versi_full.pdf",
    },
    {
        "year": 2022,
        "issuing_body": "Pusat Prestasi Nasional",
        "doc_type": "pedoman_pimnas",
        "title": "Pedoman pelaksanaan PIMNAS ke-35 tahun 2022",
        "version": "2022",
        "url": "https://pusatprestasinasional.kemdikbud.go.id/uploads/lampiran_pengumuman/343207_1666851743.pdf",
    },
    {
        "year": 2024,
        "issuing_body": "Pusat Prestasi Nasional",
        "doc_type": "pedoman_pimnas",
        "title": "Pedoman PIMNAS ke-37 Tahun 2024",
        "version": "2024",
        "url": "https://pusatprestasinasional.kemdikbud.go.id/uploads/lampiran_pengumuman/Pedoman%20PIMNAS%20ke-37%20Tahun%202024.pdf",
    },
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_guidelines(registry=GUIDELINES, out_dir=GUIDE_DIR, overwrite=False):
    import requests

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for g in registry:
        fname = f"{g['doc_type']}_{g['year']}.pdf"
        path = out_dir / fname
        rec = dict(g, file=str(path.relative_to(REPO_DIR)), access_date=str(date.today()), status="ok")
        try:
            if overwrite or not path.exists():
                r = requests.get(g["url"], timeout=60, headers={"User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
                path.write_bytes(r.content)
            rec.update(sha256=sha256_file(path), bytes=path.stat().st_size)
        except (OSError, requests.RequestException) as e:
            rec.update(status=f"gagal: {e}")
        manifest.append(rec)
        print(f"{fname:35s} {rec['status']}")
    GUIDE_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def extract_guideline_pages(pdf_path):
    import pymupdf

    with pymupdf.open(pdf_path) as doc:
        return pd.DataFrame({"page": range(1, len(doc) + 1), "text": [p.get_text() for p in doc]})


if __name__ == "__main__":
    master = load_master()
    validate_master(master)

    themes = load_themes()
    missing = sorted(set(YEARS) - set(themes.loc[themes["pimnas_theme"].notna(), "year"]))
    if missing:
        print("Tahun tanpa tema PIMNAS:", missing)

    df = flag_themes(master, themes)

    themes.to_csv(THEME_OUT_CSV, index=False, encoding="utf-8-sig")
    df.to_csv(MASTER_OUT_CSV, index=False, encoding="utf-8-sig")
    print("Tersimpan:", MASTER_OUT_CSV, df.shape, "|", THEME_OUT_CSV, themes.shape)
    print(df.groupby("year")[["pimnas_qualified"]].agg(["size", "mean"]).round(3))
