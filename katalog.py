"""Filter katalog, trending live dari Jikan, dan tautan tonton."""
import json
import re
import time
import urllib.request
from urllib.parse import quote

import ai
from fitur import bersihkan_sinopsis, era_dari_tahun, tier

URUTAN = {
    "skor": lambda a: -(a["skor"] or 0),
    "disukai": lambda a: -a["favorit"],
    "ditonton": lambda a: -a["anggota"],
    "terbaru": lambda a: (-a["tahun"], -a["anggota"]),
}


def _peringkat_cocok(a, kunci):
    """0 = judul diawali kata kunci, 1 = ada kata yang diawali kata kunci, 2 = sisanya."""
    judul = [a["judul"].lower(), (a["judul_en"] or "").lower()]
    if any(j.startswith(kunci) for j in judul):
        return 0
    return 1 if any(re.search(r"\b" + re.escape(kunci), j) for j in judul) else 2


def cari(q="", genre=(), tahun=None, era=None, urut="ditonton", halaman=1, per=24):
    kunci = q.strip().lower()
    hasil = []
    for a in ai.katalog()[0]:
        if kunci and kunci not in a["judul"].lower() and kunci not in (a["judul_en"] or "").lower() \
                and not any(kunci in s.lower() for s in a["studio"]):
            continue
        if genre and not set(genre) <= set(a["genre"]):
            continue
        if (tahun and a["tahun"] != tahun) or (era and a["era"] != era):
            continue
        hasil.append(a)
    hasil.sort(key=URUTAN.get(urut, URUTAN["ditonton"]))
    if kunci:
        hasil.sort(key=lambda a: _peringkat_cocok(a, kunci))  # sort stabil: urutan pilihan tetap di tiap peringkat
    awal = (halaman - 1) * per
    return [ai.ringkas(a) for a in hasil[awal:awal + per]], len(hasil)


def tautan_tonton(a):
    """Tautan pencarian di 5 platform streaming & referensi legal."""
    judul = quote(a["judul_en"] or a["judul"])
    return [
        ["Netflix", f"https://www.netflix.com/search?q={judul}"],
        ["Crunchyroll", f"https://www.crunchyroll.com/search?q={judul}"],
        ["Bstation", f"https://www.bilibili.tv/id/search-result?q={judul}"],
        ["Muse Indonesia", f"https://www.youtube.com/@MuseIndonesia/search?query={quote(a['judul'])}"],
        ["MyAnimeList", a["mal_url"]],
    ]


# ---------------------------------------------------------------- trending & musim live
_cache = {"waktu": 0.0, "data": [], "sumber": "", "musim": ""}
_cache_stream = {}
CACHE_DETIK = 30 * 60


