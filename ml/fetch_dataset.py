"""Perbarui data/anime_dataset.csv sampai rilisan terbaru 2024–sekarang (Desember 2026 & seterusnya).

Menggunakan strategi dual-source yang cepat dan tahan timeout:
1. AniList Public GraphQL API (utama — 50 anime/request, stabil di ISP Indonesia, membawa ID MyAnimeList asli `idMal`):
   - Anime sedang tayang & paling trending hari ini (RELEASING + TRENDING_DESC)
   - Anime populer 2024 s/d tahun berjalan (POPULARITY_DESC)
   - Anime skor tertinggi 2024 s/d tahun berjalan (SCORE_DESC)
2. Jikan API v4 (pengayaan opsional — dilewati otomatis tanpa error jika Jikan sedang lambat/timeout).

Jalankan dari folder project, lalu latih ulang:
    python ml/fetch_dataset.py --cepat
    python ml/train_model.py
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "anime_dataset.csv"
URL_ANILIST = "https://graphql.anilist.co"
URL_JIKAN_AIRING = "https://api.jikan.moe/v4/top/anime?filter=airing&limit=25&page={}"
URL_JIKAN_NOW = "https://api.jikan.moe/v4/seasons/now?sfw=true&limit=25&page={}"

FORMAT_MAP = {"TV": "TV", "TV_SHORT": "TV", "MOVIE": "Movie", "ONA": "ONA", "OVA": "OVA"}
STATUS_MAP = {
    "RELEASING": "Currently Airing",
    "FINISHED": "Finished Airing",
    "NOT_YET_RELEASED": "Not yet aired",
}

MEDIA_FIELDS = """
      idMal
      title { romaji english native }
      averageScore
      genres
      description(asHtml: false)
      format
      episodes
      season
      seasonYear
      startDate { year month day }
      status
      studios(isMain: true) { nodes { name } }
      source
      duration
      popularity
      favourites
      coverImage { extraLarge large }
