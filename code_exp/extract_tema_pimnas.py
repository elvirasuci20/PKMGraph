import re
from pathlib import Path

import pandas as pd
import pymupdf

REPO_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_DIR / "data"
DOC_DIR = DATA_DIR / "documents"
(DATA_DIR / "raw").mkdir(parents=True, exist_ok=True)
OUT_CSV = DATA_DIR / "raw" / "Tema_PIMNAS.csv"

SOURCES = {
    2022: dict(file="Buku Saku Pimnas 35 tahun 2022.pdf", pimnas_ke=35,
               host="Universitas Muhammadiyah Malang", host_pattern=r"Universitas Muhammadiyah Malang",
               url="https://pusatprestasinasional.kemendikdasmen.go.id/uploads/lampiran/Buku%20Saku%20Pimnas%2035%20%20UMM%20tahun%202022%20%281%29.pdf"),
    2023: dict(file="Buku Saku Pimnas 36 tahun 2023.pdf", pimnas_ke=36,
               host="Universitas Padjadjaran", host_pattern=r"Universitas Padjadjaran", url=""),
    2024: dict(file="Buku Saku Pimnas 37 tahun 2024.pdf", pimnas_ke=37,
               host="Universitas Airlangga", host_pattern=r"Universitas Airlangga", url=""),
    2025: dict(file="Buku Saku Pimnas 38 tahun 2025.pdf", pimnas_ke=38,
               host="Universitas Hasanuddin", host_pattern=r"Universitas Hasanuddin", url=""),
    2026: dict(file="Buku Saku Pimnas 39 tahun 2026.pdf", pimnas_ke=39,
               host="Universitas Diponegoro", host_pattern=r"Universitas Diponegoro|\(UNDIP\)",
               url="https://pimnas39.undip.ac.id/wp-content/uploads/2026/10/Buku_Saku_PIMNAS_39_2026_UNDIP-16102026-v2.pdf"),
}
HEADING = re.compile(r"(?m)^\s*(\d+\.\d+\.?)\s+Tema(?:\s+dan\s+Logo)?(?:\s+PIMNAS(?:\s+\d+)?)?\s*$")
QUOTE = re.compile(r"[“\"]([^”\"]{15,400})[”\"]\.?")


def norm(s):
    """Rapikan spasi/baris baru dari hasil ekstraksi PDF."""
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"(?<=\w)-\s+(?=\d)", "-", s)  # "ke- 37" -> "ke-37"


def is_toc(text, end_pos):
    """Baris daftar isi memakai titik-titik panjang tepat setelah judul."""
    return "...." in text[end_pos:end_pos + 40]


def find_theme(pdf_path):
    """Cari halaman bagian Tema -> dict(page, section, title, text) atau None."""
    with pymupdf.open(pdf_path) as doc:
        for i, page in enumerate(doc, 1):
            text = page.get_text()
            for m in HEADING.finditer(text):
                after = text[m.end():]
                if is_toc(text, m.end()) or "...." in text[m.start():m.end() + 40]:
                    continue
                q = QUOTE.search(after)
                if not q:
                    continue
                section_text = norm(after[:q.end()])
                return dict(page=i, section=norm(m.group(0)), title=norm(q.group(1)),
                            text=section_text)
    return None


def find_host(pdf_path, host, pattern):
    """Verifikasi tuan rumah muncul di halaman awal dokumen; bila tidak, kembalikan None."""
    with pymupdf.open(pdf_path) as doc:
        for page in list(doc)[:15]:
            if re.search(pattern, page.get_text()):
                return host
    return None


def build_theme_table(doc_dir=DOC_DIR):
    rows = []
    for year, src in SOURCES.items():
        path = doc_dir / src["file"]
        if not path.exists():
            print(f"[{year}] file tidak ditemukan: {path}")
            rows.append(dict(tahun=year, pimnas_ke=src["pimnas_ke"], nama_dokumen=src["file"],
                             jenis_sumber="primer", url=src["url"]))
            continue
        res = find_theme(path)
        if res is None:
            print(f"[{year}] bagian Tema tidak ditemukan otomatis -> isi manual")
            rows.append(dict(tahun=year, pimnas_ke=src["pimnas_ke"], nama_dokumen=src["file"],
                             jenis_sumber="primer", url=src["url"]))
            continue
        rows.append(dict(
            tahun=year,
            pimnas_ke=src["pimnas_ke"],
            universitas_tuan_rumah=find_host(path, src["host"], src["host_pattern"]),
            tema=res["title"],
            teks_tema=res["text"],
            nama_dokumen=src["file"],
            jenis_sumber="primer",   # dibaca langsung dari dokumen Buku Saku/Pedoman
            url=src["url"],
            halaman=res["page"],
            bagian=res["section"],
        ))
        print(f"[{year}] hal. {res['page']} ({res['section']}): {res['title'][:70]}...")
    return pd.DataFrame(rows)


if __name__ == "__main__":
    th = build_theme_table()
    th["tema_len_kata"] = th["tema"].str.split().str.len()
    th["teks_tema_len_kata"] = th["teks_tema"].str.split().str.len()
    th.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print("\nTersimpan:", OUT_CSV, th.shape)
    print(th[["tahun", "pimnas_ke", "universitas_tuan_rumah", "halaman",
              "tema_len_kata", "teks_tema_len_kata"]].to_string(index=False))
    print("\nPeriksa manual setiap baris sebelum di-embed (kolom tema & teks_tema).")
