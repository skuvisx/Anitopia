"""API JSON untuk katalog, detail, trending, dan cek kesehatan. Dokumentasi otomatis di /docs."""
import psycopg2
from fastapi import APIRouter, HTTPException, Query

import ai
import database
import katalog

router = APIRouter(prefix="/api", tags=["API"])


@router.get("/anime")
def daftar_anime(q: str = "", genre: list[str] = Query([]), tahun: int | None = None,
                 era: str | None = None, urut: str = "ditonton",
                 halaman: int = Query(1, ge=1), per: int = Query(24, ge=1, le=60)):
    isi, total = katalog.cari(q, genre, tahun, era, urut, halaman, per)
    return {"total": total, "halaman": halaman, "per": per, "data": isi}


@router.get("/anime/{anime_id}")
def detail_anime(anime_id: int):
    d = katalog.detail(anime_id)
    if d is None:
        raise HTTPException(404, "Anime tidak ditemukan")
    return d


@router.get("/trending")
def trending():
    data, sumber = katalog.trending()
    return {
        "sumber": sumber,
        "musim": katalog.musim_aktif(),
        "data": [ai.ringkas(a) | {"tonton": katalog.tautan_tonton(a)} for a in data],
    }


@router.get("/health")
def health():
    try:
        db = {"status": "terhubung", "server": database.cek()}
    except psycopg2.Error as e:
        db = {"status": "gagal", "pesan": str(e).strip().splitlines()[0]}
    return {
        "aplikasi": "ok",
        "database": db,
        "katalog": len(ai.katalog()[0]),
        "model": {"rekomendasi": "TF-IDF + cosine similarity", "prediksi_skor": ai.prediktor()["nama"], "runtime": "numpy"},
    }
