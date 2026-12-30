# Changelog

## 1.6.26 — Server sumber mati tidak lagi menggagalkan build libmd (30 Desember 2026)

- Run 7: keempat arsitektur gagal karena `archive.hadrons.org` timeout saat mengunduh `libmd` (dependensi `apt`).
- `libmd` kini diambil dari `libbsd.freedesktop.org` atau Ubuntu (sha256 sama), baru kemudian alamat resep.
- Jaring pengaman untuk paket lain: bila alamat resep gagal, arsip publik (NixOS, Gentoo, Buildroot, MacPorts, Ubuntu, Debian) dicoba. Hanya isi ber-sha256 sama dengan resep yang diterima. Tidak semua source ada di arsip publik.
- Kunci progres tidak berubah: paket yang sudah selesai di run 7 tetap dipakai.

## 1.6.25 — Sambung build benar-benar bekerja (30 Desember 2026)

- Run 6: keempat arsitektur habis waktu. Penyebabnya `build-bootstraps.sh` upstream menghapus semua paket jadi setiap kali dipanggil, sehingga percobaan ulang dan "Re-run failed jobs" mulai dari nol. Kini dipanggil dengan `--no-clean` (build satu arsitektur).
- nmap (libpcap), zsh, lftp, screen: sumber cadangan / checksum diperbaiki. attr: cadangan ditambahkan (belum diverifikasi).
- Bootstrap belum jadi: langkah APK dilewati, tidak lagi memunculkan error `incbin` / `Folder APK tidak ada`.
- Kunci progres dipisah dari kunci bootstrap.
- Run pertama kit ini tidak memakai progres run 6.

## 1.6.24 — apr-util 404, apt.llvm.org putus, dan btop (29 Desember 2026)

- aarch64 & i686 gagal: `apr-util-1.6.3.tar.gz` HTTP 404 di downloads.apache.org. `apr-util` dan `subversion` kini diunduh dari archive.apache.org (sha256 resep tetap).
- arm & x86_64 gagal: `Could not resolve 'apt.llvm.org'` saat membangun image. apt mengulang sendiri dan build image diulang sampai 4 kali.
- `btop` tidak ada di ref `infra-improvs`: dikeluarkan sebelum build dan dicatat, supaya perakitan tidak gagal di akhir.
- Versi NDK di `properties.sh` bentuk `: "${VAR:="28"}"` kini terbaca.

## 1.6.23 — command-not-found tidak lagi menghentikan build (29 Desember 2026)

- Run 4 (26 Des): keempat arsitektur berhenti di `command-not-found`, `generate-db.js`: `Package name not found for path: bin/xfce4-session` / `bin/zile`. Gagalnya APK hanya akibat (bootstrap belum ada).
- Dugaan penyebab (`generate-db.js` baru diunduh saat build, isinya belum bisa diperiksa): daftar isi repo resmi berprefix `com.termux`, build memakai `com.destian.termux`. `patch-destian-upstream.py` kini membungkus `generate-db`: prefix resmi dulu, bila gagal tanpa `.alternatives`.
- Mode lanjut salah menuduh `libc++` (dependensi yang hanya dilewati) sehingga percobaan ulang sia-sia. Deteksi paket gagal kini mengabaikan dependensi yang sudah `done` / `built - skipping`.
- Bila `command-not-found` tetap gagal, paket pelengkap itu dikeluarkan dari bootstrap dan build lanjut.
- Destian Doctor: aturan baru DTP-036 dan DTP-037; error di tengah build paket yang akhirnya selesai (mis. `fatal: not a git repository`) tidak lagi dipilih sebagai penyebab utama.
- Kunci cache berubah: run pertama kit ini tidak memakai progres simpanan run sebelumnya.

## 1.6.22 — Hasil sinkron Google Drive dirakit ulang otomatis (26 Desember 2026)

- Penyebab run 3 gagal: alur kerja sinkron menaruh kit di `Termux-Destian-Induk-vX/termux-destian-induk/` dan memindahkan semua folder `scripts/` (206 berkas) ke `scripts/` di root.
- Langkah "Select kit folder" kini merakit ulang susunan itu memakai `config/peta-scripts.txt`. Repo di GitHub tidak diubah.
- `scripts/validate-project.py` memeriksa peta tetap sama dengan isi kit dan tidak ada nama skrip yang bentrok saat digabung.

## 1.6.21 — Cukup upload satu zip (26 Desember 2026)

- Penyebab run gagal: repo tidak berisi kit lengkap (`VERSION`, `config/`, `dtp-app/gradlew`, `dtp-app/app/build.gradle`, `dtp-app/gradle.properties` hilang).
- Zip `Termux-Destian-Induk*.zip` di root repo dipakai sebagai pohon kerja bersih bila root tidak lengkap atau versinya lebih lama.
- Bila kit tetap tidak ada, job berhenti di langkah pertama dengan satu pesan, bukan 12 langkah merah.
- Hilang: pesan palsu `VERSION: No such file or directory`.

## 1.6.20 — Kunci tanda tangan dan repo baru (26 Desember 2026)

- Sidik jari SHA-256 cadangan di workflow diganti ke kunci `destian-dtp` yang dibuat 26 Des 2026 (`1A:75:8F:...:AB:50`).
- Repo tujuan bawaan diganti ke `Iyan587/TERMUX-BOSSTRAP`.
- APK bertanda tangan kunci baru tidak bisa menimpa APK lama. Cadangkan data, lalu uninstal APK lama dulu.

## 1.6.19 — Paket wajib lengkap: paralel, bisa disambung, dan tidak crash di HP (21 Desember 2026)

Permintaan: paket wajib lengkap harus tetap dipakai, tidak boleh error, lebih cepat, dan hasilnya harus jalan.

### Kenapa dulu mustahil selesai
- Satu job membangun ±220 resep per arsitektur, empat arsitektur berurutan: jauh di atas batas 6 jam. Job yang dibatalkan GitHub kehilangan SEMUA hasilnya.
- Aplikasi menyalin seluruh zip bootstrap ke `byte[]` Java. Zip lengkap ratusan MB melewati heap aplikasi, jadi bahkan bila APK jadi, buka pertama crash (OutOfMemoryError).
- APK universal berisi empat bootstrap lengkap berukuran lebih dari 1 GB, dan cabang `apk` menolak berkas di atas 100 MB.

### Perubahan
- `.github/workflows/build-dtp-apk.yml`: lengkap + `all` kini matriks, satu runner per arsitektur (paralel, batas 6 jam masing-masing), hasil satu APK per arsitektur. Job baru `terbitkan` menerbitkan semuanya sekali ke GitHub Release. Selain kombinasi itu, perilaku tidak berubah (job tunggal, APK universal untuk `all`).
- Job baru `periksa` memeriksa tiga secret tanda tangan SEBELUM build mahal dimulai.
- Progres tersimpan: paket yang selesai (`.deb` + penanda versi) disimpan ke cache bila build gagal atau waktu habis; run ulang memulihkannya (`scripts/progress-container.sh`) dan hanya membangun sisanya. Build berhenti sendiri 30 menit sebelum batas job supaya sempat menyimpan.
- `termux-bootstrap.c` + `TermuxInstaller.java`: zip dibaca langsung dari memori pustaka (direct ByteBuffer), tanpa salinan ke heap.
- `patch-destian-upstream.py`: `build-package.sh -C` agar folder build lama dibersihkan saat disk menipis.
- `publish-apk-branch.sh`: APK di atas 100 MB dilewati dengan pesan jelas, bukan gagal di tengah push.
- `kirim-ke-github.sh --lengkap`: memulai build lengkap semua arsitektur.
- `gradle.properties`: heap Gradle 4 GB untuk pustaka native besar.

### Batasan yang jujur
- Pemasangan di atas APK lama TIDAK memasang ulang paket (prefix lama dipertahankan). Uninstal dulu atau hapus data aplikasi.
- Repo apt/Pages tidak dibangun pada mode paralel (isi paketnya sudah di APK; empat arsitektur melewati batas 1 GB Pages). Repo yang sudah terbit tetap ada.
- Belum diuji di runner GitHub sungguhan; logika diuji dengan Docker palsu dan tes mutasi.

## 1.6.18 — Unduhan tidak lagi mati saat mirrors.kernel.org gangguan (21 Desember 2026)

Penyebab dari log run 20 Des 2026 16:44 UTC (arsitektur all, paket wajib lengkap aktif).

### Akar 1 — mirrors.kernel.org timeout (diperbaiki di kit)
- Semua galat curl di log berasal dari host itu. `libnettle` gagal diunduh sehingga `aria2` dan `gnupg` dibuang; `gdbm` gagal sehingga build berhenti.
- `scripts/patch-destian-upstream.py`: `termux_download` upstream mendapat cadangan `ftp.gnu.org`, `ftpmirror.gnu.org`, dan `cdn.kernel.org`. sha256 resep tetap diperiksa.
- `scripts/build-bootstrap.sh`, `scripts/wait-for-sources.sh`: host itu dikeluarkan dari cek koneksi awal.

### Akar 2 — secret tanda tangan masih kosong (perlu tindakan pemilik)
- `kirim-ke-github.sh` kini tidak memulai build bila salah satu dari tiga secret belum ada.

### Bukan bug kit
- Kuota Artifact penuh: hapus artifact lama.
- `paket_wajib_lengkap` + arsitektur `all` berisiko melewati batas 6 jam (sudah tertulis di keterangan input).

## 1.6.17 — Build tidak lagi mati hanya karena config/paket-wajib-inti.txt hilang dari repo (20 Desember 2026)

Penyebab dari log run 20 Des 2026 (repo Destian27/TERMUX-BOSSSTRAP): 11 langkah merah, tetapi hanya DUA akar masalah.

### Akar 1 — config/paket-wajib-inti.txt tidak ada di repo (diperbaiki di kit)
- Upload web GitHub hanya membawa sebagian berkas. Langkah **Select kit folder** mewajibkan berkas itu, langsung `exit 1`, lalu preflight, bootstrap, cek prefix, dan tempatkan bootstrap gagal berantai dengan pesan yang sama.
- `.github/workflows/build-dtp-apk.yml`: `kit_ok` dipecah menjadi `kit_min` (VERSION, build-bootstrap.sh, dtp-app/gradlew: syarat mutlak) dan `kit_ok` (kit lengkap, dengan dua daftar paket wajib). Kit yang lolos `kit_min` tetapi kurang config tetap dipakai dengan peringatan.
- `scripts/build-bootstrap.sh`: berkas `config/paket-wajib-inti.txt` / `config/paket-wajib.txt` yang hilang dipulihkan dari salinan bawaan skrip (isi sama persis), dengan peringatan. Jalur kustom (`TERMUX_MANDATORY_*_FILE`) yang tidak ada tetap error.
- `scripts/validate-project.py`: salinan bawaan wajib sama dengan `config/*.txt`; bila berbeda, pemeriksaan gagal.
- Tetap yang paling pasti: `bash kirim-ke-github.sh` (mengirim kit utuh dan memverifikasinya di GitHub).

### Akar 2 — secret tanda tangan kosong (TIDAK bisa diperbaiki dari kode; perlu tindakan pemilik)
- `DESTIAN_KEYSTORE_B64`, `DESTIAN_KEYSTORE_PASSWORD`, `DESTIAN_KEY_ALIAS` kosong di repo build, sehingga **Prepare signing keystore** gagal, Gradle `assembleRelease` gagal (`dtp-app/app/build.gradle` baris 48), dan tiga verifikasi APK + Collect APK ikut merah.
- **Check runner and configuration** kini memeriksa ketiga secret itu di AWAL run dan melaporkannya bersama masalah lain. Nilai secret tidak pernah dicetak.
- Pesan di **Prepare signing keystore** diluruskan: alur kerja 6 ada di repo sinkron, bukan di repo ini (ATURAN 1 MUTLAK), dan secret harus muncul di Settings > Secrets and variables > Actions milik repo build.

## 1.6.16 — Mode kebal error: semua langkah tetap jalan, error terkumpul maksimal (20 Desember 2026)

Permintaan: kalau ada error, build tetap jalan terus (mutlak) supaya error yang muncul sebanyak mungkin dalam SATU run, bukan berhenti di error pertama.

### Diubah (`.github/workflows/build-dtp-apk.yml`)
- Semua langkah inti (pilih kit, bersihkan sisa, preflight, cache, bootstrap, cek prefix, tempatkan bootstrap, SDK/NDK, tanda tangan, Gradle, tiga verifikasi APK, kumpulkan APK) dan langkah pelengkap (cache apt, ringkasan, repo apt) memakai `continue-on-error: true`. Satu langkah gagal tidak lagi menghentikan langkah sesudahnya. Hanya `Checkout project` tidak, karena tanpa kode tidak ada yang bisa dijalankan.
- Langkah baru **Evaluate step results** (`gate`) menghitung keberhasilan SEBENARNYA dari `outcome` tiap langkah, karena `success()` dan `job.status` selalu true bila langkah memakai `continue-on-error`. Hasilnya dipakai untuk:
  - Menyimpan cache bootstrap dan mengunggah bootstrap untuk dipakai ulang hanya bila bootstrap dan cek prefix berhasil (supaya bootstrap rusak tidak meracuni cache).
  - Menerbitkan APK ke cabang `apk` dan GitHub Release hanya bila tidak ada langkah inti yang gagal (publikasi menghapus APK lama, jadi tidak boleh jalan setelah build gagal).
  - Status untuk Destian Doctor (`--job-status`, pemindaian `--scan`) dan konteks `Langkah gagal`. Langkah diagnosis kini juga menerima hasil `kit`, `prefixcheck`, `place`, `signing`, `universal`, dan `collect`.
- Langkah terakhir **Fail the job when any core step failed** menandai run MERAH bila ada langkah inti yang gagal (gagal-tertutup: bila gerbang tidak jalan, run juga gagal). Jadi run tidak pernah hijau palsu.
- **Check runner and configuration**: tanpa `set -e`; git, python3, docker, `--validate-only`, `dtp-app/gradlew`, dan `dtp-app/app/build.gradle` diperiksa sendiri-sendiri dan semua masalah dilaporkan sekaligus.
- **Place bootstrap into app source**: semua arsitektur diperiksa, yang hilang dilaporkan semuanya sebelum langkah gagal.
- **Verify APK is universal**: semua ABI dan minSdk yang salah dilaporkan sekaligus, bukan hanya yang pertama.

### Yang perlu diketahui
- Karena semua langkah jalan, satu penyebab awal bisa memicu error turunan di langkah berikutnya (mis. kit hilang membuat bootstrap, Gradle, dan verifikasi ikut gagal). Destian Doctor tetap menandai penyebab utama; baca laporan dari yang paling atas.
- Run yang sebelumnya berhenti cepat kini bisa berjalan lebih lama bila bootstrap atau Gradle sempat jalan walau preflight gagal. Batas waktu job (340 dari 360 menit) tetap berlaku.
- Belum diuji di GitHub Actions sungguhan. Skrip preflight dan gerbang diuji lokal (satu atau banyak langkah gagal), dan semua blok `run` lulus `bash -n`.

## 1.6.15 — Pesan error jelas bila kit tidak utuh di repo, dan zip kit diekstrak otomatis (20 Desember 2026)

Sumber: log run 31 (repo Destian27/TERMUX-BOSSSTRAP). Build berhenti lagi di preflight dengan `Daftar paket wajib inti tidak ditemukan: .../config/paket-wajib-inti.txt`.

### Penyebab
- Root repo berisi campuran versi: workflow dan skrip sudah baru, tetapi `config/paket-wajib-inti.txt` tidak ada dan `dtp-app/` masih berisi berkas Java namespace lama (`com/termux/app/...`, dihapus oleh langkah "Remove stale files"). Itu ciri upload lewat web GitHub yang hanya membawa sebagian berkas (satu upload dibatasi 100 berkas, kit ribuan berkas).
- Langkah **Select kit folder** (1.6.13) berhenti dengan `exit 0` begitu tidak menemukan folder pembungkus ("Tidak ada kit bersarang"), sehingga pemeriksaan kit lengkap di akhir langkah tidak pernah jalan dan kegagalan baru muncul di preflight dengan pesan yang kurang jelas.
- Destian Doctor melaporkan 4 `PRJ-SH-002` (SC2148) palsu pada `scripts/build/toolchain/*.sh` dan `scripts/updates/...`: itu sisa skrip termux-packages di `scripts/` root repo (di-source, sengaja tanpa shebang), bukan milik kit.

### Diubah
- `.github/workflows/build-dtp-apk.yml`, langkah **Select kit folder**: tidak lagi berhenti lebih awal; pemeriksaan akhir selalu jalan dan `::error::` menyebut berkas kit yang hilang serta cara memperbaikinya. Bila root tidak lengkap dan ada zip `Termux-Destian-Induk*.zip` di repo (kedalaman sampai 3), kit versi terbaru di dalamnya diekstrak ke pohon kerja build (peringatan, repo tidak diubah).
- `scripts/destian_doctor/scan.py`: `scripts/build`, `scripts/updates`, `scripts/utils`, `scripts/bootstrap` di root repo diperlakukan sebagai pihak ketiga dan tidak dipindai.
- Aturan **DTP-035** menjelaskan penyebab upload parsial dan batas 100 berkas; `docs/ERROR-CATALOG.md` diregenerasi. `VERSION` menjadi 1.6.15.

### Yang harus dilakukan di repo
- Cara pasti: dari folder kit jalankan `bash kirim-ke-github.sh` (Termux/Cloud Shell). Skrip itu menimpa root dengan kit utuh, menghapus pembungkus, lalu menjalankan build.
- Kit 1.6.15 di workflow hanya membantu bila file workflow-nya sendiri sudah ikut ter-upload ke repo.

### Batasan yang diketahui
- Belum diuji di GitHub Actions sungguhan; langkah baru diuji lokal pada tiga skenario (root parsial, root parsial plus zip, root lengkap).

## 1.6.14 — APK terbaru di cabang `apk`, yang lama dihapus total (20 Desember 2026)

Permintaan: hasil APK ditaruh di cabang baru; APK sebelumnya dihapus total; hanya yang baru yang ada.

### Ditambah
- `scripts/publish-apk-branch.sh`: membuat ulang cabang `apk` dari commit yatim yang hanya berisi APK terbaru, `APK-SHA256SUMS`, dan `INFO.txt`, lalu push paksa. APK lama hilang dari cabang dan dari riwayatnya. Menolak nama cabang utama dan tidak menghapus apa pun bila tidak ada `.apk`. Skrip umum, bisa dipakai di repo lain.
- Langkah workflow **Publish latest APK to branch apk** (selalu jalan bila build sukses, tidak bergantung pada `buat_rilis`, tidak memakai kuota Artifact). Tautan cabang muncul di ringkasan run.

### Diubah
- Langkah **Publish GitHub Release**: semua rilis lama dan tag-nya dihapus dulu sebelum rilis baru dibuat.
- `scripts/validate-project.py` memeriksa skrip dan langkah baru. `VERSION` menjadi 1.6.14.

### Batasan yang diketahui
- Cabang `apk` tampil setelah build sukses pertama. Artifact lama tidak dihapus oleh skrip (kedaluwarsa 30 hari); hapus manual di tab Actions bila perlu.
- Berkas lama di penyimpanan GitHub dibersihkan GitHub secara berkala, bukan seketika.
- Belum diuji di GitHub Actions sungguhan; skrip diuji dengan remote git lokal.

## 1.6.13 — Kit di folder pembungkus tidak lagi menggagalkan build (20 Desember 2026)

Sumber: log run 30 (repo Destian27/TERMUX-BOSSSTRAP). Build berhenti di preflight dengan `Daftar paket wajib inti tidak ditemukan: .../config/paket-wajib-inti.txt`.

### Penyebab
- Isi zip ter-upload ke folder pembungkus di repo (`Termux-Destian-Induk-v1_6_11 (2)/termux-destian-induk/...`), sedangkan root masih berisi sisa versi lama tanpa `config/paket-wajib-inti.txt`. Akibatnya `scripts/build-bootstrap.sh --validate-only` gagal.
- Efek samping: Destian Doctor memindai folder pembungkus dan melaporkan belasan `PRJ-ENC-001` (CRLF) palsu pada berkas `.patch` milik termux-packages, karena pengecualian folder pihak ketiga hanya berlaku dari root.
- Peringatan `Failed to CreateArtifact: Artifact storage quota has been hit` hanya akibat kuota Artifact penuh; tidak menggagalkan build (APK diterbitkan lewat Release). Kosongkan kuota di Settings > Actions bila ingin artifact diagnosis.

