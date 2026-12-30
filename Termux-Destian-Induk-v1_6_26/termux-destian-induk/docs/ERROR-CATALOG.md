# Katalog aturan Destian Doctor

Dibuat otomatis oleh `python3 scripts/destian-doctor.py rules --markdown` (aturan 2026-11-23). Jangan disunting manual;
ubah aturan di `scripts/destian_doctor/rules_*.py` lalu buat ulang berkas ini.

Jumlah aturan: 189 (pola log: 146, pemeriksaan proyek/lingkungan/input: 43).

## Project Termux Destian (build bootstrap/APK) (DTP)

### DTP-001 — Server sumber tidak dapat dijangkau dari runner

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Pemeriksaan koneksi menemukan host sumber yang tidak bisa dihubungi, jadi build dihentikan di awal supaya tidak membuang berjam-jam. Host: ‹hosts›.
- Cara memperbaiki:
  1. Cek apakah host tersebut sedang bermasalah (buka di browser atau lihat halaman status penyedianya).
  2. Jalankan ulang workflow setelah host pulih: Actions → pilih run → **Re-run all jobs**.
  3. Jangan menaikkan **Build attempts** untuk kasus ini; percobaan ulang tidak membantu selama host mati.
  4. Hanya bila yakin pemeriksaan ini keliru: set `TERMUX_PREFLIGHT_WAIT_SECONDS=0` untuk melewatinya.
- Contoh baris yang dikenali: `[2026-11-18 07:49:12 UTC] Host berikut masih tidak dapat dijangkau (sebelum build):`

### DTP-002 — NDK di image Docker tidak sama dengan yang diharapkan source

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Image builder `ghcr.io/termux/package-builder:latest` berisi NDK yang berbeda dari yang dicari source upstream, sehingga build berhenti seketika pada paket pertama (biasanya `bash`).
- Cara memperbaiki:
  1. Biarkan **Builder image = auto** (bawaan): kit membangun image dari `scripts/Dockerfile` source lalu mengulang build.
  2. Bila sudah `auto` dan error tetap muncul, buka `image-build.log` di artifact; build image biasanya gagal karena disk penuh atau server paket tidak terjangkau.
  3. Bila error NDK muncul lagi setelah image dibangun, source `infra-improvs` tidak konsisten dengan Dockerfile-nya: coba ref lain lewat `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml`.
  4. Mode `pull` mematikan pencocokan otomatis ini; jangan dipakai bila error ini muncul.
- Contoh baris yang dikenali: `ERROR: NDK not pointing at a directory!`

### DTP-003 — Format properties.sh upstream berubah (package ID tidak bisa diganti dengan aman)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Kit hanya mengganti `TERMUX_APP__PACKAGE_NAME="com.termux"` bila deklarasinya persis satu. Build dihentikan dengan sengaja supaya tidak menghasilkan bootstrap `com.termux` tanpa disadari.
- Cara memperbaiki:
  1. Buka `scripts/properties.sh` pada ref upstream yang dipakai dan cari deklarasi `TERMUX_APP__PACKAGE_NAME`.
  2. Setelah memastikan deklarasi package ID yang baru, perbarui pola penggantian di blok Python “Fail closed” pada `scripts/build-bootstrap.sh`.
  3. Atau pakai `TERMUX_PACKAGES_REF` lain yang formatnya masih cocok. Jangan menonaktifkan pemeriksaan ini.
- Contoh baris yang dikenali: `Expected exactly one TERMUX_APP__PACKAGE_NAME="com.termux" line; found 0. Upstream changed; refusing to build for an uncertain package ID.`

### DTP-004 — Alias TERMUX_APP_PACKAGE tidak ditemukan di properties.sh upstream

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Upstream mengubah cara `TERMUX_APP_PACKAGE` diturunkan dari `TERMUX_APP__PACKAGE_NAME`, sehingga penggantian package ID tidak lagi terjamin.
- Cara memperbaiki:
  1. Baca `scripts/properties.sh` upstream dan pastikan `TERMUX_APP_PACKAGE="$TERMUX_APP__PACKAGE_NAME"` masih ada.
  2. Perbarui pemeriksaan di `scripts/build-bootstrap.sh` setelah memahami perubahannya, atau pakai ref upstream yang lebih lama.
- Contoh baris yang dikenali: `Expected TERMUX_APP_PACKAGE compatibility alias not found; review upstream properties.sh.`

### DTP-005 — Application ID tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Application ID (package) ditolak. Jalur B: huruf dan angka dipisahkan titik (tanpa `_` atau `-`) dan tidak memuat `com.termux` selain `com.termux` itu sendiri. Jalur A: huruf, angka, dan `_` dipisahkan titik, maksimum 33 karakter.
- Contoh yang benar: `com.destian.termux`
- Cara memperbaiki:
  1. Ganti nilai `name` (jalur B) atau `TERMUX_APP_PACKAGE` (jalur A) dengan ID yang valid.
  2. Tiap bagian dipisah titik harus diawali huruf; minimal dua bagian (mis. `com.destian.termux`).
  3. Package ID harus konsisten dengan data dir, prefix, dan konfigurasi aplikasi; jangan mengganti hanya satu sisi.
- Contoh baris yang dikenali: `[ERROR] Application ID tidak valid: 'com.my_app'. Gunakan huruf dan angka dipisahkan titik, tanpa garis bawah atau strip.`

### DTP-006 — Arsitektur tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Nilai arsitektur bukan salah satu dari `aarch64`, `arm`, `i686`, `x86_64` (atau `all` untuk jalur A).
- Contoh yang benar: `aarch64`
- Cara memperbaiki:
  1. Isi arsitektur dengan nilai yang didukung, dipisahkan koma tanpa spasi.
  2. Redmi Note 9 (ARM 64-bit) memakai `aarch64`; pilih `arm` hanya untuk APK 32-bit `armeabi-v7a`.
- Contoh baris yang dikenali: `[ERROR] Arsitektur tidak didukung: 'mips'. Gunakan aarch64, arm, i686, x86_64, atau all.`

### DTP-007 — Daftar paket tambahan tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Nama paket hanya boleh huruf, angka, `+`, `_`, `.`, `-`, dipisahkan koma TANPA spasi; maksimum 100 paket.
- Contoh yang benar: `7zip,git,python`
- Cara memperbaiki:
  1. Perbaiki isian paket tambahan: contoh benar `7zip,git,python`; contoh salah `7zip, git` (ada spasi).
  2. Bila ragu, mulai dengan profile `minimal` atau `standard` lalu tambah paket satu per satu.
- Contoh baris yang dikenali: `[ERROR] TERMUX_EXTRA_PACKAGES tidak valid. Gunakan nama paket dipisahkan koma tanpa spasi.`

### DTP-008 — Nilai konfigurasi/input workflow tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Salah satu input atau variabel konfigurasi berada di luar nilai yang diizinkan (angka di luar rentang, bukan true/false, profile atau plugin yang tidak ada, dan sebagainya).
- Cara memperbaiki:
  1. Baca pesan `[ERROR]` tepat di atas/di bawah baris ini: pesan itu menyebut nama input dan nilai yang ditolak.
  2. Perbaiki nilainya pada form **Run workflow** lalu jalankan ulang; validasi ini berjalan sebelum build sehingga tidak ada waktu terbuang.
  3. Aturan lengkap tiap input ada di `docs/TROUBLESHOOTING.md` bagian “Job berhenti di langkah Validate inputs”.
- Contoh baris yang dikenali: `[ERROR] TERMUX_BUILD_ATTEMPTS harus berupa angka 1 sampai 5 (nilai: '9').`

### DTP-009 — File ZIP bootstrap hilang, kosong, atau rusak

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Verifikasi pasca-build tidak menemukan `‹file›` atau ZIP-nya tidak bisa dibaca.
- Cara memperbaiki:
  1. Buka `build.log` dan cari error pertama sebelum langkah verifikasi; ZIP hanya dibuat bila build upstream selesai.
  2. Pastikan arsitektur yang diminta benar-benar dibangun (input arsitektur).
  3. Unduh ulang artifact; ZIP yang terpotong saat diunduh juga dilaporkan sebagai rusak (cek dengan `unzip -t file.zip`).
- Contoh baris yang dikenali: `[VERIFY ERROR] ZIP rusak: dist/bootstrap-aarch64.zip`

### DTP-010 — bin/bash tidak ada di dalam bootstrap

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: ZIP bootstrap tidak berisi `bin/bash`, jadi Termux tidak akan bisa memulai shell.
- Cara memperbaiki:
  1. Cari error pertama di `build.log` (paket `bash` mungkin gagal dibangun).
  2. Jalankan ulang build penuh; jangan memakai ZIP ini.
- Contoh baris yang dikenali: `[VERIFY ERROR] bin/bash tidak ditemukan di dist/bootstrap-aarch64.zip`

### DTP-011 — SYMLINKS.txt tidak ada di dalam bootstrap

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Bootstrap Termux mencatat symlink di `SYMLINKS.txt`; tanpa file itu instalasi pertama akan gagal.
- Cara memperbaiki:
  1. Pastikan build memakai script `build-bootstraps.sh` upstream yang sama dengan yang dipakai kit (jangan mengubah format ZIP).
  2. Bila baru berganti ref upstream, kembalikan ref ke yang terakhir berhasil.
- Contoh baris yang dikenali: `[VERIFY ERROR] SYMLINKS.txt tidak ditemukan di dist/bootstrap-aarch64.zip`

### DTP-012 — Binary 7zip tidak ada padahal paket 7zip diminta

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Profile meminta paket `7zip`, tetapi `bin/7zz`, `7z`, `7za`, atau `7zr` tidak ada di ZIP.
- Cara memperbaiki:
  1. Pastikan profile (`minimal`, `standard`, `developer`) atau input paket tambahan memuat `7zip`.
  2. Cari di `build.log` apakah paket `7zip` gagal dibangun atau dilewati (mis. karena Skip unneeded subpackages).
  3. Coba matikan **Skip unneeded subpackages** lalu jalankan ulang.
- Contoh baris yang dikenali: `[VERIFY ERROR] Binary 7zip (bin/7zz, 7z, 7za, atau 7zr) tidak ditemukan di dist/bootstrap-aarch64.zip meskipun profile meminta paket 7zip`

### DTP-013 — Path traversal ditemukan di dalam ZIP

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Ada entri ZIP yang memakai `../`. ZIP seperti ini berbahaya bila diekstrak dan ditolak oleh verifikasi.
- Cara memperbaiki:
  1. Jangan pasang ZIP ini. Cari tahu paket mana yang menghasilkan entri tersebut di `build.log`.
  2. Jalankan ulang build dari source bersih; bila tetap muncul, laporkan ke upstream.
- Contoh baris yang dikenali: `[VERIFY ERROR] Ditemukan path traversal di dist/bootstrap-aarch64.zip`

### DTP-014 — Build selesai tetapi bootstrap tidak ada atau kosong

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Script upstream tidak menghasilkan `bootstrap-‹arch›.zip` (atau ukurannya nol).
- Cara memperbaiki:
  1. Cari error pertama di `build.log` (bukan yang terakhir).
  2. Pastikan arsitektur yang diminta didukung oleh ref upstream.
- Contoh baris yang dikenali: `[ERROR] Bootstrap tidak ditemukan atau kosong untuk arsitektur aarch64: /x/bootstrap-aarch64.zip`

### DTP-015 — Gagal meng-clone source upstream setelah 3 percobaan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Repository `‹repo›` (ref `‹ref›`) tidak dapat di-clone: URL atau ref salah, atau server tidak terjangkau.
- Cara memperbaiki:
  1. Cek `TERMUX_PACKAGES_REPO` dan `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml`.
  2. Pastikan ref ada: `git ls-remote --heads <URL>` menampilkan daftar branch yang tersedia.
  3. Bila penyebabnya jaringan, jalankan ulang beberapa menit kemudian.
- Contoh baris yang dikenali: `[ERROR] Gagal meng-clone https://github.com/agnostic-apollo/termux-packages.git (infra-improvs) setelah 3 percobaan.`

### DTP-016 — Percobaan clone/pull gagal sekali (diulang otomatis)

- Tingkat: **PERINGATAN** · peran: catatan · keyakinan: tinggi
- Penyebab: Kit mencoba ulang clone atau `docker pull` sampai 3 kali. Satu kegagalan biasanya sementara dan tidak perlu tindakan.
- Cara memperbaiki:
  1. Abaikan bila build akhirnya berhasil. Bila ketiga percobaan gagal, ikuti saran pada temuan error terkait.
- Contoh baris yang dikenali: `[2026-11-18 07:40:00 UTC] docker pull gagal (percobaan 1 dari 3).`

### DTP-017 — Image Docker builder tidak dapat disiapkan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Image builder gagal diunduh atau dibangun dari Dockerfile source.
- Cara memperbaiki:
  1. Buka `image-build.log` di artifact: error pertama di sana adalah penyebabnya (sering disk penuh atau server paket tidak terjangkau).
  2. Coba mode **Builder image = pull** bila source dan image upstream memang cocok, atau `local` untuk memaksa build dari Dockerfile.
  3. Bila disk penuh, kurangi cakupan build (satu arsitektur, profile minimal).
- Contoh baris yang dikenali: `[ERROR] Gagal membangun image Docker builder dari Dockerfile source. Lihat image-build.log pada artifact.`

### DTP-018 — Docker tidak tersedia atau daemon tidak dapat diakses

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Build bootstrap memerlukan Docker yang berjalan. Di Termux Docker tidak tersedia.
- Cara memperbaiki:
  1. Di GitHub Actions pakai runner `ubuntu-24.04` (sudah menyediakan Docker); jangan ubah ke runner Android/Windows.
  2. Di Cloud Shell/Linux: pastikan daemon berjalan (`docker info`) dan akunmu boleh memakainya.
  3. Di Termux: jalankan build lewat GitHub Actions, bukan lokal.
- Contoh baris yang dikenali: `[ERROR] Docker tidak tersedia atau daemon tidak dapat diakses.`

### DTP-019 — Perintah wajib tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Script kit memerlukan perintah `‹cmd›` tetapi tidak ada di PATH. ‹install›
- Cara memperbaiki:
  1. Pasang perintah tersebut (lihat saran pada penyebab), lalu jalankan ulang.
  2. Di GitHub Actions perintah ini seharusnya sudah ada di `ubuntu-24.04`; bila hilang, cek apakah runner diganti.
- Contoh baris yang dikenali: `[ERROR] Perintah wajib tidak ditemukan: unzip`

### DTP-020 — Build bootstrap gagal setelah semua percobaan

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Pesan penutup dari script build. Ini AKIBAT, bukan penyebab: penyebabnya ada pada error yang lebih awal di log.
- Cara memperbaiki:
  1. Cari error pertama (bukan yang terakhir) di `build.log`; lihat temuan lain di laporan ini.
  2. Bila daftar “URL yang gagal diunduh” ada di failure-summary, cek host tersebut dulu.
- Contoh baris yang dikenali: `[ERROR] Build gagal setelah 2 percobaan. Cari 'Failed to build package' dan 'Failed to download' di build.log.`

