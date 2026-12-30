# Build Rilis TERMUX DTP (APK universal + AAB, bertanda tangan)

## 1. Buat keystore (sekali saja)

- Windows: klik dua kali `buat-keystore.bat`
- Linux/macOS/Cloud Shell: `./buat-keystore.sh`

Hasilnya `.signing/termux-dtp-upload.jks` dan `keystore.properties` (password acak, ditampilkan sekali di layar).
**Cadangkan keduanya di luar proyek** (flashdisk + penyimpanan cloud pribadi). Jangan commit, jangan kirim ke siapa pun.
Jika sudah punya keystore sendiri, salin `keystore.properties.contoh` menjadi `keystore.properties` lalu isi.

## 2. Build

- Windows: `build-rilis.bat`
- Linux/macOS: `./build-rilis.sh`
- Atau manual: `gradlew assembleRelease bundleRelease`

Keluaran:

| Berkas | Lokasi |
|---|---|
| APK universal (semua ABI, bisa dipasang langsung) | `app/build/outputs/apk/release/termux-app_apt-android-7-release_universal.apk` |
| AAB (untuk Play Console) | `app/build/outputs/bundle/release/app-release.aab` |

Build pertama mengunduh bootstrap keempat arsitektur dari GitHub (internet/VPN harus aktif). Proyek harus di path **tanpa spasi** (mis. `D:\termux-destian`).
Ukuran APK universal jauh lebih besar dari APK arm64 saja karena membawa 4 bootstrap.

Cek tanda tangan: `apksigner verify --print-certs <apk>` (ada di `build-tools` SDK). Sidik jari tidak boleh `testkey_untrusted`.

## 3. Setiap rilis berikutnya

Naikkan `versionCode` di `app/build.gradle` (sekarang `10001`). Play Store menolak AAB dengan `versionCode` yang sudah pernah diunggah. Pakai keystore yang SAMA selama aplikasi diperbarui.

## 4. PERINGATAN: hal yang kemungkinan besar ditolak Play Store

Tanda tangan dan AAB sudah siap, tetapi sumber Termux ini punya batasan bawaan yang tidak bisa saya selesaikan hanya dengan konfigurasi:

1. **targetSdkVersion = 28.** Play Store hanya menerima aplikasi dan pembaruan dengan targetSdk terbaru (minimal API 35; mulai 31 Agustus 2026 umumnya API 36, cek Play Console). Termux sengaja memakai 28 karena Android 10+ memblokir menjalankan program dari folder data aplikasi untuk targetSdk 29 ke atas. Menaikkan targetSdk (`TERMUX_TARGET_SDK=36`) kemungkinan besar membuat `bash`, `pkg`, dan program lain gagal jalan di Android 10+, kecuali bootstrap dan kodenya disesuaikan. Itu perubahan besar dan harus diuji di perangkat.
2. **Application ID `com.destian.termux`** (v8.2). Tidak lagi bentrok dengan Termux resmi. Bootstrap dibangun sendiri (`setup-bootstrap-vm.sh`) dan harus ada di `app/src/main/cpp/` untuk semua ABI yang dikemas (AAB universal butuh keempatnya).
3. **Izin sensitif** di manifest (`MANAGE_EXTERNAL_STORAGE`, `READ_LOGS`, `WRITE_SECURE_SETTINGS`, `REQUEST_INSTALL_PACKAGES`, `DUMP`, `PACKAGE_USAGE_STATS`, dan lain-lain) membutuhkan formulir deklarasi, dan beberapa hampir pasti ditolak untuk aplikasi biasa.
4. `android:sharedUserId` sudah usang.

Pilihan aman: distribusikan **APK universal** lewat GitHub Releases, situs sendiri, atau F-Droid. Semua itu tidak terkena aturan di atas. Jika tetap ingin Play Store, saya bisa bantu menyusun rencana migrasinya (targetSdk, ID baru, bootstrap), dengan catatan butuh uji di perangkat.

## 5. Jika build gagal

- `Build RILIS membutuhkan keystore milik Anda...`: jalankan langkah 1.
- `Your APP_BUILD_SCRIPT points to an unknown file`: path proyek mengandung spasi.
- Gagal mengunduh bootstrap: periksa internet/VPN, build ulang.
- APK lama dengan tanda tangan berbeda sudah terpasang: uninstall dulu (cadangkan data), lalu pasang APK baru. Plugin Termux (Termux:API, Boot, dan lain-lain) juga harus ditandatangani kunci yang sama agar bisa berbagi user ID.
- Kirim teks lengkap **Build Output** jika masih gagal.