### Diubah
- `.github/workflows/build-dtp-apk.yml`: langkah baru **Select kit folder (wrapper from upload)** sebelum "Remove stale files". Bila ada kit lengkap di folder pembungkus yang lebih baru (atau root tidak lengkap), kit itu disalin ke root, lalu semua folder pembungkus dibuang dari pohon kerja build. Memberi `::warning::` dan `::error::` bila tidak ada kit lengkap sama sekali.
- `kirim-ke-github.sh`: menghapus folder pembungkus di clone repo sebelum commit, jadi repo bersih setelah kirim.
- `scripts/destian_doctor/scan.py`: `dtp-app/termux-packages` dilewati di kedalaman berapa pun (termasuk di dalam folder pembungkus).
- Aturan Doctor baru **DTP-035** (kit tidak ada di root repo); `docs/ERROR-CATALOG.md` diperbarui. `VERSION` menjadi 1.6.13.

### Batasan yang diketahui
- File workflow di GitHub harus versi 1.6.13 agar langkah pemilihan kit ikut jalan; kirim dengan `bash kirim-ke-github.sh`.
- Belum diuji build sungguhan di GitHub Actions (langkah baru diuji dengan simulasi folder di sandbox).

## 1.6.12 — Aturan 1 mutlak: hanya satu workflow (20 Desember 2026)

Permintaan: di tab Actions hanya boleh ada satu workflow, **Termux Destian DTP APK Sekali Jalan**; semua yang lain dihapus, dan MD serta txt diperbarui dengan aturan 1 mutlak.

### Dihapus
- Seluruh `dtp-app/termux-packages/.github/` (11 workflow bawaan termux-packages: `bootstrap_archives`, `check_repository_health`, `codeql`, `command_not_found`, `docker_image`, `golang_validation`, `link_auto_update_issues`, `lint_pr`, `package_updates`, `packages`, `zig_validation`, plus `dependabot.yml`, `stale.yml`, `actions/zram`, `ISSUE_TEMPLATE`, `FUNDING.yml`). Tidak ada skrip build yang memakainya. Folder `.github` di root hanya berisi `workflows/build-dtp-apk.yml`.

### Ditambah
- `ATURAN-1-MUTLAK.txt`: teks aturan dan cara menegakkannya.
- `scripts/satu-workflow.sh`: menghapus semua workflow lain di folder repo, lalu (dengan `--repo`) menghapus riwayat run dan mematikan workflow lain di GitHub supaya hilang dari sidebar Actions. Mendukung `--dry-run`.

### Diubah
- `kirim-ke-github.sh`: menjalankan `satu-workflow.sh` sebelum commit, lalu GAGAL bila di GitHub masih ada berkas workflow selain `build-dtp-apk.yml`.
- `scripts/validate-project.py`: galat bila ada workflow lain, `dependabot.yml`, `.github/actions`, atau folder `.github` bersarang, atau bila `ATURAN-1-MUTLAK.txt` hilang.
- `README.md`, `docs/TROUBLESHOOTING.md`, `docs/UPLOAD-FROM-ANDROID.md`: aturan 1 mutlak dicantumkan. `VERSION` menjadi 1.6.12.

### Batasan yang diketahui
- Sidebar Actions menampilkan workflow lama selama repo di GitHub belum dibersihkan. Jalankan `bash kirim-ke-github.sh` (atau `bash scripts/satu-workflow.sh --repo Destian27/TERMUX-BOSSSTRAP`) satu kali.
- Token `gh` perlu izin `workflow` (kirim-ke-github.sh sudah memintanya) dan hak admin repo untuk menghapus riwayat run.
- Belum diuji terhadap GitHub sungguhan (tidak ada jaringan di tempat penyusunan).

## 1.6.11 — APK RILIS universal, Android 7 sampai 16 (20 Desember 2026)

Permintaan: dijadikan rilis, universal, Android 7 sampai 16 dengan ID com.destian.termux (Android 5/6 tidak diperlukan).

### Diubah
- `dtp-app/gradle.properties`: `minSdkVersion` tetap **24** (Android 7.0), sama dengan bootstrap `apt-android-7`. `targetSdkVersion` tetap 28 (Android 10+ masih boleh menjalankan program dari folder data aplikasi).
- `.github/workflows/build-dtp-apk.yml`: Gradle memakai **`assembleRelease`** (sebelumnya `assembleDebug`). APK universal, satu berkas berisi `arm64-v8a`, `armeabi-v7a`, `x86`, `x86_64`. Arsitektur bawaan menjadi `all`. Kunci tanda tangan wajib (tidak lagi diam-diam memakai test key).
- Bila build rilis ber-minify (R8) gagal, workflow mengulang otomatis dengan `TERMUX_MINIFY=0` (variabel baru di `app/build.gradle`) supaya APK rilis tetap jadi. `app/proguard-rules.pro` mempertahankan semua kelas `com.destian.termux.**`.
- Pemeriksaan baru: sidik jari sertifikat (dari variabel repo `DESTIAN_CERT_SHA256`, cadangan: kunci `destian-dtp` SHA-256 `03:E4:42:37:...:24:33`), `minSdk` = 24 dan semua ABI ada (`aapt2 dump badging`).
- Langkah **Publish GitHub Release** (input `buat_rilis`, bawaan aktif): APK diterbitkan sebagai Release, tidak bergantung pada kuota Artifact. Upload Artifact (bootstrap, APK, diagnosis) tidak lagi menggagalkan build bila kuota penuh.
- `paket_wajib_lengkap` bawaan menjadi **mati** karena arsitektur `all` dengan paket lengkap hampir pasti melewati batas 6 jam.

### Dipercepat (hasil APK sama)
- Checkout dangkal (`fetch-depth: 1`), artifact bootstrap tidak dikompres ulang (sudah `.zip`), Gradle memakai `--build-cache --parallel`, dan `~/.gradle/native` ikut di-cache. Bootstrap tetap diambil dari cache otomatis bila input dan skrip sama.

### Batasan yang diketahui
- Android 5 dan 6 tidak didukung (bootstrap `apt-android-7`, `minSdk` 24).
- Kunci tanda tangan berbeda dari kunci lama: APK sebelumnya (tanda tangan lain) harus di-uninstal dulu.
- Belum diuji build sungguhan di GitHub Actions (tidak ada Android SDK/jaringan di tempat penyusunan).

## 1.6.10 — Hanya satu workflow: Termux Destian DTP APK Sekali Jalan (20 Desember 2026)

Permintaan: di tab Actions hanya boleh ada **Termux Destian DTP APK Sekali Jalan**; workflow lain dihapus dan tidak muncul lagi.

