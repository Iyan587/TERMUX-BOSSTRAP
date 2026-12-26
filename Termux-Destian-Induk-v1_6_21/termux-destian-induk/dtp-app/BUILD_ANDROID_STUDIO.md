# Build TERMUX DTP di Android Studio Quail 4

## Versi yang dipakai

| Komponen | Versi |
|---|---|
| Android Studio | Quail 4 (2026.1.4) |
| Android Gradle Plugin | 9.4.0 (`build.gradle` root) |
| Gradle Wrapper | 9.6.0 |
| JDK | 17 atau lebih baru |
| Android SDK Platform | 36 |
| Android SDK Build-Tools | 36.0.0 |
| NDK | 29.0.14206865 (`gradle.properties`) |
| Lokasi proyek | Path **tanpa spasi**, mis. `D:\termux-destian` |
| Internet | Diperlukan saat build pertama untuk mengunduh Gradle, dependency, dan bootstrap |

Kombinasi AGP 9.4.0 + Gradle 9.6.0 cocok dengan Android Studio Quail 4. Proyek masih memakai API DSL lama (`applicationVariants` dan `android.dependencies`), sehingga `android.newDsl=false` diaktifkan sebagai kompatibilitas sementara pada AGP 9.4.x. `android.builtInKotlin=false` dipakai karena source aplikasi ini Java-only. JDK 17 adalah minimum resmi.

## Langkah build

1. Ekstrak ZIP ke folder tanpa spasi, misalnya `D:\termux-destian`.
2. Buka folder yang berisi `settings.gradle` di Android Studio (jangan buka folder `termux-packages/`).
3. Di **SDK Manager**, pasang Android SDK Platform 36, Android SDK Build-Tools 36.0.0, dan NDK 29.0.14206865.
4. Pastikan **Gradle JDK = JDK 17 atau lebih baru** di Android Studio.
5. Jalankan **Sync Project with Gradle Files**.
6. Build dengan `./gradlew assembleDebug` (Linux/macOS/Cloud Shell) atau `gradlew.bat assembleDebug` (Windows), atau gunakan **Build > Build APK(s)**.

Task `downloadBootstraps` otomatis mengunduh empat bootstrap resmi ke `app/src/main/cpp/`, menerapkan timeout koneksi/baca, menyimpan unduhan sementara, dan memverifikasi SHA-256 sebelum file dipakai. File unduhan terputus atau checksum salah tidak akan dipakai. Sumber bootstrap:
<https://github.com/termux/termux-packages/releases/tag/bootstrap-2026.02.12-r1%2Bapt.android-7>

APK debug ada di `app/build/outputs/apk/debug/` dengan nama `termux-app_apt-android-7-debug_<abi>.apk`. Untuk Redmi Note 9 / perangkat ARM 64-bit, gunakan APK `arm64-v8a` atau APK universal.

## Sebelum memasang APK

- Build ini memakai bootstrap `apt-android-7` dan `minSdkVersion=24`; perangkat Android harus versi 7.0 (API 24) atau lebih baru. Ini adalah batas minimum Android OS aplikasi, bukan persyaratan Android Studio.
- Application ID `com.destian.termux` (prefix `/data/data/com.destian.termux/files/usr`). Bootstrap resmi tidak bisa dipakai: bangun sendiri dengan `setup-bootstrap-vm.sh` lalu salin `bootstrap-<arch>.zip` ke `app/src/main/cpp/` sebelum build.
- Jika sudah ada Termux resmi/F-Droid/Play Store/GitHub, cadangkan data terlebih dahulu, lalu uninstall aplikasi lama sebelum memasang APK ini. Tanpa itu, Android dapat menolak instalasi karena `INSTALL_FAILED_UPDATE_INCOMPATIBLE` (sertifikat tanda tangan berbeda) atau `INSTALL_FAILED_ALREADY_EXISTS`. Uninstall tanpa backup dapat menghapus data lama.
- APK debug memakai test keystore yang disertakan source. Untuk distribusi publik, gunakan keystore release milik sendiri dan jangan bagikan test keystore.

## Pemeriksaan setelah terpasang

Buka TERMUX DTP, tunggu proses bootstrap sampai selesai, lalu jalankan:

```sh
echo BOOTSTRAP_OK
printf '%s\n' "$PREFIX"   # harus /data/data/com.destian.termux/files/usr
pkg update
```

## Jika build atau instalasi gagal

- `Your APP_BUILD_SCRIPT points to an unknown file`: pindahkan proyek ke path tanpa spasi, hapus folder `.gradle`, `.idea`, seluruh folder `build/` dan `.cxx/`, lalu buka kembali project.
- `INSTALL_FAILED_UPDATE_INCOMPATIBLE`: backup lalu uninstall versi lama TERMUX DTP yang memakai `com.termux` (atau tanda tangan berbeda), kemudian install APK ini.
- `INSTALL_FAILED_NO_MATCHING_ABIS`: pilih APK dengan ABI perangkat yang tepat atau APK universal.
- Bootstrap gagal diunduh: periksa internet/VPN/proxy, lalu build ulang. SHA-256 diperiksa otomatis sebelum bootstrap dipakai.
- Jika masih gagal, kirim teks lengkap bagian **Build Output** atau kode error instalasi Android.

## Batas verifikasi

Konfigurasi, struktur source, dan skrip wrapper diperiksa. APK penuh belum dapat dibangun atau dipasang dalam sesi penyuntingan ini karena Android SDK/NDK dan akses jaringan build tidak tersedia di lingkungan tersebut. Jadi keberhasilan instalasi pada perangkat fisik belum bisa dinyatakan 100% teruji.
