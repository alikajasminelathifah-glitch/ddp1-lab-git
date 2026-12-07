# Sistem Desain — TemuBalik UI

## 1. Pengguna & Konteks Pemakaian
- **Pengguna:** Mahasiswa Universitas Indonesia yang sedang panik kehilangan barang atau baru menemukan barang di sela jadwal kuliah.
- **Situasi:** Dominan memakai ponsel (375px), sering terburu-buru, dan kerap berada di luar ruangan yang terang.
- **Strategi:** Mobile-first, tema terang berkontras tinggi sebagai default.
- **Mode layar:**
  - Landing (`/`) = **Persuade**: satu pesan inti, satu cerita singkat pengembalian dompet, dua tombol aksi utama.
  - Semua layar lain = **Operate**: mudah dipindai, konsisten, dan fokus pada satu tugas per layar (terutama serah terima QR).

## 2. Palet Warna (OKLCH — Terkendali)
Terinspirasi nuansa biru dan kuning kampus secara halus tanpa memakai logo atau menyiratkan afiliasi resmi UI. Teks sekunder di atas permukaan berwarna diturunkan dari hue permukaan tersebut.

| Peran | Token CSS | Nilai OKLCH | Kontras / Catatan |
|---|---|---|---|
| Canvas | `--color-canvas` | `oklch(0.985 0.004 245)` | Latar utama halaman |
| Surface | `--color-surface` | `oklch(1 0 0)` | Panel form, daftar, kartu datar |
| Surface subtle | `--color-surface-subtle` | `oklch(0.96 0.008 245)` | Latar header/footer & area sekunder |
| Surface warm | `--color-surface-warm` | `oklch(0.975 0.024 88)` | Sorotan hangat (bukan gradien) |
| Teks utama | `--color-text-primary` | `oklch(0.20 0.025 250)` | > 13:1 pada surface |
| Teks sekunder | `--color-text-secondary` | `oklch(0.42 0.025 250)` | > 6.5:1 pada surface |
| Teks di warm | `--color-text-on-warm` | `oklch(0.32 0.06 75)` | > 8:1 pada surface warm |
| Aksi utama | `--color-action-primary` | `oklch(0.40 0.13 255)` | Teks putih > 7.5:1 |
| Aksen sekunder | `--color-action-accent` | `oklch(0.86 0.13 88)` | Teks gelap `oklch(0.22 0.04 75)` > 9:1 |
| Border | `--color-border` | `oklch(0.86 0.012 248)` | Pemisah halus |
| Sukses | `--color-success-text` / `-bg` | `oklch(0.32 0.11 152)` / `oklch(0.95 0.03 152)` | Selalu disertai label/ikon |
| Peringatan | `--color-warning-text` / `-bg` | `oklch(0.36 0.10 72)` / `oklch(0.96 0.04 82)` | Selalu disertai label/ikon |
| Error | `--color-error-text` / `-bg` | `oklch(0.40 0.16 25)` / `oklch(0.96 0.03 22)` | Selalu disertai label/ikon |
| Info | `--color-info-text` / `-bg` | `oklch(0.34 0.11 250)` / `oklch(0.95 0.025 250)` | Selalu disertai label/ikon |

## 3. Tipografi & Spasi
- **Font:** Satu keluarga sans sistem (`system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`) agar cepat dimuat tanpa ketergantungan eksternal.
- **Skala tetap (rem, rasio ~1.18):** `sm` 0.875rem, `base` 1rem (16px minimal isi), `md` 1.125rem, `lg` 1.375rem, `xl` 1.625rem, `2xl` 2rem.
- **Keterbacaan:** Lebar prosa `65ch–75ch`, `text-wrap: balance` pada judul, `text-wrap: pretty` pada paragraf, `font-variant-numeric: tabular-nums` pada skor kemiripan, waktu, dan hitung mundur QR.
- **Spasi (kelipatan 4px):** `4, 8, 12, 16, 24, 32, 48px`. Elemen sekelompok dirapatkan; ruang di atas judul selalu lebih lega daripada di bawahnya.

## 4. Komponen & State Wajib
Setiap komponen interaktif wajib memiliki state **default, hover, focus-visible, active, disabled, loading, error** dan target sentuh minimal **44x44px** (`2.75rem`).
- **Tombol (`.btn-primary`, `.btn-secondary`, `.btn-ghost`):** Nama aksi spesifik ("Masuk ke akun", "Ajukan klaim"), otomatis dinonaktifkan saat submit.
- **Input & Select (`.field-input`):** Label eksplisit, bantuan singkat, pesan error di bawah field menyebut masalah + cara memperbaiki, nilai dipertahankan saat validasi gagal.
- **Banner / Alert (`.alert`):** Memakai ikon SVG inline + teks jelas (tidak pernah warna saja).
- **Badge Status (`.badge`):** Teks eksplisit + kontras tinggi.
- **Empty State & Error Page (403/404/500):** Menjelaskan kondisi dan menyediakan tombol langkah berikutnya.
- **Motion:** 150–220ms `cubic-bezier(0.16, 1, 0.3, 1)` hanya untuk transisi state, wajib guard `prefers-reduced-motion`.