### Dihapus
- `.github/workflows/termux-generator.yml` (Termux Destian Bootstrap Generator), `.github/workflows/build-termux-app.yml` (Termux Destian App Generator), `.github/workflows/project-checks.yml` (Project Checks), dan `.github/dependabot.yml` (sumber workflow \"Pembaruan Dependabot\"). `build-dtp-apk.yml` tidak diubah.

### Diubah
- `scripts/validate-project.py` dan `scripts/destian_doctor/scan.py`: daftar berkas wajib, penanda workflow, dan pemeriksaan opsi CLI jalur B tidak lagi merujuk ke workflow yang dihapus; pemeriksaan ID aplikasi bawaan kini membaca `build-dtp-apk.yml`.
- `scripts/destian_doctor/rules_ci.py`: teks saran menunjuk `build-dtp-apk.yml`.
- `tests/test-app-generator.sh` dan `tests/test_doctor.py`: langkah tes yang membaca workflow lama dihapus atau dialihkan ke `build-dtp-apk.yml`. `README.md` disesuaikan. `VERSION` menjadi 1.6.10.

### Batasan yang diketahui
- Karena `project-checks.yml` dihapus, tes tidak lagi berjalan otomatis di GitHub. Jalankan manual: `bash tests/test-kit.sh`.
- Folder `app-generator/` dan dokumen jalur A/B lama tetap ada sebagai arsip, tetapi tidak ada workflow yang memakainya.
- Menghapus file workflow TIDAK otomatis menghapus daftarnya di sidebar Actions bila workflow itu punya riwayat run; hapus riwayat run-nya di GitHub (lihat petunjuk).

## 1.6.9 — Notifikasi sesi memakai ikon aplikasi dan selalu menyala; versi aplikasi 1.0.1 (20 Desember 2026)

Permintaan: (1) notifikasi "TERMUX DTP — 1 session" memakai ikon aplikasi, bukan ikon ">_" generik; (2) notifikasi itu selalu menyala sampai pengguna mematikannya, supaya Termux tidak hilang atau ter-reset sendiri; (3) versi aplikasi menjadi 1.0.1.

### Diubah
- `ic_service_notification.xml`: ikon kecil notifikasi kini mengikuti logo aplikasi (jendela terminal dengan prompt ">_" dan penguin), putih saja karena Android hanya memakai kanal alfa; warna biru tetap dari `setColor()`. Berkas yang sama dipakai `RunCommandService`, jadi notifikasinya ikut berubah.
- `TermuxService.buildNotification()`: logo berwarna aplikasi (`R.mipmap.ic_launcher`) dipasang sebagai ikon besar lewat `setLargeIcon`. Di Android 8+ ikon peluncur berupa adaptive-icon XML yang tidak bisa didekode `BitmapFactory`, jadi digambar lewat `Drawable` ke `Canvas` (64dp), disimpan di `mIkonBesarNotifikasi`. Bila gagal dibuat, notifikasi tetap tampil dengan ikon kecil saja. Notifikasi juga diberi `FLAG_ONGOING_EVENT | FLAG_NO_CLEAR` (tidak bisa digeser atau hilang lewat "Hapus semua").
- `TermuxService.updateNotification()`: tidak lagi memanggil `requestStopService()` saat sesi, tugas, dan wake lock habis. Sebelumnya begitu sesi terakhir ditutup, layanan berhenti sendiri dan notifikasi hilang. Kini hanya tombol **Exit** (`ACTION_STOP_SERVICE`) yang mematikan layanan. Setelah Exit (`mWantsToStop`), metode ini tidak memposting notifikasi lagi, sebab sesi yang dimatikan masih memanggilnya setelah layanan keluar dari mode foreground.
- `TermuxService.onStartCommand()`: `START_NOT_STICKY` menjadi `START_STICKY`, sehingga bila Android mematikan layanan, sistem menghidupkannya lagi dan notifikasi kembali. Exit memakai `stopSelf()`, jadi layanan yang dimatikan pengguna tidak dihidupkan ulang. `runStartForeground()` dibungkus `try/catch (RuntimeException)` agar penolakan `startForeground()` dari latar belakang tidak membuat aplikasi crash.
- `app/build.gradle`: `versionName "1.0.1"`, `versionCode 10001` (sebelumnya `1.0.0` / `10000`). `README.md`, `docs/DTP-APK.md`, `dtp-app/README_DESTIAN.md`, dan `dtp-app/BUILD_RILIS_PLAY_STORE.md` disesuaikan. `VERSION` menjadi 1.6.9.

### Perilaku baru
- Menutup sesi terakhir menutup tampilan Termux, tetapi notifikasi tetap menyala ("0 sessions"). Mengetuknya membuka Termux dan membuat sesi baru. Untuk benar-benar keluar, tekan **Exit** di notifikasi.
- 1.0.1 menimpa 1.0.0 tanpa uninstal karena `versionCode` naik, selama APK ditandatangani kunci yang sama (workflow memakai keystore sendiri bila secret terisi).

### Tes
- Bentuk ikon dirender dari path yang sama dengan `rsvg-convert` pada 96, 72, dan 36 px untuk memastikan jendela terminal dan penguin tetap terbaca di ukuran notifikasi sebenarnya.
- `ic_service_notification.xml` lolos parser XML. `TermuxService.java` lolos parser `javac`: 0 kesalahan sintaks; semua kesalahan yang tersisa hanya simbol Android/AndroidX yang tidak ada karena SDK tidak terpasang di lingkungan penyusunan.

### Batasan yang diketahui
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.** Tampilan ikon kecil dan ikon besar di MIUI (ukuran, pemotongan sudut) belum dilihat di perangkat.
- `START_STICKY` hanya menghidupkan lagi layanan dan notifikasinya. Bila Android mematikan seluruh proses, sesi terminal yang sedang berjalan tetap hilang. Yang mencegahnya adalah proses tidak dimatikan sistem: di MIUI aktifkan **Mulai otomatis** dan atur Hemat baterai aplikasi ke **Tanpa pembatasan** (setelan perangkat, tidak bisa diatur dari aplikasi).
- Android 14 ke atas mengizinkan pengguna menggeser notifikasi layanan foreground walau bertanda ongoing; belum ada penanganan khusus untuk itu.

## 1.6.8 — Paket super lengkap jadi paket WAJIB bawaan build; dependensi yang gagal tidak lagi menghentikan seluruh build (20 Desember 2026)

Permintaan: paket yang tadinya diketik di input `additional_packages` (python, openssh, curl, tar, which, ca-certificates) harus menjadi paket **wajib** yang otomatis ikut setiap build, dibuat jauh lebih lengkap, dan build harus langsung jadi tanpa error.

### Ditambah
- `config/paket-wajib-inti.txt` (6 paket yang sudah terbukti terbangun) dan `config/paket-wajib.txt` (79 paket: git, gh, ttyd, rsync, wget, aria2, nmap, dnsutils, zip, zstd, vim, micro, tmux, htop, btop, fzf, ripgrep, fd, bat, zsh, jq, yq, sqlite, perl, ruby, lua54, cmake, ninja, binutils, autoconf/automake/libtool, proot-distro, rclone, dll). Semua nama dicocokkan dengan pohon `dtp-app/termux-packages`. Digabung dengan profil dan input, tanpa duplikat, maksimum 100.
- `scripts/build-bootstrap.sh`: membaca kedua daftar di semua profil (jalur A dan C). `TERMUX_MANDATORY_PACKAGES=on|off` (bawaan on), `TERMUX_MANDATORY_CORE_FILE`, `TERMUX_MANDATORY_FILE`. `build-info.json` mendapat `mandatory_packages_enabled`, `mandatory_core`, `mandatory_packages`.
- `scripts/skip_package.py`: perintah baca-saja `dependents` (siapa yang bergantung pada paket gagal) dan `closure`.
- Ringkasan run GitHub memuat jumlah paket wajib dan daftar paket yang dilewati.
- Input workflow `paket_wajib_lengkap` (bawaan aktif). Dimatikan = `TERMUX_MANDATORY_PACKAGES=core`: hanya paket inti, build jauh lebih cepat; dipakai bila run lengkap melewati batas waktu. Nilainya ikut kunci cache bootstrap.
- `build-apt-repo.sh`: penjaga batas waktu job (`DTP_JOB_DEADLINE`, diisi langkah baru "Set job time budget" = 340 dari 360 menit). Paket repo tidak dimulai bila sisa waktu < 10 menit, dan paket yang berjalan dipotong tepat sebelum batas, sehingga repo apt disusun dari paket yang SUDAH selesai, bukan hilang seluruhnya karena job dibatalkan.

### Diubah
- Urutan paket repo apt (setelah APK): `git openssh python proot-distro nodejs-lts`. `nodejs-lts` (paling berat) kini terakhir; sebelumnya pertama dan bisa menghabiskan waktu sebelum paket ringan dibangun.
- Mode lanjut-saat-error: paket **inti** tidak pernah dibuang (build berhenti dan dilaporkan). Bila yang gagal adalah **dependensi runtime** (mis. `krb5` untuk `dnsutils`), paket tambahan yang memerlukannya dibuang dan build dilanjutkan; sebelumnya seluruh build berhenti. Bila dependensi itu juga dibutuhkan paket inti atau bootstrap dasar, tetap berhenti. Pelepasan `BUILD_DEPENDS` yang ternyata belum cukup kini boleh dilanjutkan ke aturan dependensi runtime.
- `TERMUX_MAX_SKIPPED_PACKAGES` bawaan 10 menjadi 20 (daftar paket jauh lebih panjang).
- Kunci cache bootstrap (`hashFiles`) memuat kedua daftar wajib; mengubah daftar otomatis membangun ulang bootstrap.
- `kirim-ke-github.sh`: tidak lagi mengirim `additional_packages` (kecuali `EXTRA=...` diisi), dan memeriksa bahwa daftar wajib benar-benar ada di GitHub.
- Teks input `additional_packages` dan `continue_on_error` di `build-dtp-apk.yml`.
- `scripts/validate-project.py`: memeriksa token, duplikat, inti memuat python dan openssh, total paket maksimum 90 sebelum input, dan menolak paket berat (clang, rust, nodejs, golang, openjdk, ffmpeg, imagemagick) di daftar wajib.

### Tes
- `tests/test-kit.sh` bertambah 13 kelompok tes (104-116) dengan upstream palsu: urutan dan duplikat, batas 100, mode off, paket wajib yang gagal dibuang, dependensi runtime yang gagal, paket inti yang gagal menghentikan build, dependensi bersama paket inti, mode lanjut mati, dan `dependents`/`closure` pada rantai dependensi (alternatif `a | b`, versi, subpackage, `BUILD_DEPENDS`), mode `core`, penjaga waktu repo apt, dan urutan paket repo. Tes lama dijalankan dengan paket wajib dimatikan agar maksud aslinya tidak berubah.

### Batasan yang diketahui
- **Belum pernah dijalankan sebagai build sungguhan di GitHub Actions.** Tes memakai upstream palsu; nama paket diperiksa terhadap salinan pohon paket di dalam kit, sedangkan build memakai klon upstream saat itu.
- **Durasi tidak terukur.** Daftar wajib dikompilasi dari source. Perkiraan kasar beberapa jam, dan satu job dibatasi 360 menit; bila terlampaui, seluruh hasil build hilang (cache bootstrap hanya disimpan setelah selesai). Karena itu paket yang sangat berat (nodejs, golang, rust, clang, openjdk, ffmpeg, imagemagick, php, neovim) sengaja tidak diwajibkan.
- Paket wajib lengkap yang gagal dikeluarkan dari bootstrap, jadi "wajib" di sini berarti "selalu dicoba dan kegagalannya dilaporkan", bukan "dijamin ada". Yang dijamin hanya paket inti (bila gagal, build berhenti).
- Tiap paket yang dibuang memicu build ulang di Docker; apakah paket yang sudah selesai dipakai ulang ditentukan upstream dan belum diverifikasi.
- Bootstrap dan APK menjadi lebih besar; ukurannya belum diukur.

## 1.6.7 — Ikon kirim berupa panah; menu Atur Termux (potong perintah otomatis / tanpa potong) (20 Desember 2026)

Permintaan: (1) tombol kirim biru di bar input teks berupa panah, bukan pesawat kertas; (2) menu baru **Atur Termux** di Pengaturan dengan dua pilihan: potong perintah otomatis, atau tidak dipotong sama sekali tapi tidak error dan menyesuaikan perintah.

### Diubah
- `ic_enter_kirim.xml`: pesawat kertas menjadi panah ke atas putih (garis tebal berujung bulat). Warna biru dan bentuk tombol tidak diubah.
- Pengaturan -> **Atur Termux** (baru, di bawah Kinerja): pilihan "Perintah banyak baris" (`AturTermuxPreferencesFragment`, `atur_termux_preferences.xml`, kunci `atur_termux_mode_kirim`). Berlaku seketika untuk semua sesi, termasuk yang sudah berjalan.
  1. **Potong perintah otomatis** (bawaan): perilaku 1.4.3 tidak berubah. Tempel 2 sampai 16 baris dipotong per baris, tiap baris menunggu output sepi 150 ms (maksimum 1,5 dtk); Ctrl+C membatalkan sisanya.
  2. **Tidak dipotong, menyesuaikan perintah**: tidak ada pemotongan dan tidak ada pembagian per baris, berapa pun jumlah barisnya. Seluruh teks satu tulisan utuh. Yang disesuaikan hanya waktunya: bila proses baru saja mengeluarkan output atau menerima tulisan, tulisan menunggu sepi 150 ms (maksimum 1,5 dtk) lalu dikirim sekaligus; bila sudah sepi, langsung. Ctrl+C membatalkan tulisan yang masih menunggu. Bracketed paste tetap satu unit di kedua pilihan.
- `TerminalSession`: `setModeKirim`/`getModeKirim` (statis), `tempelUtuh`, `kirimTeksBanyakBaris`. `TermuxApplication` menerapkan pilihan tersimpan saat proses mulai. Kelas baru `com.destian.termux.app.aturtermux.ModeKirimPerintah`.
- Tombol kirim biru dan tombol kirim papan ketik: teks tanpa baris baru ditulis persis seperti sebelumnya. Teks yang memuat baris baru kini lewat `kirimTeksBanyakBaris` (ESC dan kode C1 dibuang, LF/CRLF menjadi CR seperti tempel di terminal, tanpa penanda bracketed paste) dan mengikuti pilihan di atas. Sebelumnya teks itu ditulis mentah dengan LF.

### Tes
- `docs/uji-simulasi/TempelSimulasi.java` (JVM, `TerminalSession` asli) bertambah 11 pemeriksaan: nilai pilihan asing, tanpa potong saat sepi (3 dan 40 baris sekaligus), tanpa potong saat sibuk (menunggu sepi lalu satu tulisan), Ctrl+C, kolom ketik di kedua pilihan, satu baris 100 KB. Semua lulus. **Uji mutasi**: mematikan cabang tanpa-potong membuat 5 pemeriksaan GAGAL.
- `ModeKirimPerintahTest` (baru, 5 tes, jalan di JVM dengan stub): enum, nilai bawaan, dan kecocokan dengan `atur_termux_preferences.xml`, `arrays.xml`, dan `root_preferences.xml`.
- Semua XML yang diubah dan 4 berkas Java app yang baru/diubah lolos pemeriksaan sintaks (parser XML dan parser Java).

### Batasan yang diketahui
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.** Tampilan ikon panah (ukuran dan ketebalan garis) belum dilihat di perangkat.
- "Menyesuaikan perintah" pada pilihan 2 diartikan sebagai penyesuaian WAKTU kirim. Pilihan itu tidak bisa menyelamatkan dialog yang meminta beberapa jawaban berurutan (mis. password diminta dua kali) bila ditempel sekaligus; untuk itu pakai pilihan 1.
- Batas 4095 karakter per baris pada program mode kanonik tetap ada di kernel pada kedua pilihan (lihat 1.4.3).

## 1.6.6 — Seluruh bootstrap dan paket memakai `com.destian.termux` (20 Desember 2026)

Permintaan: semua bootstrap dan bagian lain wajib memakai ID `com.destian.termux`.

### Temuan
- ID aplikasi, namespace, manifest, `TermuxConstants`, dan `TERMUX_APP__PACKAGE_NAME`/`TERMUX_APP__NAMESPACE` sudah `com.destian.termux`; bootstrap dibangun dengan prefix itu dan diverifikasi `verify-bootstrap.sh`.
- Resep dan tambalan upstream masih menulis prefix resmi secara harfiah (`/data/data/com.termux/...`) di ±77 berkas, antara lain `libandroid-wordexp/wordexp.c` (memanggil `.../usr/bin/sh`), tambalan `bazel`/`turbopack`/`apr`, dan berkas bawaan `libhdf5`. Di paket inti bootstrap (`dpkg`, `gawk`, `util-linux`, `openssh`) sisanya hanya komentar atau uraian tambalan.

### Perubahan
- `scripts/patch-destian-upstream.py`: fungsi `patch_literal_prefix` mengganti `/data/data/com.termux` menjadi `/data/data/com.destian.termux` pada berkas teks UTF-8 di `packages/`, `x11-packages/`, `root-packages/`, dan `scripts/` hasil clone (metode yang sama dengan `replace_termux_name` di `app-generator`, tetapi hanya bentuk path). Jumlah baris tiap berkas tidak berubah, `build.sh` yang sintaksnya rusak dikembalikan, dan langkah ini tidak pernah menggagalkan build.
- Sengaja tidak diubah: `scripts/properties.sh` (nilai `TERMUX_REPO_APP__*` tetap milik repo resmi), ID plugin resmi (`com.termux.api`, `com.termux.x11`, `com.termux.termuxam`), koordinat Maven `com.termux:termux-am-library`, `import com.termux.am.Am`, pembanding `ext.idResmiTermux`, dan `disabled-packages/`.
- `dtp-app/termux-packages` (salinan snapshot) diproses dengan fungsi yang sama: 528 kemunculan di 77 berkas.
- `tests/test-kit.sh` (tes 95-99) dan `scripts/validate-project.py` (penanda baru) mencakup perilaku ini.

## 1.6.5 — Perbaikan `docbook-xml` (404) dan mode tetap jalan saat error (20 Desember 2026)

Berdasarkan log run **Bootstrap + APK TERMUX DTP** (repo Destian27/TERMUX-BOSSSTRAP, aarch64, profil `minimal`, ref `infra-improvs`).

### Penyebab kegagalan
- Build 28+ paket berjalan ±2 jam, lalu `apt` gagal karena dependensi build `docbook-xml` mengunduh `https://docbook.org/xml/4.1.2/docbkx412.zip` dan dijawab **HTTP 404** tiga kali. Alamat itu sudah dipindah DocBook ke `archive.docbook.org`.
- Override URL lama tidak menangkapnya: resep `docbook-xml` mengunduh lewat `termux_download` di dalam fungsi, bukan satu `TERMUX_PKG_SRCURL`.
- Pesan akhir upstream menyebut paket `apt`, padahal pelakunya `docbook-xml` (paket yang sedang dibangun saat gagal).

### Perbaikan
- `config/recipe-patches.txt` + `scripts/recipe_patches.py` (baru): mengganti `docbook.org/xml/` menjadi `archive.docbook.org/xml/` di resep hasil clone. Hash resep tidak diubah, jadi isi arsip tetap diperiksa upstream.
- Mode tetap jalan (`TERMUX_CONTINUE_ON_ERROR`, bawaan `true`, input workflow `continue_on_error`): saat sebuah paket gagal, pelaku sebenarnya dicari dari log, lalu
  1. paket tambahan yang gagal dibuang dari daftar bootstrap;
  2. paket yang hanya dependensi build dilepas dari `TERMUX_PKG_BUILD_DEPENDS` (`scripts/skip_package.py`);
  3. dependensi runtime tidak dilewati diam-diam (bootstrap bisa rusak), build berhenti dengan penyebab jelas.
  Lalu build dilanjutkan tanpa menambah hitungan percobaan. Batas `TERMUX_MAX_SKIPPED_PACKAGES` (10).
- Yang dilewati dicatat di `dist/skipped-packages.txt`, `build-info.json` (`skipped_packages`, `recipe_patches`), dan peringatan `::warning::` di halaman run.
- Belum diuji di GitHub Actions sungguhan. Alamat `archive.docbook.org` tidak bisa dicek dari lingkungan ini; bila hash berbeda, upstream menolaknya dan mode tetap jalan melepas `docbook-xml` dari `apt`.

## 1.6.4 — Unduh log mentah dan ringkasan error (15 Desember 2026)

- Artifact `log-mentah-<run>`: semua log langkah dan log build, juga saat run gagal.
- `RINGKASAN-ERROR-<run>.txt` diunggah tanpa zip: penyebab, baris error, dan 150 baris terakhir.
- Halaman Ringkasan run memuat tautan unduh APK, log, diagnosis, dan bootstrap.
- Perbaikan kesalahan 1.6.3: `dist/*.log` dan `failure-summary.txt` tidak terunggah bila bootstrap gagal.
- Belum diuji di GitHub Actions sungguhan.

## 1.6.3 — Build APK lebih cepat; waktu sesi di daftar sesi (14 Desember 2026)

- Bootstrap disimpan ke cache GitHub Actions dan dipakai ulang otomatis bila input, skrip bootstrap, dan commit upstream sama. Input baru `rebuild_bootstrap` memaksa bangun ulang. Cache yang tidak diakses 7 hari dihapus GitHub.
- APK diunggah sebelum paket repo (`nodejs-lts`, `git`, dst.) dibangun. Tahap itu pindah ke `scripts/build-apt-repo.sh`.
- Cache Gradle; artifact APK diunggah tanpa kompresi ulang.
- Daftar sesi: tanggal, jam, dan lama tiap sesi; tinggi baris mengikuti isi; bilah geser selalu terlihat. Batas 10 sesi dan On/Off sudah ada sejak sebelumnya.
- Belum diuji: build sungguhan di GitHub Actions (termasuk cache), kompilasi Gradle, dan tampilan di HP.

## 1.6.2 — Pin SWIG diperbaiki (14 Desember 2026)

- Run 22 gagal dengan error `$function` yang sama karena repo GitHub masih memakai kit 1.6.0 (tidak ada baris `[PATCH] libunbound` di log, tidak ada langkah "Verify APK embeds the built bootstrap").
- Pin kit 1.6.1 (`swig<4.5`) keliru: `$function` sudah dihapus sejak SWIG 4.4.0. Sekarang `swig~=4.3.0`; penggantian `$function` -> `$action` tetap ada.
- `kirim-ke-github.sh`: mengirim kit ke repo, memeriksa hasil kiriman, lalu menjalankan workflow.
- Belum diuji: build sungguhan di GitHub Actions.

## 1.6.1 — Perbaikan gagal build `libunbound` (SWIG 4.5.1) dan bootstrap buatan sendiri yang tertimpa bootstrap resmi oleh Gradle

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** nomor 20, 12 Desember 2026 (kit 1.6.0, aarch64, ref `infra-improvs`, profile `minimal`, paket tambahan `python,openssh,curl,tar,which,ca-certificates`), dan audit nama package `com.destian.termux` di seluruh proyek. Run 20 gagal setelah ±44 menit; run-run sebelumnya dengan resep yang sama hijau, jadi yang berubah bukan paket tambahan.

### 1. Run 20 gagal di `libunbound`, bukan karena paket tambahan

```
Collecting swig
Successfully installed swig-4.5.1
libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '$function'
[*] Building 'gpgv' exited with exit code 2
```

Yang dibuktikan log: `gpgv` adalah subpackage `gnupg` (dibutuhkan `apt`), dan urutan dependensinya memuat `libunbound` tepat sebelum `libgnutls`. Resep `libunbound` memasang `swig` lewat pip tanpa batas versi (`TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"`), jadi mendapat rilis terbaru di PyPI (4.5.1), dan berkas hasil SWIG `libunbound_wrap.c` berisi `$function` mentah. Karena `apt` butuh `gpgv`, **semua profile** terkena, dengan atau tanpa paket tambahan. Dugaan mekanismenya (tidak terlihat di log, dan tidak bisa diuji tanpa SWIG 4.5): SWIG 4.5 tidak lagi mengisi `$function` pada blok `%exception`, padahal `$action` adalah penulisan resmi yang selalu didukung. Karena itu perbaikannya dua lapis, dan masing-masing cukup:

### Diubah
- **`scripts/patch-destian-upstream.py`**: fungsi baru `patch_libunbound_swig`. (1) Token `swig` polos di `TERMUX_PKG_PYTHON_{CROSS,COMMON}_BUILD_DEPS` resep `libunbound` (dan `unbound` bila ada) menjadi `'swig<4.5'`: batas atas, jadi pip tetap memilih rilis terbaru di bawah 4.5. (2) `termux_step_post_get_source` mengganti `$function` menjadi `$action` di `libunbound/python/*.i`. Tambalan TIDAK pernah menggagalkan build: resep yang bentuknya tak dikenali dibiarkan (satu baris `-> dilewati`), fungsi `termux_step_post_get_source` milik resep tidak pernah ditimpa, batas versi milik resep (`swig>=4.2`) tidak disentuh, dan hasilnya diperiksa `bash -n` (rusak = resep asli dipertahankan). Tambalan idempoten. Log mencatat dua baris `[PATCH] libunbound: ...`.
- **`scripts/build-bootstrap.sh`**: ringkasan kegagalan (`failure-summary.txt`) mengenali pola ini: menyebut paket `libunbound`, versi SWIG dari log, bahwa ini bukan masalah jaringan/NDK/paket tambahan, dan menunjuk skrip tambalan. Dulu hanya kalimat umum "Cari Failed to build package".

### 2. Gradle menimpa bootstrap buatan sendiri dengan bootstrap resmi (ditemukan lewat audit nama package)

`dtp-app/app/build.gradle` membandingkan ID aplikasi dengan ID **resmi** Termux untuk memutuskan apakah bootstrap resmi boleh diunduh. Pada kit 1.6.0 pembanding itu ikut terganti saat penggantian massal `com.termux` -> `com.destian.termux`:

```
if (project.ext.idAplikasi != "com.destian.termux") {   // dulu: != "com.termux"
```

Karena `idAplikasi` memang `com.destian.termux`, cabang "bootstrap buatan sendiri, jangan diunduh" dilewati. Gradle lalu membandingkan SHA-256 bootstrap buatan workflow dengan checksum bootstrap resmi (pasti beda), **menghapus** bootstrap buatan sendiri, mengunduh bootstrap resmi berprefix `/data/data/com.termux/`, dan menaruhnya di APK. Build tetap hijau. Hasilnya app gagal jalan dengan `exec(".../usr/bin/login"): No such file or directory`: gejala itu cukup dijelaskan oleh bug ini; apakah ini satu-satunya penyebab gejala yang pernah terlihat sebelumnya tidak bisa dipastikan dari log run 20 (build berhenti sebelum Gradle). Task `clean` terbalik juga (menghapus bootstrap buatan sendiri untuk ID kita).

### Diubah
- **`dtp-app/app/build.gradle`**: konstanta baru `ext.idResmiTermux = "com.termux"`; `downloadBootstrap` memakai `project.ext.idAplikasi != project.ext.idResmiTermux` dan `clean` memakai `==` terhadap konstanta yang sama. ID aplikasi tetap `com.destian.termux`.
- **`.github/workflows/build-dtp-apk.yml`**: langkah baru **Verify APK embeds the built bootstrap** (sesudah Gradle, sebelum APK dikumpulkan) menjalankan `scripts/verify-apk-bootstrap.py`: membongkar `libtermux-bootstrap.so` di APK dan membandingkan isinya (nama, CRC32, ukuran tiap berkas) dengan `dist/bootstrap-<arch>.zip`. Tidak sama = langkah gagal dan APK tidak dikumpulkan. Ini memeriksa ISI APK, jadi kesalahan sejenis tertangkap walau penyebabnya bukan di `build.gradle`. Log `apk-bootstrap.log` ikut dibaca Destian Doctor.
- **`scripts/verify-bootstrap.sh`**: dulu prefix lama `/data/data/com.termux/` hanya diperingatkan. Sekarang GAGAL bila ada di berkas inti (`SYMLINKS.txt`, `bin/bash`, `bin/login`, `bin/apt`, `bin/dpkg`, `bin/pkg`, `etc/profile`, `etc/bash.bashrc`, `etc/apt/*`, `lib/libtermux-exec*`, `lib/libapt-pkg*`), dan GAGAL bila tidak ada satu pun berkas yang memuat prefix `/data/data/<ID>/` (ID dari `EXPECTED_APP_PACKAGE`, bawaan `com.destian.termux`; dua alur pemanggil sudah meneruskannya). Sebutan di dokumentasi/man page tetap hanya peringatan, supaya sebutan tak berbahaya tidak menggagalkan build berjam-jam.
- Nama package lama yang tersisa di source dan dokumen: komentar `TermuxConstants`/`TermuxFileUtils`, `termux-shared/LICENSE.md`, `dtp-app/docs/uji-simulasi/README.txt` (perintah `javac` dan nama kelas tes), `README_DESTIAN.md`, `CATATAN_PERBAIKAN.md` dikoreksi. Tiga komentar URL upstream yang ikut terganti berlebihan (jadi tautan rusak) dikembalikan. Riwayat (entri changelog lama) tidak diubah.

### Yang sengaja TIDAK diubah
- `TERMUX_REPO_*` di `scripts/properties.sh` upstream tetap `com.termux`: itu identitas repo paket RESMI. Mengubahnya membuat upstream mengunduh paket resmi berprefix salah. Baris log `Ignoring -i option to download dependencies since repo package name (com.termux) does not equal app package name (com.destian.termux)` normal: artinya semua paket dibangun dari source untuk `com.destian.termux`.
- `import com.termux.am.Am;` dan `com.termux:termux-am-library`: pustaka pihak ketiga, paket Java-nya bukan milik aplikasi ini.
- Plugin resmi `com.termux.*` (Termux:API, Boot, ...): APK terpisah dan tidak dibangun di sini.
- `dtp-app/termux-packages`: salinan upstream tanpa perubahan (selain nilai package di `properties.sh`); build GitHub Actions memakai clone baru, bukan salinan ini.

### Ditambahkan
- **`scripts/verify-apk-bootstrap.py`** (lihat di atas).
- **Destian Doctor** (aturan 182 -> 186): **DTP-032** (libunbound/SWIG `$function`, penyebab utama, mengalahkan aturan kompiler umum), **DTP-033** (APK memuat bootstrap berbeda dari bootstrap buatan workflow), **DTP-034** (bootstrap bukan untuk `com.destian.termux`: prefix lama di berkas inti atau prefix baru tidak ada), dan aturan statis **PRJ-GRADLE-001** (`scan` menunjuk pembanding ID resmi yang salah di `build.gradle`, lengkap dengan nomor baris).
- **`scripts/validate-project.py`**: pembanding `idAplikasi` di Gradle harus `project.ext.idResmiTermux` (tepat dua); sisa `com.termux`/`com/termux`/`Java_com_termux` di `dtp-app/{app,terminal-emulator,terminal-view,termux-shared}/src` dan file Gradle harus nol, kecuali `import com.termux.am.Am;`, `com.termux:termux-am-library`, dan `ext.idResmiTermux` (URL diabaikan); entri `config/removed-files.txt` tidak boleh berkas yang dikirim kit; penanda tambalan SWIG, gerbang bootstrap, dan langkah verifikasi APK wajib ada.

### Dokumen
- `docs/TROUBLESHOOTING.md`: dua bagian baru, "`use of undeclared identifier '$function'` di `libunbound_wrap.c`" dan "Build hijau tetapi app gagal jalan (`exec ... login: No such file or directory`)".
- `docs/ERROR-CATALOG.md` dibuat ulang; `README.md` dan `docs/ERROR-DETECTOR.md` memakai jumlah aturan yang benar.

### Tes
- `tests/test-kit.sh` 75-94 (sebelumnya sampai 74): 75-76 tambalan lewat alur `build-bootstrap.sh` dan ringkasan kegagalan pola run 20 (stub `swig_function`); 77-83 skrip tambalan langsung (resep bentuk asli, idempoten, fungsi sudah ada, satu baris, batas milik resep, sintaks rusak, tanpa libunbound), termasuk menjalankan hook pada source palsu; 84-89 gerbang prefix bootstrap; 90-94 `verify-apk-bootstrap.py` (identik, bootstrap resmi, arsitektur hilang, tanpa APK, salah ID). Tes dicoba terhadap skrip lama dan GAGAL di 75, jadi benar-benar menjaga perbaikannya.
- `tests/test_doctor.py`: kelas baru `SwigLibunboundTests` (fixture `gha-swig-libunbound-run20.log`, kutipan nyata log run 20), `ApkBootstrapAndPrefixRuleTests`, `GradleOfficialIdScanTests`. Jumlah tes Doctor 116 -> 130.
- Belum diuji: build sungguhan di GitHub Actions (SWIG PyPI tidak dapat diunduh di lingkungan pengujian, jadi hook `$function` -> `$action` diuji pada source palsu, bukan dengan SWIG 4.5 asli), kompilasi Gradle, dan pemasangan APK di HP.

## 1.6.0

- Akar masalah apt/dpkg hilang: `--android10` membuat bootstrap format apk. Default sekarang `false`, dan `true` ditolak.
- Repo apt sendiri untuk `com.destian.termux` lewat GitHub Pages; `pkg` tidak lagi memilih mirror resmi.
- Namespace Java dipindah dari `com.termux` ke `com.destian.termux` (nama kelas di TermuxConstants sebelumnya tidak cocok dengan kelas asli).
- `verify-bootstrap.sh` mewajibkan apt, dpkg, pkg, dan sources.list non-resmi.
- Wajib: aktifkan Pages (Settings > Pages > Source: GitHub Actions) dan uninstall APK lama sebelum memasang yang baru.

## 1.5.4 — Skip subpackage dimatikan otomatis bila ada paket tambahan: perbaikan gagal `No deb file found for package 'ncurses-ui-libs'` pada run 16

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 11 Desember 2026 (run 16, aarch64, ref `infra-improvs`, kit 1.5.3, profile `minimal`, paket tambahan `python,openssh,curl,tar,which,ca-certificates`, Skip unneeded subpackages aktif). Build berjalan ±43 menit dan **semua paket sukses dibangun** (`python`, `openssh`, `which`, `ca-certificates` masing-masing `exited with exit code 0`), lalu perakitan bootstrap berhenti:

```
[*] python dependencies: gdbm libandroid-posix-semaphore ... ncurses ncurses-ui-libs openssl readline zlib
No deb file found for package 'ncurses-ui-libs'
```

Penyebab (dibuktikan dari log): di awal build `ncurses` dibangun untuk `bash` dengan `--no-build-unneeded-subpackages`, sehingga upstream mencatat `Not building subpackage "ncurses-ui-libs" of package "ncurses" since its not a dependency of parent package`. Saat `python` (paket tambahan yang membutuhkan `ncurses-ui-libs`) menyusul, `ncurses` sudah berstatus `built - skipping`, jadi subpackage itu tidak pernah dibuat. Bukan jaringan, bukan NDK, dan bukan paket tambahan yang rusak. Kegagalan terjadi tepat saat dependensi `python` diperiksa; kit tetap mempertahankan skip untuk bootstrap dasar + `7zip` (bawaan profile `minimal`, konfigurasi tercepat) dan memilih jalur aman untuk selainnya.

Destian Doctor 1.5.3 juga menyesatkan: penyebab utama yang ditunjuk adalah `itcl4.2.4/configure: line 9259: -I...: No such file or directory` (SHL-012), pesan kosmetik paket `tcl` yang tidak menghentikan build. Ringkasan kegagalan kit hanya berkata "Cari `Failed to build package`", padahal tidak ada paket yang gagal dibangun.

### Diubah
- **`scripts/build-bootstrap.sh`**: `--no-build-unneeded-subpackages` tidak lagi dikirim ke upstream bila daftar paket (profile + `TERMUX_EXTRA_PACKAGES`) memuat paket selain `7zip`. Awal log mencatat `Skip subpackage tak terpakai: false (dimatikan otomatis; diminta: true)` dan baris `Alasan:` berisi paket pemicunya. Daftar paket tambahan diteruskan utuh dan tidak perlu diubah pengguna. Profile `minimal` tanpa tambahan tetap memakai skip (build tercepat). Nilai `false` yang diminta pengguna sendiri tidak dilabeli "dimatikan otomatis".
- `build-info.json`: `skip_unneeded_subpackages` kini nilai EFEKTIF; kunci baru `skip_unneeded_subpackages_requested` menyimpan nilai yang diminta.
- **Ringkasan kegagalan** (`failure-summary.txt`): kegagalan `No deb file found for package 'X'` kini punya penyebab sendiri (bukan lagi kalimat umum). Bila skip masih aktif, tindakannya mematikan opsi itu; bila sudah mati, tindakannya menunjuk paket induk subpackage tersebut. Build tidak diulang (bukan kegagalan jaringan).
- Teks input workflow `skip_unneeded_subpackages` (`build-dtp-apk.yml`, `termux-generator.yml`) menjelaskan perilaku otomatis; input `additional_packages` di `build-dtp-apk.yml` memberi contoh dan menyebut `curl` dan `tar` sudah ada di bootstrap dasar.

### Ditambahkan
- **Destian Doctor DTP-030** (error, penyebab, keyakinan tinggi): `No deb file found for package '<paket>'`, dengan langkah mematikan skip subpackage dan menunjuk baris bukti `Not building subpackage` di `build.log`.
- **Destian Doctor DTP-031** (info, catatan): pesan `pkgs/itcl*/configure: line N: -I...: No such file or directory` dikenali sebagai pesan kosmetik `tcl`, sehingga tidak lagi bersaing sebagai penyebab utama (SHL-012). Polanya sengaja sempit (hanya `pkgs/itcl*`): `No such file or directory` lain tetap dilaporkan SHL-012. `docs/ERROR-CATALOG.md` dibuat ulang (180 -> 182 aturan).

### Dokumen
- `docs/TROUBLESHOOTING.md`: bagian baru "`No deb file found for package 'ncurses-ui-libs'` (semua paket sukses, gagal di perakitan)" dengan kutipan run 16 dan cara memperbaikinya di kit lama maupun baru.
- `docs/BUILD-DETAILS.md` (Subpackage opsional), `docs/PACKAGES.md` (paket yang sudah ada di bootstrap dasar), `docs/DTP-APK.md`, dan `README.md` menjelaskan perilaku otomatis.

### Tes
- `tests/test-kit.sh` 67-74 (stub upstream kini mencatat argumennya ke `FAKE_ARGS_LOG`): `minimal` murni tetap mengirim flag; input persis run 16 tidak mengirimnya, log dan `build-info.json` mencatat alasan serta nilai diminta/efektif; satu paket tambahan apa pun (nilai `TRUE` huruf besar) cukup; profile `standard` terdampak; `false` dari pengguna tidak dilabeli otomatis; `--validate-only` menampilkan keputusan yang sama; dua tes ringkasan kegagalan (skip aktif vs sudah mati) dengan mode stub baru `missing_deb`.
- `tests/test_doctor.py`: kelas baru `MissingSubpackageDebTests` (7 tes) dengan fixture `tests/fixtures/doctor/gha-missing-deb-run16.log` (kutipan nyata log run 16). Jumlah tes Doctor 109 -> 116.
- **Bukti tes menangkap bug**: terhadap `build-bootstrap.sh` 1.5.3 yang asli, tes 68 gagal (flag tetap dikirim untuk input run 16) sedangkan tes 67 lulus; terhadap Doctor 1.5.3 yang asli, 4 dari 7 tes baru gagal (3 lainnya menjaga kasus lain tidak ikut berubah). Terhadap 1.5.4 semuanya lulus.
- Analisis log run 16 yang asli (16 MB): Doctor 1.5.3 menunjuk SHL-012 (itcl), Doctor 1.5.4 menunjuk DTP-030 `ncurses-ui-libs`.

### Batasan yang diketahui
- **Belum dijalankan di GitHub Actions.** Perbaikannya dibuktikan lewat tes lokal dengan upstream palsu dan log nyata run 16, bukan lewat build sungguhan (±45-60 menit, butuh Docker dan jaringan). Pesan upstream `Not building subpackage ...` hanya muncul bila opsi skip aktif, jadi dengan skip mati subpackage tidak lagi dilewati; tetapi build penuh dengan `python`, `openssh`, dan `which` tanpa skip belum pernah dijalankan sampai selesai di kit ini.
- Daftar "aman dengan skip" hanya berisi `7zip` (bawaan profile `minimal`). Itu sengaja konservatif: paket lain mungkin juga aman, tetapi tidak ada buktinya, dan kecepatan yang hilang karena subpackage ikut dibangun kecil dibanding risiko membuang satu build penuh (±45-60 menit).
- `shellcheck` dan `ruby` tidak tersedia di lingkungan penyusunan: perubahan skrip hanya diperiksa `bash -n` dan dijalankan oleh tes; YAML diperiksa dengan PyYAML. `project-checks.yml` yang akan menjalankan `shellcheck` pertama kali.

## 1.5.3 — Berkas sisa versi lama dihapus sebelum build: perbaikan gagal kompilasi `AnimasiLatarView.java` pada run 13

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 10 Desember 2026 (run 13, aarch64, ref `infra-improvs`, kit 1.5.2, commit `cf7c44c`). Perbaikan 1.5.2 berhasil: override `dos2unix` 7.5.2 -> 7.5.7 terpasang, bootstrap aarch64 selesai (±55 menit) dan artifact `dtp-bootstrap` terunggah, SDK/NDK terpasang. Yang gagal sekarang langkah `Build APK with Gradle` (1 menit 28 detik), dengan satu-satunya error kompilasi:

```
.../dtp-app/app/src/main/java/com/termux/app/tampilan/AnimasiLatarView.java:841: error: cannot find symbol
        if (mTeksMemuat == null) mTeksMemuat = getResources().getString(R.string.animasi_memuat);
  symbol:   variable animasi_memuat
  location: class string
```

Penyebab: bukan kode kit 1.5.2. `AnimasiLatar.java` dan `AnimasiLatarView.java` sudah DIHAPUS dari kit sejak 1.4.0 bersama string `animasi_memuat`, dan zip 1.5.2 memang tidak memuat keduanya. Tetapi kode dikirim ke repo dengan menimpa berkas dari zip, jadi berkas yang hilang dari zip tidak ikut terhapus di repo. `AnimasiLatarView.java` masih ada di commit yang di-checkout, ikut dikompilasi, dan menunjuk string yang sudah tidak ada. Tidak ada kelas lain yang memakainya (pencarian `AnimasiLatar` di source 1.5.2: nol hasil di Java, XML, dan Gradle), dan modul `terminal-emulator`, `terminal-view`, serta `termux-shared` terkompilasi tanpa error, jadi hanya itu masalah kompilasinya. Baru terlihat sekarang karena run yang tercatat di CHANGELOG sebelumnya berhenti sebelum kompilasi Java (run 7: konfigurasi Gradle, run 9: SDK, run 12: bootstrap).

### Ditambahkan
- **Langkah `Remove stale files`** di `build-dtp-apk.yml`, langsung sesudah `Checkout project`: sebelum bootstrap (±55 menit) dan sebelum Gradle, juga pada mode pakai ulang bootstrap. Keluarannya disimpan di `prune.log` dan ikut artifact diagnosis.
- `scripts/prune-removed-files.sh`: menghapus setiap berkas di `config/removed-files.txt` dari pohon kerja bila ada; yang tidak ada dilewati. **Fail-closed**: satu entri tidak sah (jalur absolut, `..`, di luar `dtp-app/`, pola `* ? [ ]`, garis miring terbalik, folder) atau berbahaya (folder induk keluar dari repo lewat tautan simbolik, entri ternyata folder) = tidak ada yang dihapus dan kode keluar 1. Hanya berkas yang dihapus; pada tautan simbolik yang dihapus tautannya, bukan targetnya. Opsi `--dry-run`, `--root`, `--list`. Di GitHub Actions menulis peringatan bahwa berkas itu masih ada di repo.
- `config/removed-files.txt`: daftar berkas yang sudah dihapus dari `dtp-app/` di kit. Isi awal: `AnimasiLatar.java` dan `AnimasiLatarView.java`. Aturan penulisan ada di kepala berkas itu.
- `scripts/validate-project.py`: dua berkas baru wajib ada, `build-dtp-apk.yml` wajib memanggil skrip itu SEBELUM `Build bootstrap archives` dan `Build APK with Gradle`, dan tiap entri `config/removed-files.txt` diperiksa dengan aturan yang sama dengan skripnya. `project-checks.yml` ikut memeriksa skrip baru dengan `bash -n` dan `shellcheck`.

### Diubah
- **Destian Doctor, GRD-008**: `cannot find symbol` yang menyebut resource Android (`symbol: variable X` + `location: class string/id/layout/...`) kini disebut apa adanya (`R.string.X tidak ditemukan`), dan saran pertamanya memeriksa apakah berkasnya masih ada di kit (bila tidak, itu berkas sisa) lengkap dengan perintah `git rm <jalur>` dan petunjuk mencatatnya di `config/removed-files.txt`. Sebelumnya hanya muncul "cannot find symbol" dan saran memeriksa penggantian nama jalur B, yang menyesatkan di kasus ini. Pencocokan peka huruf besar-kecil (`location: class String` = `java.lang.String` tidak dianggap resource). Aturan ini kini membaca 4 baris sesudah error (sebelumnya 2) supaya `symbol:` dan `location:` ikut terbaca dan tampil di cuplikan laporan. Tidak ada ID aturan baru; `docs/ERROR-CATALOG.md` tidak berubah.

### Dokumen
- `docs/TROUBLESHOOTING.md`: bagian baru "`cannot find symbol` / `R.string.xxx` di berkas yang sudah dihapus dari kit" dengan kutipan run 13, cara menambah entri, cara membersihkan repo, dan ID run 13 untuk memakai ulang bootstrap.
- `docs/DTP-APK.md`: bagian baru "Berkas yang dihapus dari kit".

### Tes
- `tests/test-kit.sh` 58-66: daftar sah (komentar, baris kosong, CRLF, spasi, komentar di akhir baris), jalan ulang (idempoten), `--dry-run`, 12 jenis entri tidak sah (masing-masing = tidak ada yang dihapus), entri folder, folder induk berupa tautan simbolik ke luar repo (berkas di luar tetap utuh), tautan simbolik ke berkas (target tetap utuh), daftar tidak ada / opsi tidak dikenal, dan daftar bawaan kit yang menghapus `AnimasiLatarView.java` tetapi tidak `LatarTerminal.java`.
- `tests/test_doctor.py`: kelas baru `StaleResourceCompileTests` (7 tes) dengan fixture `tests/fixtures/doctor/gha-gradle-stale-resource-run13.log` (kutipan nyata log run 13). Jumlah tes Doctor 102 -> 109.
- **Bukti tes menangkap bug**: terhadap Doctor 1.5.2 yang asli, 4 dari 7 tes baru gagal (3 lainnya menjaga agar kasus lain tidak ikut berubah); terhadap 1.5.3 semuanya lulus. `validate-project.py` baru menolak workflow 1.5.2 (tanpa langkah penghapus) dengan 3 pesan.
- Seluruh pemeriksaan `project-checks.yml` dijalankan lokal terhadap salinan kerja kit ini: `bash -n` semua skrip, YAML (ruby), `py_compile`, `validate-project.py`, kelima smoke test (`test-kit`, `test-app-generator`, `test-doctor` 109 tes, `test-android-sdk`, `test-alat-web`), dan `destian-doctor scan`: semuanya lulus (kecuali `shellcheck`, lihat batasan di bawah).
- Gladi bersih skenario run 13: pohon kit 1.5.3 + `AnimasiLatar.java` dan `AnimasiLatarView.java` sisa (yang kedua berisi `R.string.animasi_memuat`), lalu isi langkah `Remove stale files` dijalankan persis dengan shell GitHub (`bash -eo pipefail`): kedua berkas terhapus, `LatarTerminal.java` utuh, tidak ada lagi referensi `animasi_memuat` di Java, `prune.log` tertulis, kode keluar 0.

### Batasan yang diketahui
- **Belum dijalankan di GitHub Actions.** Skrip, langkah workflow, dan hint Doctor dibuktikan lewat tes lokal dan kutipan nyata log run 13, bukan lewat run sungguhan. `shellcheck` tidak tersedia di lingkungan penyusunan: skrip baru dan tambahan `tests/test-kit.sh` hanya diperiksa `bash -n` dan dijalankan oleh tes; `project-checks.yml` yang akan menjalankan `shellcheck`-nya pertama kali.
- `config/removed-files.txt` hanya memuat berkas yang tercatat dihapus (dua berkas animasi, kit 1.4.0). Sisa lain di repo yang tidak tercatat tidak ditemukan otomatis; bila ada yang merusak build, Doctor (GRD-008) menunjuk berkas dan langkahnya sama. Kit tidak bisa melihat isi repo GitHub dari luar, jadi tidak ada pemeriksaan "berkas di repo yang tidak ada di zip".
- Berkas sisa TETAP ada di repo: yang dibersihkan hanya pohon kerja runner pada tiap build. Cara membersihkan repo ada di `docs/TROUBLESHOOTING.md`; akar masalahnya (skrip kirim yang hanya menimpa berkas) ada di luar kit.

## 1.5.2 — Sumber yang dialihkan ke halaman web (HTTP 200) kini dikenali sebagai mati: perbaikan gagal unduh `dos2unix` pada run 12

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 9-10 Desember 2026 (run 12, aarch64, ref `infra-improvs`, kit 1.5.1). Build berhenti di paket `dos2unix` setelah ±40 menit:

```
Downloading https://waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz
100   162  100   162 ...
100   138  100   138 ...
100 12477  100 12477 ...
Wrong checksum for https://waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz
Expected: 264742446608442eb48f96c20af6da303cb3a92b364e72cb7e24f88239c4bf3a
Actual:   b900ed9a92ef9b2548a6ac708ec81f724c59f2c089ed90f8e39a4e1287b28c1f
```

Penyebab: pada 5 Desember alamat itu menjawab 404 dan override dari 1.3.4 mengganti `dos2unix` 7.5.2 dengan 7.5.7 (run 6, 6 Desember, berhasil). Pada 9 Desember alamat lama itu tidak lagi menjawab 404: curl mengikuti dua pengalihan kecil (162 dan 138 byte) lalu menerima badan 12.477 byte dengan HTTP 200. Pemeriksaan sebelum build di `scripts/source_url_overrides.py` menganggap "HTTP 200" = "sumber masih bisa diunduh", jadi override tidak dipasang (log baris `Override URL tidak dipasang untuk dos2unix: sumber di resep masih bisa diunduh (...; checksum arsip berbeda dari resep ...)`), dan build mati di paket itu. Ringkasan kegagalan kit dan Destian Doctor (DTP-027) lalu menyarankan "jalankan ulang sekali" / "isi arsip di server sumber berubah", yang keliru: server menjawab hal yang sama setiap kali.

### Diperbaiki
- **Sumber yang menjawab HTTP 200 tetapi isinya bukan arsip dianggap mati** (`scripts/source_url_overrides.py`, fungsi baru `probe_info`). Syaratnya SEMUA terpenuhi: URL berakhiran arsip (`.tar.gz`, `.tgz`, `.tar.xz`, `.txz`, `.tar.bz2`, `.tbz2`, `.tbz`, `.tar.zst`, `.tar.lz`, `.tar`, `.zip`), isi unduhan tidak berawalan tanda tangan format arsip (gzip, xz, bzip2, zstd, zip, 7z, lzip, atau `ustar` pada offset 257 untuk tar polos), dan sha256-nya berbeda dari resep. Setelah itu aturan override tidak berubah: versi + URL + sha256 pengganti dari `config/source-url-overrides.txt` dipasang hanya bila arsip pengganti ber-sha256 sama persis.
- **Tetap fail-closed**: arsip valid dengan sha256 berbeda tidak diganti (itu urusan `config/source-checksum-overrides.txt`); URL tanpa ekstensi arsip tidak pernah dinilai; sha256 sama dengan resep = sehat; arsip pengganti yang juga halaman web tidak dipasang (log: `arsip pengganti juga bukan arsip`). `probe()` lama tetap ada sebagai pembungkus yang kompatibel.
- **Mirror** (`scripts/source_mirrors.py`): sumber utama yang menjawab halaman web diperlakukan seperti sumber mati (mirror dicoba); mirror yang menyajikan halaman web dilewati dengan pesan sendiri, bukan lagi dilaporkan sebagai checksum salah.
- **Ringkasan kegagalan** (`scripts/build-bootstrap.sh`, fungsi baru `checksum_failure_small_download`): bila `Wrong checksum` didahului unduhan kurang dari 100.000 byte yang sudah 100% (angka polos di progres curl, tanpa akhiran `k`/`M`), ringkasan menyebut ukurannya, menduga halaman web, melarang menjalankan ulang, menyebut paket yang gagal, dan menyarankan memeriksa isi unduhan sebelum memilih `config/source-url-overrides.txt` (halaman web) atau `config/source-checksum-overrides.txt` (arsip valid yang berubah). Unduhan wajar (misalnya `1458k`) tetap memakai ringkasan lama.
- **Destian Doctor**: DTP-027 membaca baris progres curl di atasnya. Bila unduhan terakhir sudah 100% dan hanya N byte (< 100.000), judulnya menjadi "Unduhan source hanya N byte: kemungkinan besar halaman web, bukan arsip (checksum tidak cocok)", saran pertama menyuruh memeriksa isi unduhan, dan "jalankan ulang sekali" diganti "jangan jalankan ulang". Tanpa baris progres yang terbaca, atau dengan ukuran wajar, aturan dasar yang berlaku. Tidak ada ID aturan baru (jumlah aturan tetap); `docs/ERROR-CATALOG.md` dibuat ulang (hanya teks DTP-027 yang berubah).

### Dokumen
- `docs/TROUBLESHOOTING.md`: bagian baru "`Wrong checksum` dengan unduhan sangat kecil" dengan kutipan run 12, serta catatan di bagian `Wrong checksum` dan 404.
- Komentar di `config/source-url-overrides.txt` dan `config/source-mirrors.txt` diperbarui (aturan 2, catatan `dos2unix` 9 Desember).

### Tes
- `tests/test-kit.sh`: lingkungan palsu kini bisa melayani halaman web untuk alamat lama. Tes baru 37a-37i (halaman HTML bernama `.tar.gz` -> override terpasang; teks biasa bernama `.tar.gz` -> terpasang; URL tanpa ekstensi arsip tidak dinilai; halaman ber-sha256 sama dengan resep dianggap sehat; pengganti yang juga halaman web ditolak; arsip valid ber-sha256 beda tidak diganti; ringkasan kegagalan 12477 byte; Doctor memilih DTP-027 untuk log itu; unduhan 1458k tidak dituduh halaman web) dan 46a-46b (mirror dipakai saat sumber utama dialihkan ke halaman web; mirror yang menyajikan halaman web dilewati).
- `tests/test_doctor.py`: kelas baru `Dos2unixHtmlRedirectTests` (6 tes) dengan fixture `tests/fixtures/doctor/gha-dos2unix-html-redirect-run12.log` (kutipan nyata log run 12). Jumlah tes Doctor 96 -> 102.
- **Bukti tes menangkap bug**: tes kit baru dijalankan terhadap skrip 1.5.1 yang asli dan gagal di `Sumber yang dialihkan ke halaman web seharusnya diganti oleh override (kasus run 12)`; terhadap skrip 1.5.2 semuanya lulus. Sebelum perbaikan, pesan log 1.5.1 untuk kasus ini direproduksi persis (`masih bisa diunduh (...; checksum arsip berbeda dari resep ...)`).

### Batasan yang diketahui
- **Belum dijalankan di GitHub Actions.** Semua pembuktian memakai curl dan Docker palsu di mesin pembuat kit. Server `waterlan.home.xs4all.nl` tidak bisa dijangkau dari sana, jadi bahwa 12.477 byte itu halaman web adalah kesimpulan dari ukuran dan rantai pengalihan di log, bukan dari isi yang dilihat langsung. Arsip pengganti `dos2unix` 7.5.7 dari `waterlander.net` sudah terbukti diunduh dan cocok sha256-nya pada run 6 (6 Desember), tetapi belum dicoba lagi sejak itu.
- Penilaian "bukan arsip" memakai tanda tangan format dan ekstensi URL: sumber yang menyajikan halaman web di URL tanpa ekstensi arsip, atau halaman web yang kebetulan berawalan tanda tangan arsip, tidak terdeteksi (hasilnya sama dengan 1.5.1: resep dibiarkan).
- Diagnosis berdasarkan ukuran (Doctor dan ringkasan kegagalan) hanyalah dugaan: arsip source yang memang di bawah 100 KB dan checksumnya berubah akan mendapat teks yang sama, sehingga teksnya menyuruh memeriksa isi unduhan dulu.
- Hanya `dos2unix` yang punya baris di `config/source-url-overrides.txt`. Paket lain yang sumbernya kelak dialihkan ke halaman web akan dikenali sebagai sumber mati, tetapi tetap butuh baris override atau mirror (sha256 pengganti harus dicatat manual).
- Peringatan NDK pada percobaan 1 (`ERROR: NDK not pointing at a directory!`) pada run yang sama bukan penyebab kegagalan; sudah pulih lewat pembangunan image ±9 menit dan tidak diubah di versi ini.

## 1.5.1 — Daftar sesi: keterangan On/Off per sesi, batas 10 sesi, pemberitahuan saat batas tercapai

Permintaan: di drawer sesi ada keterangan **On** saat sesi sedang menjalankan perintah dan **Off** saat sudah selesai; semua sesi (sesi 1, sesi 2, dst.) bisa menjalankan perintah bersamaan; jumlah sesi dibatasi, dan bila dipaksa melewati batas muncul pemberitahuan. Batas akhirnya **10 sesi** (sempat diminta 5, lalu diubah jadi 10).

### Baru
- **Keterangan On/Off** di setiap baris daftar sesi: `● On` (hijau) bila ada perintah yang sedang berjalan di latar depan, `○ Off` (abu-abu) bila shell menunggu di prompt atau sesinya sudah selesai. Kelas baru `StatusPerintah`: membaca `/proc/<pid shell>/stat` dan membandingkan `pgrp` (grup proses shell) dengan `tpgid` (grup proses pemegang terminal di latar depan). Tanpa kode native, tanpa menyentuh isi sesi.
- **Penyegar otomatis**: selama drawer terbuka, daftar disegarkan tiap 1 detik, sehingga On berubah jadi Off sendiri begitu perintah selesai. Drawer tertutup = penyegar berhenti (tidak ada kerja latar belakang). Juga berhenti di `onStop`/`onDestroy`.
- **Batas 10 sesi** (sebelumnya 8): `TermuxTerminalSessionActivityClient.MAX_SESSIONS`. Tombol "Sesi baru" pada sesi ke-11 menampilkan dialog "Batas maksimal 10 sesi sudah tercapai. Tutup salah satu sesi dulu sebelum membuat yang baru." Batas juga dijaga di `TermuxService.createTermuxSession`, jadi sesi yang diminta dari luar (RUN_COMMAND, plugin, pintasan) ikut ditolak dan memunculkan Toast yang sama; sebelumnya jalur itu tidak mengenal batas.

### Perintah bersamaan di banyak sesi
- Tidak ada yang diubah, karena memang tidak ada yang menghalangi: setiap sesi punya pty, proses shell, dan utas baca/tulis sendiri; `TermuxService` hanya menyinkronkan pembuatan/penghapusan sesi, bukan jalannya perintah. Dibuktikan lewat uji pty (bagian Tes).

### Tes
- **Uji pty Linux nyata** (3 `bash -i` di pty sungguhan, `/proc/<pid>/stat`): ketiganya idle = Off,Off,Off; `sleep 2` di sesi 1 dan `sleep 4` di sesi 2 bersamaan = On,On,Off; setelah 2,5 dtk = Off,On,Off; setelah 4,5 dtk = Off,Off,Off; `cat` = On, lalu Ctrl+C = Off; `sleep 30 &` (latar belakang) = Off.
- `StatusPerintahTest` (JUnit, `app/src/test`): 6 tes lulus di JVM lewat `docs/uji-simulasi/Runner.java`, dikompilasi bersama `TerminalSession` asli.

### Batasan yang diketahui
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.** Yang dikompilasi dengan javac: `StatusPerintah` dan tesnya. Yang TIDAK terkompilasi: perubahan di `TermuxSessionsListViewController`, `TermuxActivity`, `TermuxService`, `TermuxTerminalSessionActivityClient`, dan `strings.xml` (hanya kurung dan kurawalnya diperiksa seimbang).
- Perintah latar belakang (`perintah &`) tidak dihitung On; sesi yang hanya menjalankan server dengan `&` tetap tampil Off. Bawaan bash: perintah bawaan shell yang menunggu (mis. `read`) juga tampil Off karena tidak punya grup proses sendiri.
- Bergantung pada shell interaktif dengan job control (bawaan bash/zsh di Termux). Shell tanpa job control selalu tampil Off.
- Android 10+ membatasi baca `/proc` milik UID lain; di sini yang dibaca proses anak aplikasi sendiri (UID sama), jadi tidak terkena. Bila suatu perangkat tetap menolak, hasilnya Off dan daftar sesi tidak gagal.

## 1.5.0 — Alat Web: buka tautan dari terminal, unduh berkas ke HP, pratinjau port, dan terminal web (ala Cloud Shell)

Permintaan: Termux DTP bisa membuka tautan langsung dari terminal bila diaktifkan (seperti Cloud Shell), bisa "download" berkas ke HP (bukan hanya di Cloud Shell), dan punya fitur sejenis terminal web.

### Baru
- **Pengaturan -> Alat Web** (layar baru) dengan dua sakelar, keduanya MATI secara bawaan:
  - **Buka tautan langsung**: aktif = `destian-open` / `dtp open` membuka browser tanpa bertanya, dan sesi terminal BARU memakai `destian-open` sebagai `$BROWSER` (supaya `gcloud auth login`, `gh auth login`, dan sejenisnya membuka tautan sendiri) bila `BROWSER` belum Anda atur. Mati = tautan ditampilkan dan Anda ditanya `[y/N]` dulu; tanpa terminal (dipanggil alat lain di latar) tautan hanya ditampilkan, tidak dibuka. Sakelar dibaca skrip setiap dijalankan, jadi berlaku seketika; hanya `$BROWSER` yang butuh sesi baru.
  - **Ketuk tautan di terminal untuk membuka**: sakelar untuk perilaku ketuk-tautan yang sudah ada di kode tetapi hanya bisa dinyalakan lewat `terminal-onclick-url-open` di `termux.properties`. Properti lama tetap berlaku (salah satu aktif = aktif).
- **`dtp`** (`$PREFIX/bin/dtp`) dengan singkatan `destian-open`, `destian-download`, `destian-preview`, `destian-web`; bantuan: `dtp bantuan`.
  - `open <tautan|berkas>`: hanya http(s), `localhost[:port]`, `127.0.0.1[:port]`, atau domain polos (diberi `https://`). Skema lain (`javascript:`, `file:`, `intent:`, ...) dan teks berspasi ditolak. Berkas dibuka lewat `termux-open` dengan jalur mutlak; folder ditolak.
  - `download <berkas|folder|tautan>... [--bagikan]`: salin ke folder Download HP (`~/storage/downloads`, lalu `/storage/emulated/0/Download`, lalu `/sdcard/Download`), cek ukuran hasil salinan, nama bentrok menjadi `nama (1).ext`, karakter yang ditolak Android (`: * ? " < > | \`) diganti `_`. Folder dijadikan `.zip` (`.tar.gz` bila `zip` tidak terpasang). Tautan http(s) diunduh dengan `curl` lalu disimpan sama. Belum ada izin penyimpanan: menjalankan `termux-setup-storage` dan meminta Anda mengulang. `--bagikan` membuka menu bagikan Android.
  - `preview <port> [/jalur]`: seperti Web Preview Cloud Shell; memeriksa dulu bahwa ada server di port itu, lalu membuka `http://127.0.0.1:PORT/jalur`.
  - `web [--port N] [--lan] [--latar]` dan `web stop`: terminal di browser lewat `ttyd` (paket sudah ada di termux-packages: versi 1.7.7). Selalu dengan pengguna `dtp` dan sandi acak 12 karakter yang dibuat tiap dijalankan; bawaan hanya mendengarkan `127.0.0.1`. `ttyd` TIDAK dipasang otomatis: bila belum ada, ditanya dulu (`pkg install ttyd`), sesuai aturan paket opsional proyek.
- Pemasangan oleh aplikasi (`AlatWeb`, `PemasangBerkas`, `SkripAlatWeb`): skrip dipasang atomik ke `$PREFIX/bin` setiap aplikasi dibuka dan setelah bootstrap, hanya ditulis ulang bila isinya berbeda. Tambahan di `$PREFIX/etc/destian/alat-web.conf` (sakelar) dan `$PREFIX/etc/profile.d/dtp-alat.sh` (`BROWSER`). Bootstrap tidak diubah. Penanda `@PREFIX@` diganti prefix saat pemasangan, jadi skrip tidak menyimpan ID aplikasi.

### Tidak dibuat (disengaja)
- **Tidak ada pembukaan otomatis dari output terminal.** Tautan yang sekadar muncul di layar (isi berkas, balasan server, tulisan program lain) tidak dibuka sendiri: itu pintu masuk phishing. Yang ada: ketuk tautan (tindakan Anda), atau perintah/`$BROWSER` yang Anda jalankan.
- `termux-open`, `termux-open-url`, dan `xdg-open` bawaan tidak diganti.
- Tidak ada unggah dari HP (`dtp upload`): memilih berkas lewat pemilih berkas Android butuh Activity di aplikasi. Untuk sekarang: menu Bagikan ke Termux, atau aplikasi Berkas -> folder Termux.

### Tes
- `tests/test-alat-web.sh` (baru, 123 pemeriksaan, Linux nyata dengan `termux-open-url`/`termux-open`/`am`/`ttyd` TIRUAN): URL dan normalisasinya, penolakan skema berbahaya, sakelar hidup/mati, tanya `[y/N]` lewat pty sungguhan (jawab y, n, Enter) dan tanpa terminal, preview port, unduh berkas/folder/tautan (termasuk 404, bentrok nama, `.env`, `.tar.gz`, nama berawalan `-`, tanpa `zip`, folder Download tak bisa ditulis), terminal web (argumen `ttyd`, sandi, jalan dua kali, port terpakai, `ttyd` mati cepat, mode latar belakang, `stop` tidak membunuh PID milik proses lain, SIGTERM di mode latar depan), dan `profile.d` di `sh`/`dash`.
- `PemasangBerkasTest` dan `SkripAlatWebTest` (JUnit, `app/src/test`): 17 tes lulus di JVM lewat `docs/uji-simulasi/Runner.java`. `Runner` kini memanggil `setUp`/`tearDown` seperti JUnit (dulu diabaikan).
- Uji ujung ke ujung: kelas `AlatWeb` asli (dikompilasi terhadap stub Android) memasang ke prefix palsu, lalu skrip hasil pasangan itu dijalankan; pasang ulang tidak menulis ulang berkas; prefix belum ada = tidak membuat apa pun.

### Batasan yang diketahui
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.** Yang dikompilasi dengan javac terhadap stub buatan sendiri: `AlatWeb`, `PemasangBerkas`, `SkripAlatWeb`, `AlatWebPreferencesFragment`. Yang TIDAK terkompilasi sama sekali: dua baris perubahan di `TermuxActivity`, satu kondisi + satu import di `TermuxTerminalViewClient`, serta XML/strings (hanya dipastikan XML-nya valid). `shellcheck` tidak tersedia di lingkungan ini, jadi `tests/test-alat-web.sh` yang ikut ke CI belum diperiksa olehnya.
- Yang hanya bisa dibuktikan di HP: `termux-open-url` dan `termux-open --send` asli (skrip termux-tools tidak ada di repo ini; bila `termux-open-url` tidak ada, dipakai `am start`), bahwa `ttyd -i 127.0.0.1 -W -c dtp:sandi` diterima `ttyd` 1.7.7 di Android (bila gagal bind: `DTP_WEB_IFACE=lo dtp web`), izin penyimpanan lewat `termux-setup-storage`, dan pemindaian media `MEDIA_SCANNER_SCAN_FILE` (upaya terbaik; di Android 10+ berkas di Download tetap terlihat di aplikasi Berkas walau aplikasi Download belum menampilkannya).
- Mode `--lan` memakai HTTP polos: sandi bisa disadap di jaringan Wi-Fi yang sama. Pakai hanya di jaringan tepercaya. Mode bawaan (`127.0.0.1`) tetap bisa dijangkau aplikasi lain di HP yang punya izin internet, makanya sandi acak selalu dipakai.
- Nama `dtp` dan `destian-*` di `$PREFIX/bin` milik aplikasi: berkas Anda sendiri dengan nama itu akan ditimpa saat aplikasi dibuka.
- `$BROWSER` hanya diatur di sesi terminal baru dan hanya bila sakelar aktif; alat yang mengabaikan `$BROWSER` (mis. yang memanggil `xdg-open` langsung) tetap memakai perilaku bawaan Termux.
- Ketuk-tautan memakai pengambil kata di bawah jari yang sudah ada (dipisah spasi): tautan yang diapit tanda baca atau terpotong di tengah kata bisa tidak terdeteksi penuh; "Pilih URL" dari menu tekan-lama tetap tersedia.

## 1.4.3 — Tempel (paste) tidak lagi kehilangan baris di prompt password; ketikan di kolom input tidak dikoreksi papan ketik

Permintaan: di TERMUX DTP, memasukkan password dan sejenisnya tidak boleh bermasalah (kadang tidak muncul), perintah tidak boleh terpotong, dan bila memang harus dipotong maka dipotong otomatis supaya satu perintah penuh terkirim.

### Yang DIBUKTIKAN lewat uji pty Linux nyata (bash + python `getpass`, bukan simulasi)
- **Satu baris lebih dari 4095 karakter dipotong KERNEL** bila program membaca dalam mode kanonik (prompt password, `read`, `cat > berkas`): hasil `LEN=4095` baik dikirim sekaligus maupun dipotong-potong 1000 byte dengan jeda. Prompt bash/readline (mode mentah) tidak punya batas itu (`LEN=10000`). Jadi memotong isi baris di aplikasi **tidak menolong**; batas ini ada di kernel Android, bukan di aplikasi. Alternatif untuk isi sangat panjang: simpan ke berkas lalu baca dari berkas (`base64 -d < berkas`, `gh secret set NAMA < berkas`), bukan menempelnya ke prompt.
- **Input yang datang sebelum prompt password tampil DIBUANG program**: `getpass` (dan `sudo`, `ssh`) mematikan echo dengan `TCSAFLUSH`, yang membuang input yang sudah masuk. Tempel "password\n" terlalu cepat = program tetap menunggu dan tidak pernah menerimanya. Dikirim sesudah prompt tampil = diterima (`LEN=9`).
- Jalur output aplikasi sendiri **tidak terbukti** menahan prompt: 300 percobaan burst + prompt terakhir tanpa output sesudahnya, pada kode 1.4.2 asli, `macet=0`. Gejala "prompt kadang tidak muncul" belum bisa direproduksi dari sisi kode; lihat jaring pengaman di bawah.

### Diubah
- **Tempel bertahap** (`TerminalSession.tempel`, dipanggil dari `TerminalEmulator.paste`): bila TIDAK ada bracketed paste dan yang ditempel 2 sampai 16 baris (dialog interaktif, mis. password yang diminta dua kali), baris pertama dikirim langsung dan tiap baris berikut menunggu output proses sepi 150 ms (maksimum 1,5 detik per baris). Tidak ada byte yang dibuang atau dipotong; urutan tetap. Lebih dari 16 baris dianggap skrip dan dikirim sekaligus seperti sebelumnya. **Ctrl+C membatalkan sisa tempel yang masih menunggu** (Ctrl+C sendiri tetap terkirim).
- **Bracketed paste**: penanda awal + isi + penanda akhir kini SATU tulisan (dulu tiga tulisan terpisah), jadi tidak bisa terpisah atau disisipi tulisan lain.
- **Jaring pengaman output** (`MainThreadHandler.handleMessage`): bila setelah satu potongan antrean output masih berisi, pesan berikutnya selalu dijadwalkan, supaya baris terakhir (mis. prompt tanpa baris baru) tidak menunggu output lain. Ini pengamanan; bukan perbaikan bug yang terbukti.
- **Kolom input teks** (`view_terminal_toolbar_text_input.xml`): `textNoSuggestions` + `flagNoPersonalizedLearning`. Papan ketik tidak lagi mengoreksi otomatis atau menyisipkan saran pada perintah/password yang diketik di kolom ini, dan tidak mempelajarinya.
- `TerminalOutput.tempel(String, boolean)` baru dengan perilaku bawaan persis seperti paste lama, jadi `MockTerminalOutput` dan tes lama tidak berubah.

### Tes
- `docs/uji-simulasi/TempelSimulasi.java` (baru, JVM, `TerminalSession` asli): 3 baris bertahap utuh dan berjeda 152 ms; 17 baris sekaligus (1 ms); bracketed satu unit; Ctrl+C membatalkan sisa; multibyte (é, ✓, emoji) utuh; satu baris 100 KB utuh dan tanpa jeda; ketikan sesudah tempel tidak menyalip; 300x burst + prompt terakhir selalu sampai. Semua lulus. **Uji mutasi**: jeda 0 ms, Ctrl+C dimatikan, penanda bracketed dibuang, dan batas baris 0 masing-masing membuat tes terkait GAGAL.
- `PasteTest.java` (baru, JUnit emulator): normalisasi baris baru, bracketed satu unit, ESC/C1 dibuang, satu baris 10000 karakter tidak terpotong. **Belum dijalankan** (butuh Gradle/Android SDK).
- Stub `TerminalEmulator` simulasi kini bisa merekam isi dan waktu kedatangan.

### Batasan yang diketahui
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.** Yang dijalankan: kompilasi `TerminalSession`, `TerminalOutput`, dan teman-temannya dengan javac terhadap stub Android buatan sendiri, serta simulasi di atas.
- Jeda tempel bertahap adalah heuristik waktu (output sepi 150 ms), bukan deteksi mode terminal. Program yang butuh lebih dari 150 ms antara dua prompt tetap bisa kehilangan baris kedua bila ditempel sekaligus; ketik langsung setelah prompt tampil selalu aman.
- Batas 4095 karakter per baris pada prompt mode kanonik tidak bisa diatasi aplikasi (lihat bukti di atas).
- Tidak ada pengaturan baru: fitur ini selalu aktif.

## 1.4.2 — Ikon dan warna notifikasi TERMUX DTP dibuat lebih profesional

Hanya tampilan notifikasi layanan ("TERMUX DTP — 1 session"); teks dan tombol tidak diubah.

### Diubah
- `res/drawable/ic_service_notification.xml`: ikon baru berupa jendela terminal bersudut membulat dengan prompt `>_` (sebelumnya `>_` polos). Tetap hanya putih/alfa sesuai aturan ikon notifikasi Android.
- `TermuxService.buildNotification()`: warna aksen notifikasi dari abu-biru `#607D8B` menjadi biru merek `#1E88E5` (sama dengan toolbar Pengaturan).

### Catatan
- Di MIUI, bentuk ikon di bilah status tetap monokrom; warna biru terlihat pada ikon dan nama aplikasi di panel notifikasi.
- **Belum dikompilasi dan belum dilihat di perangkat.**

## 1.4.1 — APK ditandatangani dengan keystore milik sendiri

APK dari workflow **Termux Destian DTP APK Sekali Jalan** kini bisa ditandatangani dengan keystore pemilik (sebelumnya test key bawaan yang publik).

### Ditambahkan
- Langkah **Prepare signing keystore**: membaca 4 secret GitHub Actions: `DESTIAN_KEYSTORE_B64` (base64 dari `destian-release.jks`, satu baris), `DESTIAN_KEYSTORE_PASSWORD`, `DESTIAN_KEY_ALIAS`, dan opsional `DESTIAN_KEY_PASSWORD` (bila kosong, sama dengan kata sandi keystore). Bila secret belum lengkap, build tetap jalan dengan test key dan memberi peringatan.
- Langkah **Verify APK signature**: memakai `apksigner` untuk mencocokkan sidik jari SHA-256 sertifikat APK dengan `DESTIAN_CERT_SHA256` di workflow. Tidak cocok = build gagal dengan pesan jelas.
- `dtp-app/app/build.gradle`: build debug memakai keystore sendiri hanya bila `TERMUX_DEBUG_SIGN_WITH_OWN_KEY=1` dan keystore lengkap. Selain itu perilaku lama.

### Catatan
- Kata sandi dan keystore TIDAK ditulis di berkas proyek; hanya lewat secret.
- Tanda tangan berbeda dari APK lama (test key): Android menolak memperbarui, jadi **uninstal TERMUX DTP lama dulu** (data ikut hilang) sebelum memasang yang baru.
- **Belum dijalankan di GitHub Actions.**

## 1.4.0 — Pengaturan Animasi dan seluruh animasi terminal dihapus

Atas permintaan: bagian **Animasi** di Pengaturan -> Tampilan (Gaya animasi, Ikon aplikasi di animasi, Animasi memuat, Hemat baterai, Status animasi) dihapus beserta fiturnya. Pengaturan Tampilan kini hanya berisi pilihan **Latar terminal**.

### Dihapus
- `AnimasiLatar.java` dan `AnimasiLatarView.java` (lapisan animasi di atas terminal, ikon, cincin, gelombang, animasi memuat di samping kursor).
- Kategori Animasi di `tampilan_preferences.xml`, string `tampilan_animasi_*` dan `animasi_memuat`, array `tampilan_animasi_*`.
- View `animasi_latar` di `activity_termux.xml`; pemanggilan di `TermuxActivity`, `TermuxApplication`, dan `TermuxTerminalSessionActivityClient`.
- `TampilanPreferencesFragment` disederhanakan (tanpa logika status animasi).

### Tidak diubah
- Pilihan Latar terminal, versi aplikasi (1.0.0), dan alur build.
- `TerminalSession.mMenungguOutputSejak` dan `TerminalView.ambilPosisiKursor` tetap ada (tidak terlihat pengguna, tidak berbahaya).
- Nilai preferensi animasi lama di HP yang sudah memasang versi sebelumnya diabaikan begitu saja.
- **Belum dikompilasi** (tanpa Android SDK/jaringan di lingkungan penyusunan); hanya diperiksa lewat pencarian referensi dan validasi XML.

## 1.3.9 — Gradle tidak lagi gagal `SDK location not found`: SDK Android dipasang sendiri setelah bootstrap

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 6 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 9, ID run 47621693856, kit 1.3.8). Perbaikan 1.3.8 berhasil: bootstrap aarch64 selesai (±46 menit) dan artifact `dtp-bootstrap` terunggah. Yang gagal sekarang langkah sesudahnya, `Build APK with Gradle`, dalam 39 detik:

```
ANDROID_HOME=/usr/local/lib/android/sdk
NDK yang dibutuhkan: 29.0.14206865
[WARN] sdkmanager tidak ditemukan; Gradle akan mencoba mengunduh komponen SDK sendiri.
...
A problem occurred configuring project ':app'.
> SDK location not found. Define a valid SDK location with an ANDROID_HOME environment variable or by setting the sdk.dir path in your project's local properties file at '.../dtp-app/local.properties'.
```

### Penyebab
Kit menghapus SDK-nya sendiri. Pada run 9 percobaan pertama bootstrap berhenti di `ERROR: NDK not pointing at a directory!` (pada paket `bash`), kit membangun ulang image Docker builder, dan sebelum itu `free_runner_space` di `scripts/build-bootstrap.sh` membersihkan runner. Disk di awal job 13 GB (`/dev/root 72G 60G 13G`), jauh di bawah ambang 30 GB, sehingga cabang `sudo rm -rf /usr/local/lib/android /opt/hostedtoolcache` hampir pasti ikut jalan; sesudah pembersihan sisa disk 44 GB. Log tidak mencetak cabang mana yang jalan, jadi ini kesimpulan dari bukti (SDK hilang, disk naik 31 GB, tidak ada langkah lain di kit yang menghapus folder itu), bukan kutipan langsung. `/usr/local/lib/android` adalah SDK Android bawaan runner. Langkah "Prepare Android SDK and NDK" hanya memasang NDK bila `${ANDROID_HOME}/cmdline-tools/latest/bin/sdkmanager` ada, dan di sini tidak ada, jadi ia hanya mencetak peringatan dan Gradle berjalan tanpa SDK.

Destian Doctor melihat gejalanya (GRD-003) tetapi sarannya salah arah: ia menyebut image builder yang tidak cocok (DTP-002) sebagai kemungkinan penyebab SDK hilang. Itu tidak benar untuk kasus ini; image Docker tidak menyediakan SDK untuk langkah Gradle di host runner.

### Diperbaiki / ditambahkan
- `scripts/prepare-android-sdk.sh` (baru): tidak lagi menganggap SDK runner ada. Urutannya: (1) pakai SDK yang ada bila bisa ditulis dan punya `sdkmanager`; (2) bila tidak, unduh cmdline-tools dari `dl.google.com` ke `$HOME/android-sdk` (build terbaru dibaca dari indeks paket Google, dengan tiga nomor build cadangan, tiap sumber dicoba 3 kali, arsip diperiksa utuh dan harus berisi `cmdline-tools/bin/sdkmanager`); (3) terima lisensi lalu pasang `platform-tools`, `platforms;android-<compileSdkVersion>`, `build-tools;36.0.0`, dan `ndk;<ndkVersion>` sesuai `dtp-app/gradle.properties`; (4) ekspor `ANDROID_HOME` dan `ANDROID_SDK_ROOT` ke `GITHUB_ENV` dan tulis `dtp-app/local.properties`. Bila disk kurang dari 10 GB, image dan container Docker bekas build bootstrap dibersihkan lebih dulu. Gagal memasang platform atau build-tools menghentikan langkah dengan pesan `[ERROR] Android SDK tidak bisa disiapkan: ...`; gagal memasang NDK hanya peringatan (Gradle masih mencoba mengunduhnya sendiri).
- `.github/workflows/build-dtp-apk.yml`: langkah "Prepare Android SDK and NDK" kini memanggil skrip itu dan menulis `sdk.log` seperti sebelumnya.
- `scripts/build-bootstrap.sh`: `free_runner_space` mencatat di log bahwa SDK runner ikut dihapus dan menunjuk skrip di atas. Perilaku pembersihannya sengaja tidak diubah: pembersihan itulah yang membuat disk cukup untuk membangun image dan bootstrap.
- Destian Doctor: saran GRD-003 kini menyebut penyebab sebenarnya (`free_runner_space`) dan skrip pemasangnya, bukan image builder. Aturan baru DTP-029 mengenali `[ERROR] Android SDK tidak bisa disiapkan: ...` dan menunjuk `sdk.log`, `reuse_bootstrap_run_id`, dan `ANDROID_CMDLINE_TOOLS_URL`. `docs/ERROR-CATALOG.md` dibuat ulang.
- Tes: `tests/test-android-sdk.sh` (baru; `curl`, `java`, dan `sdkmanager` tiruan, tanpa jaringan) memeriksa kasus run 9 (tanpa SDK sama sekali), jalan ulang tanpa unduhan dan instalasi ulang, fallback antar build cmdline-tools, semua unduhan gagal, zip tanpa `sdkmanager`, SDK runner yang masih ada, gagal pasang platform (fatal) dan gagal pasang NDK (peringatan), serta konfigurasi salah. Tes ini sudah dicek dengan merusak skrip secara sengaja (tidak menulis `local.properties`, tidak memasang NDK, mengabaikan SDK runner): tiap kerusakan membuat tes gagal. `tests/test_doctor.py` bertambah dua tes (log run 9 menjadi GRD-003 dengan saran baru; DTP-029). Fixture baru `tests/fixtures/doctor/gha-sdk-removed-run9.log` berisi baris asli dari log run 9.
- `scripts/validate-project.py`, `.github/workflows/project-checks.yml`, `README.md`: skrip dan tes baru ikut dalam daftar berkas wajib, `bash -n`, `shellcheck`, dan tes rutin.
- `docs/TROUBLESHOOTING.md`: bagian baru untuk `SDK location not found` setelah bootstrap jadi, termasuk cara memakai ulang bootstrap run 9.

### Cara melanjutkan tanpa membangun bootstrap lagi
Artifact `dtp-bootstrap` dari run 9 masih tersimpan 30 hari. Jalankan "Termux Destian DTP APK Sekali Jalan" dengan `reuse_bootstrap_run_id` = `47621693856` (ID run, bukan nomor run). Langkah bootstrap dilewati dan hanya SDK + Gradle yang berjalan.

### Batasan yang diketahui
- Belum diuji di GitHub Actions sungguhan. Sandbox tempat patch ini dibuat tidak punya internet: unduhan cmdline-tools dan `sdkmanager --install` sungguhan belum pernah dijalankan. Tes memakai tiruan.
- Tiga nomor build cadangan cmdline-tools (`13114758 11479570 11076708`) dan alamat indeks `repository2-3.xml` ditulis dari ingatan, belum diperiksa ke server Google. Jalur utamanya membaca build terbaru dari indeks itu; bila indeks tidak terbaca dan ketiga nomor 404, langkah berhenti dengan DTP-029 dan `ANDROID_CMDLINE_TOOLS_URL` bisa diisi dengan URL zip yang benar.
- Versi `build-tools;36.0.0` dipilih sesuai `compileSdkVersion=36`. Bila AGP 9.4.0 meminta versi build-tools lain, AGP mengunduhnya sendiri (lisensi sudah diterima dan SDK bisa ditulis); itu juga belum teruji.
- Gradle baru benar-benar melewati tahap konfigurasi setelah SDK ada. Kompilasi sebenarnya (ndkBuild, resource, Java) belum pernah dijalankan di run mana pun, jadi error lain mungkin muncul sesudah ini.

## 1.3.8 — Cadangan untuk `less` (HTTP 403 dari greenwoodsoftware.com) dan petunjuk memakai ulang bootstrap

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 6 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 8). Kit 1.3.7 tidak diubah di bagian Gradle; run ini gagal lebih awal, di `Build bootstrap archives`, setelah ±28 menit:

