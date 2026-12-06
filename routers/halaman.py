"""Halaman Jinja2: Home, Catalog, Rekomendasi (CRUD riwayat), Contact Us."""
import hashlib
import secrets
from datetime import timedelta, timezone

import psycopg2
from fastapi import APIRouter, Form, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

import ai
import database
import katalog
from config import ANGGOTA, MATA_KULIAH, STATIC, TEMPLATES, UJIAN
from fitur import ERA, inti_judul, normal_judul, waralaba_sama

router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATES)

WIB = timezone(timedelta(hours=7))
BULAN = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
NAMA_ERA = {"1990s": "Golden age", "2000s": "Big three", "2010s": "Modern classics", "2020s": "New gen"}
MAKS_GENRE = 4


def angka(n):
    return f"{n:,}".replace(",", ".") if n is not None else "-"


def ringkas(n):
    if n is None:
        return "-"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} jt".replace(".", ",")
    if n >= 1_000:
        return f"{n / 1_000:.1f} rb".replace(".", ",")
    return str(n)


def desimal(x, digit=2):
    return "-" if x is None else f"{x:.{digit}f}".replace(".", ",")


def waktu(dt):
    w = dt.astimezone(WIB)
    return f"{w.day} {BULAN[w.month - 1]} {w.year}, {w:%H.%M} WIB"


def alamat_situs(request):
    """https://domain-asli. Di belakang Vercel atau Cloudflare Tunnel, skema dan host asli ada di X-Forwarded-*."""
    skema = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host", request.url.netloc).split(",")[0].strip()
    return f"{skema}://{host}"


templates.env.filters.update(angka=angka, ringkas=ringkas, desimal=desimal, waktu=waktu)
templates.env.globals.update(
    ERA=ERA, NAMA_ERA=NAMA_ERA, ANGGOTA=ANGGOTA, MATA_KULIAH=MATA_KULIAH, UJIAN=UJIAN,
    tautan_tonton=katalog.tautan_tonton, alamat_situs=alamat_situs,
    ada_foto=lambda u: (STATIC / "img" / "founders" / f"{u}.jpg").exists(),
)

# Penanda browser pembuat riwayat. SameSite=Lax membuat cookie ini tidak ikut terkirim pada POST
# dari situs lain, jadi situs lain tidak bisa menyuruh browser pengunjung menghapus riwayatnya (CSRF).
COOKIE_PEMILIK = "anitopia_pemilik"


def pemilik(request):
    token = request.cookies.get(COOKIE_PEMILIK)
    return hashlib.sha256(token.encode()).hexdigest() if token else None


def tampil(request, nama, status_code=200, **isi):
    return templates.TemplateResponse(request, nama, isi, status_code=status_code)


def teratas(daftar, n):
    """n anime teratas, satu judul per waralaba (Naruto dan Naruto Shippuden dihitung satu)."""
    hasil = []
    for a in daftar:
        if not any(waralaba_sama(inti_judul(b["judul"]), inti_judul(a["judul"]), normal_judul(a["judul"]))
                   for b in hasil):
            hasil.append(a)
        if len(hasil) == n:
            break
    return [ai.ringkas(a) for a in hasil]


@router.get("/")
def home(request: Request):
    data = ai.katalog()[0]  # katalog sudah urut dari anggota terbanyak
    per_era = {e: teratas([a for a in data if a["era"] == e], 6) for e in ERA}
    return tampil(request, "home.html", halaman="home", stat=ai.statistik(), metrik=ai.metrik(),
                  poster=[ai.ringkas(a) for a in data[:9]], per_era=per_era)


@router.get("/catalog")
def catalog(request: Request):
    tahun = sorted({a["tahun"] for a in ai.katalog()[0]}, reverse=True)
    return tampil(request, "catalog.html", halaman="catalog", genre=ai.daftar_genre(), tahun=tahun)


def _halaman_prediksi(request, form=None, galat=None, hasil_id=None, pesan=None, pesan_galat=False,
                      status_code=200):
    riwayat, galat_db = [], None
    try:
        riwayat = database.semua_riwayat()
    except psycopg2.Error as e:
        galat_db = str(e).strip().splitlines()[0]
    hasil = next((r for r in riwayat if r["id"] == hasil_id), None) if hasil_id else None
    return tampil(request, "predict.html", status_code=status_code, halaman="predict",
                  genre=ai.daftar_genre(), form=form or {"era": "All", "genre": []}, galat=galat or [],
                  riwayat=riwayat, hasil=hasil, pesan=pesan, pesan_galat=pesan_galat, galat_db=galat_db,
                  maks_genre=MAKS_GENRE, pemilik=pemilik(request))