### DTP-021 — Paket gagal dibangun

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Upstream melaporkan paket `‹pkg›` (‹arch›) gagal dibangun. Itu paket yang sedang dibangun saat error terjadi, belum tentu paket yang rusak: sering paket pertama yang membutuhkan sumber yang tidak bisa diunduh.
- Cara memperbaiki:
  1. Cari baris error TEPAT SEBELUM pesan ini di `build.log` (biasanya `Failed to download`, error kompilasi, atau checksum).
  2. Bila penyebabnya download, lihat temuan jaringan di laporan ini dan jalankan ulang setelah host pulih.
- Contoh baris yang dikenali: `Failed to build package 'bash' for arch 'aarch64'`

### DTP-022 — Langkah build paket keluar dengan kode error

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Script bootstrap upstream mencatat `‹pkg›` keluar dengan exit code ‹code›.
- Cara memperbaiki:
  1. Lihat error yang mendahului baris ini; baris ini hanya penutup.
- Contoh baris yang dikenali: `[*] Building 'apt' exited with exit code 1`

### DTP-023 — Paket hasil build tidak ditemukan (No package file found)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Upstream tidak menemukan berkas `.deb` hasil build. Biasanya karena build subpackage dilewati atau paket tidak menghasilkan keluaran.
- Cara memperbaiki:
  1. Matikan input **Skip unneeded subpackages** lalu ulangi build.
  2. Pastikan nama paket tambahan benar dan tersedia pada ref upstream; coba profile `minimal` dulu.
- Contoh baris yang dikenali: `[*] No package file found for 'xkeyboard-config'`

### DTP-024 — Hasil build (APK/DEB/bootstrap) tidak ditemukan saat dipindahkan

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: sedang
- Penyebab: Langkah `mv` tidak menemukan `‹path›`: build sebelumnya tidak menghasilkan keluaran itu (gagal diam-diam atau addon dimatikan).
- Cara memperbaiki:
  1. Cari error pertama di log build di atas langkah ini.
  2. Pastikan addon yang diminta memang aktif; bila `terminal` dimatikan, bootstrap tidak ikut dimasukkan ke APK.
  3. Jalankan ulang setelah penyebab di atas diperbaiki.
- Contoh baris yang dikenali: `mv: cannot stat 'termux-apps-main/*/app/build/outputs/apk/debug/*.apk': No such file or directory`

### DTP-025 — Image builder lama tidak dihapus (normal)

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Pesan peringatan bawaan generator: image lama tidak bisa dihapus karena belum diunduh atau sedang dipakai container lain. Normal pada runner baru.
- Cara memperbaiki:
  1. Tidak perlu tindakan.
- Contoh baris yang dikenali: `[*] Warning: not removing Docker package builder image for "F-Droid" Termux, likely because it is either not downloaded yet`

### DTP-026 — Build tidak diulang otomatis

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Kit hanya mengulang build untuk kegagalan jaringan/download. Pesan ini menjelaskan kenapa percobaan ulang tidak dilakukan atau dibatalkan.
- Cara memperbaiki:
  1. Perbaiki penyebab utama (lihat temuan error) lalu jalankan ulang manual.
- Contoh baris yang dikenali: `[2026-11-18 08:10:00 UTC] Kegagalan tidak tampak seperti masalah download/jaringan (tidak ada pola itu di 200 baris terakhir log). Build tidak diulang.`

### DTP-027 — Checksum arsip source tidak cocok dengan resep paket

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Checksum arsip source tidak sama dengan yang dicatat resep paket. Artinya unduhan rusak/terpotong, isi arsip di server sumber berubah, atau yang terunduh bukan arsip sama sekali (dugaan). Arsip `archive/<tag>.tar.gz` dari Codeberg/Forgejo dibuat ulang di server, jadi checksumnya bisa berubah walau tag sama. Server yang memindahkan berkas juga bisa mengalihkan alamat lama ke halaman web yang menjawab HTTP 200: curl menganggapnya sukses padahal isinya HTML (cirinya: ukuran unduhan hanya puluhan KB di baris progress curl tepat di atas pesan ini).
- Cara memperbaiki:
  1. Lihat baris progress `curl` tepat di atas pesan ini. Bila ukuran yang diterima hanya puluhan KB (angka polos di bawah 100000, bukan berakhiran `k`/`M`), yang terunduh halaman web, bukan arsip: jangan jalankan ulang, pakai `config/source-url-overrides.txt` atau mirror (Doctor menampilkan langkahnya bila ukuran itu terbaca). Bila ukurannya wajar: jalankan ulang sekali, unduhan yang rusak sementara akan terunduh ulang dengan benar.
  2. Bila gagal konsisten pada arsip yang sama, salin baris `Expected:` dan `Actual:` di bawah pesan ini. Untuk checksum yang berubah kit tidak mengganti sumber ke mirror (`config/source-mirrors.txt` hanya untuk server yang tidak bisa dijangkau); yang didukung adalah `config/source-checksum-overrides.txt` (baris: `<sha256-lama> <sha256-baru> <url-arsip>`). Script hanya memasangnya bila arsip yang disajikan server sekarang berupa tar.gz valid dengan sha256 persis sama dengan nilai baru, dan checksum lama memang ada di resep. Periksa dulu isi arsip sebelum menambah baris.
  3. Atau pakai ref upstream yang resepnya sudah diperbarui (`TERMUX_PACKAGES_REF`) atau tunggu upstream memperbarui checksum.
- Contoh baris yang dikenali: `Wrong checksum for foot-1.23.1.tar.gz: Expected: aaaa1111 Actual: bbbb2222`

### DTP-028 — Kode keluar upstream bukan nol diabaikan karena bootstrap sudah selesai

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Upstream keluar dengan kode ‹code›, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP lolos pemeriksaan, jadi kit menganggap build BERHASIL. Penyebab kode itu: EXIT trap `build_bootstrap_trap` di `scripts/build-bootstraps.sh` upstream selalu keluar dengan kode 1 di bawah `set -e` (lihat docs/CHANGELOG.md 1.3.6).
- Cara memperbaiki:
  1. Tidak perlu tindakan. `dist/build-info.json` mencatat nilainya di `upstream_exit_code_ignored`.
- Contoh baris yang dikenali: `[2026-12-06 03:29:51 UTC] Upstream keluar dengan kode 1, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP utuh. Dianggap BERHASIL (EXIT trap upst`

### DTP-029 — Android SDK/NDK tidak bisa disiapkan sebelum Gradle

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `scripts/prepare-android-sdk.sh` berhenti sebelum Gradle dijalankan: ‹msg›. Skrip ini dibutuhkan karena `free_runner_space` di `scripts/build-bootstrap.sh` menghapus SDK bawaan runner saat disk sempit, jadi SDK harus dipasang ulang.
- Cara memperbaiki:
  1. Buka `sdk.log` di artifact `termux-destian-diagnosis-N` (folder `logs/`) dan cari baris `[WARN]` pertama: unduhan cmdline-tools dari dl.google.com, `sdkmanager --install`, atau verifikasi akhir.
  2. Bila penyebabnya jaringan atau server Google sesaat, jalankan ulang tanpa membangun bootstrap lagi: isi `reuse_bootstrap_run_id` dengan ID run yang artifact `dtp-bootstrap`-nya sudah jadi (angka di URL `.../actions/runs/<ID>`).
  3. Bila dl.google.com memang tidak terjangkau dari runner, tambahkan `ANDROID_CMDLINE_TOOLS_URL` (zip cmdline-tools dari sumber lain) pada `env:` langkah "Prepare Android SDK and NDK" di `.github/workflows/build-dtp-apk.yml`.
  4. Bila pesannya soal disk, lihat baris `Ruang disk kosong` di `sdk.log`; NDK butuh sekitar 4 GB setelah diekstrak.
- Contoh baris yang dikenali: `[2026-12-06 07:57:41 UTC] [ERROR] Android SDK tidak bisa disiapkan: sdkmanager gagal memasang platform-tools platforms;android-36 build-tools;36.0.0 setelah 3 p`

### DTP-030 — Subpackage dependensi tidak ditemukan saat merakit bootstrap

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Semua paket sudah selesai dibangun, tetapi perakitan bootstrap tidak menemukan berkas `.deb` untuk `‹pkg›`, dependensi dari paket lain (mis. `python` membutuhkan `ncurses-ui-libs`). Penyebab yang umum: opsi **Skip unneeded subpackages** aktif. Upstream memutuskan subpackage mana yang dibangun saat paket induknya (`ncurses`) pertama kali dibangun untuk paket dasar seperti `bash`; ketika paket tambahan yang membutuhkan subpackage itu menyusul, induknya sudah berstatus `built - skipping` sehingga subpackage tidak pernah dibuat. Ini bukan masalah jaringan, NDK, maupun kerusakan paket tambahan itu sendiri.
- Cara memperbaiki:
  1. Jalankan ulang dengan input **Skip unneeded subpackages** DIMATIKAN (kotak `skip_unneeded_subpackages` di dialog Run workflow). Daftar paket tambahan tidak perlu diubah.
  2. Kit 1.5.4 ke atas mematikan opsi itu otomatis bila ada paket tambahan selain `7zip` (lihat baris `dimatikan otomatis` di awal log build). Bila pesan ini tetap muncul di kit tersebut, penyebabnya lain: cari baris `Not building subpackage "‹pkg›"` dan error paket induknya di `build.log`.
  3. Cek dulu di `build.log` apakah baris `Not building subpackage "‹pkg›" ... since its not a dependency of parent package` memang ada; itu tanda pasti penyebabnya skip subpackage.
- Contoh baris yang dikenali: `No deb file found for package 'ncurses-ui-libs'`

### DTP-031 — Pesan configure bawaan paket tcl (itcl) yang tidak menghentikan build

- Tingkat: **INFO** · peran: catatan · keyakinan: sedang
- Penyebab: Skrip `configure` milik itcl (bagian dari paket `tcl`, dibangun sebagai dependensi `python`) mencoba menjalankan `-I<folder>` sebagai perintah lalu mencetak "No such file or directory". Itu pesan kosmetik upstream: build `tcl` tetap berlanjut dan menghasilkan paketnya (terbukti pada run 16, 11 Des 2026, yang sesudahnya masih membangun `python`, `openssh`, dan `which` dengan sukses).
- Cara memperbaiki:
  1. Tidak perlu tindakan. Jangan menjadikan baris ini penyebab kegagalan; cari error pertama yang BUKAN baris ini (mis. `Failed to build package`, `No deb file found`).
- Contoh baris yang dikenali: `/home/builder/.termux-build/tcl/src/pkgs/itcl4.2.4/configure: line 9259: -I/home/builder/.termux-build/tcl/src/pkgs/itcl4.2.4: No such file or directory`

### DTP-032 — libunbound gagal dikompilasi: SWIG terbaru meninggalkan $function mentah

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Paket `libunbound` (dependensi `gnupg`, jadi dibutuhkan `apt` lewat `gpgv` pada SEMUA profile) gagal dikompilasi: berkas hasil SWIG `libunbound_wrap.c` memuat `$function` mentah (`use of undeclared identifier '$function'`). Resep upstream memasang `swig` dari PyPI tanpa batas versi, sehingga hasil build berubah sendiri saat SWIG baru terbit (run 20, 12 Des 2026: swig 4.5.1, padahal run-run sebelumnya lulus). Ini bukan masalah jaringan, NDK, maupun paket tambahan: build yang sama gagal juga bila daftar paket tambahan dikosongkan.
- Cara memperbaiki:
  1. Pakai kit 1.6.2 ke atas: `scripts/patch-destian-upstream.py` menahan SWIG di seri 4.3 (SWIG 4.4+ menghapus `$function`) dan mengganti `$function` menjadi `$action` pada `libunbound/python/*.i`.
  2. Bila pesan ini tetap muncul di kit itu, cari dua baris `[PATCH] libunbound` di awal `build.log` (swig ditahan, dan `$function -> $action ... dipasang`). Bila tidak ada, resep libunbound di ref upstream berubah bentuk dan tambalan perlu disesuaikan.
  3. Jangan mengosongkan paket tambahan atau mengganti profile: `libunbound` tetap dibangun. Jalankan ulang tanpa membangun bootstrap lagi hanya setelah kit diperbarui.
- Contoh baris yang dikenali: `libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '$function'`

### DTP-033 — APK memuat bootstrap yang berbeda dari bootstrap buatan workflow

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Langkah `Verify APK embeds the built bootstrap` membongkar `libtermux-bootstrap.so` di APK dan membandingkannya dengan `dist/bootstrap-‹arch›.zip`: isinya BERBEDA. Penyebab yang pernah terjadi (kit 1.6.0): `downloadBootstrap` di `dtp-app/app/build.gradle` membandingkan ID aplikasi dengan `com.destian.termux` (hasil penggantian massal nama package) padahal pembandingnya harus ID RESMI `com.termux`. Akibatnya Gradle menghapus bootstrap buatan sendiri lalu menimpanya dengan bootstrap resmi berprefix `/data/data/com.termux/`; build tetap hijau, tetapi app gagal jalan dengan `exec(".../usr/bin/login"): No such file or directory`.
- Cara memperbaiki:
  1. JANGAN memasang APK ini. Workflow sengaja tidak mengumpulkannya.
  2. Di `dtp-app/app/build.gradle` pastikan ada `ext.idResmiTermux = "com.termux"` dan bahwa `downloadBootstrap` serta task `clean` membandingkan `project.ext.idAplikasi` dengan `project.ext.idResmiTermux` (bukan dengan `"com.destian.termux"`). `python3 scripts/validate-project.py` memeriksa ini.
  3. Buka `gradle.log` di artifact diagnosis (folder `logs/`) dan cari `Deleting local bootstrap` atau `Downloading bootstrap`; keduanya tanda Gradle menimpa bootstrap.
  4. Bila pesan menyebut bootstrap yang BERBEDA tetapi bukan bootstrap resmi, bandingkan `dist/SHA256SUMS` dengan isi APK pada `apk-bootstrap.log`.
- Contoh baris yang dikenali: `[ERROR] app-debug.apk (arm64-v8a): APK memuat bootstrap yang BERBEDA dari dist/bootstrap-aarch64.zip (2 berkas beda isi, 0 hanya di APK, 0 hanya di dist).`

### DTP-034 — Bootstrap bukan untuk com.destian.termux (prefix lama di berkas inti atau prefix baru tidak ada)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `scripts/verify-bootstrap.sh` menolak `‹archive›`: berkas inti (`SYMLINKS.txt`, `bin/login`, `bin/apt`, `etc/apt/*`, dan sejenisnya) masih memuat prefix `/data/data/com.termux/`, atau tidak ada satu pun berkas yang memuat prefix `/data/data/‹app›/`. Bootstrap seperti itu dibangun untuk ID lain; bila dipasang, shell tidak bisa dijalankan (`exec(".../usr/bin/login"): No such file or directory`).
- Cara memperbaiki:
  1. Bangun ulang bootstrap. Pastikan di awal `build.log` ada `[PATCH] TERMUX_APP__NAMESPACE: 1 baris diubah` dan `TERMUX_APP__PACKAGE_NAME` terpasang untuk `‹app›` (kit menolak build bila tidak).
  2. Jangan menukar dengan bootstrap resmi Termux atau bootstrap dari generator lain: prefix-nya `com.termux`.
  3. Daftar berkas bermasalah ada di `validation.log` (artifact `dtp-bootstrap`/diagnosis). Sebutan di dokumentasi hanya diberi peringatan; hanya berkas inti yang menggagalkan.
