# Detektor error — Destian Doctor

Alat bawaan kit (`scripts/destian-doctor.py`) yang membaca log build, memindai project, lalu menulis **laporan yang bisa diunduh**: di mana error-nya, apa penyebabnya, mana yang peringatan, dan **cara memperbaikinya**. Hanya memakai Python 3.8+ (tanpa pustaka luar), jadi bisa dijalankan di GitHub Actions, Google Cloud Shell, Termux, atau Linux.

## Yang dilaporkan untuk setiap temuan

| Bagian | Isi |
|---|---|
| Tingkat | **ERROR**, **PERINGATAN**, atau **INFO** |
| Penyebab utama | Satu error yang paling mungkin menjadi pangkal masalah (error pertama pada percobaan build terakhir). Error lain ditandai *penyebab*, *akibat dari masalah lain*, atau *catatan* |
| Lokasi | `Di log`: nama berkas log + nomor baris. `Tahap`: percobaan build, paket yang sedang dibangun, patch, task Gradle, langkah image Docker. `Di kode`: `berkas:baris:kolom` bila pesan menyebutnya, plus cuplikan kodenya bila berkas ada di project ini |
| Pesan asli + cuplikan | Baris log yang cocok beserta beberapa baris sebelum/sesudahnya |
| Penyebab | Penjelasan singkat dalam Bahasa Indonesia |
| Cara memperbaiki | Langkah berurutan, lengkap dengan perintah. Ada *contoh yang benar* bila relevan (mis. Application ID) |
| Keyakinan | `tinggi` (pesan khas), `sedang`, atau `rendah` (dugaan dari pola luas) |

Temuan identik digabung dan dihitung (mis. `muncul 500×`). Error yang terjadi pada percobaan build sebelumnya lalu diulang, atau yang akhirnya pulih karena build berhasil, diturunkan menjadi peringatan bertanda **pulih**.

## Di GitHub Actions (otomatis)

Setiap run jalur A dan jalur B menjalankan langkah **Diagnose build (Destian Doctor)**, baik berhasil maupun gagal.

1. **Langsung di halaman run:** buka run → **Summary**. Ada ringkasan *Diagnosis build* dengan penyebab utama, lokasi, dan cara memperbaiki. Error/peringatan dengan lokasi di file project juga muncul sebagai anotasi.
2. **Unduh laporan:** pada halaman run yang sama, gulir ke **Artifacts** → ketuk **`termux-destian-diagnosis-<nomor run>`** → ekstrak ZIP. Isinya:
   - `diagnosis-report.html` — paling enak dibaca di HP (buka dengan peramban, mendukung mode gelap, tanpa internet)
   - `diagnosis-report.md` — teks biasa; cocok ditempel ke chat atau issue
   - `diagnosis-report.json` — untuk dibaca program
   - `logs/` — salinan log konsol mentah (output skrip, cek runner, dst.)

   Artifact ini kecil dan dibuat **selalu** (walau build gagal), jadi tidak perlu mengunduh ZIP bootstrap/APK yang besar. Disimpan 30 hari.

Pada run yang gagal, detektor juga memindai project (struktur, YAML, shell, patch) dan mengecek koneksi ke server sumber saat itu. Pada run yang berhasil, kedua pemeriksaan itu dilewati.

## Di Termux / Cloud Shell / Linux

```bash
# periksa project sebelum push atau build
python3 scripts/destian-doctor.py scan

# analisis log build (berkas, folder, .gz, atau arsip log ZIP dari GitHub)
python3 scripts/destian-doctor.py analyze dist/build.log
python3 scripts/destian-doctor.py analyze dist/            # semua log di folder
python3 scripts/destian-doctor.py analyze arsip-log.zip    # Actions → ⚙ → Download log archive

# analisis keluaran terminal, mis. push yang ditolak
git push 2>&1 | python3 scripts/destian-doctor.py analyze -

# lihat aturan
python3 scripts/destian-doctor.py rules
python3 scripts/destian-doctor.py explain NET-001
```

Laporan ditulis ke folder `diagnosis/`. Setelah selesai, terminal menampilkan penyebab utama, lokasi, dan cara mengambil file:

- **Termux:** `cp diagnosis/diagnosis-report.html ~/storage/downloads/` (jalankan `termux-setup-storage` sekali bila belum).
- **Cloud Shell:** menu ⋮ (More) → **Download**, lalu isi path file laporan.

Di Termux pasang Python lebih dulu: `pkg install python`. Pasang `pyyaml` (Termux: `pkg install python-yaml` bila ada, lainnya `pip install pyyaml`) agar sintaks YAML diperiksa mendalam; tanpanya hanya pengecekan tab dan struktur dasar.

## Yang diperiksa

**`analyze`** — pola error/peringatan pada log: jaringan/DNS/unduhan, Docker, Gradle/Java/Android SDK/NDK, kompilasi (javac, Kotlin, C/C++), patch, apt, Python, shell, Git/push/`gh`, GitHub Actions, Termux, kehabisan RAM/disk/waktu, dan pesan khas kit ini. Total **145 pola**, lihat [ERROR-CATALOG.md](ERROR-CATALOG.md). Pelacak konteks mencatat percobaan build, paket, patch, task Gradle, dan langkah image Docker yang sedang berjalan saat error muncul. Juga memvalidasi input workflow dari variabel lingkungan (`IN_*` jalur B, `TERMUX_*` jalur A) dengan aturan yang sama persis dengan validasi asli.