```
Downloading less@679 source from 'https://www.greenwoodsoftware.com/less/less-679.tar.gz' if necessary...
curl: (22) The requested URL returned error: 403
Retrying #1 download ... in 60
curl: (22) The requested URL returned error: 403
Retrying #2 download ... in 60
curl: (22) The requested URL returned error: 403
Failed to download https://www.greenwoodsoftware.com/less/less-679.tar.gz
[*] Building 'bash' exited with exit code 1
[ERROR] Build gagal setelah 2 percobaan.
```

`less` dibutuhkan `bash` sebagai dependensi. Server membalas 403 dengan tubuh 239 byte (bukan timeout) pada kedua percobaan. Run 7, beberapa jam sebelumnya, mengunduh arsip yang sama dari host yang sama dengan sukses, jadi ini pembatasan per IP runner yang bersifat sementara, bukan arsip yang hilang (kesimpulan dari perbandingan dua log, belum dikonfirmasi pemilik situs). Kit 1.3.7 hanya punya mirror untuk `nano`, jadi `Mirror sumber terpasang: 0` dan percobaan 2 membangun ulang semua paket (±11 menit) lalu gagal di titik yang sama.

### Diperbaiki / ditambahkan
- `config/source-mirrors.txt`: empat mirror untuk `less` (`ftp.gnu.org`, `mirrors.kernel.org`, `sources.buildroot.net`, `distfiles.macports.org`), semuanya dengan nama berkas yang sama. Aturan keamanan tidak berubah: mirror dipasang hanya bila arsipnya ber-sha256 sama persis dengan `TERMUX_PKG_SHA256` di resep upstream, dan dipakai baik sebelum build (sumber utama diperiksa dulu; balasan 403 dihitung "tidak dapat diunduh") maupun sesudah percobaan gagal.
- `tests/test-kit.sh` nomor 38 kini memeriksa tiap paket di berkas mirror (nano dan less): nama berkas cocok dengan resep di snapshot, minimal dua mirror per paket, dan tidak ada mirror di host sumber bermasalah.
- Destian Doctor: saran `NET-006` (HTTP 401/403/429) kini menyebut `config/source-mirrors.txt` dan `reuse_bootstrap_run_id` (pakai ulang bootstrap dari run sebelumnya yang sudah jadi, tanpa membangun ulang 30-45 menit). `docs/ERROR-CATALOG.md` dibuat ulang. `docs/TROUBLESHOOTING.md` mendapat bagian baru.
- `docs/CHANGELOG.md` dan `tests/fixtures/doctor/README.md`: tanggal log run 7 dikoreksi dari "7 Desember" menjadi "6 Desember 2026" (hanya dokumentasi).