- Contoh baris yang dikenali: `[VERIFY ERROR] Bootstrap dist/bootstrap-aarch64.zip berprefix com.termux, bukan com.destian.termux. App akan gagal jalan (exec login: No such file or directory)`

### DTP-035 — Kit tidak ada di root repo (daftar paket wajib inti tidak ditemukan)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Build berhenti di preflight karena `‹path›` tidak ada. Penyebab paling umum: kit TIDAK masuk utuh ke root repo. Bisa karena isi zip ter-upload ke folder pembungkus (mis. `Termux-Destian-Induk-v1_6_11 (2)/termux-destian-induk/...`), atau upload lewat web GitHub hanya membawa sebagian berkas (satu upload dibatasi 100 berkas, sedangkan kit ribuan berkas). Hasilnya root berisi campuran versi lama dan baru.
- Cara memperbaiki:
  1. Dari folder kit di Cloud Shell/Termux jalankan: `bash kirim-ke-github.sh`. Skrip itu menimpa root dengan kit baru dan menghapus folder pembungkus.
  2. Dari 1.6.13 workflow memilih kit bersarang secara otomatis (peringatan `Kit ... ada di folder pembungkus`), tetapi file workflow di repo harus versi 1.6.13 atau lebih baru.
  3. Bila upload manual lewat web GitHub: unggah ISI folder `termux-destian-induk`, bukan folder pembungkusnya, lalu hapus folder pembungkus di repo.
  4. Dari 1.6.15 workflow juga mengekstrak zip kit (`Termux-Destian-Induk*.zip`) yang ikut ter-upload ke repo, dan pesan error-nya menyebut berkas kit yang hilang. Cara paling pasti tetap `bash kirim-ke-github.sh` (upload web terbatas 100 berkas per kali).
- Contoh baris yang dikenali: `[ERROR] Daftar paket wajib inti tidak ditemukan: /home/runner/work/R/R/config/paket-wajib-inti.txt`

### DTP-036 — command-not-found gagal membuat daftar perintah (generate-db)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: `generate-db.js` milik command-not-found tidak menemukan paket pemilik `‹path›`. Dugaan: build memakai prefix `com.destian.termux`, sedangkan daftar isi (Contents) repo resmi yang dibacanya berprefix `com.termux`. Paket ini hanya pelengkap (saran paket saat perintah tak dikenal). Ini bukan masalah jaringan, NDK, maupun paket tambahan.
- Cara memperbaiki:
  1. Pakai kit 1.6.23 ke atas: generate-db dibungkus (lihat baris `[PATCH] command-not-found` di awal `build.log`).
  2. Bila tetap muncul di kit itu, biarkan lanjut-saat-error AKTIF: `command-not-found` dikeluarkan dari bootstrap dan build dilanjutkan.
- Contoh baris yang dikenali: `Package name not found for path: bin/xfce4-session`

### DTP-037 — APK tidak jadi karena bootstrap belum ada

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Langkah APK tetap berjalan walau build bootstrap gagal, jadi `‹file›` / folder APK tidak ada. Ini akibat, bukan penyebab.
- Cara memperbaiki:
  1. Perbaiki dulu error build bootstrap di laporan ini (biasanya sebelum `Failed to build package`), lalu jalankan ulang.
- Contoh baris yang dikenali: `termux-bootstrap-zip.S:10:14: error: Could not find incbin file 'bootstrap-aarch64.zip'`

## Patch (PAT)

### PAT-001 — Patch gagal diterapkan (Hunk #‹hunk› FAILED)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Patch `‹patch›` tidak cocok dengan source upstream: hunk #‹hunk› gagal di baris ‹line› berkas `‹file›`. Source upstream berubah sejak snapshot `app-generator/` dibuat (30 Oktober 2026).
- Cara memperbaiki:
  1. Cari baris `[*] Applying patch:` terakhir di atas untuk tahu patch mana yang gagal.
  2. Perbarui snapshot `app-generator/` dari termux-generator upstream (lihat `docs/APP-GENERATOR.md`) atau perbarui patch tersebut.
  3. Jangan menghapus patch begitu saja: hasil build bisa tidak konsisten.
  4. Berkas `.rej` menyimpan hunk yang gagal; namanya ada di baris “saving rejects to file”.
- Contoh baris yang dikenali: `Hunk #2 FAILED at 41.`

### PAT-002 — Ringkasan patch gagal

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: ‹n› dari ‹m› hunk gagal diterapkan; hunk yang gagal disimpan di `‹rej›`.
- Cara memperbaiki:
  1. Lihat temuan PAT-001 untuk penyebab dan lokasinya.
- Contoh baris yang dikenali: `1 out of 1 hunk FAILED -- saving rejects to file termux-app/app/build.gradle.rej`

### PAT-003 — Berkas target patch tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `patch` tidak menemukan berkas yang harus diubah (baris input ‹line›). Berkas dipindah/diganti nama di upstream, atau tingkat `-p` tidak cocok.
- Cara memperbaiki:
  1. Lihat baris `[*] Applying patch:` terakhir untuk mengetahui patch yang bermasalah.
  2. Periksa path di header patch (`--- a/...`) terhadap struktur source upstream terbaru lalu perbarui patch.
  3. Bila baru berganti tipe (f-droid/play-store), pastikan patch ada di folder yang sesuai.
- Contoh baris yang dikenali: `can't find file to patch at input line 5`

### PAT-004 — Patch sudah pernah diterapkan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `patch` mendeteksi patch ini sudah ada di source (working directory tidak bersih), jadi akan dibalik.
- Cara memperbaiki:
  1. Jalankan build tanpa `--dirty` agar source di-clone ulang bersih (jalur B memanggil `build-termux.sh` tanpa `--dirty`).
  2. Hapus folder hasil clone lama (`termux-packages-main`, `termux-apps-main`) lalu ulangi.
- Contoh baris yang dikenali: `Reversed (or previously applied) patch detected!  Assume -R? [n]`

### PAT-005 — Berkas patch rusak/terpotong

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `patch` tidak bisa membaca berkas patch: format rusak, terpotong, atau berubah saat disalin/diedit.
- Cara memperbaiki:
  1. Jalankan `python3 scripts/destian-doctor.py scan` untuk menemukan berkas patch yang rusak beserta baris hunk-nya.
  2. Salin ulang berkas dari sumber asli; pastikan akhir baris LF (bukan CRLF) dan tidak ada spasi/baris yang hilang di editor.
  3. Jangan menyunting patch di aplikasi yang menghapus spasi di akhir baris konteks.
- Contoh baris yang dikenali: `patch: **** malformed patch at line 12: @@ -1,3 +1,4 @@`

### PAT-006 — Patch diterapkan dengan fuzz (source mulai bergeser)

- Tingkat: **PERINGATAN** · peran: catatan · keyakinan: tinggi
- Penyebab: Hunk diterapkan dengan fuzz ‹fuzz›: konteks tidak persis sama dengan yang diharapkan. Hasil biasanya benar, tetapi menandakan upstream mulai berubah.
- Cara memperbaiki:
  1. Pantau: bila build berikutnya gagal dengan `Hunk FAILED`, perbarui patch yang bersangkutan.
  2. Perbarui snapshot patch dari upstream agar konteksnya cocok lagi.
- Contoh baris yang dikenali: `Hunk #1 succeeded at 120 with fuzz 2 (offset 3 lines).`

## Git, push, dan gh CLI (GIT)

### GIT-001 — Push ditolak: token tidak punya izin `workflow`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: GitHub menolak mengubah file workflow `‹wf›` karena token tidak punya izin workflow.
- Cara memperbaiki:
  1. Token klasik: buat token baru dengan scope **`repo`** dan **`workflow`** (Settings → Developer settings → Personal access tokens).
  2. Token fine-grained: beri izin repository **Workflows: Read and write** dan **Contents: Read and write**.
  3. Pakai GitHub CLI: `gh auth refresh -h github.com -s workflow`.
  4. Alternatif tanpa token: unggah file `.github/workflows/*` lewat web GitHub (Add file → Upload files), lalu push sisanya.
- Contoh baris yang dikenali: `! [remote rejected] main -> main (refusing to allow a Personal Access Token to create or update workflow '.github/workflows/termux-generator.yml' without 'workf`

### GIT-002 — Akses tulis ke repository ditolak (403 / Permission denied)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Akun/token yang dipakai tidak punya hak tulis ke repository‹repo›.
- Cara memperbaiki:
  1. Pastikan remote menunjuk ke repository milikmu: `git remote -v`.
  2. Token klasik butuh scope `repo`; token fine-grained butuh **Contents: Read and write** pada repository itu.
  3. Pastikan akun yang login adalah pemilik/kolaborator dengan akses tulis; pada organisasi dengan SSO, otorisasi token untuk SSO.
  4. Pakai `gh auth status` untuk melihat akun yang sedang aktif.
- Contoh baris yang dikenali: `remote: Permission to OWNER/REPO.git denied to user123.`

### GIT-003 — Autentikasi Git/GitHub gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Kredensial tidak diterima atau tidak ada. Password akun tidak lagi bisa dipakai untuk Git lewat HTTPS; harus token atau SSH key.
- Cara memperbaiki:
  1. Gunakan personal access token sebagai password, atau login dengan `gh auth login`.
  2. Cek login aktif: `gh auth status`; bila token kedaluwarsa, buat token baru.
  3. Jangan menaruh token di dalam URL remote (tersimpan di `.git/config`); pakai credential helper atau `gh auth setup-git`.
- Contoh baris yang dikenali: `remote: Support for password authentication was removed on August 13, 2021.`

### GIT-004 — Repository tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: URL repository salah, repository belum dibuat, atau repository privat dan akunmu tidak punya akses (GitHub menampilkan pesan yang sama).
- Cara memperbaiki:
  1. Periksa ejaan URL: `git remote -v`; perbaiki dengan `git remote set-url origin https://github.com/OWNER/REPO.git`.
  2. Pastikan repository sudah dibuat dan akunmu punya akses (untuk repo privat).
  3. Pastikan token punya scope `repo` agar bisa melihat repository privat.
- Contoh baris yang dikenali: `remote: Repository not found.`

### GIT-005 — Push ditolak: remote punya commit yang belum ada di lokal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Branch remote lebih maju dari branch lokalmu (non-fast-forward).
- Cara memperbaiki:
  1. Ambil dan gabungkan dulu: `git pull --rebase origin main` (ganti `main` sesuai branch), lalu `git push`.
  2. Jangan memakai `git push --force` kecuali yakin ingin menimpa isi remote.
- Contoh baris yang dikenali: ` ! [rejected]        main -> main (fetch first)`

### GIT-006 — Branch/commit belum ada (src refspec tidak cocok)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Tidak ada commit pada branch `‹ref›` atau nama branch lokal berbeda (mis. `master` vs `main`).
- Cara memperbaiki:
  1. Buat commit dulu: `git add -A && git commit -m "pesan"`.
  2. Samakan nama branch: `git branch -M main`, lalu `git push -u origin main`.
- Contoh baris yang dikenali: `error: src refspec main does not match any`

### GIT-007 — Folder ini bukan repository Git

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Perintah git dijalankan di luar folder repository (tidak ada `.git`).
- Cara memperbaiki:
  1. Masuk ke folder repository (`cd` ke root project) atau jalankan `git init` bila memang repository baru.
- Contoh baris yang dikenali: `fatal: not a git repository (or any of the parent directories): .git`

### GIT-008 — Histori Git tidak berhubungan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Repository lokal dan remote dibuat terpisah sehingga tidak punya commit awal yang sama.
- Cara memperbaiki:
  1. Bila remote memang kosong/boleh ditimpa dari lokal, push langsung. Bila ingin menggabungkan: `git pull origin main --allow-unrelated-histories`.
- Contoh baris yang dikenali: `fatal: refusing to merge unrelated histories`

### GIT-009 — Autentikasi SSH gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Kunci SSH tidak diterima server atau host key belum dikenal.
- Cara memperbaiki:
  1. Pakai HTTPS dengan token, atau daftarkan kunci SSH di GitHub (Settings → SSH keys) dan uji dengan `ssh -T git@github.com`.
- Contoh baris yang dikenali: `git@github.com: Permission denied (publickey).`

### GIT-010 — Koneksi Git terputus saat push/fetch

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Server menutup koneksi di tengah transfer. Penyebab umum: file terlalu besar untuk satu push, jaringan tidak stabil, atau batas ukuran HTTP.
- Cara memperbaiki:
  1. Untuk push besar: `git config http.postBuffer 524288000` lalu ulangi.
  2. Periksa ukuran file yang ikut ter-commit (APK/ZIP/hasil build tidak boleh masuk repo); lihat `.gitignore` kit.
  3. Ulangi di jaringan yang lebih stabil.
- Contoh baris yang dikenali: `error: RPC failed; HTTP 500 curl 22 The requested URL returned error: 500`

### GIT-011 — File melebihi batas 100 MB GitHub

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: GitHub menolak file besar‹file›‹size›. Batas per file adalah 100 MB.
- Cara memperbaiki:
  1. Keluarkan file dari commit: `git rm --cached NAMA_FILE`, tambahkan ke `.gitignore`, lalu `git commit --amend --no-edit` bila itu commit terakhir.
  2. Bila file sudah ada di beberapa commit, bersihkan histori dengan `git filter-repo` atau BFG.
  3. Untuk hasil build (APK/ZIP) pakai GitHub Releases atau artifact Actions, bukan commit.
- Contoh baris yang dikenali: `remote: error: File dist/bootstrap-aarch64.zip is 123.45 MB; this exceeds GitHub's file size limit of 100.00 MB`

### GIT-012 — Push ditolak: terdeteksi rahasia (secret) atau aturan repository

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: GitHub push protection menemukan token/kunci di dalam commit, atau ada aturan repository yang dilanggar.
- Cara memperbaiki:
  1. Hapus rahasia dari file lalu buat ulang commit: `git reset --soft HEAD~1`, edit file, `git commit` lagi.
  2. CABUT (revoke) token/kunci yang terlanjur tertulis; anggap sudah bocor.
  3. Simpan rahasia di GitHub Secrets atau variabel lingkungan, bukan di kode.
- Contoh baris yang dikenali: `remote: error: GH013: Repository rule violations found for refs/heads/main.`

### GIT-013 — Branch/tag/ref tidak ada di repository sumber

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Ref `‹ref›` tidak ditemukan di remote: ejaan salah atau ref sudah dihapus/diganti nama.
- Cara memperbaiki:
  1. Lihat ref yang tersedia: `git ls-remote --heads URL_REPO` (dan `--tags`).
  2. Perbaiki `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml` dengan ref yang ada.
