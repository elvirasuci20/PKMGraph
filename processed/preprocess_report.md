# Laporan Preprocessing PKMGraph

Dibuat otomatis oleh `preprocess_pkmgraph.py` pada 10-12-2026.

## 1. Ringkasan data

| Split | Tahun | Proyek | Finalis | % Finalis |
|---|---|---|---|---|
| train | 2022-2024 | 9,707 | 1,238 | 12.8% |
| val | 2025 | 1,470 | 366 | 24.9% |
| test | 2026 | 1,001 | 365 | 36.5% |
| **total** | 2022-2026 | **12,178** | **1,969** | **16.2%** |

- Institusi unik (`institution_code`): **539**
- Model embedding judul: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-d)
- Missing value: judul = 0, skema = 0, institusi = 0

## 2. Fitur proyek

| Blok fitur | Dimensi | Keterangan |
|---|---|---|
| Embedding judul (SBERT) | 384 | L2-normalized, tidak di-scale |
| Panjang judul | 1 | jumlah kata, z-score dengan mean/std train |
| Skema (one-hot) | 8 | K, KC, KI, PI, PM, RE, RSH, VGK |
| **Total** | **393** | 12,178 proyek |

> `theme_cos_sim` **tidak** dipakai sebagai fitur: Buku Saku PIMNAS terbit setelah pengumuman pendanaan (melanggar information cutoff). Kolomnya hanya dibawa di `project_table.csv` untuk analisis tema terpisah.

## 3. Fitur institusi (riwayat siklus sebelumnya)

| Parameter | Nilai |
|---|---|
| Fitur | `log1p(jumlah proyek)` dan rate lolos ter-smoothing, di-z-score (statistik train) |
| Smoothing (pseudo-count) | 5.0 |
| Prior siklus pertama (2022) | 0.5 |
| Uji kebocoran label | lolos |

| Split | Proyek dari institusi yang punya riwayat |
|---|---|
| val | 96.8% |
| test | 97.7% |

## 4. Topik (dipelajari dari embedding judul train)

- Metode terpilih: kmeans (parameter 15), silhouette tertinggi = 0.0863, noise 0.0%
- Jumlah topik **K = 15**, topik kosong di train: **0**
- Ukuran topik di train (min / median / maks): **354 / 626 / 914** proyek
- Proyek val/test ditempel ke centroid hasil train (tidak ada refit)

<details><summary>Kata kunci tiap topik</summary>

| Topik | Proyek train | Kata kunci |
|---|---|---|
| 0 | 547 | delivery, antikanker, kanker, payudara, sel, tikus |
| 1 | 511 | kabupaten, desa, daun, pemanfaatan, ekstrak, limbah |
| 2 | 418 | melitus, antidiabetes, mellitus, diabetes, ulkus, kolesterol |
| 3 | 354 | ikan, nelayan, lele, pakan, laut, tulang |
| 4 | 687 | monitoring, things, machine, internet, pendeteksi, sensor |
| 5 | 914 | pembelajaran, augmented, matematika, siswa, literasi, reality |
| 6 | 710 | tio, ion, zno, komposit, baterai, katalis |
| 7 | 626 | solar, water, listrik, energi, air, surya |
| 8 | 767 | kekerasan, mental, seksual, remaja, diri, self |
| 9 | 546 | staphylococcus, antibakteri, bakteri, penyebab, vitro, senyawa |
| 10 | 846 | pertanian, waste, eco, ekonomi, berkelanjutan, pemberdayaan |
| 11 | 859 | edible, buah, tanaman, kelapa, antioksidan, organik |
| 12 | 584 | keuangan, umkm, platform, digital, sosial, kota |
| 13 | 759 | suku, tradisi, budaya, wisata, kearifan, pkk |
| 14 | 579 | mask, wajah, rambut, aromaterapi, jerawat, spray |

</details>

## 5. File keluaran (`processed/`)

| File | Isi |
|---|---|
| `project_features.npz` | fitur 393-d, label, tahun, split, topik, indeks institusi/skema, embedding judul |
| `project_table.csv` | tabel proyek lengkap (termasuk kolom tema untuk analisis terpisah) |
| `institution_features.npz`, `institution_history.csv`, `institution_index.csv` | fitur & riwayat institusi per tahun |
| `topic_centroids.npy`, `topic_labels.csv` | centroid topik dan kata kuncinya |
| `preprocess_config.json` | parameter, scaler, nama fitur (untuk reproduksi) |
