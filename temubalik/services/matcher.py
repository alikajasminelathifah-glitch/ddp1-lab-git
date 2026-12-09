"""Service rekomendasi kecocokan laporan hilang dan temuan.

Layer ini hanya mengolah dictionary laporan; tidak mengakses Flask, database,
atau template. Route bertugas mengambil data yang sah dari database dan
meneruskan kandidat yang boleh dilihat pengguna. Skor adalah heuristik, bukan
probabilitas kepemilikan; persetujuan klaim tetap dilakukan oleh penemu.
"""

import re
import unicodedata
from datetime import date

BOBOT = {"nama_barang": 45, "kategori": 20, "detail_barang": 15,
         "detail_lokasi": 15, "tanggal_kejadian": 5}


def _normalisasi(teks):
    """Samakan bentuk Unicode dan kapitalisasi serta pisahkan kata."""
    teks = unicodedata.normalize("NFKC", str(teks or "")).casefold()
    return " ".join(re.findall(r"[^\W_]+", teks))


def _kemiripan(a, b):
    """Hitung Jaccard similarity: irisan kata dibagi gabungan kata."""
    a, b = set(_normalisasi(a).split()), set(_normalisasi(b).split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _jenis(laporan):
    """Petakan variasi label laporan ke hilang, temuan, atau None."""
    nilai = _normalisasi(laporan.get("jenis_laporan"))
    if nilai in {"hilang", "kehilangan", "barang hilang", "lost"}:
        return "hilang"
    if nilai in {"temuan", "ditemukan", "penemuan", "barang ditemukan", "barang temuan", "found"}:
        return "temuan"
    return None


def _tanggal(a, b):
    """Turunkan kemiripan tanggal secara linear hingga selisih tujuh hari."""
    try:
        beda = abs((date.fromisoformat(str(a)) - date.fromisoformat(str(b))).days)
    except (ValueError, TypeError):
        return 0.0
    return max(0, 1 - beda / 7)


def hitung_skor(a, b):
    """Hitung skor heuristik 0–100 untuk dua dictionary laporan.

    Pasangan sejenis, laporan sendiri, dan laporan selesai diberi skor nol.
    Field teks menggunakan Jaccard, kategori menggunakan kesamaan label,
    dan tanggal menggunakan selisih hari. Field kosong tidak menambah skor.
    """
    ja, jb = _jenis(a), _jenis(b)
    if ja is None or jb is None or ja == jb:
        return 0.0
    if a.get("id") is not None and a.get("id") == b.get("id"):
        return 0.0
    if a.get("user_id") is not None and a.get("user_id") == b.get("user_id"):
        return 0.0
    for laporan in (a, b):
        if _normalisasi(laporan.get("status")) in {
            "sudah ditemukan", "selesai", "diserahkan", "completed", "resolved", "closed"
        }:
            return 0.0
    # Bobot setiap atribut berjumlah 100; skor akhir dibulatkan dua desimal.
    skor = 0.0
    for kolom, bobot in BOBOT.items():
        x, y = a.get(kolom), b.get(kolom)
        if kolom == "tanggal_kejadian":
            skor += bobot * _tanggal(x, y)
        elif kolom == "kategori":
            skor += bobot * bool(_normalisasi(x) and _normalisasi(x) == _normalisasi(y))
        else:
            skor += bobot * _kemiripan(x, y)
    return round(skor, 2)


def cari_kecocokan(laporan, daftar_laporan, min_score=40):
    """Urutkan kandidat yang mencapai min_score, dari skor terbesar.

    Hanya ID dan skor dikembalikan, bukan isi field privat. Route tetap
    bertanggung jawab atas kontrol akses data dan tampilan hasil matching.
    Raise ValueError jika min_score berada di luar rentang (0, 100].
    """
    if not 0 < min_score <= 100:
        raise ValueError("min_score harus lebih dari 0 dan maksimal 100")
    hasil = []
    for kandidat in daftar_laporan:
        if kandidat.get("id") is None:
            continue
        skor = hitung_skor(laporan, kandidat)
        if skor >= min_score:
            hasil.append({"report_id": kandidat["id"], "score": skor})
    return sorted(hasil, key=lambda item: item["score"], reverse=True)