- Contoh baris yang dikenali: `fatal: Remote branch infra-improvs not found in upstream origin`

### GIT-014 — Workflow tidak bisa dijalankan lewat `gh workflow run`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Workflow tidak ditemukan atau belum bisa dipicu manual: file belum ada di branch default, tidak punya `workflow_dispatch`, atau nama yang diketik salah.
- Cara memperbaiki:
  1. Lihat daftar workflow yang dikenali GitHub: `gh workflow list`.
  2. Di kit ini hanya ada satu workflow: file `build-dtp-apk.yml`, nama di GitHub “Termux Destian DTP APK Sekali Jalan”.
  3. Pastikan file ada di branch default (sudah di-push) dan memuat `workflow_dispatch:` di bawah `on:`.
  4. Contoh: `gh workflow run build-dtp-apk.yml -f architectures=aarch64`.
- Contoh baris yang dikenali: `could not create workflow dispatch event: HTTP 422: Workflow does not have 'workflow_dispatch' trigger`

### GIT-015 — Push gagal (ringkasan)

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Pesan penutup dari git bahwa push gagal. Penyebabnya ada di baris `remote:`/`!` sebelumnya.
- Cara memperbaiki:
  1. Baca baris di atas pesan ini; lihat temuan lain di laporan.
- Contoh baris yang dikenali: `error: failed to push some refs to 'https://github.com/OWNER/REPO.git'`

### GIT-016 — Git gagal mengakses URL

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Git tidak bisa mengakses `‹url›`: ‹why›.
- Cara memperbaiki:
  1. Periksa URL dan koneksi internet; coba buka URL itu di browser.
  2. Bila pesannya soal sertifikat/SSL atau DNS, ikuti saran pada temuan jaringan terkait.
- Contoh baris yang dikenali: `fatal: unable to access 'https://github.com/OWNER/REPO.git/': Proxy CONNECT aborted`

## GitHub Actions (GHA)

### GHA-001 — File workflow tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: GitHub menolak file workflow `‹file›` pada baris ‹line›, kolom ‹col›: ‹msg›.
- Cara memperbaiki:
  1. Buka file di baris tersebut dan periksa indentasi (hanya spasi), tanda `:`, kutip, dan nama kunci.
  2. Jalankan `python3 scripts/destian-doctor.py scan` untuk menemukan kesalahan YAML sebelum push.
  3. Kunci `on:` yang tidak dikutip kadang dibaca sebagai boolean oleh pemeriksa lain; kit memakai `'on':`.
- Contoh baris yang dikenali: `The workflow is not valid. .github/workflows/termux-generator.yml (Line: 14, Col: 9): Unexpected value 'optionz'`

### GHA-002 — Action atau versi action tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: GitHub tidak menemukan action `‹action›` (versi `‹ver›`): nama atau tag versinya salah, atau repository action-nya tidak ada.
- Cara memperbaiki:
  1. Cek nama dan versi di halaman Releases/Tags action tersebut lalu perbaiki di file workflow.
  2. Kit memakai `actions/checkout@v7` dan `actions/upload-artifact@v7`; bila GitHub mengubah versi yang tersedia, ganti ke tag mayor yang ada.
- Contoh baris yang dikenali: `Unable to resolve action 'actions/checkout@v99', unable to find version 'v99'`

### GHA-003 — Token workflow tidak punya izin

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: `GITHUB_TOKEN` atau token yang dipakai tidak punya izin untuk operasi ini (Resource not accessible).
- Cara memperbaiki:
  1. Tambahkan izin yang dibutuhkan pada blok `permissions:` di workflow (prinsipnya: sekecil mungkin).
  2. Pada pull request dari fork, token bersifat read-only secara bawaan; operasi tulis tidak akan berhasil.
  3. Untuk personal access token: periksa scope/permission token itu.
- Contoh baris yang dikenali: `Error: Resource not accessible by integration`

### GHA-004 — Kuota penyimpanan artifact penuh

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Akun/organisasi mencapai kuota penyimpanan Actions, sehingga artifact baru tidak bisa diunggah.
- Cara memperbaiki:
  1. Hapus artifact lama: Actions → pilih run lama → hapus artifact, atau hapus run lama.
  2. Turunkan `retention-days` di workflow untuk file besar (bootstrap/APK).
  3. Penggunaan kuota dihitung ulang berkala (sekitar 6–12 jam), jadi hasilnya tidak langsung terlihat setelah menghapus.
- Contoh baris yang dikenali: `Error: Failed to CreateArtifact: Artifact storage quota has been hit. Unable to upload any new artifacts`

### GHA-005 — Tidak ada file untuk diunggah sebagai artifact

- Tingkat: **PERINGATAN** · peran: akibat dari masalah lain · keyakinan: sedang
- Penyebab: Langkah upload tidak menemukan file di path `‹path›`: build tidak menghasilkan keluaran itu.
- Cara memperbaiki:
  1. Cari penyebabnya di langkah build SEBELUM upload (error pertama di log build).
  2. Pada jalur B, ZIP bootstrap terpisah tidak dibuat bila `terminal` aktif (bootstrap masuk ke APK).
- Contoh baris yang dikenali: `Warning: No files were found with the provided path: dist/. No artifacts will be uploaded.`

### GHA-006 — Job/run dibatalkan

- Tingkat: **PERINGATAN** · peran: catatan · keyakinan: sedang
- Penyebab: Run dibatalkan oleh pengguna, oleh batas waktu, atau oleh aturan concurrency.
- Cara memperbaiki:
  1. Bila bukan kamu yang membatalkan, cek apakah ada run baru yang memakai `concurrency` yang sama.
  2. Workflow kit memakai `cancel-in-progress: false`, jadi run baru menunggu, bukan membatalkan run lama.
- Contoh baris yang dikenali: `##[error]The operation was canceled.`

### GHA-007 — Peringatan deprecation versi Node.js pada action

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: GitHub memberi tahu bahwa action yang dipakai berjalan di versi Node.js yang akan dihentikan.
- Cara memperbaiki:
  1. Perbarui versi action ke rilis mayor terbaru.
- Contoh baris yang dikenali: `##[warning]Node.js 20 actions are deprecated. Please update the following actions to use Node.js 24`

### GHA-008 — Proses git/shell di dalam action gagal

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: sedang
- Penyebab: Sebuah action menjalankan proses `‹cmd›` yang keluar dengan kode ‹code›. Penyebab sebenarnya ada di baris error sebelumnya.
- Cara memperbaiki:
  1. Lihat baris tepat di atas pesan ini; untuk `actions/checkout` biasanya masalah jaringan atau izin repository.
- Contoh baris yang dikenali: `The process '/usr/bin/git' failed with exit code 128`

## Docker (DKR)

### DKR-001 — Tidak bisa terhubung ke daemon Docker

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Docker tidak berjalan atau socket `‹sock›` tidak bisa dijangkau.
- Cara memperbaiki:
  1. Pastikan daemon berjalan: `docker info`; di Linux `sudo systemctl start docker`.
  2. Di GitHub Actions gunakan runner `ubuntu-24.04` (Docker tersedia).
  3. Termux tidak mendukung Docker: jalankan build lewat GitHub Actions.
- Contoh baris yang dikenali: `Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?`

### DKR-002 — Izin ke socket Docker ditolak

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Akun pengguna tidak boleh memakai Docker (bukan anggota grup `docker`).
- Cara memperbaiki:
  1. Tambahkan akun ke grup: `sudo usermod -aG docker $USER`, lalu logout/login atau `newgrp docker`.
  2. Atau jalankan dengan `sudo` (tidak disarankan untuk script build).
- Contoh baris yang dikenali: `permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock`

### DKR-003 — Batas unduh image Docker tercapai (rate limit)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Registry membatasi unduhan anonim dari IP ini (umum pada runner bersama).
- Cara memperbaiki:
  1. Jalankan ulang beberapa saat kemudian.
  2. Login ke registry: `docker login` (akun gratis menaikkan batas).
  3. Image builder kit ada di ghcr.io; bila yang terkena adalah base image Docker Hub, ulangi atau gunakan mirror.
- Contoh baris yang dikenali: `toomanyrequests: You have reached your pull rate limit. You may increase the limit by authenticating and upgrading`

### DKR-004 — Akses ke image ditolak atau image tidak ada

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Registry menolak akses ke image: nama salah, image privat, atau butuh login.
- Cara memperbaiki:
  1. Periksa nama image dan tag; untuk image privat jalankan `docker login ghcr.io`.
  2. Image builder bawaan kit publik (`ghcr.io/termux/package-builder`); bila diubah, kembalikan ke nilai asli.
- Contoh baris yang dikenali: `Error response from daemon: pull access denied for ghcr.io/x/package-builder, repository does not exist or may require 'docker login'`

### DKR-005 — Tag/manifest image tidak ada

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Tag image yang diminta tidak ada di registry.
- Cara memperbaiki:
  1. Periksa tag image (mis. `latest`) dan ejaan nama image; lihat daftar tag di halaman registry.
- Contoh baris yang dikenali: `Error response from daemon: manifest unknown: manifest unknown`

### DKR-006 — Perintah docker tidak ada

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Docker belum terpasang di mesin ini.
- Cara memperbaiki:
  1. Pasang Docker di Linux/Cloud Shell (`sudo apt-get install -y docker.io`).
  2. Termux tidak mendukung Docker: jalankan build lewat GitHub Actions.
- Contoh baris yang dikenali: `bash: docker: command not found`

### DKR-007 — Nama container sudah dipakai

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Container `‹name›` sudah ada (sisa build sebelumnya).
- Cara memperbaiki:
  1. Hapus container lama: `docker rm -f ‹name›`, lalu ulangi.
- Contoh baris yang dikenali: `docker: Error response from daemon: Conflict. The container name "/com.destian.termux-f-droid-package-builder" is already in use by container "abc".`

### DKR-008 — Langkah build image Docker gagal

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: sedang
- Penyebab: Sebuah langkah `RUN` di Dockerfile gagal (kode ‹code›)‹docker_step›. Penyebab sebenarnya ada pada baris error tepat di atasnya.
- Cara memperbaiki:
  1. Buka `image-build.log` dan baca error pertama sebelum baris ini (biasanya `apt-get`, unduhan, atau disk penuh).
  2. Coba mode **Builder image = pull** bila image upstream cocok dengan source, atau ulangi bila penyebabnya jaringan.
- Contoh baris yang dikenali: `ERROR: failed to solve: process "/bin/sh -c apt-get update" did not complete successfully: exit code: 100`

### DKR-009 — Arsitektur image tidak cocok dengan mesin (exec format error)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Image/binary dibuat untuk arsitektur CPU lain dari yang dipakai mesin ini.
- Cara memperbaiki:
  1. Gunakan mesin x86_64 (runner Actions/Cloud Shell) untuk build ini.
  2. Di mesin ARM, pilih image `--platform linux/amd64` dengan emulasi QEMU (lambat).
- Contoh baris yang dikenali: `standard_init_linux.go:228: exec user process caused: exec format error`

### DKR-010 — Container tidak berjalan / runtime gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Docker gagal menjalankan perintah di dalam container (container berhenti atau runtime error).
- Cara memperbaiki:
  1. Lihat `docker ps -a` untuk status container; hapus yang rusak dengan `docker rm -f NAMA`.
  2. Bila container dihentikan oleh kehabisan memori, kurangi cakupan build.
- Contoh baris yang dikenali: `OCI runtime exec failed: exec failed: unable to start container process: exec: "bash": executable file not found in $PATH: unknown`

### DKR-011 — Pesan error dari daemon Docker

- Tingkat: **PERINGATAN** · peran: catatan · keyakinan: rendah
- Penyebab: Daemon Docker mengembalikan pesan: ‹msg›.
- Cara memperbaiki:
  1. Baca pesan lengkapnya; bila hanya muncul saat membersihkan container/image lama, biasanya aman diabaikan.
- Contoh baris yang dikenali: `Error response from daemon: conflict: unable to remove repository reference "ghcr.io/termux/package-builder" (must force)`

## Gradle, Java, dan Android (GRD)

### GRD-001 — Java kehabisan memori (OutOfMemoryError)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: JVM kehabisan memori (‹kind›). Gradle/Kotlin daemon menumpuk memori, apalagi tiap aplikasi Termux memakai versi Gradle berbeda.
- Cara memperbaiki:
  1. Matikan addon yang tidak dibutuhkan (`gui`, `x11`, `float`, `boot`, `api`, `widget`, `styling`, `tasker`).
  2. Kit sudah menurunkan heap `termux-app` ke 4096M dan menjalankan Gradle tanpa daemon; jangan menaikkannya melebihi RAM runner.
  3. Bila terjadi di lokal: tambah RAM/swap atau atur `org.gradle.jvmargs=-Xmx3g` di `gradle.properties` project terkait.
- Contoh baris yang dikenali: `java.lang.OutOfMemoryError: Java heap space`

### GRD-002 — Daemon Gradle mati mendadak

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Daemon Gradle berhenti tiba-tiba, hampir selalu karena memori habis.
- Cara memperbaiki:
  1. Lihat baris `[*] Sumber daya (...)` terakhir di log (RAM/disk).
  2. Matikan addon yang tidak dibutuhkan lalu jalankan ulang.
- Contoh baris yang dikenali: `Gradle build daemon disappeared unexpectedly (it may have been killed or may have crashed)`

### GRD-003 — Android SDK / build-tools / platform tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Gradle tidak menemukan Android SDK atau komponen yang dibutuhkan (SDK location, build-tools, atau platform).
- Cara memperbaiki:
  1. Pastikan `ANDROID_HOME` / `ANDROID_SDK_ROOT` menunjuk ke SDK yang berisi `platforms` dan `build-tools` yang diminta.
  2. Pasang komponen yang diminta: `sdkmanager "platforms;android-NN" "build-tools;X.Y.Z"`.
  3. Di build kit ini, SDK bawaan runner (`/usr/local/lib/android`) ikut dihapus oleh `free_runner_space` di `scripts/build-bootstrap.sh` saat disk sempit; sejak 1.3.9 `scripts/prepare-android-sdk.sh` memasangnya ulang. Bila error ini tetap muncul, buka `sdk.log` di artifact diagnosis (folder `logs/`): lihat apakah langkah "Prepare Android SDK and NDK" benar-benar jalan dan apa nilai `ANDROID_HOME` sesudahnya (lihat DTP-029).
- Contoh baris yang dikenali: `Failed to find Build Tools revision 35.0.0`

### GRD-004 — Lisensi Android SDK belum diterima

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Komponen SDK yang akan dipasang otomatis memerlukan persetujuan lisensi.
- Cara memperbaiki:
  1. Terima lisensi: `yes | "$ANDROID_HOME"/cmdline-tools/latest/bin/sdkmanager --licenses`.
  2. Pada CI, jalankan perintah itu sebelum build, atau gunakan image yang sudah menerima lisensi.
- Contoh baris yang dikenali: `Failed to install the following Android SDK packages as some licences have not been accepted.`

