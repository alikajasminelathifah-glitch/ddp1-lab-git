# TemuBalik UI — Final Technical & Product Specification (v1.2 — Locked)

> **Status:** Single Source of Truth untuk seluruh tim & AI coding assistant
> **Mata Kuliah:** Dasar-Dasar Pemrograman 1 (Semester Gasal 2026/2027)
> **Deadline:** 9 Desember 2026 | **Feature Freeze:** 8 Desember 2026 malam
> **Stack:** Python 3.10+, Flask, SQLite (`sqlite3`), Flask-Login, Flask-WTF, `qrcode[pil]`, `python-dotenv`
> **Hosting Target:** PythonAnywhere (akun gratis, subdomain `username.pythonanywhere.com`)
> **Aturan Kerja AI:** Setiap AI yang membantu Anggota A, B, atau C **wajib mematuhi 100% skema database, struktur folder, nama route, kontrak fungsi service, dan aturan desain di dokumen ini**. Jangan mengubah nama tabel, kolom, URL route, atau signature fungsi tanpa kesepakatan seluruh tim.

---

## 1. Ringkasan Produk, Nilai Jual, dan Kejujuran Akademik

- **Nama:** TemuBalik UI — *Context-Aware Campus Lost & Found System*
- **Tagline:** *More than finding lost items, reconnecting people with what matters.*
- **Pembeda Utama:** Bukan sekadar papan pengumuman hilang-temu. Fokus utamanya adalah **pengembalian barang yang aman dan tercatat**:
  1. **Smart Matching Engine** berbobot dengan **alasan kecocokan** (*match explanation*), bukan angka gelap.
  2. **Verifikasi kepemilikan** melalui ciri rahasia barang (`private_clue`) yang hanya dilihat pelapornya.
  3. **QR Handover sementara** (token acak 32 byte, disimpan sebagai hash SHA-256, berlaku 3 menit, sekali pakai, konsumsi atomik).
  4. **Dual Confirmation** (status `completed` & `returned` hanya terjadi jika pemilik DAN penemu sama-sama mengonfirmasi).
- **Aturan Kejujuran & Dampak (Wajib untuk Video & README):**
  - Aplikasi diberi label jelas sebagai **prototipe tugas DDP 1** (bukan layanan resmi UI; dilarang memakai logo/lambang resmi UI; belum terintegrasi SSO UI).
  - Jangan mengarang hasil wawancara, angka statistik, atau kerja sama dengan petugas UI.
  - Bukti dampak yang sah dalam 2 hari: (1) hasil wawancara 5–10 mahasiswa apa adanya (termasuk pertanyaan preferensi kanal notifikasi: Discord/LINE/WhatsApp/email/web), (2) uji coba singkat 2–3 orang beserta catatan waktu & kendala, dan (3) hasil pengujian otomatis `pytest` (TC01–TC22 + 8 pasang uji matcher).
  - Catat seluruh tautan sesi AI aktual di `AI_PROMPT_LOG.md` (dilarang membuat tautan palsu).

---

## 2. Ruang Lingkup Terkunci (MVP)

### Wajib Selesai (Alur End-to-End)
1. Registrasi, login, logout (POST + CSRF).
2. Lapor barang hilang (`/report/lost`) & lapor barang temuan (`/report/found`) dengan pemisahan data publik vs privat.
3. Daftar barang (`/items`) dengan pencarian, filter, dan pagination + detail barang (`/items/<id>`).
4. Smart Matching otomatis saat laporan dibuat + halaman `/matches` berisi skor kemiripan, label kategori, dan daftar alasan.
5. Pengajuan klaim dengan jawaban ciri rahasia (`proof_answer`) + peninjauan klaim (setuju/tolak) oleh penemu.
6. Pembuatan/penjadwalan serah terima (mode **`peer_to_peer`** saja).
7. Penerbitan QR sementara oleh penemu (gambar QR tampil satu kali + hitung mundur 3 menit + tombol buat QR baru saat kedaluwarsa).
8. Pemindaian QR oleh pemilik (`GET` hanya menampilkan konfirmasi, `POST` mengonsumsi token secara atomik -> `owner_arrived`).
9. Konfirmasi ganda (pemilik & penemu -> `completed` dan kedua item menjadi `returned`).
10. Notifikasi in-app sederhana (`/notifications`) + status log (`status_logs`).
11. CLI `flask init-db` dan `flask seed-demo` (cerita demo Andi & Budi + data Strong & Possible Match).

### Ditunda (JANGAN dikerjakan sebelum MVP lulus `pytest` & jalan di PythonAnywhere)
- UI dan route `staff_assisted` (kolom tetap ada di `schema.sql` sebagai kesiapan pengembangan lanjutan).
- Upload foto barang, chat real-time, bot Discord/LINE, WhatsApp/email, SSO UI, Google Maps API, AI/ML image recognition, in-app camera scanner.
- **Urutan opsional hanya jika waktu tersisa:** (1) Tampilan riwayat `status_logs`, (2) Hotspot analytics (`/analytics`), (3) Tombol dispute (`POST /handoffs/<id>/dispute`), (4) Duplicate report warning, (5) Satu fungsi webhook Discord ke channel demo.

---

## 3. Pembagian Peran & Alur Git
- **Anggota A (Damar — Tech Lead, Backend Core & Integrator):** M1 (fondasi, DB, auth, tokens awal), M2 (route items), bantu integrasi M5, merge PR, deploy PythonAnywhere.
- **Anggota B (Algoritma, Keamanan & Testing):** M3 (`matcher.py` + tes), M4 (`verification.py` + `authz.py` + tes), M5 (`handover.py` + QR + dual confirmation + tes).
- **Anggota C (Frontend, UX & Dokumentasi):** M2 (template form/list/detail items), M6 (landing, dashboard, notifikasi, empty/error state, CSS Impeccable audit 375px & 1280px), M7 (README, panduan cerita demo).

---

## 4. Kontrak Database, Waktu, Service, Route & Pengujian
Lihat rincian kontrak skema di `schema.sql`, konstanta di `temubalik/constants.py`, waktu di `temubalik/timeutils.py`, exception di `temubalik/exceptions.py`, dan sistem desain di `docs/DESIGN.md`.
