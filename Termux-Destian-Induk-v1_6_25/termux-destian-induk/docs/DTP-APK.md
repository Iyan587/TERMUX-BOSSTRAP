# Jalur C — Bootstrap + APK TERMUX DTP sekali jalan

Workflow **Termux Destian DTP APK Sekali Jalan** (`.github/workflows/build-dtp-apk.yml`) menggabungkan dua pekerjaan dalam satu run:

1. Membangun bootstrap `com.destian.termux` (skrip yang sama dengan jalur A: `scripts/build-bootstrap.sh`).
2. Meletakkan `bootstrap-<arsitektur>.zip` ke `dtp-app/app/src/main/cpp/`, lalu membangun APK **TERMUX DTP** dari source di `dtp-app/` dengan Gradle (`assembleDebug`).

3. Sesudah Gradle, langkah **Verify APK embeds the built bootstrap** (`scripts/verify-apk-bootstrap.py`) membongkar APK dan memastikan bootstrap di dalamnya sama dengan `dist/bootstrap-<arsitektur>.zip`. Bila berbeda (mis. Gradle menimpanya dengan bootstrap resmi `com.termux`), langkah gagal dan APK tidak dikumpulkan.

Hasil: artifact `termux-dtp-apk-<run>` berisi APK, `APK-SHA256SUMS`, `build-info.json`, dan `SHA256SUMS` bootstrap.

## Source aplikasi

`dtp-app/` adalah project `termux-destian-v8_3-versi-1_0_3` (TERMUX DTP, versi sekarang **1.0.1** / `versionCode 10001` (kit 1.6.9; sebelumnya 1.0.0 / 10000), `applicationId com.destian.termux`) tanpa folder `.github`. Folder `dtp-app/termux-packages/` (salinan bawaan project itu, ±73 MB) ikut disimpan supaya mudah dibawa dan diubah, **tetapi workflow tidak membacanya**: bootstrap tetap dibangun dari upstream oleh `scripts/build-bootstrap.sh`, jadi mengubah isi folder itu tidak mengubah hasil build workflow. Untuk memperbarui aplikasi, ganti isi `dtp-app/` dengan source baru; jangan ubah ID aplikasi (harus tetap `com.destian.termux`, diperiksa oleh `scripts/validate-project.py`).

## Mengisi form (Redmi Note 9)

| Kolom | Nilai |
| --- | --- |
| Arsitektur | `aarch64` |
| Paket di dalam bootstrap | `minimal` |
| Paket tambahan | kosong (paket wajib `config/paket-wajib*.txt` sudah otomatis ikut) |
| ID run bootstrap lama | kosong untuk run pertama |
| Format Android 10+ | aktif |
| Lewati subpackage tak perlu | aktif (otomatis mati bila ada paket tambahan selain `7zip`) |
| Percobaan build | `2` (diulang hanya bila gagal karena jaringan) |
| Image builder | `auto` |

## Unduh log (1.6.4)

Buka run, pilih **Ringkasan** (Summary), lalu ketuk **Ringkasan error** (berkas .txt) atau **Log mentah lengkap** (.zip). Keduanya tersedia setelah run selesai, termasuk run yang gagal.

## Cache otomatis (1.6.3)

Run yang berhasil membangun bootstrap menyimpannya ke cache. Run berikutnya dengan input, skrip bootstrap, dan commit upstream yang sama memakainya tanpa membangun ulang. Aktifkan `rebuild_bootstrap` untuk memaksa bangun dari source. Pada run yang membangun dari source, APK bisa diunduh dari halaman run sebelum paket repo selesai.

## Super cepat: pakai ulang bootstrap

Bootstrap adalah bagian paling lama (puluhan menit sampai beberapa jam). Setiap run yang membangun bootstrap menyimpannya sebagai artifact `dtp-bootstrap` (30 hari). Untuk build berikutnya (mis. setelah mengubah kode aplikasi), isi kolom **ID run bootstrap lama** dengan angka di URL run sebelumnya (`.../actions/runs/<ANGKA>`). Run itu hanya membangun APK, kira-kira belasan menit. Syarat: arsitektur dan ID aplikasi sama, dan artifact belum kedaluwarsa.

## Berkas yang dihapus dari kit

Kode dikirim ke repo dengan menimpa berkas dari zip, jadi berkas yang sudah dihapus dari kit tetap tinggal di repo dan ikut dikompilasi (kasus nyata: run 13, `AnimasiLatarView.java`). Langkah **Remove stale files** (`scripts/prune-removed-files.sh`) menghapus dari pohon kerja build semua jalur di `config/removed-files.txt` sebelum bootstrap dan APK dibangun. Setiap kali sebuah berkas dihapus dari `dtp-app/` di kit, tambahkan jalurnya ke daftar itu. Rincian dan cara membersihkan repo: `docs/TROUBLESHOOTING.md`.

## Batasan

- Aturan 1 mutlak: hanya satu workflow (lihat ATURAN-1-MUTLAK.txt).
- Sejak 1.6.11 workflow membangun APK **RILIS** universal (`assembleRelease`) yang ditandatangani kunci dari secret `DESTIAN_KEYSTORE_*` (buat dengan alur kerja 6 "Bikin Tanda Tangan"). Tanpa secret itu build berhenti dengan pesan jelas.
- Varian bootstrap `apt-android-7`, `minSdk` 24: Android 7 sampai 16. Android 5/6 tidak didukung.
- Plugin (API, Boot, Float, dst.) tidak ikut dibangun; itu tugas jalur B (`build-termux-app.yml`).
- `scripts/verify-apk-bootstrap.py` diuji dengan APK sintetis (`tests/test-kit.sh` 90-94), belum dengan APK hasil Gradle sungguhan.
- Belum diuji di GitHub Actions sungguhan: pemasangan SDK/NDK oleh `scripts/prepare-android-sdk.sh` (unduhan cmdline-tools dari `dl.google.com` dan `sdkmanager --install`), kompilasi Gradle di runner, dan unduhan artifact lewat `gh run download`. Skripnya sudah diuji offline (`tests/test-android-sdk.sh`) dengan `curl` dan `sdkmanager` tiruan. Nomor build cmdline-tools di skrip (`13114758 11479570 11076708`) berasal dari ingatan, belum diperiksa ke server Google; bila semuanya 404, set `ANDROID_CMDLINE_TOOLS_URL`. Bila gagal, buka artifact `termux-destian-diagnosis-<run>`.