### GRD-005 — Versi class Java terlalu baru untuk Gradle/Kotlin ini

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Ada class yang dikompilasi dengan Java ‹java› (major ‹major›), tetapi alat yang membacanya (Gradle, Kotlin, ASM) belum mendukung versi itu.
- Cara memperbaiki:
  1. Pakai JDK yang didukung Gradle versi project (lihat tabel kompatibilitas di dokumentasi Gradle), atau naikkan versi Gradle/plugin.
  2. Set `JAVA_HOME` ke JDK yang sesuai sebelum build.
  3. Kit memakai JDK bawaan image Docker/runner; jangan mengganti JDK tanpa memeriksa versi Gradle tiap aplikasi.
- Contoh baris yang dikenali: `Unsupported class file major version 69`

### GRD-006 — Versi Java tidak cocok dengan yang dibutuhkan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Versi JDK yang dipakai tidak sesuai kebutuhan Gradle/Android Gradle Plugin{need| (butuh Java ‹need›)}‹have›.
- Cara memperbaiki:
  1. Pasang/pilih JDK yang diminta lalu set `JAVA_HOME` ke sana (di CI: langkah `actions/setup-java`).
  2. Kode kit sudah memilih JDK 21 Temurin untuk tipe `play-store` di CI; untuk `f-droid`, JDK mengikuti image/runner.
  3. Alternatif: gunakan versi Gradle/AGP yang mendukung JDK yang terpasang.
- Contoh baris yang dikenali: `Android Gradle plugin requires Java 17 to run. You are currently using Java 11.`

### GRD-007 — Dependensi tidak ditemukan di repository mana pun

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Gradle tidak menemukan `‹dep›` di repository yang dikonfigurasi (termasuk Maven lokal).
- Cara memperbaiki:
  1. Periksa ejaan grup:nama:versi dan apakah repository yang menyimpannya ada di `repositories {}` project.
  2. Bila dependensi seharusnya dipublikasikan oleh langkah build sebelumnya (Maven lokal), pastikan langkah itu berjalan dan berhasil.
  3. Bila baru berganti Application ID, periksa apakah penggantian nama dilakukan konsisten pada penerbit dan pemakai dependensi.
- Contoh baris yang dikenali: `> Could not find com.destian.termux:termux-shared:0.118.0.`

### GRD-008 — Error kompilasi Java

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: javac menolak kode di `‹file›` baris ‹line›: ‹msg›.
- Cara memperbaiki:
  1. Buka berkas pada baris tersebut dan perbaiki kodenya.
  2. Bila berkas berasal dari upstream (bukan kode kamu), kemungkinan patch/penggantian nama merusaknya: periksa patch yang dipakai dan hasil `replace_termux_name`.
- Contoh baris yang dikenali: `app/src/main/java/com/destian/termux/app/TermuxActivity.java:123: error: cannot find symbol`

### GRD-009 — Error kompilasi Kotlin

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Kompiler Kotlin menolak kode di `‹file›` baris ‹line›: ‹msg›.
- Cara memperbaiki:
  1. Buka berkas pada baris tersebut dan perbaiki kodenya.
  2. Bila berkas berasal dari upstream, periksa patch dan penggantian nama yang dipakai.
- Contoh baris yang dikenali: `e: file:///home/runner/work/x/app/src/main/kotlin/Foo.kt:12:5 Unresolved reference 'bar'.`

### GRD-010 — Gagal menautkan resource Android (AAPT)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: AAPT2 gagal memproses resource: ‹msg›.
- Cara memperbaiki:
  1. Lihat baris `error:` AAPT yang menyebut berkas XML dan nama resource-nya, lalu perbaiki.
  2. Setelah mengganti Application ID, periksa nama resource/string yang ikut tergantikan oleh penggantian nama massal.
- Contoh baris yang dikenali: `AAPT: error: resource android:attr/foo not found.`

### GRD-011 — Kelas ganda di beberapa modul

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Kelas `‹cls›` ada di lebih dari satu dependensi sehingga bentrok.
- Cara memperbaiki:
  1. Gunakan `./gradlew :app:dependencies` untuk menemukan dua dependensi yang membawanya, lalu `exclude` salah satunya.
- Contoh baris yang dikenali: `Duplicate class org.jetbrains.annotations.NotNull found in modules annotations-13.0 and annotations-23.0`

### GRD-012 — Manifest merger gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: AndroidManifest dari modul/library bentrok atau salah.
- Cara memperbaiki:
  1. Baca baris di bawah pesan ini: ia menyebut atribut/elemen yang bentrok dan berkas asalnya.
  2. Setelah mengganti Application ID, pastikan `sharedUserId`/nama komponen di tiap addon ikut tergantikan secara konsisten.
- Contoh baris yang dikenali: `Manifest merger failed : Attribute application@label value=(Termux) from AndroidManifest.xml:12:9-31`

### GRD-013 — Task Gradle tidak ada

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Task `‹task›` tidak dikenal di project ini (nama task berubah di upstream).
- Cara memperbaiki:
  1. Periksa nama task dengan `./gradlew tasks --all` di project tersebut dan sesuaikan pemanggilan di `app-generator/scripts/termux_generator_steps.sh`.
- Contoh baris yang dikenali: `Task 'publishReleasePublicationToMavenLocal' not found in root project 'termux-app'.`

### GRD-014 — Plugin Gradle tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Plugin `‹plugin›` tidak ditemukan di sumber mana pun (nama/versi salah, atau repository plugin tidak terjangkau).
- Cara memperbaiki:
  1. Periksa ejaan dan versi plugin di `build.gradle`.
  2. Bila plugin berasal dari Maven lokal, pastikan langkah publikasi berjalan lebih dulu; bila dari Plugin Portal, cek `plugins.gradle.org`.
- Contoh baris yang dikenali: `Plugin [id: 'com.android.application', version: '9.4.0'] was not found in any of the following sources:`

### GRD-015 — Gagal mengunduh distribusi Gradle

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Wrapper tidak bisa mengunduh distribusi Gradle dari `‹url›`.
- Cara memperbaiki:
  1. Biasanya masalah jaringan ke `services.gradle.org`; jalankan ulang beberapa saat kemudian.
  2. Pastikan versi di `gradle/wrapper/gradle-wrapper.properties` ada.
- Contoh baris yang dikenali: `Could not install Gradle distribution from 'https://services.gradle.org/distributions/gradle-9.2.1-bin.zip'.`

### GRD-016 — Error di file build Gradle (lokasi pasti)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Gradle menunjuk kesalahan di `‹file›` baris ‹line›.
- Cara memperbaiki:
  1. Buka berkas build tersebut di baris itu; baca baris `* What went wrong:` sesudahnya untuk pesannya.
  2. Bila berkas berasal dari upstream, periksa patch yang mengubahnya (`app-generator/*-patches`).
- Contoh baris yang dikenali: `Build file '/home/runner/work/x/termux-apps-main/termux-app/app/build.gradle' line: 42`

### GRD-017 — Program eksternal tidak bisa dijalankan oleh Gradle

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Java tidak dapat menjalankan program `‹prog›`: tidak ada, tidak bisa dieksekusi, atau arsitekturnya tidak cocok.
- Cara memperbaiki:
  1. Pasang program itu atau betulkan PATH; pada image builder biasanya berarti image tidak cocok dengan source.
  2. Pada mesin ARM dengan image x86 (atau sebaliknya), binary alat build (aapt2, cmake) tidak bisa jalan.
- Contoh baris yang dikenali: `java.io.IOException: Cannot run program "/opt/android-sdk/build-tools/35.0.0/aapt2": error=2, No such file or directory`

### GRD-018 — Android NDK tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Gradle butuh NDK‹ver› tetapi tidak menemukannya.
- Cara memperbaiki:
  1. Pasang NDK yang diminta (`sdkmanager "ndk;VERSI"`) atau set `ANDROID_NDK_HOME`.
  2. Pada build kit, NDK dari image builder harus cocok dengan source (lihat DTP-002).
- Contoh baris yang dikenali: `No version of NDK matched the requested version 28.2.13676358`

### GRD-019 — Task Gradle gagal: ‹task›

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Gradle melaporkan task `‹task›` gagal. Itu lokasi kegagalannya; penyebabnya ada pada error di atas baris ini.
- Cara memperbaiki:
  1. Baca error tepat di atas (kompilasi, dependensi, atau memori).
  2. Jalankan ulang hanya task itu di lokal untuk melihat error penuh: `./gradlew ‹task› --stacktrace`.
- Contoh baris yang dikenali: `Execution failed for task ':app:compileDebugJavaWithJavac'.`

### GRD-020 — Penjelasan kegagalan dari Gradle (What went wrong)

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: sedang
- Penyebab: Gradle merangkum penyebab kegagalan: ‹next›.
- Cara memperbaiki:
  1. Baca beberapa baris sesudah penanda ini; Gradle menuliskan task dan alasannya di sana.
  2. Tambahkan `--stacktrace` (dan `--info`) pada pemanggilan Gradle untuk detail bila ringkasan tidak cukup.
- Contoh baris yang dikenali: `* What went wrong:`

### GRD-021 — Build Gradle gagal (ringkasan)

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Pesan penutup Gradle bahwa build gagal. Penyebabnya ada pada error yang lebih awal.
- Cara memperbaiki:
  1. Cari error pertama di log aplikasi yang sedang dibangun (lihat temuan lain).
- Contoh baris yang dikenali: `BUILD FAILED in 2m 14s`

### GRD-022 — Fitur Gradle usang dipakai (peringatan Gradle)

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Build memakai fitur yang akan dihapus di Gradle ‹ver›. Tidak menggagalkan build sekarang.
- Cara memperbaiki:
  1. Abaikan untuk saat ini; ini sumber upstream (bukan kode kit).
- Contoh baris yang dikenali: `Deprecated Gradle features were used in this build, making it incompatible with Gradle 10.0.`

### GRD-023 — Gagal me-resolve dependensi

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Gradle gagal me-resolve dependensi `‹dep›`. Penyebab sebenarnya ada pada baris di bawahnya (`Could not find`, `Could not GET`, ...).
- Cara memperbaiki:
  1. Baca beberapa baris di bawah pesan ini untuk alasan akhirnya; lihat juga temuan GRD-007 dan NET-011.
- Contoh baris yang dikenali: `> Could not resolve all files for configuration ':app:debugCompileClasspath'.`

### GRD-024 — Skrip build mengubah nilai kosong (null) menjadi angka

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Skrip build Groovy memanggil `.toInteger()` pada teks `"null"` (NumberFormatException). Pola yang paling sering menyebabkannya: `targetSdkVersion (A ?: B).toString().toInteger()`. Groovy membaca spasi + kurung sebagai pemanggilan metode `targetSdkVersion(...)`, lalu `.toString().toInteger()` dijalankan pada HASIL pemanggilan itu (kosong, jadi `"null"`), bukan pada nilai di dalam kurung. Penyebab lain: properti di `gradle.properties` tidak ada, sehingga `project.properties.<nama>` bernilai null.
- Cara memperbaiki:
  1. Hitung nilainya dulu ke variabel, lalu pakai tanpa rantai metode: `def targetSdkDipakai = (System.getenv("X") ?: project.properties.targetSdkVersion).toString().toInteger()` lalu `targetSdkVersion targetSdkDipakai`. Lokasi barisnya ada di temuan GRD-016 (file dan nomor baris).
  2. Pastikan properti yang dibaca (`minSdkVersion`, `targetSdkVersion`, `compileSdkVersion`) ada di `gradle.properties` modul terkait.
  3. Jangan menaruh `.metode()` setelah `)` pada pemanggilan DSL Android yang memakai spasi sebelum kurung; pakai variabel perantara atau kurung pemanggilan tanpa spasi.
- Contoh baris yang dikenali: `Caused by: java.lang.NumberFormatException: For input string: "null"`

## apt/dpkg (APT)

### APT-001 — Paket apt tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: apt tidak menemukan paket `‹pkg›`: nama salah, indeks paket belum diperbarui, atau paket tidak ada di rilis Ubuntu ini.
- Cara memperbaiki:
  1. Perbarui indeks: `sudo apt-get update`, lalu ulangi.
  2. Periksa ejaan nama paket dan ketersediaannya: `apt-cache policy NAMA`.
- Contoh baris yang dikenali: `E: Unable to locate package libfoo-dev`

### APT-002 — apt/dpkg terkunci oleh proses lain

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Ada proses apt/dpkg lain yang sedang berjalan (kunci `‹lock›`).
- Cara memperbaiki:
  1. Tunggu sampai proses lain selesai (`ps aux | grep -E 'apt|dpkg'`), lalu ulangi.
  2. Hindari menghapus berkas lock secara manual kecuali yakin tidak ada proses apt yang berjalan.
- Contoh baris yang dikenali: `E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process 1234 (apt-get)`

### APT-003 — apt gagal mengambil indeks/paket dari mirror

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: apt tidak bisa mengambil data dari mirror (‹url›): mirror sedang sinkron ulang, indeks usang, atau tanda tangan paket bermasalah.
- Cara memperbaiki:
  1. Jalankan `sudo apt-get update` lalu ulangi; bila mirror sedang tidak sinkron, tunggu atau ganti mirror.
  2. Di Termux: `termux-change-repo` untuk memilih mirror yang sehat, lalu `pkg update`.
  3. Untuk `NO_PUBKEY`/GPG error, perbarui kunci repository terkait.
- Contoh baris yang dikenali: `E: Failed to fetch http://archive.ubuntu.com/ubuntu/pool/main/g/gcc/libgcc.deb  404  Not Found [IP: 91.189.91.82 80]`

### APT-004 — Dependensi paket rusak / dpkg gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: apt/dpkg tidak bisa menyelesaikan dependensi atau pemasangan paket (`‹pkg›`).
- Cara memperbaiki:
  1. Perbaiki: `sudo apt-get -f install` lalu `sudo dpkg --configure -a`.
  2. Bila berulang pada paket tertentu, hapus lalu pasang ulang paket itu.
- Contoh baris yang dikenali: `E: Unable to correct problems, you have held broken packages.`

## Python (PY)

### PY-001 — Exception Python (traceback)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: Skrip Python berhenti dengan ‹exc›: ‹msg›.
- Cara memperbaiki:
  1. Buka berkas dan baris terakhir pada traceback (lokasi pasti ada di bagian “Lokasi”).
  2. Baca baris exception paling bawah: itu pesan intinya; baris traceback di atasnya adalah jejak pemanggilan.

### PY-002 — Modul Python tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Python tidak menemukan modul `‹mod›`.
- Cara memperbaiki:
  1. Pasang modulnya di lingkungan virtual: `python3 -m venv .venv && . .venv/bin/activate && pip install NAMA_MODUL`.
  2. Di Termux: `pkg install python-NAMA` bila tersedia, atau `pip install NAMA_MODUL`.
  3. Pastikan menjalankan dengan Python yang sama dengan tempat modul dipasang (`python3 -m pip ...`).
- Contoh baris yang dikenali: `ModuleNotFoundError: No module named 'yaml'`