### Batasan yang diketahui
- Belum diuji: run sungguhan di GitHub Actions dan unduhan dari mirror. Sandbox tempat patch ini dibuat tidak punya internet, jadi **belum diketahui mirror mana yang benar-benar menyimpan `less-679.tar.gz`** dan apakah sha256-nya cocok. Bila tidak ada yang cocok, kit berperilaku seperti 1.3.7 (log: `Mirror dilewati` / `Mirror DITOLAK` / `Tidak ada mirror yang lolos untuk less`).
- Hanya `nano` dan `less` yang punya mirror. Paket lain dengan satu sumber (mis. `dash` di `gondor.apana.org.au`, `dialog` di `invisible-island.net`, `procps` di SourceForge, `psmisc`/`libbz2` di `fossies.org`) bisa mengalami hal serupa; log run 8 menunjukkan semuanya masih berhasil diunduh.
- Cara paling andal menghindari kegagalan unduhan: pakai ulang bootstrap yang sudah jadi (`reuse_bootstrap_run_id`), karena langkah unduhan sumber dilewati sama sekali.

## 1.3.7 — Build APK Gradle tidak lagi gagal di `targetSdkVersion` (`For input string: "null"`)

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 6 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 7, ID run 47608557684). Perbaikan 1.3.6 berhasil: bootstrap aarch64 selesai (34 menit 32 detik), kode keluar upstream 1 dianggap berhasil karena buktinya lengkap, `verify-bootstrap.sh` lolos, dan ZIP (22 MB) ditempatkan ke `dtp-app/app/src/main/cpp/`. Langkah `Prepare Android SDK and NDK` juga berhasil. Yang gagal tinggal `Build APK with Gradle`:

