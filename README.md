# UC-08 · Peta Titik Rawan Laka dan Tindak Lanjut Rekomendasi

> **DATA DUMMY.** Seluruh data di repositori ini sintetis (dibangkitkan generator, seed 42) dengan format menyerupai IRSMS.
> Tidak ada data operasional, data pribadi, maupun kredensial. Angka kinerja model **tidak** mewakili kinerja pada data nyata.

Projek akhir mata kuliah **Sistem Kecerdasan Buatan**, Magister Sistem Informasi, Telkom University.

| Tautan | |
|---|---|
| Dashboard online | `https://<isi-setelah-deploy>.streamlit.app` |
| Notebook Google Colab | `https://colab.research.google.com/drive/<isi-link-colab>` |

![Pratinjau dashboard](docs/pratinjau_dashboard.png)

## Kelompok

| Nama | Peran |
|---|---|
| Indra | (a) Data dan notebook Colab |
| Aldi Maulana Kartawiria | (b) Repositori, README, deploy dashboard |
| Narendra | (c) Slide, penyuntingan laporan, video |

## Masalah dan tujuan

Unit pelayanan perlu tahu **di mana titik rawan kecelakaan** berada dan **ruas jalan mana yang perlu diprioritaskan bulan depan**,
lalu memantau apakah rekomendasi tindak lanjut sudah dijalankan. Projek ini menggabungkan tiga langkah:

1. **Klasterisasi titik rawan** – DBSCAN (jarak haversine) pada koordinat kejadian laka.
2. **Prediksi risiko ruas** – peluang total bobot korban sebuah ruas pada bulan berikutnya melewati Batas Kontrol Atas (BKA).
3. **Tindak lanjut rekomendasi** – faktor pendorong per ruas, saran action plan, dan status pelaksanaan rekomendasi.

## Metode singkat

| Tahap | Isi |
|---|---|
| Data | `laka_irsms.csv` (36 kolom, 75.955 baris) dan `tindak_lanjut.csv` (12 kolom, 1.482 baris), periode 2022 – 2026 |
| Pembersihan | Hapus duplikat (1.855 baris), isi `kode_ruas`, perbaiki koordinat tertukar / desimal koma, hitung ulang total korban |
| Panel | Ruas × bulan, 750 ruas × 60 bulan |
| Target | Total bobot korban ruas bulan depan > BKA = C + 3√C (C = rata-rata periode latih = 6,48; BKA = 14,11). Bobot korban 10·MD + 5·LB + 1·LR per korban |
| Split waktu | Latih s.d. Nov 2025 · uji Des 2025 – Nov 2026 (target Jan – Des 2026) · skoring Des 2026 → prediksi Jan 2027 (tanpa label, tidak ada kebocoran) |
| Model | Logistic Regression, Random Forest, HistGradientBoosting; dibandingkan dengan baseline mayoritas dan persistence |
| Validasi | Validasi silang berurutan waktu (4 lipatan), metrik utama PR-AUC |
| Kalibrasi | Platt scaling dari prediksi out-of-fold data latih |
| Penjelasan | Kontribusi koefisien Logistic Regression per ruas; SHAP untuk HistGradientBoosting sebagai pembanding |
| Uji sensitivitas | Ambang BKA k = 2 (batas peringatan) dan k = 3 (batas aksi), UCL Pd T-09-2004-B; pembobotan Korlantas per korban, Korlantas per kejadian, AEK Bina Marga 12/3/3 |

## Hasil utama (data uji 2026)

| Model | PR-AUC | ROC-AUC | F1 | Precision@30 nasional | Precision@5 per kanwil |
|---|---|---|---|---|---|
| **Logistic Regression (terpilih)** | **0,473** | 0,789 | 0,479 | 0,639 | 0,388 |
| Random Forest | 0,467 | 0,787 | 0,465 | 0,636 | 0,390 |
| HistGradientBoosting | 0,467 | 0,790 | 0,481 | 0,639 | 0,390 |
| Baseline persistence | 0,310 | 0,682 | 0,327 | 0,494 | 0,303 |
| Baseline mayoritas | 0,158 | 0,500 | 0,000 | 0,192 | 0,201 |

- DBSCAN (eps 0,2 km, min_samples 50): **92 titik rawan**, noise 60%.
- Kalibrasi menurunkan Brier score dari 0,184 menjadi 0,108.
- Prediksi Januari 2027: **185 dari 750 ruas** berisiko tinggi (peluang ≥ ambang F1 dari validasi).
- Uji sensitivitas: korelasi peringkat Spearman seluruh ruas ≥ 0,99 di semua skenario; 27 – 30 dari 30 ruas teratas tetap sama.

## Struktur repositori

```
├── app.py                   dashboard Streamlit
├── requirements.txt         paket untuk dashboard (dipakai juga oleh Streamlit Community Cloud)
├── .streamlit/config.toml   tema gelap dashboard
├── data/                    data siap pakai dashboard (hasil ekspor notebook + 2 file referensi peta)
├── dataset/dataset_uc08.zip data mentah dummy: laka_irsms.csv dan tindak_lanjut.csv
├── notebook/                notebook Colab lengkap beserta hasil eksekusinya
└── docs/                    gambar pratinjau
```

## Menjalankan

**Dashboard di komputer sendiri** (Python 3.11 – 3.13):

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

**Notebook di Google Colab:** buka `notebook/UC08_titik_rawan_laka.ipynb` di Colab → *Runtime → Run all* →
unggah `dataset/dataset_uc08.zip` saat diminta (atau isi `DATA_URL` dengan tautan *raw* file zip di repo ini).
Di akhir notebook, `dashboard_data.zip` terunduh; isinya sama dengan folder `data/`
(kecuali `kabkota.geojson` dan `ruas_kab.csv`, yang merupakan referensi peta tetap).

## Rujukan

- Korlantas Polri (2016). *Pedoman Penentuan dan Pengkajian Lokasi Rawan Kecelakaan (Blackspot)*.
- Departemen Pekerjaan Umum (2004). *Pd T-09-2004-B Penanganan Lokasi Rawan Kecelakaan Lalu Lintas*.
- ISO 7870-2:2023. *Control charts – Part 2: Shewhart control charts*.
- Ester, M., Kriegel, H.-P., Sander, J., & Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. *KDD-96*.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods.
- Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. *NeurIPS*.
- Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *JMLR*, 12.
- Batas wilayah kab/kota pada peta dashboard: [cahyadsn/wilayah](https://github.com/cahyadsn/wilayah) (MIT License), disederhanakan.

## Keterbatasan

- Data sintetis dengan sinyal yang ditanam; metrik tidak mewakili kinerja di data nyata.
- Koordinat berada di dalam poligon kab/kota, tetapi tidak di atas geometri jalan; segmen KM pada nama ruas fiktif.
- Faktor pendorong adalah asosiasi statistik model, bukan bukti sebab-akibat.
- Volume lalu lintas harian (LHR) tidak tersedia, sehingga risiko diukur sebagai beban korban absolut.
- Bobot korban mengadaptasi pedoman Korlantas (MD 10, LB 5, LR 1) dan dihitung per korban.

## Pernyataan penggunaan AI

Kelompok menggunakan asisten AI untuk membantu penulisan kode, perancangan dashboard, dan penyusunan dokumen.
Semua keputusan pada akhirnya ada pada kelompok.