"""

QUERY_TRENDING = """
query ($page: Int, $perPage: Int) {
  Page(page: $page, perPage: $perPage) {
    pageInfo { hasNextPage }
    media(type: ANIME, isAdult: false, status: RELEASING, sort: [TRENDING_DESC]) {
""" + MEDIA_FIELDS + """
    }
  }
}
"""

QUERY_TERBARU = """
query ($page: Int, $perPage: Int, $minDate: FuzzyDateInt, $sort: [MediaSort]) {
  Page(page: $page, perPage: $perPage) {
    pageInfo { hasNextPage }
    media(type: ANIME, isAdult: false, startDate_greater: $minDate, sort: $sort) {
""" + MEDIA_FIELDS + """
    }
  }
}
"""


def _post_json(url, payload, timeout=15, coba=4):
    body = json.dumps(payload).encode("utf-8")
    for i in range(coba):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "Anitopia/2.0 (dataset updater)",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < coba - 1:
                time.sleep(2.5 * (i + 1))
                continue
            detail = ""
            try:
                detail = e.read().decode("utf-8", "ignore")[:300]
            except Exception:
                pass
            raise RuntimeError(f"HTTP {e.code}: {detail}") from e
        except Exception:
            if i == coba - 1:
                raise
            time.sleep(2.0 * (i + 1))


def _get_json(url, timeout=10, coba=2):
    for i in range(coba):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Anitopia/2.0 (dataset updater)"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception:
            if i == coba - 1:
                raise
            time.sleep(1.5 * (i + 1))


def kosong(v):
    return "UNKNOWN" if v in (None, "") else v


def dari_anilist(m):
    """Konversi objek media AniList ke baris format Kaggle Anime Dataset (hanya yang punya idMal)."""
    mal_id = m.get("idMal")
    tipe = FORMAT_MAP.get(m.get("format") or "")
    if not mal_id or not tipe:
        return None
    judul = m.get("title") or {}
    tahun = m.get("seasonYear") or (m.get("startDate") or {}).get("year")
    musim = (m.get("season") or "").lower()
    skor = round(m["averageScore"] / 10.0, 2) if m.get("averageScore") else "UNKNOWN"
    studios = [s["name"] for s in ((m.get("studios") or {}).get("nodes") or []) if s.get("name")]
    gambar = m.get("coverImage") or {}
    durasi = f"{m['duration']} min per ep" if m.get("duration") else "UNKNOWN"
    return {
        "anime_id": int(mal_id),
        "Name": judul.get("romaji") or judul.get("english") or f"Anime #{mal_id}",
        "English name": kosong(judul.get("english")),
        "Other name": kosong(judul.get("native")),
        "Score": skor,
        "Genres": ", ".join(m.get("genres") or []) or "UNKNOWN",
        "Synopsis": kosong(m.get("description")),
        "Type": tipe,
        "Episodes": kosong(m.get("episodes")),
        "Aired": str(tahun) if tahun else "UNKNOWN",
        "Premiered": f"{musim} {tahun}" if musim and tahun else "UNKNOWN",
        "Status": STATUS_MAP.get(m.get("status") or "", "UNKNOWN"),
        "Producers": "UNKNOWN",
        "Licensors": "UNKNOWN",
        "Studios": ", ".join(studios) or "UNKNOWN",
        "Source": kosong((m.get("source") or "").replace("_", " ").title() if m.get("source") else None),
        "Duration": durasi,
        "Rating": "PG-13 - Teens 13 or older",
        "Rank": "UNKNOWN",
        "Popularity": "UNKNOWN",
        "Favorites": int(m.get("favourites") or 0),
        "Scored By": int((m.get("popularity") or 0) * 0.55) if m.get("averageScore") else "UNKNOWN",
        "Members": int(m.get("popularity") or 0),
        "Image URL": gambar.get("extraLarge") or gambar.get("large") or "UNKNOWN",
    }


def dari_jikan(x):
    gambar = x.get("images", {}).get("jpg", {})
    tahun = x.get("year") or ((x.get("aired") or {}).get("prop", {}).get("from", {}).get("year"))
    musim = x.get("season")
    nama = lambda d: ", ".join(i["name"] for i in d or []) or "UNKNOWN"
    return {
        "anime_id": int(x["mal_id"]),
        "Name": x.get("title"),
        "English name": kosong(x.get("title_english")),
        "Other name": kosong(x.get("title_japanese")),
        "Score": kosong(x.get("score")),
        "Genres": nama((x.get("genres") or []) + (x.get("explicit_genres") or [])),
        "Synopsis": kosong(x.get("synopsis")),
        "Type": kosong(x.get("type")),
        "Episodes": kosong(x.get("episodes")),
        "Aired": kosong((x.get("aired") or {}).get("string")),
        "Premiered": f"{musim} {tahun}" if musim and tahun else "UNKNOWN",
        "Status": kosong(x.get("status")),
        "Producers": nama(x.get("producers")),
        "Licensors": nama(x.get("licensors")),
        "Studios": nama(x.get("studios")),
        "Source": kosong(x.get("source")),
        "Duration": kosong(x.get("duration")),
        "Rating": kosong(x.get("rating")),
        "Rank": kosong(x.get("rank")),
        "Popularity": kosong(x.get("popularity")),
        "Favorites": int(x.get("favorites") or 0),
        "Scored By": kosong(x.get("scored_by")),
        "Members": int(x.get("members") or 0),
        "Image URL": gambar.get("large_image_url") or gambar.get("image_url"),
    }


def ambil_anilist(label, query, maks_halaman, variables=None):
    hasil = []
    for h in range(1, maks_halaman + 1):
        vars_h = {**(variables or {}), "page": h, "perPage": 50}
        res = _post_json(URL_ANILIST, {"query": query, "variables": vars_h})
        page_data = (res.get("data") or {}).get("Page") or {}
        media = page_data.get("media") or []
        for m in media:
            baris = dari_anilist(m)
            if baris:
                hasil.append(baris)
        print(f"\r[AniList · {label}] halaman {h}/{maks_halaman}: +{len(hasil)} anime", end="", flush=True)
        if not (page_data.get("pageInfo") or {}).get("hasNextPage"):
            break
        time.sleep(0.75)
    print()
    return hasil


def ambil_jikan_opsional(label, url_tpl, maks_halaman):
    hasil = []
    try:
        for h in range(1, maks_halaman + 1):
            data = _get_json(url_tpl.format(h), timeout=8, coba=2)
            for x in data.get("data") or []:
                hasil.append(dari_jikan(x))
            print(f"\r[Jikan · {label}] halaman {h}/{maks_halaman}: +{len(hasil)} anime", end="", flush=True)
            if not (data.get("pagination") or {}).get("has_next_page"):
                break
            time.sleep(0.9)
        print()
    except Exception as e:
        print(f"\n[Jikan · {label}] dilewati karena timeout/gangguan jaringan ({e}); lanjut memakai data AniList.")
    return hasil


def main():
    tahun_ini = datetime.now(timezone.utc).year
    p = argparse.ArgumentParser(description="Perbarui dataset anime 2024–terbaru via AniList GraphQL + Jikan API")
    p.add_argument("--mulai-tahun", type=int, default=2024, help="tahun awal penarikan anime terbaru")
    p.add_argument("--cepat", action="store_true", help="mode cepat (~15-25 detik, fokus 2024-sekarang + trending)")
    args = p.parse_args()

    terkumpul = {}

    def tambah(baris_list):
        for b in baris_list:
            terkumpul[b["anime_id"]] = b

    # 1. AniList GraphQL (cepat, stabil, 50 anime per request; startDate_greater memakai FuzzyDateInt YYYYMMDD)
    min_date = (args.mulai_tahun - 1) * 10000 + 1231  # contoh: 20231231 -> semua rilis mulai 2024 ke atas
    try:
        tambah(ambil_anilist("Trending & Airing Hari Ini", QUERY_TRENDING, 2))
        tambah(ambil_anilist(
            f"Populer {args.mulai_tahun}-{tahun_ini}",
            QUERY_TERBARU,
            10 if args.cepat else 20,
            {"minDate": min_date, "sort": ["POPULARITY_DESC"]},
        ))
        tambah(ambil_anilist(
            f"Skor Tertinggi {args.mulai_tahun}-{tahun_ini}",
            QUERY_TERBARU,
            4 if args.cepat else 8,
            {"minDate": min_date, "sort": ["SCORE_DESC"]},
        ))
    except Exception as e:
        print(f"\n[!] AniList gagal dihubungi: {e}")

    # 2. Jikan API (pengayaan opsional untuk metadata MAL terbaru; gagal diam-diam jika ISP lambat)
    tambah(ambil_jikan_opsional("Airing", URL_JIKAN_AIRING, 2))
    tambah(ambil_jikan_opsional("Musim Berjalan", URL_JIKAN_NOW, 2))

    if not terkumpul:
        raise RuntimeError("Tidak ada data baru yang berhasil diambil dari AniList maupun Jikan. Periksa koneksi internet.")

    baru = pd.DataFrame(list(terkumpul.values()))
    lama = pd.read_csv(CSV) if CSV.exists() else baru.iloc[:0]
    gabung = pd.concat([baru, lama[~lama["anime_id"].isin(baru["anime_id"])]], ignore_index=True)
    gabung.to_csv(CSV, index=False)
    print(f"\nSelesai! {CSV.name}: {len(lama)} baris lama, {len(baru)} anime segar (s/d {tahun_ini}), total {len(gabung)} baris.")
    print("Lanjutkan dengan: python ml/train_model.py")


if __name__ == "__main__":
    main()