```
Build file '.../dtp-app/app/build.gradle' line: 92
A problem occurred evaluating project ':app'.
> For input string: "null"
Caused by: java.lang.NumberFormatException: For input string: "null"
```

Penyebab: baris 92 `dtp-app/app/build.gradle` (ditambahkan di v8.1 untuk menimpa targetSdk lewat `TERMUX_TARGET_SDK`) berbunyi `targetSdkVersion (System.getenv("TERMUX_TARGET_SDK") ?: project.properties.targetSdkVersion).toString().toInteger()`. Groovy membaca spasi + kurung di awal sebagai pemanggilan metode `targetSdkVersion(...)`, lalu `.toString().toInteger()` dijalankan pada HASIL pemanggilan itu (kosong, yang di Groovy menjadi teks `"null"`), bukan pada nilai di dalam kurung. `"null".toInteger()` melempar `NumberFormatException`. Nilai `targetSdkVersion=28` di `gradle.properties` sebenarnya ada dan benar; masalahnya urutan pemanggilan, bukan datanya.

### Diperbaiki / ditambahkan
- `dtp-app/app/build.gradle`: nilai targetSdk dihitung lebih dulu ke variabel `targetSdkDipakai` (di blok `android`, sebelum `defaultConfig`), lalu dipakai dengan `targetSdkVersion targetSdkDipakai`. Perilaku yang dimaksud tetap: `TERMUX_TARGET_SDK` (mis. 36) menimpa nilai `gradle.properties`; bila kosong atau tidak ada, dipakai `targetSdkVersion` dari `gradle.properties` (28). Modul lain (`terminal-view`, `terminal-emulator`, `termux-shared`) memakai bentuk `targetSdkVersion project.properties.targetSdkVersion.toInteger()` tanpa kurung depan sehingga tidak terpengaruh.
- Destian Doctor: aturan baru **GRD-024** (skrip build mengubah nilai kosong menjadi angka) yang menjelaskan alasan error ini dan cara memperbaikinya. GRD-016 (lokasi file + baris) tetap tampil di "Temuan lain" dengan lokasi pasti, tetapi kini kalah dari root error lain yang menjelaskan ALASAN; bila tidak ada yang lain, GRD-016 tetap menjadi penyebab utama seperti sebelumnya. Sebelumnya laporan run 7 menunjuk lokasi saja dan menyuruh membaca "What went wrong" sendiri.
- Tes: fixture NYATA `tests/fixtures/doctor/gha-gradle-null-sdk.log` dan dua tes baru; `docs/ERROR-CATALOG.md` diregenerasi.

## 1.3.6 — Build yang sebenarnya sukses tidak lagi dilaporkan gagal (EXIT trap upstream selalu keluar dengan kode 1)

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 6 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 6, ID run 47600776592). Perbaikan 1.3.5 berhasil: `nano` kini dibangun lewat mirror dan seluruh 32 paket (`bash` sampai `7zip`) selesai dalam 23 menit 31 detik. Log menulis:

```
[*] Finished successfully (bootstrap-aarch64.zip).
[*] Building bootstraps completed in 0 hours 23 minutes 31 seconds
[... UTC] Kegagalan tidak tampak seperti masalah download/jaringan ... Build tidak diulang.
[ERROR] Build gagal setelah 1 percobaan.
```

Jadi bootstrap sudah jadi, tetapi `scripts/build-bootstrap.sh` mencatat gagal, tidak menyalin ZIP ke `dist/`, dan langkah `Prepare Android SDK and NDK` serta `Build APK with Gradle` dilewati. Run berakhir tanpa APK dan tanpa ZIP.

Penyebab (berasal dari upstream, bukan dari konfigurasi project): `scripts/build-bootstraps.sh` di `termux-packages` memasang EXIT trap `build_bootstrap_trap` yang memanggil `build_bootstrap_killtree "$1" $$` dengan `$1` kosong. Di dalamnya `kill "-$signal" "$pid"` menjadi `kill "-" $$` (sinyal kosong), yang gagal dengan `invalid signal specification`. Skrip itu berjalan dengan `set -e`, jadi trap berhenti dengan kode 1 SEBELUM mencapai `exit $build_bootstrap_trap_exit_code`. Akibatnya upstream selalu keluar dengan kode 1 walau semuanya berhasil. Run 4 dan 5 tidak pernah sampai ke titik ini (gagal di `dos2unix` dan `nano`), jadi run 6 adalah yang pertama menemuinya. Perilaku trap itu direproduksi lokal dengan salinan fungsinya (keluar dengan kode 1 setelah mencetak hasil sukses) dan cocok dengan urutan baris di log.

Hal lain dari log yang sama, bukan penyebab:
- `ERROR: NDK not pointing at a directory!` di awal percobaan 1: sudah ditangani kit (image builder dibangun dari Dockerfile source, ±6 menit), lalu build diulang tanpa memakai jatah percobaan.
- Timeout `mirrors.kernel.org` di tengah build: diulang sendiri oleh pembungkus unduhan Termux, lalu berhasil.
- `start-stop-daemon: unable to stat /usr/libexec/polkitd` di `image-build.log`: pesan postinst `apt` yang tidak berbahaya (image tetap jadi). Destian Doctor 1.2.0 salah menunjuknya sebagai penyebab utama (lihat di bawah).

### Diperbaiki / ditambahkan
- `scripts/build-bootstrap.sh`: kode keluar upstream tidak lagi dipercaya sendirian. Bila kode bukan nol, fungsi baru `bootstrap_completed_despite_exit_code` memeriksa bukti sukses pada log percobaan ITU: (1) baris `Building bootstraps completed in`, (2) tidak ada `Failed to build package`, (3) untuk tiap arsitektur ada baris `Finished successfully (bootstrap-<arch>.zip)`, berkas `bootstrap-<arch>.zip` tidak kosong, dan lolos `unzip -t`. Hanya bila semuanya terpenuhi build dianggap berhasil dan lanjut ke penyalinan ke `dist/` serta `verify-bootstrap.sh` (yang tetap memeriksa isi ZIP). Kegagalan sungguhan tidak berubah: tanpa salah satu bukti itu, build tetap gagal dan perilaku retry sama seperti 1.3.5. `bootstrap-*.zip` sisa percobaan sebelumnya dibuang sebelum tiap percobaan, supaya arsip yang ada pasti dibuat oleh percobaan yang sedang diperiksa.
- `dist/build-info.json`: kunci baru `upstream_exit_code_ignored` (0 pada build normal; 1 bila trap upstream diabaikan).
- Destian Doctor: (1) `DTP-020` ("Build gagal setelah N percobaan") kini memeriksa apakah upstream sudah menulis `Finished successfully (bootstrap-...zip)` pada percobaan yang sama; bila ya, menjadi penyebab utama dengan judul "Bootstrap sudah berhasil dibangun, tetapi kit menganggapnya gagal" dan saran yang benar (dulu: "penyebab tidak dikenali"). Engine melacak konteks `bootstrap_done`, direset tiap `Build percobaan`. (2) `DTP-028` (INFO, catatan) untuk pesan kit "Upstream keluar dengan kode N, tetapi log-nya menyatakan semua bootstrap selesai". (3) `SHL-015` (INFO, catatan) untuk `start-stop-daemon: unable to stat ... (No such file or directory)` di build image, supaya tidak lagi cocok dengan `SHL-012`. `docs/ERROR-CATALOG.md` dibuat ulang.
- Tes baru: `tests/test-kit.sh` nomor 51-57 (pola run 6 dianggap sukses dan tercatat di `build-info.json`; build normal mencatat 0; tiap bukti yang hilang — marker sukses, arsip, arsip rusak, paket gagal — tetap gagal; Doctor membaca log kit yang sama) dan `tests/test_doctor.py` (`ExitTrapAfterSuccessTests`) dengan fixture `tests/fixtures/doctor/gha-exit-trap-run6.log` (kutipan nyata). Tes 51 gagal bila `build-bootstrap.sh` 1.3.5 dipakai, jadi benar-benar mereproduksi bug.