def _ambil_json(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "Anitopia/2.0 (tugas kuliah)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _dari_jikan(x):
    tahun = x.get("year") or ((x.get("aired") or {}).get("prop", {}).get("from", {}).get("year"))
    gambar = x.get("images", {}).get("jpg", {})
    return {
        "id": x["mal_id"], "judul": x.get("title") or "", "judul_en": x.get("title_english"),
        "genre": [g["name"] for g in x.get("genres", [])],
        "studio": [s["name"] for s in x.get("studios", [])],
        "sinopsis": bersihkan_sinopsis(x.get("synopsis")),
        "skor": x.get("score"), "skor_oleh": x.get("scored_by"),
        "anggota": x.get("members") or 0, "favorit": x.get("favorites") or 0,
        "tahun": tahun, "musim": x.get("season"), "era": era_dari_tahun(tahun),
        "tipe": x.get("type"), "episode": x.get("episodes"), "status": x.get("status"),
        "rating": x.get("rating"), "sumber": x.get("source"),
        "poster": gambar.get("large_image_url") or gambar.get("image_url"),
        "mal_url": x.get("url") or f"https://myanimelist.net/anime/{x['mal_id']}",
    }


def _streaming_resmi(anime_id):
    """Ambil daftar platform streaming resmi dari Jikan (cache 6 jam), gagal diam-diam agar modal tetap cepat."""
    sekarang = time.time()
    tersimpan = _cache_stream.get(anime_id)
    if tersimpan and sekarang - tersimpan[0] < 6 * 3600:
        return tersimpan[1]
    try:
        hasil = [
            [s["name"], s["url"]]
            for s in _ambil_json(f"https://api.jikan.moe/v4/anime/{anime_id}/streaming", timeout=3).get("data", [])
            if s.get("name") and s.get("url")
        ][:6]
    except Exception:
        hasil = []
    _cache_stream[anime_id] = (sekarang, hasil)
    return hasil


def _trending_anilist():
    """Fallback & sumber live ultra-cepat via AniList GraphQL (membawa tren harian & link streaming resmi)."""
    q = """
    query {
      Page(page: 1, perPage: 20) {
        media(type: ANIME, isAdult: false, status: RELEASING, sort: [TRENDING_DESC]) {
          idMal
          title { romaji english }
          genres
          studios(isMain: true) { nodes { name } }
          description(asHtml: false)
          averageScore
          popularity
          favourites
          season
          seasonYear
          startDate { year }
          format
          episodes
          status
          source
          coverImage { extraLarge large }
          externalLinks { site url type }
        }
      }
    }
    """
    req = urllib.request.Request(
        "https://graphql.anilist.co",
        data=json.dumps({"query": q}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Anitopia/2.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        media = (json.load(r).get("data") or {}).get("Page", {}).get("media") or []
    fmt = {"TV": "TV", "TV_SHORT": "TV", "MOVIE": "Movie", "ONA": "ONA", "OVA": "OVA"}
    hasil, musim_label = [], ""
    for m in media:
        mal_id = m.get("idMal")
        if not mal_id:
            continue
        tahun = m.get("seasonYear") or (m.get("startDate") or {}).get("year")
        musim = (m.get("season") or "").lower() or None
        if not musim_label and musim and tahun:
            musim_label = f"{musim.title()} {tahun}"
        stream = [
            [l["site"], l["url"]]
            for l in (m.get("externalLinks") or [])
            if l.get("type") == "STREAMING" and l.get("site") and l.get("url")
        ][:6]
        if stream:
            _cache_stream[int(mal_id)] = (time.time(), stream)
        judul = m.get("title") or {}
        gambar = m.get("coverImage") or {}
        hasil.append({
            "id": int(mal_id),
            "judul": judul.get("romaji") or judul.get("english") or "",
            "judul_en": judul.get("english"),
            "genre": m.get("genres") or [],
            "studio": [s["name"] for s in ((m.get("studios") or {}).get("nodes") or []) if s.get("name")],
            "sinopsis": bersihkan_sinopsis(m.get("description")),
            "skor": round(m["averageScore"] / 10.0, 2) if m.get("averageScore") else None,
            "skor_oleh": None,
            "anggota": int(m.get("popularity") or 0),
            "favorit": int(m.get("favourites") or 0),
            "tahun": tahun,
            "musim": musim,
            "era": era_dari_tahun(tahun),
            "tipe": fmt.get(m.get("format") or "", "TV"),
            "episode": m.get("episodes"),
            "status": "Currently Airing",
            "rating": None,
            "sumber": m.get("source"),
            "poster": gambar.get("extraLarge") or gambar.get("large"),
            "mal_url": f"https://myanimelist.net/anime/{int(mal_id)}",
        })
    return hasil, musim_label


def trending():
    """Anime trending hari ini + hits musim berjalan (Jikan API + fallback live AniList GraphQL, cache 30 menit)."""
    if time.time() - _cache["waktu"] < CACHE_DETIK and _cache["data"]:
        return _cache["data"], _cache["sumber"]
    gabung = {}
    musim_label = ""
    data = []
    sumber = "cadangan"
    try:
        airing = _ambil_json("https://api.jikan.moe/v4/top/anime?filter=airing&limit=18&sfw=true", timeout=4)
        for x in airing.get("data", []):
            item = _dari_jikan(x)
            gabung[item["id"]] = item
        try:
            now = _ambil_json("https://api.jikan.moe/v4/seasons/now?limit=12&sfw=true", timeout=4)
            for x in now.get("data", []):
                item = _dari_jikan(x)
                if not musim_label and item.get("musim") and item.get("tahun"):
                    musim_label = f"{item['musim'].title()} {item['tahun']}"
                gabung.setdefault(item["id"], item)
        except Exception:
            pass
        data = sorted(gabung.values(), key=lambda a: (-(a["skor"] or 0), -a["anggota"]))[:20]
        if data:
            sumber = "live"
    except Exception:
        pass
    if not data:
        try:
            data, musim_label = _trending_anilist()
            if data:
                sumber = "live"
        except Exception:
            data = []
    if not data:
        data = sorted(ai.katalog()[0], key=lambda a: (-a["tahun"], -a["anggota"]))[:18]
        sumber = "cadangan"
    _cache.update(waktu=time.time(), data=data, sumber=sumber, musim=musim_label)
    return data, sumber


def musim_aktif():
    return _cache.get("musim") or ""


def detail(anime_id):
    di_katalog = ai.anime(anime_id)
    a = di_katalog or next((t for t in _cache["data"] if t["id"] == anime_id), None)
    if a is None:
        return None
    skor_ai = ai.prediksi_skor([a])[0]
    return a | {
        "skor_ai": skor_ai,
        "tier_ai": tier(skor_ai),
        "mirip": ai.mirip(a),
        "tonton": tautan_tonton(a),
        "streaming_resmi": _streaming_resmi(anime_id),
        "di_katalog": di_katalog is not None,
    }
