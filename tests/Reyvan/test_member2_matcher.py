import pytest

from temubalik.services.matcher import cari_kecocokan, hitung_skor

HILANG = {
    "id": 1,
    "user_id": 2,
    "jenis_laporan": "Hilang",
    "nama_barang": "Dompet hitam",
    "kategori": "Aksesori",
    "detail_barang": "kulit hitam",
    "detail_lokasi": "Kantin UI",
    "tanggal_kejadian": "2026-12-07",
    "status": "Belum Ditemukan",
}
TEMUAN = dict(HILANG, id=2, user_id=3, jenis_laporan="Temuan")


def test_identik():
    assert hitung_skor(HILANG, TEMUAN) == 100


def test_case_insensitive():
    assert hitung_skor(HILANG, dict(TEMUAN, nama_barang=" DOMPET HITAM! ")) == 100


@pytest.mark.parametrize(
    "perubahan",
    [
        {"jenis_laporan": "Hilang"},
        {"id": 1},
        {"user_id": 2},
        {"status": "Sudah Ditemukan"},
        {"jenis_laporan": "tidak diketahui"},
    ],
)
def test_kandidat_tidak_valid(perubahan):
    assert hitung_skor(HILANG, dict(TEMUAN, **perubahan)) == 0


def test_ranking():
    kurang = dict(TEMUAN, id=3, detail_barang="plastik", detail_lokasi="perpustakaan")
    assert cari_kecocokan(HILANG, [kurang, TEMUAN]) == [
        {"report_id": 2, "score": 100},
        {"report_id": 3, "score": 70},
    ]


def test_data_kosong():
    assert hitung_skor({"jenis_laporan": "Hilang"}, {"jenis_laporan": "Temuan"}) == 0


def test_tanggal_invalid():
    assert hitung_skor(HILANG, dict(TEMUAN, tanggal_kejadian="bukan tanggal")) == 95


def test_threshold():
    assert cari_kecocokan(HILANG, [dict(TEMUAN, nama_barang="buku")], 90) == []
    with pytest.raises(ValueError):
        cari_kecocokan(HILANG, [TEMUAN], 0)