### Batasan yang diketahui
- Belum diuji: run sungguhan di GitHub Actions. Tes memakai upstream dan Docker palsu. Penyebab trap diverifikasi dengan membaca source upstream (`scripts/build-bootstraps.sh`, ref `infra-improvs`, clone 6 Des 2026) dan mereproduksi fungsinya di Bash lokal, bukan dengan menjalankan ulang build 23 menit itu. Yang terverifikasi dari log: marker sukses ada, lalu kit mencatat gagal 0,1 detik kemudian.
- Langkah sesudah bootstrap (`Prepare Android SDK and NDK`, `Build APK with Gradle`, unggah APK) belum pernah berjalan di run mana pun dengan kit ini karena run 6 berhenti sebelum sampai ke sana. Bila ada masalah di langkah-langkah itu, baru akan terlihat di run berikutnya.
- Arsip bootstrap dari run 6 tidak tersimpan (kit berhenti sebelum menyalinnya ke `dist/`), jadi `reuse_bootstrap_run_id` dengan ID run 6 tidak bisa dipakai. Run baru perlu membangun bootstrap lagi (±30 menit termasuk image).

## 1.3.5 — Mirror cadangan untuk sumber yang tidak bisa diunduh (`nano`) dan Doctor yang tidak lagi melaporkan "exit code 0" sebagai error

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 5 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 5, ID run 47522432904). Run ini berjalan 55 menit lalu gagal:

```
curl: (28) Failed to connect to nano-editor.org port 443 after 30002 ms: Timeout was reached
curl: (28) SSL connection timeout
Failed to download https://nano-editor.org/dist/latest/nano-8.5.tar.xz
```

Penyebab: gangguan jaringan/server, bukan kesalahan konfigurasi. 28 paket pertama (`bash` sampai `lsof`) berhasil dibangun. `nano` mencoba mengunduh delapan kali selama ±8 menit, lalu kit menunggu host pulih 10 menit, menyerah, dan seluruh run terbuang. Kit 1.3.4 tidak berdaya karena tiga hal: (1) override URL sengaja hanya aktif untuk HTTP 404/410, bukan timeout; (2) `nano-editor.org` tidak ada di daftar cek koneksi awal, jadi baru ketahuan setelah ±35 menit; (3) tidak ada sumber alternatif untuk dicoba.

Dugaan tambahan, **belum terbukti** karena host tidak bisa dijangkau saat run: resep memakai `dist/latest/`, alias yang selalu menunjuk rilis terbaru. Snapshot termux-packages di repo ini sudah memakai nano 9.3 (ref `infra-improvs` masih 8.5), jadi `dist/latest/nano-8.5.tar.xz` kemungkinan 404 begitu host pulih. Mirror GNU menyimpan semua rilis, sehingga kedua kemungkinan tertangani.

Hal lain dari log yang sama, bukan penyebab kegagalan:
- `ERROR: NDK not pointing at a directory!` di awal percobaan 1: sudah ditangani kit (image builder dibangun dari Dockerfile source, ±9 menit).
- `mv: cannot stat '.../libreadline.a'` / `libhistory.a` (`Error 1 (ignored)`): pesan pembersihan pustaka lama yang diabaikan build.
- Tujuh baris `Building '<paket>' exited with exit code 0` (bash, bzip2, proot, coreutils, curl, dash, diffutils): paket yang SUKSES. Destian Doctor salah melaporkannya sebagai ERROR (lihat di bawah).

### Diperbaiki / ditambahkan
- `config/source-mirrors.txt` (baru) dan `scripts/source_mirrors.py` (baru): daftar `<paket> <url-mirror>`. Berisi dua mirror GNU untuk `nano` (`ftp.gnu.org`, `mirrors.kernel.org`). Mirror dipasang hanya bila arsipnya ber-sha256 sama persis dengan `TERMUX_PKG_SHA256` milik resep upstream (berkas ini tidak menyimpan hash), host berbeda, dan nama berkas sama; hanya baris `TERMUX_PKG_SRCURL` yang berubah. Semua syarat gagal-aman: bila ada yang tidak terpenuhi, resep dibiarkan dan build berjalan seperti 1.3.4.
- `scripts/build-bootstrap.sh`: (1) `apply_source_mirrors` memeriksa sumber di resep sebelum build dan mengalihkannya bila tidak bisa diunduh atau 404/410; sumber yang masih sehat dan cocok tidak disentuh. (2) `apply_mirrors_after_failure` dipanggil di loop percobaan ulang: host yang gagal di log langsung dialihkan ke mirror, tidak lagi ditunggu pulih, dan percobaan ulang jalan tanpa jeda. (3) Ringkasan kegagalan untuk DNS/timeout menunjuk `config/source-mirrors.txt`. (4) `dist/build-info.json` mencatat `source_mirrors`. Variabel baru `TERMUX_SOURCE_MIRRORS` (path berkas atau `off`).
- Destian Doctor: `DTP-022` hanya untuk exit code bukan nol (dulu `exit code 0` ikut dilaporkan sebagai ERROR dan menggelembungkan hitungan menjadi "19 error" padahal penyebab sebenarnya satu). Saran `NET-002` (timeout curl, penyebab utama pada kasus ini) dan `NET-008` menyebut `config/source-mirrors.txt`. Teks aturan checksum diperbarui agar tidak mengatakan kit tidak pernah memakai mirror. `docs/ERROR-CATALOG.md` dibuat ulang.
- `config/source-mirrors.txt` dan `scripts/source_mirrors.py` ditambahkan ke daftar file wajib `validate-project.py` dan `scan`. `docs/TROUBLESHOOTING.md` mendapat bagian baru.
- Tes baru: `tests/test-kit.sh` nomor 38-50 (berkas bawaan valid dan cocok dengan resep snapshot, format salah ditolak, mirror terpasang sebelum build, mirror terpasang setelah gagal tanpa menunggu host, dan tiap kasus gagal-aman: sha256 beda, nama berkas beda, host sama, sumber sehat, checksum beda, resep array, mirror dimatikan mereproduksi perilaku run 5) dan `tests/test_doctor.py` (`ExitCodeZeroTests`).

### Batasan yang diketahui
- Belum diuji: run sungguhan di GitHub Actions. Tes memakai upstream dan `curl` palsu tanpa jaringan. Sandbox tempat patch ini dibuat tidak punya akses internet, jadi arsip `nano-8.5.tar.xz` di `ftp.gnu.org` dan `mirrors.kernel.org` **belum diunduh dan sha256-nya belum dibandingkan**. Yang terverifikasi hanya secara tidak langsung: Guix mengambil nano 8.5 lewat `mirror://gnu/nano/`, dan resep Yocto mencatat nano 8.5 dari `nano-editor.org/dist/v8/`. Bila arsip mirror ternyata berbeda dari resep, mirror ditolak otomatis (log: `Mirror DITOLAK untuk nano`) dan build gagal seperti 1.3.4.
- Hanya `nano` yang punya mirror. Run ini baru sampai paket ke-29; paket sesudahnya (`net-tools`, `patch`, `unzip`, lalu `7zip` dari profil `minimal`) belum pernah dibangun di run mana pun dengan ref ini dan bisa membuka sumber rusak lain. Di snapshot, `net-tools` dan `unzip` mengunduh dari SourceForge. Resep `7zip` memakai bentuk array sehingga tidak bisa ditangani mekanisme override/mirror ini.
- Preflight tetap tidak mengecek semua URL source sekaligus; satu sumber rusak per run masih mungkin muncul sampai daftar mirror/override cukup lengkap.

## 1.3.4 — Perbaikan gagal unduh `dos2unix` (HTTP 404) dan diagnosis yang salah menunjuk penyebab

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 5 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`, run 4): build berhenti di paket `dos2unix` dengan

```
Downloading https://waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz
curl: (22) The requested URL returned error: 404
Failed to download https://waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz
```

Penyebab: bukan gangguan jaringan. Profil `minimal` memuat `7zip`, yang memakai `dos2unix` saat build (`TERMUX_PKG_BUILD_DEPENDS`). Resep `dos2unix` di ref upstream `infra-improvs` masih memakai versi 7.5.2 dari `waterlan.home.xs4all.nl`, dan berkas itu sudah dihapus dari server (404 permanen). Snapshot termux-packages yang ikut di repo ini (`dtp-app/termux-packages`) sudah memakai `dos2unix` 7.5.7 dari `waterlander.net`. Kedua percobaan build gagal dengan hasil sama dan menghabiskan ±75 menit, karena kit menganggap `Failed to download` selalu masalah jaringan lalu menunggu 180 detik dan mengulang.

Hal lain dari log yang sama, semuanya bukan penyebab kegagalan:
- `ERROR: NDK not pointing at a directory!` pada awal percobaan 1: sudah ditangani kit sebelumnya (image builder dibangun dari Dockerfile source, ±9 menit).
- `mv: cannot stat '.../libreadline.a'`, `libhistory.a` dan `rm: cannot remove '.../libtalloc*'`: pesan pembersihan pustaka lama yang diabaikan build, paket sesudahnya tetap dibangun.
- Timeout `mirrors.kernel.org`: curl dan pembungkus unduhan Termux mengulang sendiri, lalu unduhan berhasil.

### Diperbaiki / ditambahkan
- `config/source-url-overrides.txt` (baru) dan `scripts/source_url_overrides.py` (baru): daftar `<paket> <versi> <sha256> <url-arsip>` yang mengganti versi, URL, dan sha256 sebuah resep upstream. Berisi satu baris, `dos2unix` 7.5.7 (nilai dari snapshot repo ini). Dipasang setelah clone dan sebelum build, hanya bila **semua** syarat ini terpenuhi: (1) resep memakai bentuk sederhana (satu VERSION/SRCURL/SHA256), (2) sumber di resep sekarang terbukti mati dengan HTTP 404 atau 410, bukan timeout atau 5xx, (3) arsip pengganti bisa diunduh dan sha256-nya sama persis dengan yang tercatat. Resep tidak pernah dieksekusi, hanya dibaca sebagai teks. Bila ada syarat yang gagal, resep dibiarkan dan build berjalan seperti sebelumnya.
- `scripts/build-bootstrap.sh`: kegagalan unduh yang berakhir HTTP 404/410 kini diperlakukan permanen, jadi tidak diulang (menghemat jeda dan percobaan yang pasti gagal). Ringkasan kegagalan menyebut penyebab yang benar dan menyarankan override, bukan "jalankan ulang". Variabel baru `TERMUX_SOURCE_URL_OVERRIDES` (path berkas atau `off`). `dist/build-info.json`: kunci baru `source_url_overrides`.
- `scripts/destian_doctor`: (1) penyebab utama kini mengutamakan error berkeyakinan sedang/tinggi, jadi tebakan berkeyakinan rendah seperti `No such file or directory` di awal log tidak lagi menutupi penyebab sebenarnya; (2) kejadian timeout/reset/5xx yang langsung diikuti percobaan ulang otomatis (curl `Will retry in` atau Termux `Retrying #N download`) diturunkan menjadi peringatan "pulih"; (3) aturan baru `SHL-014` (INFO) untuk pesan `mv`/`rm` pembersihan `libreadline.a`, `libhistory.a`, `libtalloc*`; (4) saran `NET-005` menjelaskan bahwa 404 itu permanen dan menunjuk ke berkas override. Pada log run 4, penyebab utama kini `NET-005` (404 pada paket `dos2unix`), sebelumnya `SHL-012` (pesan `libreadline.a`).
- `config/source-url-overrides.txt` dan `scripts/source_url_overrides.py` ditambahkan ke daftar file wajib `validate-project.py` dan `scan`. `docs/ERROR-CATALOG.md` dibuat ulang.
- Tes baru di `tests/test-kit.sh` (override URL terpasang, tidak terpasang pada tiap kasus gagal-aman, 404 tidak diulang) dan `tests/test_doctor.py` (penyebab utama, retry otomatis, `SHL-014`).

### Batasan yang diketahui
- Belum diuji: run sungguhan di GitHub Actions. Tes memakai upstream dan `curl` palsu tanpa jaringan. Nilai versi, URL, dan sha256 `dos2unix` 7.5.7 diambil dari resep di snapshot repo ini, bukan dari unduhan langsung. Bila `waterlander.net` tidak menyajikan arsip dengan sha256 itu, override tidak dipasang (log menyebut alasannya) dan build gagal seperti sebelumnya, tetapi kini tanpa mengulang dan dengan pesan yang benar.
- Override mengganti **versi** `dos2unix` dari 7.5.2 ke 7.5.7, sedangkan berkas patch di folder resep upstream tetap dipakai. `dos2unix` hanya alat saat build bagi `7zip`; bila patch tidak cocok dengan 7.5.7, kegagalannya akan muncul sebagai error `patch` yang berbeda dan terlihat jelas di log.
- Paket lain yang sumbernya mati di kemudian hari tidak otomatis tertangani: tambahkan barisnya ke berkas override setelah memeriksa nilai barunya.

## 1.3.3 — Perbaikan gagal "Wrong checksum" pada arsip `foot` (Codeberg)

Diperbaiki berdasarkan log run **Bootstrap + APK TERMUX DTP** 5 Desember 2026 (aarch64, profil `minimal`, ref `infra-improvs`): build berhenti di paket `ncurses` dengan

```
Wrong checksum for https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz
Expected: 02072b8f0aaf26907b6b02293c875539ce52fc59079344e7cf811ab03394cfa3
Actual:   b3fa774983abb5f95aecca4557d146091d8666bc65fb310d4d3e38327357ade9
```

Penyebab: bukan kesalahan konfigurasi project dan bukan unduhan terpotong (ukuran arsip lengkap, 599 KB). Resep `ncurses` memakai arsip source `foot` dari Codeberg untuk terminfo `foot`; arsip `archive/<tag>.tar.gz` dibuat ulang oleh server saat diminta, sehingga checksumnya bisa berubah walau tag sama. Ini kesimpulan dari log dan perilaku umum Forgejo; isi arsip lama tidak bisa dibandingkan lagi karena hanya checksumnya yang tercatat. Menjalankan ulang tidak membantu: checksum yang disajikan server sekarang tetap berbeda dari resep.

Satu hal lain dari log yang sama: pada percobaan 1 muncul `ERROR: NDK not pointing at a directory!`. Itu sudah ditangani kit sebelumnya (image builder dibangun dari Dockerfile source, ±10 menit, tidak memakai jatah percobaan) dan **bukan** penyebab kegagalan akhir.

### Diperbaiki / ditambahkan
- `config/source-checksum-overrides.txt` (baru): daftar `<sha256-lama> <sha256-baru> <url-arsip>`. Berisi satu baris untuk `foot` 1.23.1 (nilai dari log di atas).
- `scripts/build-bootstrap.sh`: fungsi `apply_source_checksum_overrides`, dijalankan setelah clone dan sebelum build. Checksum di resep hasil clone hanya diganti bila **semua** syarat ini terpenuhi: (1) checksum lama memang ada di `build.sh` resep, (2) arsip diunduh dari URL-nya sebelum build dan sha256-nya sama persis dengan nilai baru, (3) arsip adalah tar.gz yang valid. Bila ada syarat yang gagal, resep dibiarkan dan build tetap gagal seperti sebelumnya (fail-closed); bila upstream sudah memperbarui resepnya, baris override otomatis tidak terpakai. Format berkas divalidasi pada `--validate-only`. Nonaktifkan dengan `TERMUX_SOURCE_CHECKSUM_OVERRIDES=off`, atau tunjuk berkas lain dengan path.
- `dist/build-info.json`: kunci baru `source_checksum_overrides` mencatat override yang benar-benar dipasang (checksum di resep, checksum baru, URL, berkas resep), jadi terlihat jelas dari artifact.
- `scripts/destian_doctor`: saran perbaikan DTP-027 kini menjelaskan penyebab arsip yang dibuat ulang dan cara memakai berkas override. Aturan baru `SHL-013` (INFO): pesan `Failed to connect to socket /run/dbus/system_bus_socket` pada build image Docker tidak lagi dilaporkan sebagai error "Berkas atau folder tidak ditemukan" (di laporan sebelumnya muncul sebagai F002 dan F003; keduanya bukan penyebab kegagalan). Katalog dibuat ulang (133 pola log).
- `config/source-checksum-overrides.txt` ditambahkan ke daftar file wajib `validate-project.py` dan `scan`.
- Tes baru di `tests/test-kit.sh` (nomor 21-27): berkas bawaan valid; format salah ditolak; tanpa override build gagal checksum; override terpasang bila arsip cocok dan tercatat di `build-info.json`; tidak terpasang bila server menyajikan arsip lain, bila arsip bukan tar.gz, atau bila checksum lama sudah tidak ada di resep. Tes dipastikan gagal bila pemasangan override dimatikan.

### Batasan yang diketahui
- Checksum baru `b3fa7749...` diambil dari log runner, bukan dibandingkan dengan arsip asli: kit hanya bisa memastikan arsip yang disajikan Codeberg saat build sama dengan yang tercatat, bukan bahwa isinya identik dengan arsip lama. Yang terdampak hanya terminfo `foot` (`foot.info`, dikompilasi `tic`); tidak ada kode foot yang ikut dikompilasi di bootstrap. Periksa dulu isi arsip sebelum menambah baris override untuk arsip lain.
- Bila Codeberg mengubah arsipnya lagi, override tidak dipasang dan build gagal dengan pesan yang menjelaskan hal itu; perbarui nilai baru di berkas override setelah memeriksa arsipnya.
- Belum diuji: run sungguhan di GitHub Actions. Tes memakai upstream dan `curl` palsu tanpa jaringan.

## 1.3.2 — Versi aplikasi TERMUX DTP menjadi 1.0.0

Atas permintaan: `dtp-app/app/build.gradle` sekarang `versionName "1.0.0"` dan `versionCode 10000` (sebelumnya `1.0.3` / `10003`). Hanya nomor versi; workflow tidak berubah.

- `versionCode` 10000 > 118, sehingga APK ini bisa memperbarui TERMUX DTP bawaan generator yang bernomor 0.118.0. APK 1.0.1-1.0.3 (versionCode 10001-10003) tidak bisa ditimpa (Android menolak downgrade): uninstal dulu bila pernah dipasang.
- Dicatat di `dtp-app/CATATAN_PERBAIKAN.md` (v8.4), `dtp-app/README_DESTIAN.md`, `dtp-app/BUILD_RILIS_PLAY_STORE.md`, dan README.

## 1.3.1 — termux-packages ikut di dalam dtp-app

Atas permintaan: salinan `termux-packages` dari TERMUX DTP 1.0.3 dikembalikan ke `dtp-app/termux-packages/` supaya seluruh project bisa dibawa dan diubah langsung dari satu repo.

- `dtp-app/.gitignore`: aturan `build/` sebelumnya membuat 91 file source `termux-packages/scripts/build/**` terabaikan saat `git push` (hilang diam-diam). Ditambah pengecualian `!/termux-packages/**/build/`; folder `build/` hasil Gradle (`app/build/` dst.) tetap diabaikan.
- `.gitignore` root: `llvm-snapshot.gpg.key` (kunci GPG publik) dikecualikan dari aturan `*.key`.
- `scripts/destian_doctor/scan.py`: `dtp-app/termux-packages` dikecualikan dari pemindaian proyek (source pihak ketiga; patch upstream sengaja memakai akhir baris CRLF, jika tidak, 66 temuan palsu).
- Perilaku workflow **tidak berubah**: `build-dtp-apk.yml` dan jalur A tetap membangun bootstrap dari upstream `agnostic-apollo/termux-packages` (ref `infra-improvs`), bukan dari salinan lokal. Salinan lokal berasal dari `termux/termux-packages` dan tidak punya opsi `--packages-post-additional` serta `--no-build-unneeded-subpackages` yang dipakai `scripts/build-bootstrap.sh`, jadi tidak bisa dipakai langsung tanpa perubahan lebih lanjut.

## 1.3.0 — Bootstrap + APK TERMUX DTP sekali jalan (jalur C)

Ditambahkan atas permintaan: dua zip (Induk 1.2.0 dan `termux-destian-v8_3-versi-1_0_3`) digabung jadi satu project, dan satu workflow membangun bootstrap sekaligus APK-nya.