### PY-003 — pip menolak karena lingkungan dikelola sistem

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Python sistem ditandai `externally-managed-environment` (PEP 668): pip tidak boleh memasang langsung ke lingkungan sistem.
- Cara memperbaiki:
  1. Pakai lingkungan virtual: `python3 -m venv .venv && . .venv/bin/activate`, lalu `pip install ...`.
  2. Atau pakai `pipx` untuk aplikasi; hindari `--break-system-packages` kecuali paham risikonya.
- Contoh baris yang dikenali: `error: externally-managed-environment`

### PY-004 — Kesalahan sintaks Python

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Berkas Python punya kesalahan sintaks/indentasi: ‹msg›.
- Cara memperbaiki:
  1. Buka berkas pada baris yang ditunjuk traceback dan periksa tanda kurung/kutip/indentasi (jangan campur tab dan spasi).
- Contoh baris yang dikenali: `SyntaxError: invalid syntax`

### PY-005 — Berkas atau folder tidak ditemukan (Python)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Python tidak menemukan `‹path›`.
- Cara memperbaiki:
  1. Periksa path dan direktori kerja saat menjalankan skrip (jalankan dari root project).
  2. Pastikan berkas dibuat oleh langkah sebelumnya.
- Contoh baris yang dikenali: `FileNotFoundError: [Errno 2] No such file or directory: 'config/package-profiles/standard.txt'`

### PY-006 — Berkas bukan teks UTF-8 yang valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Python gagal membaca berkas sebagai teks (`‹codec›`): berkas biner atau berenkode lain.
- Cara memperbaiki:
  1. Pastikan berkas disimpan sebagai UTF-8 (tanpa BOM bila skrip/YAML).
  2. Jangan membuka berkas biner (APK/ZIP) sebagai teks.
- Contoh baris yang dikenali: `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte`

### PY-007 — Izin akses ditolak (Python)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Python tidak diizinkan mengakses `‹path›`.
- Cara memperbaiki:
  1. Periksa izin berkas/folder (`ls -l`) dan pemilik; jalankan sebagai pengguna yang tepat.
  2. Di Termux, folder `/sdcard` butuh `termux-setup-storage`.
- Contoh baris yang dikenali: `PermissionError: [Errno 13] Permission denied: '/sdcard/Download/x.html'`

## Termux (TMX)

### TMX-001 — Pustaka/binary Termux tidak cocok (CANNOT LINK EXECUTABLE)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Program `‹bin›` membutuhkan pustaka yang hilang atau versinya tidak cocok: ‹why›. Ini terjadi bila paket Termux hanya sebagian diperbarui.
- Cara memperbaiki:
  1. Perbarui semua paket: `pkg update && pkg upgrade -y`.
  2. Bila masih gagal, pasang ulang paketnya: `pkg reinstall NAMA_PAKET`.
  3. Bila memakai mirror, jalankan `termux-change-repo` dan pilih mirror yang sinkron.
- Contoh baris yang dikenali: `CANNOT LINK EXECUTABLE "git": library "libpcre2-8.so" not found: needed by /data/data/com.termux/files/usr/bin/git`

### TMX-002 — Akses penyimpanan Android ditolak

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Termux belum diberi izin penyimpanan sehingga `/sdcard` atau `~/storage` tidak bisa dibaca/ditulis.
- Cara memperbaiki:
  1. Jalankan `termux-setup-storage` lalu izinkan akses pada dialog Android.
  2. Bila sudah pernah, cabut lalu beri izin lagi lewat Pengaturan Android → Aplikasi → Termux → Izin.
- Contoh baris yang dikenali: `cp: cannot create regular file '/sdcard/Download/laporan.html': Permission denied`

## Shell/Bash (SHL)

### SHL-001 — Akhir baris Windows (CRLF) pada skrip

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Skrip memakai akhir baris Windows (`\r\n`) sehingga Bash membaca `\r` sebagai bagian perintah{file| pada `‹file›`}{line| (baris ‹line›)}.
- Cara memperbaiki:
  1. Konversi ke LF: `sed -i 's/\r$//' NAMA_BERKAS` atau `dos2unix NAMA_BERKAS`.
  2. Pindai seluruh project: `python3 scripts/destian-doctor.py scan` menyebut semua berkas CRLF.
  3. Cegah ulang: `git config core.autocrlf input` (kit menyertakan `.gitattributes` untuk memaksa LF); di editor Android set akhir baris ke LF/Unix.
- Contoh baris yang dikenali: `scripts/build-bootstrap.sh: line 2: $'\r': command not found`

### SHL-002 — Kesalahan sintaks Bash

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Bash menolak sintaks di `‹file›` baris ‹line›: ‹token›.
- Cara memperbaiki:
  1. Buka berkas pada baris itu (dan beberapa baris di atasnya): cari `if`/`for`/`case` tanpa `fi`/`done`/`esac`, kurung/kutip tidak berpasangan.
  2. Periksa sintaks tanpa menjalankan: `bash -n NAMA_BERKAS`.
  3. Bila memakai fitur Bash 4+ (`mapfile`, `${var,,}`), pastikan dijalankan dengan `bash`, bukan `sh`.
- Contoh baris yang dikenali: `scripts/build-bootstrap.sh: line 120: syntax error near unexpected token 'fi'`

### SHL-003 — Variabel belum didefinisikan (unbound variable)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Skrip memakai variabel `‹var›` yang belum diisi (`set -u` aktif) di `‹file›` baris ‹line›.
- Cara memperbaiki:
  1. Definisikan variabel itu sebelum dipakai, atau beri nilai bawaan: `"${NAMA:-nilai}"`.
  2. Bila variabel berasal dari input workflow, pastikan inputnya diteruskan lewat `env:`.
- Contoh baris yang dikenali: `scripts/build-bootstrap.sh: line 88: IN_NAME: unbound variable`

### SHL-004 — Perintah tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Perintah `‹cmd›` tidak ada di PATH{file| (di `‹file›`}{line| baris ‹line›)}. ‹install›
- Cara memperbaiki:
  1. Pasang perintah tersebut (lihat saran pada penyebab) atau perbaiki ejaan perintah/PATH.
  2. Bila namanya terlihat aneh (mengandung `\r` atau karakter tak terlihat), berkasnya CRLF: lihat SHL-001.
- Contoh baris yang dikenali: `bash: line 7: unzip: command not found`

### SHL-005 — Skrip Bash dijalankan dengan `sh` (bukan bash)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Skrip memakai fitur khusus Bash tetapi dijalankan dengan `sh`/`dash`, yang tidak mendukungnya.
- Cara memperbaiki:
  1. Jalankan dengan `bash NAMA_SKRIP` (bukan `sh NAMA_SKRIP`).
  2. Pastikan baris pertama skrip `#!/usr/bin/env bash`.
- Contoh baris yang dikenali: `scripts/build-bootstrap.sh: 138: Bad substitution`

### SHL-013 — Pesan D-Bus saat membangun image Docker (tidak berbahaya)

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Skrip instalasi paket di dalam image Docker mencoba menghubungi D-Bus sistem (`‹path›`), yang memang tidak berjalan di container. Pesan ini muncul pada build image Ubuntu biasa dan tidak menggagalkan build.
- Cara memperbaiki:
  1. Abaikan. Cari penyebab di temuan lain; bila build image benar-benar gagal, lihat 60 baris terakhir `image-build.log`.
- Contoh baris yang dikenali: `Failed to connect to socket /run/dbus/system_bus_socket: No such file or directory`

### SHL-014 — Pesan pembersihan pustaka lama saat build paket (tidak berbahaya)

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Resep atau Makefile paket mencoba memindahkan/menghapus pustaka lama (`‹path›`) sebelum menulis yang baru. Pada build bersih berkas itu memang belum ada, dan langkahnya mengabaikan kegagalan itu, jadi build berlanjut. Contoh nyata: `readline`/`history` (`libreadline.a`, `libhistory.a`) dan `libtalloc`.
- Cara memperbaiki:
  1. Abaikan. Pesan ini bukan penyebab kegagalan; cari error sebenarnya di temuan lain, biasanya yang muncul paling dekat sebelum `Failed to build package`.
- Contoh baris yang dikenali: `mv: cannot stat '/data/data/com.termux/files/usr/lib/libreadline.a': No such file or directory`

### SHL-015 — Pesan start-stop-daemon saat membangun image Docker (tidak berbahaya)

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi
- Penyebab: Skrip instalasi paket (postinst) di dalam image Docker mencoba menjalankan layanan `‹path›` lewat `start-stop-daemon`, tetapi binary layanan itu tidak ada di container. Pesan ini muncul pada `apt-get install` di image Ubuntu (contoh nyata: `polkitd` pada langkah `apt-get install sudo lsb-release ...` image builder Termux) dan tidak menggagalkan build image. Pada run 6 (6 Des 2026) image tetap selesai dibangun.
- Cara memperbaiki:
  1. Abaikan. Cari penyebab di temuan lain; bila build image benar-benar gagal, lihat 60 baris terakhir `image-build.log`.
- Contoh baris yang dikenali: `start-stop-daemon: unable to stat /usr/libexec/polkitd (No such file or directory)`

### SHL-010 — Berkas tidak bisa dieksekusi (Permission denied)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Berkas `‹cmd›` tidak punya izin eksekusi atau bukan program yang valid.
- Cara memperbaiki:
  1. Beri izin: `chmod +x ‹cmd›`, atau jalankan lewat interpreter: `bash ‹cmd›`.
  2. Workflow kit memanggil skrip dengan `bash ...` sehingga bit eksekusi tidak wajib.
- Contoh baris yang dikenali: `bash: ./scripts/wait-for-sources.sh: Permission denied`

### SHL-011 — Akses ditolak (Permission denied)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: rendah
- Penyebab: Sebuah operasi ditolak karena izin: ‹msg›.
- Cara memperbaiki:
  1. Periksa pemilik dan izin berkas/folder (`ls -l`); jangan menjalankan build sebagai pengguna yang tidak berhak.
  2. Di Termux, akses `/sdcard` butuh `termux-setup-storage`; di Docker, periksa pemilik volume yang di-mount.
- Contoh baris yang dikenali: `mkdir: cannot create directory '/opt/x': Permission denied`

### SHL-012 — Berkas atau folder tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: rendah
- Penyebab: Sebuah perintah tidak menemukan `‹path›`.
- Cara memperbaiki:
  1. Periksa ejaan path dan direktori kerja saat perintah dijalankan.
  2. Bila berkas seharusnya dihasilkan langkah sebelumnya, cari error di langkah itu: biasanya penyebab sebenarnya ada di sana.
- Contoh baris yang dikenali: `cd: termux-apps-main/termux-app: No such file or directory`

## Jaringan dan unduhan (NET)

### NET-001 — DNS tidak dapat me-resolve host sumber

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: DNS tidak mengenali `‹host›`. Ini gangguan di server/domain sumber atau jaringan runner, bukan kesalahan konfigurasi project (contoh terdokumentasi: `codeberg.org` pada 18 November 2026, lihat docs/TROUBLESHOOTING.md).
- Cara memperbaiki:
  1. Cek apakah `‹host›` sedang bermasalah: buka di browser atau lihat halaman status penyedianya.
  2. Jalankan ulang workflow setelah host pulih (Actions → run → **Re-run all jobs**).
  3. Jangan menaikkan **Build attempts** untuk kasus ini; percobaan ulang tidak membantu selama host mati.
  4. Bila terjadi di Termux/Cloud Shell: coba `ping -c1 github.com`, ganti jaringan, atau ganti DNS (mis. 1.1.1.1 atau 8.8.8.8).
- Contoh baris yang dikenali: `curl: (6) Could not resolve host: codeberg.org`

### NET-002 — Koneksi timeout atau ditolak

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Server‹host› tidak merespons tepat waktu atau menolak koneksi. Penyebab umum: server sedang padat/mati, atau jaringan memblokir.
- Cara memperbaiki:
  1. Jalankan ulang beberapa menit atau jam kemudian.
  2. Bila terjadi berulang pada host yang sama, cek apakah host itu sedang gangguan; kit akan menunggu host pulih sebelum mengulang (lihat `TERMUX_PREFLIGHT_WAIT_SECONDS`).
  3. Di jaringan lokal: matikan VPN/proxy yang memblokir, atau pindah jaringan.
  4. Bila host itu server source paket (ada baris `Failed to download <url>`) dan arsip yang sama ada di mirror resmi, daftarkan di `config/source-mirrors.txt`; jalur A lalu memakai mirror otomatis (sha256 arsip mirror wajib sama dengan resep).
- Contoh baris yang dikenali: `curl: (28) Connection timed out after 300001 milliseconds`

### NET-003 — Koneksi terputus di tengah transfer

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Koneksi diputus atau direset saat mengunduh. Hampir selalu sementara (jaringan atau server sumber).
- Cara memperbaiki:
  1. Jalankan ulang workflow; pada jalur A atur **Build attempts** menjadi 2 atau 3 agar kegagalan sementara diulang otomatis.
  2. Bila terjadi saat `git clone/fetch`: ulangi, atau di lokal gunakan `git config --global http.version HTTP/1.1`.
  3. Bila selalu gagal pada URL yang sama, cek URL itu di browser.
- Contoh baris yang dikenali: `error: RPC failed; curl 92 HTTP/2 stream 5 was not closed cleanly: CANCEL (err 8)`

### NET-004 — Sertifikat SSL/TLS tidak dipercaya

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Verifikasi sertifikat server gagal. Penyebab umum: daftar CA di sistem kosong/usang, jam sistem salah, atau ada proxy yang mencegat koneksi.
- Cara memperbaiki:
  1. Perbarui CA: Ubuntu `sudo apt-get install --reinstall ca-certificates && sudo update-ca-certificates`; Termux `pkg install ca-certificates`.
  2. Periksa tanggal/jam sistem (`date`); jam yang jauh meleset membuat sertifikat dianggap belum/sudah tidak berlaku.
  3. Jangan mematikan verifikasi (`-k`, `GIT_SSL_NO_VERIFY`) kecuali sementara untuk diagnosis.
- Contoh baris yang dikenali: `curl: (60) SSL certificate problem: unable to get local issuer certificate`

### NET-011 — Gradle gagal mengunduh dependensi

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Gradle tidak bisa mengambil `‹url›`‹status›. Penyebab umum: repository (Maven Central, Google, Gradle Plugin Portal) sedang gangguan atau tidak terjangkau.
- Cara memperbaiki:
  1. Lihat baris `Received status code ...` di sekitarnya untuk alasan pastinya.
  2. Jalankan ulang setelah beberapa menit; repository besar jarang mati lama.
  3. Pastikan host berikut terjangkau dari runner: `repo.maven.apache.org`, `dl.google.com`, `plugins.gradle.org`, `services.gradle.org`.
- Contoh baris yang dikenali: `> Could not GET 'https://dl.google.com/dl/android/maven2/com/android/tools/build/gradle/9.4.0/gradle-9.4.0.pom'. Received status code 503 from server: Service U`