@router.get("/predict")
def predict(request: Request, hasil: int | None = None, pesan: str | None = None, id: int | None = None):
    teks = {"simpan": f"Rekomendasi #{hasil} tersimpan", "hapus": f"Riwayat #{id} dihapus",
            "hilang": f"Riwayat #{id} sudah tidak ada",
            "bukan": f"Riwayat #{id} hanya bisa dihapus dari browser yang membuatnya"}.get(pesan)
    return _halaman_prediksi(request, hasil_id=hasil, pesan=teks, pesan_galat=pesan in ("hilang", "bukan"))


@router.post("/predict")
def predict_simpan(request: Request, nama: str = Form(""), favorit: str = Form(""),
                   genre: list[str] = Form([]), suasana: str = Form(""), era: str = Form("All")):
    form = {"nama": nama.strip(), "favorit": favorit.strip(), "genre": genre, "suasana": suasana.strip(),
            "era": era}
    galat = []
    if not form["nama"]:
        galat.append("Isi nama dulu, supaya riwayatnya bisa dikenali")
    elif len(form["nama"]) > 100:
        galat.append("Nama maksimal 100 karakter")
    anime_fav, hilang = ai.cari_favorit(form["favorit"])
    for judul in hilang:
        galat.append(f"“{judul[:80]}” tidak ditemukan di katalog. Coba judul lain atau pilih dari saran")
    if len(anime_fav) > ai.MAKS_FAVORIT:
        galat.append(f"Anime favorit maksimal {ai.MAKS_FAVORIT} judul")
    if len(genre) > MAKS_GENRE or not set(genre) <= set(ai.daftar_genre()):
        galat.append(f"Pilih paling banyak {MAKS_GENRE} genre dari daftar")
    if len(form["suasana"]) > 300:
        galat.append("Kata kunci suasana maksimal 300 karakter")
    if era not in ERA and era != "All":
        galat.append("Pilihan era tidak dikenal")
    if not (form["favorit"] or genre or form["suasana"]):
        galat.append("Isi minimal satu: anime favorit, genre, atau kata kunci suasana")

    hasil = []
    if not galat:
        hasil = ai.rekomendasi(anime_fav, genre, form["suasana"], None if era == "All" else era)
        if not hasil:
            galat.append("Belum ada anime yang cocok. Coba longgarkan pilihan era atau genre")
    if galat:
        return _halaman_prediksi(request, form=form, galat=galat, status_code=400)

    token = request.cookies.get(COOKIE_PEMILIK) or secrets.token_urlsafe(32)
    try:
        # shortcut: kolom favorite_anime VARCHAR(255), judul gabungan yang lebih panjang dipotong
        rid = database.simpan_riwayat({**form, "favorit": ", ".join(a["judul"] for a in anime_fav)[:255] or None,
                                       "hasil": hasil, "pemilik": hashlib.sha256(token.encode()).hexdigest()})
    except psycopg2.Error as e:
        return _halaman_prediksi(request, form=form, status_code=503,
                                 galat=[f"Gagal menyimpan ke database: {str(e).strip().splitlines()[0]}"])
    jawab = RedirectResponse(f"/predict?hasil={rid}&pesan=simpan#hasil", status_code=303)
    jawab.set_cookie(COOKIE_PEMILIK, token, max_age=365 * 24 * 3600, httponly=True, samesite="lax",
                     secure=alamat_situs(request).startswith("https"))
    return jawab


@router.post("/predict/hapus/{rid}")
def predict_hapus(request: Request, rid: int):
    if database.hapus_riwayat(rid, pemilik(request)):
        pesan = "hapus"
    else:
        pesan = "bukan" if database.satu_riwayat(rid) else "hilang"
    return RedirectResponse(f"/predict?pesan={pesan}&id={rid}#riwayat", status_code=303)


@router.get("/contact")
def contact(request: Request):
    return tampil(request, "contact.html", halaman="contact")


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots(request: Request):
    situs = alamat_situs(request)
    return f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {situs}/sitemap.xml\n"


@router.get("/sitemap.xml")
def sitemap(request: Request):
    situs = alamat_situs(request)
    halaman = [
        ("/", "daily", "1.0"),
        ("/catalog", "daily", "0.9"),
        ("/predict", "weekly", "0.9"),
        ("/contact", "monthly", "0.6"),
    ]
    urls = "".join(
        f"<url><loc>{situs}{jalur}</loc><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        for jalur, freq, prio in halaman
    )
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(content=xml, media_type="application/xml")
