# Integrasi ke aplikasi Android Termux Destian

## Yang dihasilkan ZIP ini

ZIP yang dihasilkan merupakan isi bootstrap untuk aplikasi Termux fork, bukan APK dan bukan installer mandiri. Android app membutuhkan kode native/app yang tahu cara menaruh bootstrap ke direktori internal dan melakukan tahap inisialisasi pertama.

> Dokumen ini berlaku untuk **jalur A** (bootstrap ZIP). Pada **jalur B** (`docs/APP-GENERATOR.md`) APK dibangun bersama bootstrap-nya dari satu sumber, sehingga langkah integrasi manual di bawah tidak diperlukan; yang tetap berlaku hanyalah syarat `applicationId` = `com.destian.termux` dan ABI yang sesuai.

## Hal yang wajib cocok

1. `applicationId` aplikasi Android harus `com.destian.termux`.
2. Bootstrap harus dibangun untuk ABI yang sesuai. Untuk perangkat ARM64 gunakan `aarch64` / Android ABI `arm64-v8a`.
3. Konfigurasi native Termux harus menunjuk prefix yang sama dengan package ID tersebut, umumnya `/data/data/com.destian.termux/files/usr`.
4. Jangan mengganti package ID di Gradle saja. Library/native code dan bootstrap juga harus sesuai.
5. Integrasikan bootstrap ke lokasi resource yang memang dipakai oleh versi/fork `termux-app` milikmu. Periksa fungsi pengunduh bootstrap, resource C++/JNI, checksum, dan proses bootstrap tahap kedua pada source app yang dipakai. Lokasi file dapat berubah antarversi; jangan menebak path berdasarkan versi fork lain.

## Checklist sebelum build APK

- [ ] Package ID Gradle = `com.destian.termux`.
- [ ] ABI APK menyertakan `arm64-v8a` untuk Redmi Note 9 ARM64.
- [ ] Nama bootstrap yang dicari app sama dengan nama hasil build, misalnya `bootstrap-aarch64.zip`.
- [ ] App memvalidasi checksum dan menangani kegagalan ekstraksi.
- [ ] Proses bootstrap tidak menimpa data pengguna saat update.
- [ ] Uji instalasi bersih pada perangkat tanpa instalasi Termux lain yang berbagi package ID.

## Jangan lakukan

- Jangan mengekstrak bootstrap ZIP langsung ke filesystem Android dari PC/Termux lalu menganggap aplikasi otomatis siap.
- Jangan menggunakan bootstrap `com.termux` resmi di APK dengan package ID `com.destian.termux` tanpa membangun ulang konfigurasi package.
- Jangan menyalin prefix dari instalasi Termux lain karena binary, path, dan metadata paket bisa tidak cocok.
