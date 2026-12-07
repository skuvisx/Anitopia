"""Pengaturan Anitopia. Data anggota untuk halaman Contact Us diisi di sini."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
MODELS = ROOT / "models"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:admin@localhost:5432/db_anitopia")
# Sebagian layanan hosting memberi awalan postgres://, psycopg2 menerima keduanya tapi kita samakan
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

MATA_KULIAH = "TIH07 Pemrograman Web Framework (Python)"
UJIAN = "UAS semester ganjil 2026/2027, kelas Pagi"

# Isi nama, NIM, dan tautan. Baris yang kosong tidak ditampilkan.
# Foto: static/img/founders/<username>.jpg (persegi, untuk lingkaran kecil) dan
#       static/img/founders/<username>-penuh.jpg (potret 3:4, untuk kartu Contact Us).
ANGGOTA = [
    {
        "username": "txc",
        "nama": "Brian Teo",
        "nim": "32230162",
        "peran": "Full-stack developer",
        "tugas": [
            "Backend FastAPI, routing, dan template Jinja2",
            "Tampilan halaman: CSS dan JavaScript",
            "Model AI: preprocessing, training, evaluasi",
            "Pengujian Create, Read, Delete riwayat",
        ],
        "github": "ToxicChinese",
        "email": "",
        "instagram": "txc.17",
    },
    {
        "username": "skuvis",
        "nama": "Putra Dharma Prajna Adhitta Nabun",
        "nim": "32230161",
        "peran": "Database dan deployment",
        "tugas": [
            "Skema PostgreSQL dan file schema.sql",
            "Database lokal di pgAdmin dan ekspor file .sql",
            "Database Supabase dan deploy ke Vercel",
            "Peremajaan UI/UX, fitur tema, responsif mobile, dan optimasi SEO",
        ],
        "github": "skuvisx",
        "email": "",
        "instagram": "skuvis_",
    },
]