**`scan`** — pemeriksaan project (**43 aturan** `PRJ-*`): folder pembungkus yang membuat tab Actions kosong, file wajib hilang, akhir baris CRLF, BOM, UTF-8 tidak valid, tab di YAML, sintaks YAML (baris dan kolom) dan kunci ganda, sintaks Bash (`bash -n`) dan shellcheck, sintaks Python, integritas hunk patch, profil paket, `VERSION` vs CHANGELOG, workflow (`workflow_dispatch`, izin, versi action, ekspresi input berbahaya di `run:`, backtick di `echo`), token di URL remote Git, pembanding ID resmi di `dtp-app/app/build.gradle` (PRJ-GRADLE-001), file besar yang mendekati batas 100 MB GitHub, serta lingkungan (versi Bash/Python, perintah pendukung, disk dan RAM).

**`--probe`** — uji DNS dan TCP 443 ke server sumber. Host yang gagal hanya menjadi *error* bila juga disebut di log; bila semuanya gagal, laporan menyebut tidak ada koneksi internet.

## Opsi

| Opsi | Fungsi |
|---|---|
| `--out DIR` | Folder laporan (bawaan `diagnosis`) |
| `--format html,md,json` / `all` | Format yang ditulis |
| `--min-severity error\|warning\|info` | Sembunyikan temuan di bawah tingkat ini |
| `--job-status`, `--step "Nama=hasil"` | Status job dan langkah workflow (dipakai workflow; menentukan apakah error dianggap pulih) |
| `--note-file BERKAS` | Sertakan isi berkas apa adanya (mis. `failure-summary.txt`) |
| `--context "Kunci=Nilai"` | Keterangan tambahan di laporan |
| `--scan` | Pada `analyze`: sekalian pindai project |
| `--probe`, `--probe-host HOST` | Cek jaringan |
| `--github` | Tulis ringkasan ke `$GITHUB_STEP_SUMMARY` dan cetak anotasi |
| `--exit-code`, `--strict` | Kode keluar 1 bila ada error (dan peringatan, dengan `--strict`). Bawaan: selalu 0 |
| `--inputs auto\|a\|b\|none` | Validasi input workflow dari variabel lingkungan |
| `--no-shellcheck`, `--quiet`, `--root` | Lewati shellcheck, diam, folder project |

## Privasi

Token GitHub/GitLab/Hugging Face/AWS/Slack, kredensial di URL (`https://user:token@...`), header `Authorization`, `password=...`, dan penanda private key **disamarkan** pada semua laporan, termasuk cuplikan kode. Laporan HTML tidak memuat JavaScript atau sumber luar, dan seluruh isi log di-*escape*. Tetap periksa sebelum membagikan; token yang sudah pernah tampil di log sebaiknya dicabut.

## Batasan

- Berbasis pola teks. Temuan berkeyakinan `sedang`/`rendah` adalah **dugaan**. Error yang belum dikenali tetap ditampilkan sebagai *Pesan error (tidak ada aturan khusus)* dengan lokasinya.
- Bila job gagal tetapi tidak ada pola yang dikenali, laporan menyebut langkah yang gagal dan cara mengambil log lengkap (`PRJ-UNK-001`).
- Aturan dibuat dari dokumentasi project dan pesan error yang umum. Pesan kit sendiri diuji terhadap log nyata `build-bootstrap.sh`; pesan alat lain (Gradle, Docker, apt, Git, GitHub Actions) diuji dengan contoh sintetis, bukan tangkapan log asli. Bila ada pesan yang tidak dikenali, kirim laporannya agar aturan bisa ditambah.
- Pengecekan jaringan menggambarkan kondisi saat diagnosis, bukan saat build.
- Langkah workflow yang gagal sebelum sempat membuat log hanya terdeteksi dari statusnya (`--step`); detektor lalu menyarankan membuka log langkah itu.

## Menambah aturan

1. Tambahkan `Rule(...)` di `scripts/destian_doctor/rules_*.py` (`rules_ci.py` untuk kit/Actions/Git/Termux, `rules_net.py` untuk jaringan dan sumber daya, `rules_build.py` untuk patch/Docker/Gradle/apt/Python/shell). Isi `id`, `severity`, `title`, `cause`, `fixes`, `patterns` (regex), dan **`sample`** (satu baris log nyata). Placeholder `{nama}` atau `{nama|cadangan}` diisi dari grup bernama pada regex.
2. Urutan di daftar menentukan prioritas: aturan spesifik harus mendahului yang umum. Tes memastikan `sample` cocok dengan aturannya sendiri dan bukan aturan lain.
3. Jangkar pra-filter diturunkan otomatis dari regex. Pola yang tidak punya literal minimal 3 karakter perlu `starts=` atau `extra_anchors=` (tes `test_no_unanchored_rules` mengingatkan).
4. Jalankan `bash tests/test-doctor.sh`, lalu buat ulang katalog: `python3 scripts/destian-doctor.py rules --markdown > docs/ERROR-CATALOG.md`.