Baru:
- `.github/workflows/build-dtp-apk.yml` (**Termux Destian DTP APK Sekali Jalan**): satu job membangun bootstrap `com.destian.termux` (profil `minimal` bawaan, `aarch64` bawaan), memeriksa asal bootstrap (`dist/build-info.json`), menaruhnya di `dtp-app/app/src/main/cpp/`, menyiapkan NDK, lalu `gradlew assembleDebug` untuk APK TERMUX DTP. Artifact: `termux-dtp-apk-<run>`, `termux-destian-diagnosis-<run>`, dan `dtp-bootstrap` (untuk dipakai ulang).
- Input `reuse_bootstrap_run_id`: lewati build bootstrap dan ambil `dtp-bootstrap` dari run sebelumnya (`gh run download`), sehingga run hanya membangun APK.
- `dtp-app/`: source TERMUX DTP 1.0.3 (tanpa `.github`; `termux-packages` dikembalikan di 1.3.1).
- `docs/DTP-APK.md`; `scripts/validate-project.py` memeriksa file, marker workflow baru, dan ID aplikasi di `dtp-app/app/build.gradle`; `project-checks.yml` ikut memvalidasi YAML baru.

Tidak berubah: jalur A (`termux-generator.yml`), jalur B (`build-termux-app.yml`), dan Destian Doctor.

Belum diuji: run sungguhan di GitHub Actions (NDK, Gradle, `gh run download`).

## 1.2.0 — Detektor error (Destian Doctor)

Ditambahkan atas permintaan: deteksi error yang lengkap (tahu **di mana** errornya, ada **peringatan**, ada **cara memperbaiki yang benar**) dengan laporan yang **bisa diunduh**.

Baru:
- `scripts/destian-doctor.py` dan paket `scripts/destian_doctor/` (Python 3.8+, tanpa pustaka luar). Perintah `analyze` (log: berkas, folder, `.gz`, arsip log ZIP GitHub, atau stdin), `scan` (project, lingkungan, input workflow), `rules`, `explain`.
- 131 aturan pola log dan 42 pemeriksaan project/lingkungan/input (`docs/ERROR-CATALOG.md`, dibuat otomatis dari kode dan dijaga sinkron oleh tes). Tiap temuan memuat tingkat, penyebab, langkah perbaikan, keyakinan (tinggi/sedang/rendah), lokasi di log (berkas dan baris), tahap (percobaan build, paket, patch, task Gradle, langkah image Docker), lokasi kode (`berkas:baris:kolom` dan cuplikannya bila ada di project), serta pesan asli beserta baris sekitarnya.
- Penyebab utama dipilih dari error ROOT paling awal yang belum dilampaui percobaan ulang; error yang terjadi pada percobaan sebelumnya atau yang pulih karena build akhirnya berhasil diturunkan menjadi peringatan bertanda *pulih*. Akibat (exit code, "Build gagal", dst.) dipisahkan dari penyebab.
- Laporan: `diagnosis-report.html` (mandiri, mode gelap, nyaman di HP, tanpa JavaScript), `.md`, dan `.json`. Rahasia (token GitHub/HF/AWS, kredensial di URL, `password=...`) disamarkan. Seluruh isi log di-escape di HTML.
- `scan` memeriksa: folder pembungkus (tab Actions kosong), file wajib, CRLF/BOM/UTF-8, tab di YAML, sintaks YAML dan kunci ganda, `bash -n` dan shellcheck, sintaks Python, hunk patch, profil paket, VERSION vs CHANGELOG, `workflow_dispatch`/izin/versi action, ekspresi input di `run:`, backtick di `echo`, token di URL remote Git, file besar (batas 100 MB GitHub), dan lingkungan (Bash/Python, perintah, disk, RAM). `--probe` mengecek DNS/TCP ke server sumber.
- Validasi input (`IN_*` jalur B, `TERMUX_*` jalur A) dicerminkan dari validasi asli; tes membandingkan hasilnya dengan menjalankan `build-bootstrap.sh --validate-only` dan langkah **Validate inputs** sungguhan.
- `.gitattributes` memaksa akhir baris LF; `.gitignore` mengabaikan `diagnosis/`.

Perubahan workflow:
- Jalur A dan B: langkah **Diagnose build (Destian Doctor)** (`if: always()`, `continue-on-error: true` supaya detektor tidak pernah menggagalkan atau menutupi hasil build) dan artifact **`termux-destian-diagnosis-<run>`** (30 hari, kecil, selalu diunggah). Ringkasan juga tampil di **Summary** run dan sebagai anotasi.
- Output langkah pengecekan dan build di-`tee` ke `$RUNNER_TEMP/diag/` agar log konsol utuh (termasuk pesan `[ERROR]` dan `Build percobaan N`) bisa dianalisis. Status job dan tiap langkah (`steps.<id>.outcome`) diteruskan ke detektor; langkah diberi `id`.
- `project-checks.yml`: `timeout-minutes: 30`, `python3-yaml`, `py_compile`, `tests/test-doctor.sh`, pemindaian project oleh detektor (`--exit-code`), dan artifact `termux-destian-project-diagnosis`.
- `scripts/validate-project.py`: file dan marker baru.

Diuji: 79 tes `tests/test-doctor.sh` (tiap aturan harus mengenali contohnya sendiri; jalur cepat setara dengan jalur lambat; skenario nyata `build-bootstrap.sh` pada lingkungan palsu `tests/test-kit.sh` ditambah uji ujung-ke-ujung di `test-kit.sh`; mutasi project untuk tiap pemeriksaan `scan`; paritas validasi input; XSS, redaksi rahasia, path traversal, pelepasan perintah workflow; 1 juta baris log diproses sekitar 11 detik). Langkah **Diagnose** dari YAML dijalankan lokal dengan substitusi manual `${ }`.

Belum diuji: run sungguhan di GitHub Actions (ketersediaan PyYAML/shellcheck di runner, perilaku `tee`, tampilan artifact di HP), dan pesan alat selain kit (Gradle, Docker, apt, Git, Actions) hanya dengan contoh sintetis. Detektor berbasis pola, jadi temuan berkeyakinan sedang/rendah adalah dugaan.

## 1.1.2 — Perbaikan gagal download `foot` dari codeberg.org

Diperbaiki berdasarkan log build GitHub Actions 18 November 2026 (workflow **Generator Bootstrap Termux Destian**, run #2, langkah **Build bootstrap archives**, gagal setelah 20 menit): `Failed to download https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz` dengan `curl: (6) Could not resolve host: codeberg.org`, lalu `Failed to build package 'bash' for arch 'aarch64'`.

Penyebab: bukan kesalahan konfigurasi project. Resep `ncurses` di termux-packages memakai arsip source `foot` dari codeberg.org (untuk terminfo `foot`), dan `bash` bergantung pada `ncurses` lewat `readline`, jadi build berhenti di paket yang pertama membutuhkannya. Pada 18 November 2026 domain `codeberg.org` ditangguhkan registrar (status `clientHold`) sehingga DNS tidak me-resolve domain itu dari mana pun; Codeberg melaporkan delegasi dipulihkan di hari yang sama, dengan jeda propagasi DNS. Waktu log (07:49 UTC) cocok dengan gangguan itu. Ini kesimpulan dari log dan laporan publik, belum dibuktikan dengan menjalankan ulang build di GitHub Actions.

Kelemahan project yang membuat kegagalan ini lebih mahal dari seharusnya:
- Cek koneksi hanya memeriksa `github.com`, `git.kernel.org`, `mirrors.kernel.org`. Host yang benar-benar gagal tidak diperiksa, sehingga percobaan ulang dilakukan walau hasilnya pasti sama dan 20 menit terbuang.
- Pesan penyebab di akhir log menyalahkan NDK (`Penyebab: NDK di image Docker tidak sama...`) padahal penyebab sebenarnya DNS. Pesan dibuat dari seluruh `build.log` (semua percobaan), bukan dari percobaan terakhir.

### Diperbaiki
- `scripts/build-bootstrap.sh`: `https://codeberg.org` ditambahkan ke host bawaan cek koneksi.
- `scripts/build-bootstrap.sh`: host yang muncul di baris `Failed to download <url>` atau `Could not resolve host: <host>` otomatis ditambahkan ke cek koneksi sebelum percobaan ulang. Script menunggu host itu pulih (sampai `TERMUX_PREFLIGHT_WAIT_SECONDS`) dan membatalkan percobaan ulang bila tetap mati, alih-alih mengulang build yang pasti gagal. Jeda `TERMUX_BUILD_RETRY_DELAY` kini dijalankan setelah host pulih, bukan sebelumnya.
- `scripts/build-bootstrap.sh`: penyebab kegagalan ditentukan dari 200 baris terakhir log **percobaan terakhir** (NDK, DNS, jaringan/server, checksum, atau lainnya) dan ditulis ke `dist/failure-summary.txt`, termasuk daftar URL yang gagal diunduh. Workflow menampilkannya pada halaman ringkasan run.
- `scripts/build-bootstrap.sh`: pemeriksaan daftar paket memakai `"${array[*]}"` padahal `IFS` global adalah newline, sehingga paket duplikat tidak pernah dibuang dan `7zip` tidak terdeteksi bila profile berisi banyak paket (verifikasi `bin/7zz` terlewat untuk profile `standard` dan `developer`). Diganti fungsi `has_package`.
- `scripts/verify-bootstrap.sh`: **gagal palsu pada ZIP besar**. `printf ... | grep -q` dengan `set -o pipefail` gagal bila `grep` berhenti lebih dulu dan `printf` menerima SIGPIPE; pada ZIP berisi 12.000 entri pemeriksaan gagal sekitar 2 dari 5 kali dengan pesan `SYMLINKS.txt tidak ditemukan` padahal ada. Daftar isi sekarang ditulis ke file sementara. Bug ini belum pernah muncul karena tidak ada build yang sampai ke langkah verifikasi.
- `scripts/verify-bootstrap.sh`: binary 7zip diterima bila berupa `bin/7zz`, `7z`, `7za`, atau `7zr`, baik sebagai berkas asli maupun symlink yang dicatat di `SYMLINKS.txt`.

### Ditambahkan
- `scripts/wait-for-sources.sh` dan langkah **Check source servers** pada `build-termux-app.yml` (jalur B): build APK berhenti sejak awal bila `github.com`, `codeberg.org`, `git.kernel.org`, atau `mirrors.kernel.org` tidak dapat dijangkau, alih-alih gagal setelah berjam-jam.
- Tes pada `tests/test-kit.sh` (tanpa jaringan dan Docker): DNS host mati, host pulih saat percobaan ulang, pesan penyebab tidak menyalahkan NDK bila percobaan terakhir gagal DNS, deduplikasi paket, deteksi 7zip pada profile `standard`, 7zip sebagai symlink, verifikasi stabil 12 kali pada ZIP 12.000 entri, dan `wait-for-sources.sh`. Tes baru dipastikan gagal bila dijalankan terhadap script versi 1.1.1.

### Batasan yang diketahui
- Tidak ada kode yang dapat menjamin build berhasil bila server sumber mati. Perbaikan ini membuat kegagalan semacam itu cepat, jelas penyebabnya, dan tidak menyalahkan hal yang salah.
- Perbaikan belum dijalankan penuh di GitHub Actions. Tes memakai Docker, curl, dan upstream palsu; `shellcheck` tidak tersedia di lingkungan penyusunan, jadi hanya `bash -n` dan tinjauan manual yang dilakukan (workflow **Project Checks** menjalankan `shellcheck` sungguhan).
- Bila Codeberg kelak mengubah isi arsip `foot` 1.23.1, build berhenti dengan checksum tidak cocok; kit ini tidak memasang mirror pengganti karena arsip pengganti harus sama persis dengan checksum resep upstream.

## 1.1.1 — Perbaikan job mati di langkah APK

Diperbaiki berdasarkan log build GitHub Actions 17 November 2026 (job **Build APK dan bootstrap**, 1 jam 53 menit): bootstrap dan APK `termux-x11`, `termux-app`, `termux-api`, `termux-boot`, `termux-float` selesai (`BUILD SUCCESSFUL`), lalu job mati tepat saat `termux-gui` memulai Gradle Daemon dengan `Process completed with exit code 143` dan `The runner has received a shutdown signal`. Itu bukan error kompilasi dan bukan timeout (batas job 360 menit).

Penyebab (kesimpulan dari log, belum dibuktikan di GitHub Actions sungguhan): tiap aplikasi memakai versi Gradle berbeda (9.9.1, 9.2.1, 8.9, 8.5, 8.10.2), sehingga tiap aplikasi memulai daemon Gradle baru yang tidak dipakai ulang dan tidak pernah dihentikan. Daemon (dan Kotlin daemon) menumpuk, ditambah `org.gradle.jvmargs=-Xmx8192M` pada `termux-app`, sampai RAM runner habis dan runner dimatikan.

### Diperbaiki
- `app-generator/scripts/termux_generator_steps.sh`: semua pemanggilan Gradle sekarang lewat `run_gradle`, yaitu `./gradlew --no-daemon ...`, lalu `./gradlew --stop` dan (di CI) membersihkan sisa proses Gradle/Kotlin daemon, termasuk saat build gagal.
- `app-generator/f-droid-patches/app-patches/increase-gradle-memory.patch`: batas heap Gradle `termux-app` 8192M diturunkan menjadi 4096M.

### Ditambahkan
- Log `[*] Sumber daya (sebelum/sesudah ./gradlew ...)` berisi `free -m` dan `df -h` di tiap langkah Gradle agar kehabisan RAM/disk terlihat di log.
- Tes `run_gradle` pada `tests/test-app-generator.sh` (memakai `gradlew` palsu): memastikan `--no-daemon`, `--stop`, status gagal diteruskan, dan tidak ada `./gradlew` langsung.

### Batasan yang diketahui
- Tidak ada pesan OOM di log, jadi kehabisan RAM adalah dugaan terkuat, bukan bukti. Bila job mati lagi, bandingkan baris `Sumber daya` terakhir di log.

## 1.1.0 — Induk

Menggabungkan **Termux Destian Bootstrap Generator FULL 1.0.2** dan **termux-generator** (snapshot 30 Oktober 2026) menjadi satu repository induk.

### Ditambahkan
- `app-generator/`: salinan termux-generator upstream (build APK + bootstrap dengan nama package kustom).
- Workflow **Termux Destian App Generator** (`build-termux-app.yml`): bawaan `com.destian.termux`, tipe `f-droid`, arsitektur `aarch64`. Input divalidasi lebih dulu, diteruskan lewat variabel lingkungan, log build selalu diunggah.
- `tests/test-app-generator.sh`: tes tanpa jaringan/Docker untuk parsing opsi, aturan nama, penggantian nama dan migrasi folder, `apply_patches`, serta script langkah workflow dengan `build-termux.sh` palsu.
- `scripts/validate-project.py`: pemeriksaan integritas seluruh file `.patch` (jumlah baris tiap hunk), kecocokan opsi CLI `build-termux.sh` dengan workflow, dan kesamaan `VERSION` dengan entri teratas changelog.
- `docs/APP-GENERATOR.md`.

### Diperbaiki
- Workflow upstream: input `user-path` menimpa nama package (`TERMUX_APP__PACKAGE_NAME`) sehingga opsi `--user-path` tidak pernah diteruskan. Diganti oleh `build-termux-app.yml`.
- `app-generator/build-termux.sh`: opsi `--architectures` tanpa argumen memakai `return` di luar fungsi; sekarang `exit 1`.
- `app-generator/play-store-patches/bootstrap-patches/build-bootstraps.patch`: satu baris konteks tanpa spasi awal diperbaiki.
- `project-checks.yml` kini memeriksa kedua workflow dan kedua set tes, serta berjalan juga saat `app-generator/`, `docs/`, atau `VERSION` berubah.

### Diubah
- `app-generator/scripts/termux_generator_utils.sh`: `apply_patches` mencetak nama patch yang sedang diterapkan.
- README, `docs/UPLOAD-FROM-ANDROID.md`, `docs/TROUBLESHOOTING.md`, `docs/ANDROID-APP-INTEGRATION.md`, `docs/SECURITY.md`, dan `NOTICE.md` disesuaikan dengan dua jalur build.
- Script jalur A (`scripts/build-bootstrap.sh`, `scripts/verify-bootstrap.sh`) dan workflow `termux-generator.yml` tidak diubah.

### Batasan yang diketahui
- Versi gabungan ini belum dijalankan penuh di GitHub Actions. Pemeriksaan yang dilakukan bersifat statis dan memakai Docker/upstream palsu.
- Patch `app-generator/` mengikuti kondisi `termux-packages` pada 30 Oktober 2026; patch bisa gagal diterapkan bila upstream berubah.
- Jalur B tidak memiliki percobaan ulang otomatis, pencocokan image Docker, maupun `SHA256SUMS` seperti jalur A.

## 1.0.2

Diperbaiki berdasarkan log build GitHub Actions yang gagal pada 17 November 2026 (pukul 04:34 UTC): build berhenti kurang dari satu detik setelah dimulai, saat membangun paket `bash`, dengan pesan `ERROR: NDK not pointing at a directory!`. Pada run sebelumnya, source dan script yang sama berhasil membangun sekitar 70 paket; yang berubah adalah image Docker `ghcr.io/termux/package-builder:latest` yang selalu diunduh versi terbarunya, sedangkan branch `infra-improvs` lebih lama dari `master` dan mengharapkan NDK lain. Ini kesimpulan dari log, belum dibuktikan pada GitHub Actions sungguhan.

### Ditambahkan
- `ensure_builder_image` di `scripts/build-bootstrap.sh`: sebelum `clean.sh`, script membaca versi NDK yang diharapkan dari `scripts/properties.sh` source, membandingkannya dengan NDK di dalam image, dan bila jelas tidak cocok membangun image dari `scripts/Dockerfile` milik source itu sendiri dengan tag yang sama sehingga `run-docker.sh` memakainya.
- Pemulihan otomatis: bila build tetap berhenti dengan `NDK not pointing at a directory` (misalnya versi NDK tidak terbaca), image dibangun dari Dockerfile source dan build diulang **satu kali**. Pemulihan ini tidak memakai jatah **Build attempts**.
- Input workflow **Builder image** (`TERMUX_BUILDER_IMAGE_MODE`): `auto` (bawaan), `pull` (image upstream apa adanya), `local` (selalu build dari Dockerfile source).
- `image-build.log` pada artifact, dan `builder_image_source` (`pulled` atau `local`) pada `build-info.json`.
- Pembersihan paket besar bawaan runner (hanya di GitHub Actions dan hanya saat image dibangun lokal) agar disk cukup.
- Tes smoke baru dengan Docker palsu untuk image cocok, tidak cocok, tidak terdeteksi, error NDK permanen, mode `pull`, dan mode `local`.

### Batasan yang diketahui
- Build image lokal menambah sekitar 15-25 menit dan belum diuji pada GitHub Actions sungguhan (tes memakai Docker palsu).
- Bila Dockerfile source sendiri gagal dibangun, atau error NDK tetap ada setelah image dibangun, build berhenti dengan petunjuk dan `image-build.log`.

## 1.0.1

Diperbaiki berdasarkan log build GitHub Actions yang gagal pada 17 November 2026: build berjalan 1 jam 21 menit, lalu berhenti karena runner tidak dapat terhubung ke `git.kernel.org` saat mengunduh source `dash` (`Failed to download ...dash-0.5.13.5.tar.gz`, `curl: (28) Connection timed out`). Sekitar 70 paket yang sudah selesai ikut terbuang.

### Ditambahkan
- Percobaan build otomatis (`TERMUX_BUILD_ATTEMPTS`, bawaan 2; input workflow **Build attempts**). Build hanya diulang bila 200 baris terakhir log memuat pola kegagalan download/jaringan. Kegagalan kompilasi tidak diulang.
- Cek koneksi ke `github.com`, `git.kernel.org`, dan `mirrors.kernel.org` sebelum build dimulai dan sebelum setiap percobaan ulang (`TERMUX_PREFLIGHT_*`).
- Clone upstream diulang sampai 3 kali.
- `build-info.json` mencatat `build_attempts_used`.
- Test end-to-end retry memakai upstream palsu (tanpa jaringan dan tanpa Docker) pada `tests/test-kit.sh`.
- Pemeriksaan statis yang mendeteksi backtick tanpa escape di dalam `echo "..."` pada workflow.

### Diperbaiki
- Ringkasan hasil build di workflow tidak menampilkan nama file ZIP karena backtick di dalam tanda kutip ganda dieksekusi sebagai perintah (`command not found`).
- Teks bantuan script menyebut `TERMUX_EXTRA_PACKAGES` hanya untuk profile `custom`, padahal kode menambahkannya ke semua profile.
- README dan `docs/PACKAGES.md` menyebut `clang` ada di profile `developer`, padahal `config/package-profiles/developer.txt` tidak memuatnya. Dokumen disesuaikan dengan isi file.

### Batasan yang diketahui
- Percobaan ulang tidak menjalankan `clean.sh`. Apakah paket yang sudah selesai dilewati bergantung pada upstream dan belum diuji pada GitHub Actions sungguhan. Bila tidak dilewati, percobaan ulang membangun dari awal.
- Retry tidak dapat memperbaiki server sumber yang mati lebih lama dari batas tunggu.

## 1.0.0

Rilis awal.