### NET-005 — URL tidak ditemukan di server (HTTP 404)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: File yang diminta sudah tidak ada di server, dan itu permanen (bukan gangguan sementara). Pada build Termux biasanya versi source di resep paket upstream sudah dihapus atau dipindah.
- Cara memperbaiki:
  1. Jangan menjalankan ulang: berkas yang sudah dihapus tidak akan muncul lagi. Kit berhenti mengulang otomatis untuk HTTP 404/410.
  2. Buka URL yang gagal (lihat baris `Failed to download` di sekitar) di browser untuk memastikan.
  3. Tambahkan satu baris `<paket> <versi> <sha256> <url-baru>` ke `config/source-url-overrides.txt` (nilai dari resep upstream terbaru atau halaman rilis resmi). Override hanya dipasang bila sumber lama terbukti 404/410 dan arsip pengganti cocok persis dengan sha256 itu.
  4. Atau gunakan ref upstream yang lebih baru (`TERMUX_PACKAGES_REF`) yang resepnya sudah diperbarui.
- Contoh baris yang dikenali: `curl: (22) The requested URL returned error: 404`

### NET-006 — Server menolak atau membatasi permintaan (HTTP ‹code›)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Server membalas HTTP ‹code›: akses ditolak (401/403) atau permintaan dibatasi (429, rate limit). Runner bersama sering berbagi IP sehingga kena batas.
- Cara memperbaiki:
  1. Tunggu beberapa menit lalu jalankan ulang; untuk 429 jeda lebih lama membantu.
  2. Untuk GitHub/registry yang butuh login, gunakan token yang valid.
  3. Untuk 403 pada URL tertentu, cek URL itu di browser; mungkin memang tidak boleh diakses dari IP runner.
  4. Bila itu server source paket (ada baris `Failed to download <url>`), daftarkan mirror resmi di `config/source-mirrors.txt` (arsip mirror harus ber-sha256 sama dengan resep).
  5. Bila bootstrap dari run sebelumnya sudah jadi, isi `reuse_bootstrap_run_id` (ID run, angka di URL run) supaya unduhan source dan build bootstrap dilewati.
- Contoh baris yang dikenali: `curl: (22) The requested URL returned error: 429`

### NET-007 — Server sumber error (HTTP ‹code›)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Server sumber membalas HTTP ‹code› (gangguan di sisi server). Bukan kesalahan konfigurasi project.
- Cara memperbaiki:
  1. Jalankan ulang setelah beberapa menit atau jam.
  2. Bila terus gagal, cek halaman status penyedia sumbernya.
- Contoh baris yang dikenali: `curl: (22) The requested URL returned error: 503`

### NET-008 — Download source gagal

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Termux gagal mengunduh `‹url›` (host `‹host›`). Lihat pesan curl tepat di atasnya untuk alasan sebenarnya (DNS, timeout, 404, dst).
- Cara memperbaiki:
  1. Cek temuan jaringan lain di laporan ini; biasanya penyebabnya DNS/timeout/404 pada host yang sama.
  2. Buka URL tersebut di browser untuk memastikan masih ada.
  3. Bila host sedang gangguan, tunggu lalu jalankan ulang; jalur A menunggu host pulih sebelum mengulang.
  4. Bila host itu sering gangguan dan arsip yang sama ada di mirror resmi, daftarkan di `config/source-mirrors.txt`; jalur A lalu memakai mirror otomatis (sha256 arsip mirror wajib sama dengan resep).
- Contoh baris yang dikenali: `Failed to download https://git.kernel.org/pub/scm/utils/dash/dash.git/snapshot/dash-0.5.13.5.tar.gz`

### NET-009 — curl gagal (kode ‹code›): ‹meaning›

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: curl keluar dengan kode ‹code› (‹meaning›): ‹msg›.
- Cara memperbaiki:
  1. Cari arti kode di `man curl` (bagian EXIT CODES) bila belum jelas.
  2. Ulangi; bila konsisten gagal, cek URL dan koneksi.
- Contoh baris yang dikenali: `curl: (23) Failure writing output to destination`

### NET-010 — Batas laju API tercapai (rate limit)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Server membatasi jumlah permintaan dari IP/akun ini.
- Cara memperbaiki:
  1. Tunggu (biasanya hingga satu jam) lalu ulangi.
  2. Gunakan token terautentikasi (batas jauh lebih besar), mis. `GITHUB_TOKEN` pada Actions.
  3. Kurangi jumlah permintaan berulang.
- Contoh baris yang dikenali: `HTTP 403: API rate limit exceeded for 1.2.3.4.`

## Sumber daya sistem (SYS)

### SYS-001 — Disk penuh (No space left on device)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Penyimpanan habis di tengah proses. Build dari source butuh puluhan GB; runner GitHub dan Cloud Shell (5 GB home) terbatas.
- Cara memperbaiki:
  1. Kurangi cakupan: satu arsitektur (`aarch64`), profile `minimal`/`standard`, matikan addon yang tidak perlu.
  2. Cek sisa ruang di log (`df -h`, baris `[*] Sumber daya`) atau jalankan `df -h` di mesin lokal.
  3. Lokal: bersihkan `docker system prune -af`, hapus folder `.work/` dan `dist/` lama; Termux: `pkg clean`.
  4. Kit sudah membersihkan paket besar bawaan runner (`free_runner_space`); bila masih penuh, kurangi cakupan build.
- Contoh baris yang dikenali: `tar: ./usr/lib/libfoo.so: Cannot write: No space left on device`

### SYS-002 — Memori (RAM) habis

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Sistem atau program melaporkan kehabisan memori.
- Cara memperbaiki:
  1. Matikan addon yang tidak dibutuhkan atau bangun satu arsitektur saja.
  2. Kurangi paralelisme build (lihat `-j`/`org.gradle.workers.max`), atau turunkan heap JVM (`org.gradle.jvmargs`).
  3. Bila terjadi di perangkat/VM lokal, tambah swap atau gunakan mesin dengan RAM lebih besar.
- Contoh baris yang dikenali: `c++: fatal error: Killed signal terminated program cc1plus; internal compiler error: Killed (program cc1plus)`

### SYS-003 — Langkah keluar dengan kode error ‹code›

- Tingkat: **ERROR** · peran: akibat dari masalah lain · keyakinan: tinggi
- Penyebab: Langkah workflow keluar dengan kode ‹code›: ‹meaning›. Ini umumnya AKIBAT dari error lain di log; baca error pertama sebelum baris ini.
- Cara memperbaiki:
  1. Cari error pertama di log langkah ini (bukan yang terakhir); lihat temuan lain di laporan.
- Contoh baris yang dikenali: `##[error]Process completed with exit code 1.`

### SYS-004 — Runner dimatikan / kehilangan koneksi

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Runner menerima sinyal shutdown atau terputus dari server. Bukan error kompilasi: biasanya RAM atau disk habis, atau gangguan di sisi GitHub.
- Cara memperbaiki:
  1. Lihat baris `[*] Sumber daya (...)` terakhir di log: RAM (`available`) atau disk (`Avail`) mendekati 0 menunjukkan kehabisan sumber daya.
  2. Matikan addon yang tidak dibutuhkan, bangun satu arsitektur, lalu jalankan ulang.
  3. Bila sumber daya terlihat cukup, cek https://www.githubstatus.com lalu jalankan ulang.
- Contoh baris yang dikenali: `##[error]The runner has received a shutdown signal. Runner application has been terminated.`

### SYS-005 — Job melewati batas waktu ‹minutes› menit

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi
- Penyebab: Job berjalan lebih lama dari batas waktu (‹minutes› menit) dan dihentikan GitHub.
- Cara memperbaiki:
  1. Bangun satu arsitektur saja (`aarch64`), pakai profile `minimal`/`standard`, dan matikan addon yang tidak perlu.
  2. Pada jalur B, matikan addon besar (`gui`, `x11`) bila tidak dibutuhkan.
  3. Pecah pekerjaan: bangun bootstrap (jalur A) dan APK (jalur B) di run terpisah.
- Contoh baris yang dikenali: `The job running on runner GitHub Actions 5 has exceeded the maximum execution time of 360 minutes.`

### SYS-006 — Proses dibunuh (Killed)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Shell melaporkan sebuah proses `Killed` (SIGKILL). Hampir selalu OOM killer karena RAM habis.
- Cara memperbaiki:
  1. Kurangi beban memori: satu arsitektur, matikan addon, turunkan heap JVM.
  2. Cek `free -m` di baris `[*] Sumber daya` terakhir pada log.
- Contoh baris yang dikenali: `/bin/bash: line 1:  1234 Killed                  java -Xmx8g -jar gradle-launcher.jar`

## Umum (GEN)

### GEN-001 — Error kompilasi C/C++

- Tingkat: **ERROR** · peran: penyebab · keyakinan: sedang
- Penyebab: Kompiler menolak kode di `‹file›` baris ‹line›: ‹msg›.
- Cara memperbaiki:
  1. Buka berkas pada baris tersebut dan perbaiki kodenya.
  2. Pada build paket Termux, error kompilasi biasanya berarti resep/patch tidak cocok dengan versi source yang diunduh.
- Contoh baris yang dikenali: `src/main.c:42:10: fatal error: foo.h: No such file or directory`

### GEN-002 — Pesan error (tidak ada aturan khusus)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: rendah
- Penyebab: Baris ini memuat penanda error, tetapi polanya belum dikenali aturan yang lebih spesifik: ‹msg›.
- Cara memperbaiki:
  1. Baca pesan lengkap beserta baris di sekitarnya (lihat cuplikan); cari error pertama di log, bukan yang terakhir.
  2. Kirim file laporan ini untuk ditinjau; aturan baru bisa ditambahkan (lihat `docs/ERROR-DETECTOR.md`, bagian menambah aturan).
- Contoh baris yang dikenali: `ERROR: something unexpected happened in step 4`

### GEN-003 — Peringatan

- Tingkat: **PERINGATAN** · peran: catatan · keyakinan: sedang
- Penyebab: Alat build melaporkan peringatan: ‹msg›.
- Cara memperbaiki:
  1. Peringatan tidak menghentikan build. Perhatikan hanya bila build gagal atau perilaku aplikasi aneh.
- Contoh baris yang dikenali: `src/util.c:10:5: warning: unused variable 'x' [-Wunused-variable]`

## Pemeriksaan proyek, lingkungan, dan input (PRJ)

### PRJ-ROOT-001 — Folder project terbungkus folder tambahan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `.github/workflows` tidak ada di root, tetapi ada di `‹wrapper›/`. GitHub hanya membaca workflow dari `.github/workflows` di ROOT repository, jadi tab Actions kosong dan tombol **Run workflow** tidak muncul.
- Cara memperbaiki:
  1. Pindahkan ISI `‹wrapper›/` (termasuk folder tersembunyi `.github`) ke root repository, bukan folder pembungkusnya.
  2. Di Linux/Cloud Shell/Termux: `shopt -s dotglob && mv ‹wrapper›/* . && rmdir ‹wrapper›`.
  3. Di file manager Android, aktifkan “tampilkan file tersembunyi” agar `.github` ikut terpindah.

### PRJ-ROOT-002 — Folder .github/workflows tidak ditemukan

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Folder `.github/workflows` tidak ada di `‹root›`. Tanpa folder itu GitHub tidak mengenali workflow apa pun.
- Cara memperbaiki:
  1. Pastikan folder tersembunyi `.github` ikut terunggah/tersalin (file manager sering menyembunyikannya).
  2. Lihat `docs/UPLOAD-FROM-ANDROID.md` untuk langkah salin dan commit dari HP.
  3. Bila memindai dari folder yang salah, jalankan dari root project atau pakai `--root`.

### PRJ-FILE-001 — File/folder wajib hilang

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` wajib ada di project tetapi tidak ditemukan.
- Cara memperbaiki:
  1. Salin ulang file/folder tersebut dari ZIP asli kit.
  2. Bila baru mengunggah ke GitHub: pastikan file dengan awalan titik (mis. `.github`, `.gitignore`) ikut diunggah.

### PRJ-ENC-001 — Akhir baris Windows (CRLF) pada `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` memakai akhir baris Windows (CRLF, `\r\n`) pada ‹count› baris (pertama di baris ‹line›). Bash/YAML/patch di Linux membaca `\r` sebagai karakter tambahan sehingga muncul `$'\r': command not found`, `bad interpreter`, atau patch gagal.
- Cara memperbaiki:
  1. Konversi ke LF: `sed -i 's/\r$//' ‹file›` atau `dos2unix ‹file›`.
  2. Cegah ulang: `git config core.autocrlf input` (kit menyertakan `.gitattributes` yang memaksa LF).
  3. Di editor Android, set “Line ending” ke LF/Unix sebelum menyimpan.

### PRJ-ENC-002 — BOM UTF-8 di awal `‹file›`

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` diawali penanda BOM UTF-8. Pada skrip, BOM menggeser `#!` sehingga shebang tidak dikenali; pada YAML/patch bisa menimbulkan error aneh.
- Cara memperbaiki:
  1. Simpan ulang sebagai “UTF-8 tanpa BOM”, atau hapus 3 byte pertama: `sed -i '1s/^\xEF\xBB\xBF//' ‹file›`.

### PRJ-ENC-003 — `‹file›` bukan teks UTF-8 yang valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Ada byte tidak valid di baris ‹line› `‹file›`. File teks project harus UTF-8.
- Cara memperbaiki:
  1. Buka file di editor dan simpan ulang sebagai UTF-8.
  2. Bila file itu memang biner (gambar/arsip), jangan beri ekstensi file teks.

### PRJ-ENC-004 — Tab dipakai untuk indentasi YAML

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: YAML tidak mengizinkan karakter tab untuk indentasi; GitHub akan menolak workflow ini.
- Cara memperbaiki:
  1. Ganti tab di awal baris dengan spasi: `sed -i ':a;s/^\( *\)\t/\1  /;ta' ‹file›`.
  2. Atur editor agar memakai spasi untuk indentasi YAML.

### PRJ-SH-001 — Kesalahan sintaks Bash di `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `bash -n` menolak `‹file›` baris ‹line›: ‹detail›.
- Cara memperbaiki:
  1. Buka `‹file›` di baris ‹line› (dan beberapa baris di atasnya): cari `if`/`for`/`case` tanpa `fi`/`done`/`esac`, kurung atau kutip tidak berpasangan.
  2. Ulangi `bash -n ‹file›` sampai tidak ada keluaran.

### PRJ-SH-002 — Temuan shellcheck SC‹code›: `‹file›` baris ‹line›

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: ‹detail›
- Cara memperbaiki:
  1. Baca penjelasan dan contoh perbaikan di https://www.shellcheck.net/wiki/SC‹code›.
  2. Bila memang disengaja, tambahkan `# shellcheck disable=SC‹code›` di baris sebelumnya beserta alasannya.

### PRJ-SH-003 — shellcheck tidak terpasang

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Pemeriksaan gaya/risiko skrip Bash lewat shellcheck dilewati karena `shellcheck` tidak ada. `bash -n` (sintaks) tetap dijalankan.
- Cara memperbaiki:
  1. Pasang untuk pemeriksaan lengkap: Ubuntu/Cloud Shell `sudo apt-get install -y shellcheck`; Termux `pkg install shellcheck`.

