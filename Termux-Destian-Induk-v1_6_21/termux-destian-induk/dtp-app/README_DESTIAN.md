# TERMUX DTP

Ini source **Termux resmi** (`termux-app-master`) yang **hanya diganti nama aplikasinya** menjadi `TERMUX DTP`.
Semua yang lain memakai nama dan nilai resmi Termux supaya bootstrap, `pkg`, dan plugin Termux berjalan normal.

## Yang diubah dari Termux resmi

| Yang diubah | Lokasi |
|---|---|
| Nama aplikasi `TERMUX DTP` (label launcher, judul notifikasi, teks UI) | `app/build.gradle` (`manifestPlaceholders.TERMUX_APP_NAME`), `app/src/main/res/values/strings.xml` (entity `TERMUX_APP_NAME`), `termux-shared/src/main/res/values/strings.xml` (entity `TERMUX_APP_NAME`), `termux-shared/.../TermuxConstants.java` (`TERMUX_APP_NAME`) |
| Ikon launcher milik Anda | `app/src/main/res/mipmap-*`, `drawable-nodpi/ic_launcher_foreground.png` |
| Pengecekan path berspasi (hanya memberi pesan error yang jelas; tidak mengubah hasil build) | `settings.gradle` |

Untuk mengganti nama lagi, ubah keempat tempat nama aplikasi di atas ke nama yang sama.

## Yang sengaja TIDAK diubah (resmi)

- Application ID / package: `com.destian.termux`, `sharedUserId`: `com.destian.termux` (namespace dan paket Java juga `com.destian.termux` sejak kit 1.6.0)
- Prefix: `/data/data/com.destian.termux/files/usr`
- Versi aplikasi: `versionName 1.0.1`, `versionCode 10001` (kit 1.6.9, dinaikkan dari `1.0.0`/`10000` atas permintaan pemilik; sebelumnya v8.4 mengubahnya dari `1.0.3`/`10003`; sebelumnya naik dari `1.0.2`/`10002` di v8.0; sebelumnya diubah di v7.7 dari `0.118.0`/`118`; versionCode wajib naik agar bisa memperbarui pemasangan lama)
- Bootstrap resmi `bootstrap-2026.02.12-r1+apt.android-7` dengan checksum SHA-256 bawaan upstream, diunduh otomatis oleh `downloadBootstraps`
- `TermuxInstaller.java` (kode instalasi bootstrap) dan seluruh kode lain
- Android Gradle Plugin 9.4.0, Gradle 9.6.0, `minSdkVersion 24` (Android 7+); NDK 29.0.14206865
- Debug keystore resmi (`app/testkey_untrusted.jks`), hanya untuk build debug. Build rilis memakai keystore sendiri (v8.1)
- Folder `termux-packages/` = salinan resmi tanpa perubahan

## Perhatian

- ID `com.destian.termux` berbeda dari Termux resmi: bisa dipasang berdampingan. Plugin resmi (Termux:API, Boot, dll.) memakai ID `com.termux.*` dan TIDAK cocok dengan aplikasi ini.
- APK debug ditandatangani dengan test key publik upstream, sama seperti APK debug GitHub Termux resmi. Itu yang membuat plugin Termux (Termux:API, Boot, Widget, dll.) versi GitHub bisa berbagi user ID. Jangan bagikan APK debug ini ke orang lain; untuk rilis publik pakai keystore pribadi.

Cara build dan persiapan instalasi: lihat [BUILD_ANDROID_STUDIO.md](BUILD_ANDROID_STUDIO.md).

## v8.1

Siap build rilis: APK **universal**, **AAB**, dan tanda tangan keystore milik sendiri. Panduan lengkap dan peringatan syarat Play Store ada di [BUILD_RILIS_PLAY_STORE.md](BUILD_RILIS_PLAY_STORE.md). Versi aplikasi tetap 1.0.3. **Belum dibangun dan belum diuji di perangkat.**

## v8.0

Buffer I/O terminal, ekstraksi bootstrap, dan penerimaan berkas kini **adaptif sampai 1024 KB**: mulai kecil (prompt biasa hanya memakai sekitar 56 KB per sesi) dan membesar bertahap saat output deras atau paste panjang, lalu menyusut lagi saat sepi. Paste besar tidak lagi memblokir thread utama. Halaman input teks di bar bawah punya **tombol Enter biru berpanah** di kanan kolom ketik. Versi aplikasi 1.0.3. **Belum dibangun dan belum diuji di perangkat**; rincian, tabel buffer, hasil uji simulasi, dan batasannya ada di [CATATAN_PERBAIKAN.md](CATATAN_PERBAIKAN.md). Cara build tidak berubah.

## v7.9

Dialog "Atur nama sesi" punya tombol HAPUS, nama sesi tersimpan permanen (hilang hanya saat data aplikasi dihapus), dan buffer I/O terminal naik ke 64 KB. Rincian dan batasannya ada di [CATATAN_PERBAIKAN.md](CATATAN_PERBAIKAN.md).

## v7.8

Bagian bawah layar (bar tombol dan sekitarnya) selalu hitam penuh, dan ada animasi Memuat di samping kursor saat perintah menunggu output (animasi ini dihapus di v8.5). Rincian dan batasannya ada di [CATATAN_PERBAIKAN.md](CATATAN_PERBAIKAN.md).
