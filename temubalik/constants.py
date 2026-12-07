"""Konstanta domain terpusat untuk menghindari angka ajaib dan teks ganda."""

from __future__ import annotations

ITEM_CATEGORIES: tuple[str, ...] = (
    "Dompet & Kartu",
    "Elektronik",
    "Kunci",
    "Botol & Wadah",
    "Tas & Aksesoris",
    "Buku & Alat Tulis",
    "Pakaian & Kacamata",
    "Lainnya",
)

ITEM_COLORS: tuple[str, ...] = (
    "Hitam",
    "Putih",
    "Abu-abu",
    "Cokelat",
    "Biru",
    "Merah",
    "Hijau",
    "Kuning",
    "Ungu",
    "Oranye",
    "Merah Muda",
    "Perak/Emas",
    "Lainnya",
)

# Graf kedekatan area kampus UI Depok (simetris).
# Daftar kunci menjadi sumber tunggal dropdown lokasi pada formulir laporan.
NEARBY_ZONES: dict[str, frozenset[str]] = {
    "Fasilkom": frozenset({"Perpustakaan UI", "Balairung", "RIK", "FIB"}),
    "Perpustakaan UI": frozenset(
        {"Fasilkom", "Balairung", "Rektorat", "Masjid UI", "FIB", "FISIP"}
    ),
    "Balairung": frozenset(
        {"Fasilkom", "Perpustakaan UI", "Rektorat", "Masjid UI", "FT"}
    ),
    "Rektorat": frozenset({"Perpustakaan UI", "Balairung", "Masjid UI", "FT"}),
    "Masjid UI": frozenset(
        {"Perpustakaan UI", "Balairung", "Rektorat", "Stasiun UI"}
    ),
    "RIK": frozenset({"Fasilkom", "FMIPA", "FKM", "FIK"}),
    "FMIPA": frozenset({"RIK", "FT", "Vokasi"}),
    "FT": frozenset({"Balairung", "Rektorat", "FMIPA", "Kukusan Teknik (Kutek)"}),
    "FEB": frozenset({"FH", "FISIP", "FPsi", "Stasiun Pondok Cina"}),
    "FH": frozenset({"FEB", "FIB", "FISIP"}),
    "FIB": frozenset({"Fasilkom", "Perpustakaan UI", "FH", "FISIP", "FPsi"}),
    "FISIP": frozenset({"Perpustakaan UI", "FIB", "FH", "FEB", "FPsi"}),
    "FPsi": frozenset({"FIB", "FISIP", "FEB", "Stasiun Pondok Cina"}),
    "FKM": frozenset({"RIK", "FIK", "Vokasi"}),
    "FIK": frozenset({"RIK", "FKM"}),
    "Vokasi": frozenset({"FMIPA", "FKM", "Kukusan Kelurahan"}),
    "Stasiun UI": frozenset({"Masjid UI", "Asrama UI"}),
    "Stasiun Pondok Cina": frozenset({"FEB", "FPsi"}),
    "Kukusan Teknik (Kutek)": frozenset({"FT"}),
    "Kukusan Kelurahan": frozenset({"Vokasi"}),
    "Asrama UI": frozenset({"Stasiun UI"}),
    "Lainnya (Area UI)": frozenset(),
}

CAMPUS_ZONES: tuple[str, ...] = tuple(NEARBY_ZONES.keys())

# Parameter Smart Matching Engine
MATCH_WEIGHTS: dict[str, int] = {
    "category": 25,
    "color": 15,
    "location": 20,
    "time": 15,
    "brand": 10,
    "description": 15,
}
MATCH_RECOMMEND_THRESHOLD: float = 40.0
MATCH_POSSIBLE_THRESHOLD: float = 60.0
MATCH_STRONG_THRESHOLD: float = 80.0
FOUND_BEFORE_LOST_TOLERANCE_HOURS: float = 6.0

# Parameter QR Handover & Pagination
QR_TTL_MINUTES: int = 3
ITEMS_PER_PAGE: int = 12

# Batas panjang input pengguna untuk mencegah payload berlebih
MIN_PASSWORD_LEN: int = 8
MAX_PASSWORD_LEN: int = 128
MAX_NAME_LEN: int = 80
MAX_EMAIL_LEN: int = 120
MAX_TITLE_LEN: int = 120
MAX_BRAND_LEN: int = 60
MAX_DESC_LEN: int = 600
MAX_CLUE_LEN: int = 400
MAX_PROOF_LEN: int = 500
MAX_LOCATION_DETAIL_LEN: int = 200
MAX_NOTE_LEN: int = 300
