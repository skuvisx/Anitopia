# Anitopia (アニトピア)

Platform katalog interaktif dan sistem rekomendasi anime berbasis **Artificial Intelligence** dari data MyAnimeList & AniList. Dibuat untuk UAS **TIH07 Pemrograman Web Framework (Python)**, semester ganjil 2026/2027. Co-founded by **skuvis** & **txc**.

**Teknologi:** FastAPI, Jinja2, CSS, Vanilla JavaScript, Three.js (3D Scroll), Chart.js, scikit-learn (training), numpy (inferensi ringan di server), PostgreSQL (Supabase), Vercel, dan GitHub Actions (auto-update dataset musiman).

---

## Pemetaan Soal

| Soal | Implementasi |
|---|---|
| 1a. Preprocessing, training, testing | `ml/train_model.py` (split 80/20, `random_state=42`: 3.297 latih, 825 uji) |
| 1b. Evaluasi dengan metrik | Terminal saat training, `models/metrics.json`, bagian "Cara kerja model AI" di Home |
| 1c. Model disimpan untuk website | `models/recommender.joblib` (1,8 MB), `models/score_predictor.joblib` (2,3 MB), `models/sklearn/` |
| 2i. Website FastAPI, Jinja2, CSS, JS | `main.py`, `routers/`, `templates/`, `static/` |
| 2i-a. Home: tujuan, dataset, detail model AI | `/` (Intro Anitopia, Carousel Trending, 3D Hero, Populer pada Masanya, Tujuan, Dataset, Model AI) |
| 2i-b. Contact Us | `/contact`, data anggota di `config.py` |
| 2ii. Database untuk hasil AI | `schema.sql`, tabel `recommendation_history` (PostgreSQL / Supabase dengan RLS) |
| 3a. Create | Form di `/predict` (`POST /predict`) |
| 3b. Read | Riwayat di `/predict` dan tombol "Lihat" |
| 3c. Delete | Tombol "Hapus" di riwayat (`POST /predict/hapus/{id}`), terlindungi cookie `owner_token` |
| 4. Laporan PDF | Disusun dari dokumentasi kode, metrik evaluasi, isi database, dan video demonstrasi |

---

## Fitur Utama

- **Intro & Carousel Trending Hari Ini:** Banner intro **Anitopia** di tengah atas diikuti carousel *Trending hari ini* yang bisa digeser kiri–kanan ala platform streaming (live via Jikan API + fallback otomatis AniList GraphQL), dilengkapi tautan langsung ke platform streaming legal (**Netflix, Crunchyroll, Bstation, Muse Indonesia, MyAnimeList**, serta platform streaming resmi dari API).
- **Switch Tema Terang / Gelap Manual:** Tombol switch Dark/Light di bar menu atas yang tersimpan di `localStorage` dan otomatis menyinkronkan warna Chart.js dan animasi 3D.
- **3D Scroll Three.js & Animasi Interaktif:** Kelopak sakura 3D (`InstancedMesh` 1 draw-call) + ornamen kristal yang mengikuti scroll, efek 3D tilt poster, *scroll progress bar*, dekorasi sakura melayang di navbar, serta **karakter anime chibi interaktif (*Ani-chan*)** yang berjalan, melompat, dan memunculkan pop-up berbeda di setiap bagian halaman.
- **Responsif Desktop & Mobile:** Layout presisi untuk layar desktop maupun HP (modal detail anti-overflow, kartu pipeline langkah 2 kolom, tab katalog horizontal swipe, dan kartu riwayat mobile).
- **Auto-Update Dataset Musiman:** Dataset diperbarui sampai rilisan terbaru **2024–2026 (dan Winter 2027)** via AniList GraphQL + Jikan API (`ml/fetch_dataset.py`), serta terjadwal otomatis setiap minggu lewat GitHub Actions (`.github/workflows/update-dataset.yml`) agar Vercel selalu menampilkan data & tren terbaru.

---

## Model AI

1. **Rekomendasi Content-Based (`TF-IDF + Cosine Similarity + MMR`):**
   - Setiap anime diubah menjadi vektor TF-IDF (3.000 kata dan frasa) dari genre (bobot 3x), studio (2x), dan sinopsis (1x).
   - Input pengguna (60% anime favorit, 40% genre & kata kunci suasana) dibandingkan dengan cosine similarity. Dari 30 kandidat teratas, 5 dipilih dengan **Maximal Marginal Relevance** (MMR, Carbonell & Goldstein 1998, λ = 0,7) dengan aturan satu judul per waralaba.
   - **Evaluasi (825 anime uji):** `Precision@5 = 0,260`, `Hit rate@5 = 0,676`, keragaman daftar (`ILD`) `= 0,897` (tanpa MMR: `P@5 0,277`, `ILD 0,875`; pembanding acak `0,102`, populer `0,109`).
