"""Soal 1: preprocessing, training, testing, evaluasi, dan simpan model Anitopia.

Jalankan dari folder project:
    python ml/train_model.py

Input : data/anime_dataset.csv (kolom format Kaggle "Anime Dataset 2023")
Output: data/katalog.json             katalog bersih yang dibaca website
        models/recommender.joblib     Model 1, content-based (TF-IDF + cosine similarity)
        models/score_predictor.joblib Model 2, prediksi skor (Ridge vs Random Forest)
        models/metrics.json           hasil evaluasi, ditampilkan di Home
        models/dataset_stats.json     statistik dataset, ditampilkan di Home
        models/sklearn/*.joblib       objek scikit-learn asli (untuk dibuka ulang di Python)

Dua file .joblib pertama berisi parameter hasil training dalam bentuk array numpy, supaya website
bisa menjalankannya tanpa scikit-learn (lihat inferensi.py). Sebelum disimpan, hasilnya dicek
harus sama dengan hasil scikit-learn.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import inferensi  # noqa: E402
from fitur import (ERA, KOLAM_MMR, LAMBDA_MMR, MIN_SINOPSIS, TIPE,  # noqa: E402
                   baris_prediktor, bersihkan_sinopsis, bobot_populer, era_dari_tahun, inti_judul, normal_judul, teks_fitur, tier,
                   waralaba_sama)

ACAK = 42
K = 5
AMBANG_JACCARD = 0.5   # rekomendasi dianggap relevan kalau genre-nya mirip minimal 50%
MIN_ANGGOTA = 25_000   # buang anime yang terlalu jarang ditonton (data tipis)


def tfidf():
    return TfidfVectorizer(max_features=3000, stop_words="english", ngram_range=(1, 2),
                           sublinear_tf=True, min_df=2)


# ---------------------------------------------------------------- preprocessing
def muat_dataset():
    df = pd.read_csv(ROOT / "data" / "anime_dataset.csv")
    mentah = len(df)
    df = df.replace("UNKNOWN", np.nan).drop_duplicates("anime_id")

    angka = {"Score": "skor", "Episodes": "episode", "Members": "anggota",
             "Favorites": "favorit", "Scored By": "skor_oleh"}
    for asal, baru in angka.items():
        df[baru] = pd.to_numeric(df[asal], errors="coerce")

    teks_tanggal = df["Premiered"].fillna("") + " " + df["Aired"].fillna("")
    df["tahun"] = teks_tanggal.str.extract(r"((?:19|20)\d\d)")[0].astype(float)
    df["musim"] = df["Premiered"].str.extract(r"^(spring|summer|fall|winter)", expand=False)

    dewasa = df["Genres"].str.contains("Hentai|Erotica", na=False) | df["Rating"].str.startswith("Rx", na=False)
    # Anime rilis 2024 ke atas cukup 5.000 anggota/popularitas agar rilisan terbaru (termasuk 2025-2026) terindeks lengkap
    ambang_anggota = np.where(df["tahun"] >= 2024, 5_000, MIN_ANGGOTA)
    df = df[~dewasa & df["Type"].isin(TIPE) & (df["tahun"] >= 1990) & (df["anggota"] >= ambang_anggota)]

    pisah = lambda s: [x.strip() for x in str(s).split(",") if x.strip() and s == s]  # noqa: E731
    df = df.assign(
        genre=df["Genres"].map(pisah),
        studio=df["Studios"].map(pisah),
        sinopsis=df["Synopsis"].fillna("").map(bersihkan_sinopsis),
    )
    df["tahun"] = df["tahun"].astype(int)
    df["era"] = df["tahun"].map(era_dari_tahun)
    df = df.sort_values("anggota", ascending=False).reset_index(drop=True)
    print(f"Dataset: {mentah} baris mentah -> {len(df)} anime setelah dibersihkan")
    return df, mentah


def ke_katalog(df):
    """Bentuk ringkas tiap anime. Urutannya sama dengan baris matriks recommender."""
    def bersih(v):
        return None if pd.isna(v) else v

    def bulat(v):
        return None if pd.isna(v) else int(v)

    hasil = []
    for r in df.to_dict("records"):
        hasil.append({
            "id": int(r["anime_id"]),
            "judul": r["Name"],
            "judul_en": bersih(r["English name"]),
            "genre": r["genre"],
            "studio": r["studio"],
            "sinopsis": r["sinopsis"],
            "skor": bersih(r["skor"]),
            "skor_oleh": bulat(r["skor_oleh"]),
            "anggota": int(r["anggota"]),
            "favorit": bulat(r["favorit"]) or 0,
            "tahun": int(r["tahun"]),
            "musim": bersih(r["musim"]),
            "era": r["era"],
            "tipe": r["Type"],
            "episode": bulat(r["episode"]),
            "status": bersih(r["Status"]),
            "rating": bersih(r["Rating"]),
            "sumber": bersih(r["Source"]),
            "poster": bersih(r["Image URL"]),
            "mal_url": f"https://myanimelist.net/anime/{int(r['anime_id'])}",
        })
    return hasil


# ---------------------------------------------------------------- model 1: rekomendasi
def top_k(skor_baris, inti_kueri, inti_kandidat, judul_kandidat, k=K):
    hasil = []
    for j in np.argsort(-skor_baris):
        if waralaba_sama(inti_kueri, inti_kandidat[j], judul_kandidat[j]):
            continue  # jangan rekomendasikan sekuel atau movie dari anime itu sendiri
        hasil.append(j)
        if len(hasil) == k:
            break
    return hasil


def top_k_mmr(skor_baris, X, inti_kueri, inti_kandidat, judul_kandidat, k=K):
    """Sama dengan website: ambil 30 kandidat teratas, lalu pilih 5 dengan MMR."""
    kolam = top_k(skor_baris, inti_kueri, inti_kandidat, judul_kandidat, k=KOLAM_MMR)
    V = X[kolam]
    return [kolam[p] for p in inferensi.mmr(skor_baris[kolam], (V @ V.T).toarray(), k, LAMBDA_MMR)]


def keragaman(rek, X):
    """Intra-list diversity: 1 dikurangi rata-rata cosine antarpasangan di daftar rekomendasi."""
    M = (X[rek] @ X[rek].T).toarray()
    return 1 - M[np.triu_indices(len(rek), 1)].mean()


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def nilai(daftar_rek, genre_kueri, genre_kandidat):
    relevan = [jaccard(genre_kueri, genre_kandidat[j]) >= AMBANG_JACCARD for j in daftar_rek]
    return sum(relevan) / K, float(any(relevan))


def evaluasi_rekomendasi(df, latih, uji):
    """Uji tanpa bocoran: kueri hanya berisi sinopsis + studio (genre disembunyikan),
    lalu dicek apakah 5 anime yang ditemukan memang ber-genre mirip."""
    vec = tfidf().fit(df.loc[latih, "dok"])
    X_latih = vec.transform(df.loc[latih, "dok"])
    Q = vec.transform(df.loc[uji, "dok_tanpa_genre"])
    S = (Q @ X_latih.T).toarray()
    # urutan sama dengan yang dipakai website: dikali bobot popularitas, sinopsis pendek dibuang
    urutan = S * bobot_populer(df.loc[latih, "anggota"]) * df.loc[latih, "kandidat"].to_numpy()

    g_latih = df.loc[latih, "genre"].tolist()
    i_latih = df.loc[latih, "inti"].tolist()
    j_latih = df.loc[latih, "judul_norm"].tolist()
    populer = np.argsort(-df.loc[latih, "anggota"].to_numpy())
    rng = np.random.default_rng(ACAK)

    model, tanpa_mmr, acak, pop, kemiripan, ild, ild_tanpa = [], [], [], [], [], [], []
    for baris, (genre_q, inti_q) in enumerate(zip(df.loc[uji, "genre"], df.loc[uji, "inti"])):
        rek = top_k_mmr(urutan[baris], X_latih, inti_q, i_latih, j_latih)
        model.append(nilai(rek, genre_q, g_latih))
        kemiripan.append(S[baris, rek].mean())
        ild.append(keragaman(rek, X_latih))
        polos = top_k(urutan[baris], inti_q, i_latih, j_latih)
        tanpa_mmr.append(nilai(polos, genre_q, g_latih))
        ild_tanpa.append(keragaman(polos, X_latih))
        lain = lambda j: not waralaba_sama(inti_q, i_latih[j], j_latih[j])  # noqa: E731
        acak.append(nilai([j for j in rng.choice(len(latih), 20, replace=False) if lain(j)][:K], genre_q, g_latih))
        pop.append(nilai([j for j in populer[:20] if lain(j)][:K], genre_q, g_latih))

    def rata(xs, i):
        return round(float(np.mean([x[i] for x in xs])), 4)

    return {
        "precision_at_5": rata(model, 0),
        "hit_rate_at_5": rata(model, 1),
        "rata_kemiripan_cosine": round(float(np.mean(kemiripan)), 4),
        "keragaman_ild": round(float(np.mean(ild)), 4),
        "lambda_mmr": LAMBDA_MMR,
        "tanpa_mmr": {"precision_at_5": rata(tanpa_mmr, 0), "hit_rate_at_5": rata(tanpa_mmr, 1),
                      "keragaman_ild": round(float(np.mean(ild_tanpa)), 4)},
        "baseline_acak": {"precision_at_5": rata(acak, 0), "hit_rate_at_5": rata(acak, 1)},
        "baseline_populer": {"precision_at_5": rata(pop, 0), "hit_rate_at_5": rata(pop, 1)},
        "ambang_jaccard": AMBANG_JACCARD,
        "k": K,
        "jumlah_kueri_uji": len(uji),
    }


def ekspor_tfidf(vec):
    return {"kosakata": {t: int(j) for t, j in vec.vocabulary_.items()}, "idf": vec.idf_.copy(),
            "stop": frozenset(vec.get_stop_words())}


def latih_rekomendasi_final(df):
    """Model yang dipakai website dilatih ulang dengan seluruh katalog."""
    vec = tfidf().fit(df["dok"])
    X = vec.transform(df["dok"]).tocsr()
    X.sort_indices()
    m = ekspor_tfidf(vec) | {"data": X.data.copy(), "indices": X.indices.astype(np.int32),
                             "indptr": X.indptr.astype(np.int64), "istilah": list(vec.get_feature_names_out())}

    # Cek: TF-IDF versi numpy harus sama dengan TfidfVectorizer
    for i in np.random.default_rng(ACAK).choice(len(df), 50, replace=False):
        assert np.allclose(inferensi.tfidf(df.at[i, "dok"], m), X[i].toarray().ravel()), "TF-IDF numpy beda"
        assert np.allclose(inferensi.baris(m, i), X[i].toarray().ravel())

    inti = df["inti"].tolist()
    judul = df["judul_norm"].tolist()
    populer = bobot_populer(df["anggota"])
    kandidat = df["kandidat"].to_numpy()

    # Kalibrasi persen kecocokan. Cosine kueri teks pendek jauh lebih kecil daripada cosine
    # antaranime, jadi tiap jenis kueri punya tabel sendiri: persen = posisi cosine di antara
    # cosine top-5 yang biasa muncul untuk kueri jenis itu (simulasi dari 600 anime acak).
    rng = np.random.default_rng(ACAK)
    kumpulan = {"favorit": [], "genre": [], "kata": []}
    for i in rng.choice(len(df), min(600, len(df)), replace=False):
        genre = list(rng.choice(df.at[i, "genre"], min(len(df.at[i, "genre"]), rng.integers(1, 4)),
                                replace=False)) if df.at[i, "genre"] else []
        kata = [w for w in df.at[i, "sinopsis"].lower().split() if w.isalpha() and len(w) > 4]
        suasana = " ".join(rng.choice(kata, min(3, len(kata)), replace=False)) if kata else ""
        kueri = {"favorit": [inferensi.vektor_kueri(m, i), inferensi.vektor_kueri(m, i, teks_fitur(genre, [], suasana))],
                 "genre": [inferensi.vektor_kueri(m, None, teks_fitur(genre, [], "")),
                           inferensi.vektor_kueri(m, None, teks_fitur(genre, [], suasana))],
                 "kata": [inferensi.vektor_kueri(m, None, suasana)]}
        for jenis, daftar in kueri.items():
            for q in daftar:
                if q is None:
                    continue
                sims = inferensi.kemiripan(m, q)
                kumpulan[jenis] += [sims[j] for j in top_k_mmr(sims * populer * kandidat, X, inti[i], inti, judul)]
    kalibrasi = {j: np.percentile(v, np.arange(101)) for j, v in kumpulan.items()}

    m |= {"kalibrasi": kalibrasi, "inti": inti, "judul": judul, "populer": populer, "kandidat": kandidat}
    return m, {"vectorizer": vec, "matriks": X}


# ---------------------------------------------------------------- model 2: prediksi skor
def praproses_skor():
    teks = make_pipeline(tfidf(), TruncatedSVD(n_components=30, random_state=ACAK))
    return ColumnTransformer([
        ("teks", teks, 0),
        ("angka", StandardScaler(), [1, 2, 3, 4]),
        ("tipe", OneHotEncoder(handle_unknown="ignore"), [5]),
    ])


def nama_fitur(pipa):
    pre = pipa[0]
    nama = [f"Topik teks {i + 1}" for i in range(30)]
    nama += ["Jumlah anggota (log)", "Jumlah favorit (log)", "Jumlah episode (log)", "Tahun rilis"]
    nama += [f"Tipe {t}" for t in pre.named_transformers_["tipe"].categories_[0]]
    return nama


def kata_topik(pipa, nomor):
    vec, svd = (s[1] for s in pipa[0].named_transformers_["teks"].steps)
    istilah = vec.get_feature_names_out()
    kata = []
    for i in np.argsort(-np.abs(svd.components_[nomor])):
        t = istilah[i]
        if " " in t and ("g_" in t or "s_" in t):
            continue  # bigram buatan dari token genre/studio yang diulang, tidak bermakna
        kata.append(t.replace("g_", "genre ").replace("s_", "studio "))
        if len(kata) == 6:
            break
    return kata


def latih_prediksi_skor(katalog):
    data = [a for a in katalog if a["skor"] is not None]
    X = np.array([baris_prediktor(a) for a in data], dtype=object)
    y = np.array([a["skor"] for a in data])
    X_latih, X_uji, y_latih, y_uji = train_test_split(X, y, test_size=0.2, random_state=ACAK)

    kandidat = {
        "ridge": make_pipeline(praproses_skor(), Ridge(alpha=1.0)),
        "random_forest": make_pipeline(praproses_skor(), RandomForestRegressor(
            n_estimators=150, max_depth=12, min_samples_leaf=3, n_jobs=-1, random_state=ACAK)),
    }
    hasil = {}
    for nama, pipa in kandidat.items():
        mulai = datetime.now()
        pipa.fit(X_latih, y_latih)
        pred = pipa.predict(X_uji)
        hasil[nama] = {
            "mae": round(float(mean_absolute_error(y_uji, pred)), 4),
            "rmse": round(float(np.sqrt(mean_squared_error(y_uji, pred))), 4),
            "r2": round(float(r2_score(y_uji, pred)), 4),
            "akurasi_tier": round(float(accuracy_score([tier(v) for v in y_uji], [tier(v) for v in pred])), 4),
            "detik_latih": round((datetime.now() - mulai).total_seconds(), 2),
        }

    terpilih = min(hasil, key=lambda n: hasil[n]["rmse"])
    pipa = kandidat[terpilih]
    ekspor = ekspor_prediktor(pipa, terpilih)
    sampel = X_uji[:300]
    assert np.allclose(inferensi.prediksi(ekspor, sampel.tolist()), pipa.predict(sampel), atol=1e-6), \
        "prediksi numpy beda dengan scikit-learn"
    penting = []
    if terpilih == "random_forest":
        bobot = pipa[-1].feature_importances_
        nama = nama_fitur(pipa)
        for i in np.argsort(-bobot)[:8]:
            item = {"nama": nama[i], "nilai": round(float(bobot[i]), 4)}
            if nama[i].startswith("Topik"):
                item["kata"] = kata_topik(pipa, i)
            penting.append(item)

    ringkas = {
        "baseline": "ridge", "utama": "random_forest", "terpilih": terpilih,
        "data_latih": len(X_latih), "data_uji": len(X_uji),
        "skor_rata_uji": round(float(y_uji.mean()), 3),
        "hasil": hasil, "fitur_penting": penting,
    }
    return pipa, ekspor, ringkas


def ekspor_prediktor(pipa, nama):
    pre = pipa[0]
    vec, svd = (s[1] for s in pre.named_transformers_["teks"].steps)
    skala = pre.named_transformers_["angka"]
    p = {"jenis": nama, "nama": nama, "tfidf": ekspor_tfidf(vec), "svd": svd.components_.copy(),
         "rata": skala.mean_.copy(), "skala": skala.scale_.copy(),
         "tipe": [str(t) for t in pre.named_transformers_["tipe"].categories_[0]]}
    model = pipa[-1]
    if nama == "ridge":
        p |= {"koef": model.coef_.copy(), "intersep": float(model.intercept_)}
    else:
        p["pohon"] = [(t.tree_.children_left.copy(), t.tree_.children_right.copy(), t.tree_.feature.copy(),
                       t.tree_.threshold.copy(), t.tree_.value[:, 0, 0].copy()) for t in model.estimators_]
    return p


# ---------------------------------------------------------------- statistik dataset
def statistik(df, mentah):
    def hitung(s, n=None):
        return {str(k): int(v) for k, v in s.value_counts().head(n).items()}

    skor = df["skor"].dropna()
    tepi = np.arange(5.0, 9.51, 0.5)
    hist, _ = np.histogram(skor.clip(5.0, 9.49), bins=tepi)
    return {
        "baris_sumber": mentah,
        "jumlah_anime": len(df),
        "jumlah_kolom_asli": 24,
        "kolom_dipakai": ["judul", "genre", "studio", "sinopsis", "skor", "anggota", "favorit",
                          "tahun", "musim", "tipe", "episode", "status", "rating", "poster"],
        "rentang_tahun": [int(df["tahun"].min()), int(df["tahun"].max())],
        "punya_skor": int(skor.size),
        "skor_rata": round(float(skor.mean()), 2),
        "per_era": {e: int((df["era"] == e).sum()) for e in ERA},
        "per_tahun": {str(t): int(n) for t, n in df["tahun"].value_counts().sort_index().items()},
        "genre_teratas": hitung(df["genre"].explode(), 12),
        "studio_teratas": hitung(df["studio"].explode(), 8),
        "tipe": hitung(df["Type"]),
        "distribusi_skor": {f"{a:.1f}-{a + 0.5:.1f}": int(n) for a, n in zip(tepi[:-1], hist)},
        "diperbarui": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "sumber": f"MyAnimeList (Kaggle Dataset + Jikan API otomatis s/d {int(df['tahun'].max())})",
    }


def main():
    df, mentah = muat_dataset()
    df["dok"] = [teks_fitur(g, s, t) for g, s, t in zip(df["genre"], df["studio"], df["sinopsis"])]
    df["dok_tanpa_genre"] = [teks_fitur(g, s, t, pakai_genre=False)
                             for g, s, t in zip(df["genre"], df["studio"], df["sinopsis"])]
    df["inti"] = df["Name"].map(inti_judul)
    df["judul_norm"] = df["Name"].map(normal_judul)
    df["kandidat"] = (df["sinopsis"].str.len() >= MIN_SINOPSIS).astype(float)
    katalog = ke_katalog(df)

    latih, uji = train_test_split(df.index.to_numpy(), test_size=0.2, random_state=ACAK)
    print(f"Split 80/20: {len(latih)} data latih, {len(uji)} data uji")

    print("\n[Model 1] Content-based recommender (TF-IDF + cosine similarity)")
    m_rek = evaluasi_rekomendasi(df, latih, uji)
    print(f"  Precision@5 {m_rek['precision_at_5']:.3f}  Hit rate@5 {m_rek['hit_rate_at_5']:.3f}  "
          f"rata cosine {m_rek['rata_kemiripan_cosine']:.3f}  ILD {m_rek['keragaman_ild']:.3f}")
    print(f"  Tanpa MMR       P@5 {m_rek['tanpa_mmr']['precision_at_5']:.3f}  "
          f"ILD {m_rek['tanpa_mmr']['keragaman_ild']:.3f}")
    print(f"  Baseline acak   P@5 {m_rek['baseline_acak']['precision_at_5']:.3f}  "
          f"populer P@5 {m_rek['baseline_populer']['precision_at_5']:.3f}")
    rekomender, rekomender_sklearn = latih_rekomendasi_final(df)

    print("\n[Model 2] Prediksi skor (Ridge baseline vs Random Forest)")
    pipa_skor, prediktor, m_skor = latih_prediksi_skor(katalog)
    for nama, h in m_skor["hasil"].items():
        print(f"  {nama:14} MAE {h['mae']:.3f}  RMSE {h['rmse']:.3f}  R2 {h['r2']:.3f}  "
              f"akurasi tier {h['akurasi_tier']:.3f}")
    print(f"  Model terpilih: {m_skor['terpilih']}")

    (ROOT / "models" / "sklearn").mkdir(parents=True, exist_ok=True)
    joblib.dump(rekomender, ROOT / "models" / "recommender.joblib", compress=3)
    joblib.dump(prediktor, ROOT / "models" / "score_predictor.joblib", compress=3)
    joblib.dump(rekomender_sklearn, ROOT / "models" / "sklearn" / "recommender_tfidf.joblib", compress=3)
    joblib.dump(pipa_skor, ROOT / "models" / "sklearn" / "score_predictor_pipeline.joblib", compress=3)
    print("Cek ekspor numpy: TF-IDF dan prediksi skor sama dengan scikit-learn")
    metrik = {
        "dibuat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "split": {"latih": len(latih), "uji": len(uji), "random_state": ACAK},
        "rekomendasi": m_rek,
        "prediksi_skor": m_skor,
    }
    (ROOT / "models" / "metrics.json").write_text(json.dumps(metrik, indent=2, ensure_ascii=False), "utf-8")
    (ROOT / "models" / "dataset_stats.json").write_text(
        json.dumps(statistik(df, mentah), indent=2, ensure_ascii=False), "utf-8")
    (ROOT / "data" / "katalog.json").write_text(json.dumps(katalog, ensure_ascii=False), "utf-8")

    for f in ["models/recommender.joblib", "models/score_predictor.joblib", "data/katalog.json"]:
        print(f"Tersimpan {f} ({(ROOT / f).stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