### PRJ-PY-001 — Kesalahan sintaks Python di `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: ‹detail›.
- Cara memperbaiki:
  1. Buka file pada baris tersebut dan perbaiki sintaksnya (tanda kurung, kutip, indentasi).

### PRJ-YAML-001 — YAML tidak valid di `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›, kolom ‹col›: ‹detail›.
- Cara memperbaiki:
  1. Periksa indentasi (hanya spasi), tanda `:` setelah kunci, dan kutip pada baris itu (serta baris di atasnya).
  2. Tempel isi file ke validator YAML bila perlu. GitHub akan menolak workflow ini dengan “Invalid workflow file”.

### PRJ-YAML-002 — PyYAML tidak terpasang: validasi YAML terbatas

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Pustaka `PyYAML` tidak ada, jadi kesalahan sintaks YAML mendalam tidak diperiksa (pengecekan tab dan struktur dasar tetap berjalan).
- Cara memperbaiki:
  1. Pasang: `pip install pyyaml` (Termux: `pkg install python-yaml` bila tersedia), lalu jalankan ulang.

### PRJ-YAML-003 — Kunci ganda pada YAML `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: kunci `‹detail›` muncul lebih dari sekali dalam satu blok. GitHub menolak workflow dengan kunci ganda.
- Cara memperbaiki:
  1. Hapus atau gabungkan kunci yang dobel; biasanya hasil salin-tempel dua blok `env:`/`with:`.

### PRJ-WF-001 — Ekspresi input dipakai langsung di perintah `run:`

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: `${{ ... }}` dari input/event disisipkan sebagai teks ke dalam skrip shell sebelum dijalankan, sehingga nilai input yang berisi karakter khusus bisa menyuntikkan perintah (script injection). Input bertipe `choice`/`boolean` dikecualikan karena nilainya dibatasi GitHub.
- Cara memperbaiki:
  1. Teruskan nilainya lewat `env:` lalu pakai `"$NAMA"` di skrip, seperti yang dilakukan `build-termux-app.yml` (`IN_NAME`, dst).

### PRJ-WF-002 — Workflow tanpa blok `permissions`

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` tidak membatasi izin `GITHUB_TOKEN`; izin bawaan bisa lebih luas dari yang dibutuhkan.
- Cara memperbaiki:
  1. Tambahkan `permissions:\n  contents: read` di tingkat workflow (kit sudah memakainya).

### PRJ-WF-003 — Job tanpa `timeout-minutes`

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` job `‹detail›` tidak punya batas waktu; job yang menggantung baru berhenti pada batas bawaan 6 jam.
- Cara memperbaiki:
  1. Tambahkan `timeout-minutes: N` pada job.

### PRJ-WF-004 — Workflow build tidak punya pemicu `workflow_dispatch`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` tidak punya `workflow_dispatch`, sehingga tombol **Run workflow** (dan `gh workflow run`) tidak bisa dipakai.
- Cara memperbaiki:
  1. Tambahkan `workflow_dispatch:` di bawah `on:` (dan commit ke branch default).

### PRJ-WF-005 — Action dipakai tanpa versi

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: `uses: ‹detail›` tanpa `@versi`, sehingga memakai branch default yang bisa berubah kapan saja.
- Cara memperbaiki:
  1. Tulis versi tetap, mis. `actions/checkout@v7`.

### PRJ-WF-006 — Backtick tanpa escape di dalam echo "..." pada workflow

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: backtick di dalam `echo "..."` dieksekusi shell sebagai perintah (command substitution), bukan dicetak sebagai teks.
- Cara memperbaiki:
  1. Escape backtick dengan backslash (`\``), atau pakai tanda kutip tunggal `echo '...'` bila tidak ada variabel di dalamnya.
  2. Contoh benar: `echo "Gunakan \`gh workflow run\`"`.

### PRJ-PATCH-001 — Berkas patch rusak: `‹file›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: ‹detail›. Patch seperti ini membuat `patch` berhenti dengan `malformed patch` atau `Hunk FAILED`.
- Cara memperbaiki:
  1. Salin ulang patch dari sumber asli (snapshot termux-generator) tanpa mengeditnya.
  2. Pastikan akhir baris LF dan baris konteks tidak kehilangan spasi di awal (editor yang memangkas spasi merusak patch).
  3. Jangan menghapus patch yang rusak: hasil build menjadi tidak konsisten.

### PRJ-PROF-001 — Nama paket tidak valid pada profile

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: token `‹detail›` bukan nama paket yang valid (huruf, angka, `+ _ . -`).
- Cara memperbaiki:
  1. Perbaiki baris itu: satu paket per token, dipisah spasi atau koma, komentar diawali `#`.

### PRJ-PROF-002 — Profile standard tidak memuat 7zip

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Verifikasi bootstrap mengharapkan binary 7zip untuk profile `standard`; tanpa `7zip` verifikasi akan gagal.
- Cara memperbaiki:
  1. Tambahkan `7zip` ke `config/package-profiles/standard.txt`.

### PRJ-VER-001 — Isi VERSION tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `VERSION` berisi `‹detail›`; formatnya harus `MAJOR.MINOR.PATCH` (mis. `1.2.0`).
- Cara memperbaiki:
  1. Perbaiki isi `VERSION` dan samakan dengan entri teratas `docs/CHANGELOG.md`.

### PRJ-VER-002 — VERSION tidak sama dengan CHANGELOG

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `VERSION` (‹detail›) tidak sama dengan entri teratas `docs/CHANGELOG.md`.
- Cara memperbaiki:
  1. Samakan keduanya: tambah entri `## X.Y.Z` di paling atas CHANGELOG atau perbaiki `VERSION`.

### PRJ-ID-001 — Application ID bawaan di workflow tidak valid

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›`: Application ID bawaan `‹detail›` tidak lolos aturan penamaan.
- Contoh yang benar: `com.destian.termux`
- Cara memperbaiki:
  1. Ganti dengan ID valid, mis. `com.destian.termux` (huruf/angka dipisah titik, tanpa `_`/`-`, bukan `com.termux.*`).

### PRJ-GRADLE-001 — Gradle membandingkan ID aplikasi dengan nilai yang salah (bootstrap buatan sendiri akan tertimpa bootstrap resmi)

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` baris ‹line›: `idAplikasi` dibandingkan dengan `‹detail›`. Pembanding di `downloadBootstrap` dan task `clean` harus `project.ext.idResmiTermux` (ID RESMI `com.termux`), karena hanya aplikasi ber-ID resmi yang boleh memakai bootstrap resmi. Bila dibandingkan dengan ID aplikasi ini sendiri, Gradle menghapus bootstrap buatan sendiri lalu mengunduh bootstrap resmi berprefix `/data/data/com.termux/`: build hijau, app gagal jalan (`exec(".../usr/bin/login"): No such file or directory`). Ini terjadi pada kit 1.6.0 akibat penggantian massal nama package.
- Cara memperbaiki:
  1. Pulihkan `ext.idResmiTermux = "com.termux"` dan ubah kedua pembanding menjadi `project.ext.idAplikasi != project.ext.idResmiTermux` (downloadBootstrap) dan `project.ext.idAplikasi == project.ext.idResmiTermux` (clean).
  2. Saat mengganti nama package dengan cari-dan-ganti, JANGAN ikut mengganti pembanding ID resmi `com.termux`: itu bukan ID aplikasi kamu.
  3. Jalankan `python3 scripts/validate-project.py`; pemeriksaan yang sama berjalan di workflow Project checks.

### PRJ-FLAG-001 — Opsi build-termux.sh tidak diteruskan oleh workflow

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Opsi `‹detail›` ada di `app-generator/build-termux.sh` tetapi tidak dipakai di `build-termux-app.yml`; input workflow terkait tidak berefek.
- Cara memperbaiki:
  1. Tambahkan input dan penerusan opsinya di `build-termux-app.yml`, atau hapus opsi bila memang tidak dipakai.

### PRJ-GIT-001 — Token/kata sandi tersimpan di URL remote Git

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Remote `‹detail›` di `.git/config` memuat kredensial di dalam URL. Siapa pun yang bisa membaca folder ini (atau backup-nya) dapat memakainya.
- Cara memperbaiki:
  1. Ganti URL tanpa kredensial: `git remote set-url origin https://github.com/OWNER/REPO.git`.
  2. Login dengan `gh auth login` atau credential helper, bukan token di URL.
  3. Bila token pernah terlihat orang lain atau terunggah, CABUT token itu di GitHub lalu buat yang baru.

### PRJ-GIT-002 — File besar di folder project (mendekati batas GitHub)

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹file›` berukuran ‹detail›. GitHub memperingatkan di atas 50 MB dan menolak di atas 100 MB per file.
- Cara memperbaiki:
  1. Jangan commit hasil build (APK/ZIP/log): tambahkan ke `.gitignore` atau pindahkan keluar folder repo.
  2. Gunakan GitHub Releases atau artifact Actions untuk file besar.

### PRJ-ENV-001 — Versi Bash terlalu lama

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Bash di mesin ini versi ‹detail›. Skrip kit memakai `mapfile` dan `${var,,}` yang membutuhkan Bash 4 atau lebih baru.
- Cara memperbaiki:
  1. Pasang Bash terbaru (macOS: `brew install bash`) dan jalankan skrip dengan bash itu. Linux, Cloud Shell, dan Termux sudah memakai Bash 5.

### PRJ-ENV-002 — Versi Python terlalu lama

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Python ‹detail› terdeteksi; Destian Doctor membutuhkan Python 3.8 atau lebih baru.
- Cara memperbaiki:
  1. Perbarui Python (Ubuntu `sudo apt-get install python3`; Termux `pkg upgrade python`).

### PRJ-ENV-003 — Perintah pendukung tidak ada: ‹cmd›

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: `‹cmd›` tidak ditemukan di PATH. ‹install›
- Cara memperbaiki:
  1. Pasang bila kamu akan menjalankan build/pemeriksaan lokal. Untuk build lewat GitHub Actions, ini tidak perlu di mesinmu.

### PRJ-ENV-004 — Ruang disk bebas sedikit

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: Sisa disk di lokasi kerja hanya ‹detail›. Build dari source butuh puluhan GB; kegagalan `No space left on device` mungkin terjadi.
- Cara memperbaiki:
  1. Bebaskan ruang (hapus `.work/`, `dist/` lama, `docker system prune -af`) atau gunakan GitHub Actions untuk build.

### PRJ-ENV-005 — RAM tersedia sedikit

- Tingkat: **PERINGATAN** · peran: penyebab · keyakinan: sedang · dibuat oleh kode (bukan pola baris)
- Penyebab: RAM yang tersedia hanya ‹detail›. Proses bisa dibunuh sistem (exit code 137/143).
- Cara memperbaiki:
  1. Tutup aplikasi lain atau tambah swap; kurangi cakupan build.

### PRJ-NET-001 — Host sumber tidak terjangkau saat diagnosis: ‹host›

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Saat diagnosis berjalan, `‹host›` tidak dapat dijangkau (‹detail›). Ini kondisi SEKARANG, belum tentu sama dengan saat build; tetapi bila host yang sama muncul pada error log, itu bukti kuat penyebabnya.
- Cara memperbaiki:
  1. Cek apakah `‹host›` sedang gangguan (buka di browser atau halaman status penyedianya).
  2. Jalankan ulang build setelah host pulih; bila hanya terjadi di mesinmu, cek DNS/VPN/jaringan.

### PRJ-NET-002 — Tidak ada koneksi internet dari mesin ini

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Semua ‹count› host uji tidak dapat dijangkau dari mesin ini: tidak ada internet, DNS mati, atau jaringan memblokir. Unduhan/build apa pun dari mesin ini akan gagal.
- Cara memperbaiki:
  1. Periksa koneksi (Wi-Fi/data seluler), VPN/proxy, dan DNS. Di Termux coba `ping -c1 github.com`.
  2. Setelah koneksi pulih, jalankan ulang perintah/build.
  3. Bila ini terjadi di GitHub Actions, jalankan ulang run (gangguan jaringan runner jarang berlangsung lama).

### PRJ-IN-001 — Application ID tidak valid: `‹value›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Input `‹field›` bernilai `‹value›`: ‹detail›.
- Contoh yang benar: `com.destian.termux`
- Cara memperbaiki:
  1. Pakai huruf dan angka dipisahkan titik, tanpa garis bawah/strip, dan jangan memuat `com.termux` (selain `com.termux` itu sendiri).
  2. Contoh benar: `com.destian.termux`.

### PRJ-IN-002 — Arsitektur tidak valid: `‹value›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Input `‹field›` bernilai `‹value›`: ‹detail›.
- Contoh yang benar: `aarch64`
- Cara memperbaiki:
  1. Pilih dari `aarch64`, `arm`, `x86_64`, `i686` (dipisah koma tanpa spasi); jalur A juga menerima `all`.
  2. Redmi Note 9 memakai `aarch64`.

### PRJ-IN-003 — Daftar paket tidak valid: `‹value›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Input `‹field›` bernilai `‹value›`: ‹detail›.
- Contoh yang benar: `7zip,git,python`
- Cara memperbaiki:
  1. Nama paket dipisah koma TANPA spasi, hanya huruf/angka/`+_.-`; maksimum 100 paket.

### PRJ-IN-004 — Input `‹field›` tidak valid: `‹value›`

- Tingkat: **ERROR** · peran: penyebab · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: Input `‹field›` bernilai `‹value›`: ‹detail›.
- Cara memperbaiki:
  1. Perbaiki nilai input pada form **Run workflow** lalu jalankan ulang.
  2. Aturan tiap input: lihat `docs/TROUBLESHOOTING.md` bagian “Job berhenti di langkah Validate inputs”.

### PRJ-UNK-001 — Langkah gagal tetapi penyebab tidak dikenali

- Tingkat: **ERROR** · peran: penyebab · keyakinan: rendah · dibuat oleh kode (bukan pola baris)
- Penyebab: ‹detail› Tidak ada pola error yang dikenal pada log yang dianalisis. Bisa jadi log langkah itu belum diberikan ke detektor, atau penyebabnya belum punya aturan.
- Cara memperbaiki:
  1. Buka log mentah langkah yang gagal di GitHub (Actions → run → langkah bertanda merah) dan cari baris `error`/`fatal` pertama.
  2. Unduh arsip log lengkap (ikon ⚙ → **Download log archive**) lalu jalankan: `python3 scripts/destian-doctor.py analyze arsip-log.zip`.
  3. Kirim file laporan ini untuk ditinjau; aturan baru dapat ditambahkan (lihat `docs/ERROR-DETECTOR.md`).

### PRJ-SRC-001 — Sumber log tidak dapat dianalisis: ‹source›

- Tingkat: **INFO** · peran: catatan · keyakinan: tinggi · dibuat oleh kode (bukan pola baris)
- Penyebab: ‹detail›
- Cara memperbaiki:
  1. Pastikan path log benar. Pada workflow, log hanya ada bila langkah sebelumnya sempat membuatnya.