2. **Prediksi Skor (`Ridge` vs `Random Forest`):**
   - Memperkirakan skor MyAnimeList dari 30 topik TruncatedSVD + jumlah anggota, favorit, episode, tahun, dan tipe.
   - **Random Forest terpilih:** `MAE = 0,362`, `RMSE = 0,492`, `R² = 0,553`, akurasi tier `67,7%` (vs Ridge: `MAE 0,368`, `RMSE 0,503`, `R² 0,533`).

> **Kenapa server memakai `numpy`, bukan `scikit-learn`:** Paket `scikit-learn` + `SciPy` (~140 MB) membuat bundle serverless Vercel melewati batas 225 MB. Setelah training, parameter model diekspor ke array `numpy` (`inferensi.py`) dan diverifikasi oleh `train_model.py` agar output-nya identik dengan `scikit-learn`.

---

## Dataset

`data/anime_dataset.csv` menggabungkan **Kaggle Anime Dataset 2023** dengan pembaruan otomatis **2024–2026+** dari **AniList Public GraphQL API** dan **Jikan API** (total **25.370 baris mentah** → **4.122 anime bersih** setelah penyaringan tipe TV/Movie/ONA/OVA, rilis 1990–2027, tanpa konten dewasa):
- Era 1990s: `167` anime | 2000s: `825` anime | 2010s: `1.926` anime | 2020s: `1.204` anime (termasuk `174` judul 2024, `162` judul 2025, `198` judul 2026, dan `16` judul awal 2027).

---

## Menjalankan di Laptop (Windows)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

1. Di pgAdmin, buat database `db_anitopia`, lalu jalankan isi `schema.sql` di Query Tool.
2. Salin `.env.example` menjadi `.env`, sesuaikan `DATABASE_URL`.
3. Jalankan server lalu buka `http://127.0.0.1:8000`:

```powershell
uvicorn main:app --reload
```

Cek kesehatan koneksi database di `/api/health` dan dokumentasi Swagger di `/docs`.

---

## Memperbarui Dataset & Melatih Ulang Model

```powershell
pip install -r requirements-ml.txt
python ml/fetch_dataset.py --cepat
python ml/train_model.py
```

Uji otomatis end-to-end (Create, Read, Delete & validasi):

```powershell
python tests/uji_alur.py
```

---

## Deploy ke Vercel + Supabase

1. Push repository ke GitHub (`.vercelignore` mengecualikan dataset mentah, `ml/`, `tests/`, `.github/`, dan `models/sklearn/` agar bundle tetap kecil).
2. Di **Supabase** (region Singapore): buka **SQL Editor**, jalankan isi `schema.sql` (sudah menyalakan Row Level Security / RLS).
3. Klik **Connect** → salin URI **Transaction pooler** (port `6543`, `...pooler.supabase.com`) dan ganti `[YOUR-PASSWORD]` dengan password database (gunakan huruf & angka saja).
4. Di **Vercel**: import repository (Framework Preset **FastAPI**), tambahkan Environment Variable `DATABASE_URL` berisi URI Supabase tadi, set Function Region ke **Singapore (`sin1`)**, lalu **Deploy**.
5. Buka `/api/health` di domain Vercel untuk memastikan database tertulis `terhubung`.

---

## Struktur Project

```text
main.py                               aplikasi FastAPI (entrypoint lokal dan Vercel)
config.py                             path, DATABASE_URL, data anggota Contact Us
database.py                           koneksi psycopg2 dan query CRUD riwayat
ai.py                                 memuat model .joblib dan menjalankan rekomendasi
inferensi.py                          TF-IDF, cosine similarity, MMR, & Random Forest versi numpy
fitur.py                              aturan fitur bersama antara training dan server
katalog.py                            filter katalog, live trending (Jikan + AniList), tautan tonton
routers/halaman.py                    Home, Katalog, Rekomendasi (Create, Read, Delete), Contact Us
routers/api.py                        /api/anime, /api/anime/{id}, /api/trending, /api/health
ml/                                   fetch_dataset.py (AniList + Jikan), train_model.py
data/                                 anime_dataset.csv (mentah), katalog.json (4.122 anime bersih)
models/                               recommender.joblib, score_predictor.joblib, metrics.json, dataset_stats.json
templates/                            base.html, home.html, catalog.html, predict.html, contact.html, _komponen.html
static/css/style.css                  desain responsif Desktop & Mobile, Dark/Light theme, animasi sakura & maskot
static/js/                            main.js, home.js, catalog.js, predict.js, scene3d.js, mascot.js
.github/workflows/update-dataset.yml  auto-update dataset & retrain model mingguan otomatis
schema.sql                            struktur tabel PostgreSQL + RLS Supabase
tests/uji_alur.py                     uji alur otomatis dari ujung ke ujung
```

## Sumber dan Lisensi

- Data anime dari MyAnimeList & AniList (Kaggle Anime Dataset 2023, [AniList GraphQL API](https://anilist.co), dan [Jikan API](https://jikan.moe)). Poster milik pemegang hak masing-masing.
- Font Dela Gothic One dan Overpass berlisensi SIL Open Font License (`static/fonts/LISENSI-FONT.txt`).
- Chart.js & Three.js berlisensi MIT.
