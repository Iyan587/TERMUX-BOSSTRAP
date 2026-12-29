# Profil dan paket tambahan

## Paket wajib (1.6.8): ikut SETIAP build, tanpa mengetik apa pun

Dua daftar di `config/` selalu digabung ke bootstrap di semua profil (`minimal`, `standard`, `developer`, `custom`) dan di semua jalur yang memakai `scripts/build-bootstrap.sh` (A dan C). Input `Additional packages` tidak perlu diisi lagi; kosongkan saja.

| Berkas | Isi | Bila paketnya gagal dibangun |
|---|---|---|
| `config/paket-wajib-inti.txt` | `python`, `openssh`, `which`, `ca-certificates`, `curl`, `tar` (yang sudah terbukti terbangun) | Build **berhenti** dan penyebabnya dilaporkan. Tidak dibuang diam-diam. |
| `config/paket-wajib.txt` | Alat proyek (`git`, `gh`, `ttyd`, `python-pip`), jaringan, arsip, editor, utilitas, bahasa skrip, alat build tanpa compiler besar, `proot-distro` | Paket itu **dikeluarkan**, build **dilanjutkan**, dan hasilnya dilaporkan (peringatan kuning di halaman run, `dist/skipped-packages.txt`, `build-info.json`). |

Bila yang gagal adalah **dependensi** (mis. `krb5` untuk `dnsutils`), paket tambahan yang memerlukannya dibuang dan build lanjut, kecuali dependensi itu juga dibutuhkan paket inti atau bootstrap dasar (build berhenti). Batas bawaan 20 paket yang boleh dilewati per build (`TERMUX_MAX_SKIPPED_PACKAGES`, maksimum 50). Mode ini mati bila input `continue_on_error` dimatikan.

Mengubah daftar: edit berkas teksnya (satu paket per baris, komentar diawali `#`), lalu dorong kit ke GitHub. Kunci cache bootstrap memuat isi kedua berkas, jadi build berikutnya otomatis membangun ulang. Memindahkan satu baris dari `paket-wajib.txt` ke `paket-wajib-inti.txt` berarti "harus berhasil atau build berhenti".

**Yang sengaja tidak diwajibkan:** `nodejs-lts`, `golang`, `rust`, `clang`, `openjdk-17`, `php`, `ffmpeg`, `imagemagick`, `gdb`, `neovim`. Masing-masing dikompilasi dari source dan bisa memakan jam-jam; digabung dengan daftar wajib, satu job bisa melewati batas 360 menit GitHub Actions dan seluruh hasil build hilang. Pasang satu atau dua sekaligus lewat input `Additional packages` (mis. `nodejs-lts,php`) dan pantau durasinya. `scripts/validate-project.py` menolak daftar wajib yang memuat paket berat ini.

Batas total tetap 100 paket per build (wajib + profil + input; duplikat dihitung sekali). `TERMUX_MANDATORY_PACKAGES=off` mematikan paket wajib untuk uji cepat lokal; bootstrap hasilnya tidak lengkap.

**Tombol cepat:** input workflow `paket_wajib_lengkap`. Dimatikan, build hanya membawa paket inti (`TERMUX_MANDATORY_PACKAGES=core`) dan selesai jauh lebih cepat. Pakai bila run lengkap melewati batas waktu 360 menit.

**Paket repo (setelah APK):** `pkg install` mengambil paket dari repo apt GitHub Pages, bukan dari bootstrap. Paket berat seperti `nodejs-lts` dibangun di tahap repo setelah APK diunggah (`TERMUX_REPO_PACKAGES`, bawaan `git openssh python proot-distro nodejs-lts`). Tahap ini dihentikan sebelum batas waktu job supaya repo berisi paket yang sudah selesai.

Konsekuensi: karena ada paket selain `7zip`, **Skip unneeded subpackages** selalu mati otomatis, build lebih lama, dan bootstrap (jadi APK) lebih besar.

# Profil paket

Bootstrap upstream sudah membawa paket inti yang dibutuhkan untuk memulai Termux. File pada `config/package-profiles/` hanya menambahkan paket pilihan ke bootstrap.

| Profile | Tambahan | Kegunaan |
|---|---|---|
| minimal | `7zip` | Ukuran dan waktu build lebih terkendali, tetap ada 7-Zip |
| standard | `7zip`, `git`, `openssh`, `python`, `nano`, `unzip`, `zip`, `wget` | Rekomendasi umum untuk Termux Destian |
| developer | Standard + `cmake`, `make`, `nodejs-lts`, `php`, `rsync` | Tool pengembangan; ukuran dan durasi build lebih besar |
| custom | Input sendiri | Pilih paket sesuai kebutuhan |

## Paket yang sudah ada di bootstrap dasar

Bootstrap dasar upstream sudah memuat antara lain `bash`, `coreutils`, `curl`, `tar`, `gzip`, `grep`, `sed`, `gawk`, `nano`, `unzip`, `util-linux`, `inetutils`, `lsof`, `net-tools`, `patch`, dan `proot` (dibangun lebih dulu di log, sebelum paket tambahan). Menulis `curl` atau `tar` di `Additional packages` tidak menambah apa pun. `ca-certificates` juga sudah ikut terbangun sebagai dependensi. Paket yang benar-benar tambahan contohnya `python`, `openssh`, `which`, `git`.

Bila daftar paket memuat apa pun selain `7zip`, kit mematikan opsi **Skip unneeded subpackages** otomatis (lihat `docs/BUILD-DETAILS.md`, bagian Subpackage opsional). Tanpa itu, `python` gagal dirakit karena subpackage `ncurses-ui-libs` terlewat.

## 7-Zip

Paket Termux upstream bernama `7zip`. Build recipe menginstal executable `7zz` pada direktori `bin` prefix Termux. Karena itu, perintah untuk pengujian di Termux adalah:

```bash
7zz
7zz l arsip.zip
7zz a arsip.7z folder/
7zz x arsip.7z
```

Paket `7zip` tidak sama dengan mengunggah folder source `7zip-main` ke repository generator. Source package dikelola oleh repository Termux upstream saat build.

## Menambah paket custom

Pilih profile `custom`, lalu isi input `Additional packages` seperti ini. Pada profile lain, input tersebut menjadi tambahan di atas paket profile:

```text
7zip,git,python,php
```

Jangan memakai spasi, titik koma, atau menempelkan perintah shell di kolom tersebut. Nama paket harus tersedia dalam source package upstream yang dipilih.

## Catatan profile developer

Paket seperti `clang` dan toolchain lain dapat menambah beban build secara signifikan. Profile `developer` tidak memuat `clang`; tambahkan lewat input `Additional packages` bila dibutuhkan. Jika butuh hanya `php` atau `nodejs-lts`, lebih baik gunakan profile `custom` dan pilih paket yang diperlukan saja.
