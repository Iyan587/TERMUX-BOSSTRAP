# TERMUX DESTIAN — INDUK

Repository induk untuk membangun Termux khusus **`com.destian.termux`** lewat GitHub Actions. Versi: lihat file `VERSION`.

> **ATURAN 1 MUTLAK:** di repo ini HANYA ADA SATU workflow, yaitu **Termux Destian DTP APK Sekali Jalan** (`build-dtp-apk.yml`). Tidak ada yang lain, tanpa pengecualian. Rincian dan cara menegakkan: [ATURAN-1-MUTLAK.txt](ATURAN-1-MUTLAK.txt).

Induk ini hanya punya **satu workflow** GitHub Actions:

| Workflow | File | Hasil | Sumber upstream |
|---|---|---|---|
| **Termux Destian DTP APK Sekali Jalan** | `build-dtp-apk.yml` | APK RILIS universal **TERMUX DTP 1.0.1** (Android 7 sampai 16, semua arsitektur, bertanda tangan sendiri) dari source `dtp-app/` dengan bootstrap hasil build sendiri | `dtp-app/` + bootstrap dari `agnostic-apollo/termux-packages` |

> Workflow lama (Bootstrap Generator, App Generator, Project Checks, Dependabot) dan semua workflow bawaan `termux-packages` (Periksa Kesehatan Repositori, CodeQL, Gambar Docker, Hasilkan arsip bootstrap, Validasi Golang, Lint PR, Pembaruan paket, dst) sudah dihapus. `kirim-ke-github.sh` menghapus sisanya di repo GitHub dan riwayat run-nya lewat `scripts/satu-workflow.sh`. Application ID selalu harus sama persis: `com.destian.termux`.

## Isi project

```text
.
├── .github/
│   └── workflows/
│       └── build-dtp-apk.yml         # satu-satunya workflow (aturan 1 mutlak)
├── ATURAN-1-MUTLAK.txt               # satu workflow saja, mutlak
├── app-generator/                    # termux-generator upstream (utuh, + 2 perbaikan kecil)
│   ├── build-termux.sh
│   ├── f-droid-patches/
│   ├── play-store-patches/
│   ├── plugins/
│   └── scripts/
├── config/package-profiles/          # minimal, standard, developer (jalur A dan C)
├── config/paket-wajib-inti.txt       # paket WAJIB inti, ikut setiap build; gagal = build berhenti
├── config/paket-wajib.txt            # paket WAJIB lengkap, ikut setiap build; gagal = dikeluarkan dan dilaporkan
├── dtp-app/                          # source TERMUX DTP 1.0.1 + termux-packages (jalur C)
├── docs/
├── scripts/                          # satu-workflow.sh, build-bootstrap.sh, verify-bootstrap.sh, verify-apk-bootstrap.py, wait-for-sources.sh, validate-project.py
│   ├── destian-doctor.py             # detektor error (peluncur)
│   └── destian_doctor/               # mesin analisis, aturan, dan penulis laporan
├── tests/                            # test-kit.sh, test-app-generator.sh, test-doctor.sh, test-android-sdk.sh
├── LICENSE
├── NOTICE.md
├── VERSION
└── README.md
```

Source `7zip-main` sengaja **tidak** ada di sini. Paket `7zip` diminta dari resep paket Termux upstream dan membangun executable `7zz`.

## Cara memakai

Jalankan **Termux Destian DTP APK Sekali Jalan** bila ingin APK **TERMUX DTP** (source di `dtp-app/`) lengkap dengan bootstrapnya dalam satu kali Run workflow. Ini yang paling praktis untuk Redmi Note 9: [docs/DTP-APK.md](docs/DTP-APK.md).

## Rekomendasi konfigurasi Redmi Note 9

Input utama **Termux Destian DTP APK Sekali Jalan**: `architectures` = `aarch64`, `package_profile` = `minimal` (bawaan), sisanya biarkan bawaan. Detail lengkap ada di [docs/DTP-APK.md](docs/DTP-APK.md).

Redmi Note 9 ARM64 menggunakan `aarch64`; jangan pilih `arm` kecuali APK target memang dibuat untuk ABI 32-bit `armeabi-v7a`.

## Cara upload ke GitHub dari ZIP

1. Download ZIP ini lalu ekstrak sampai isi folder project terlihat.
2. Buka repository GitHub yang akan digunakan.
3. Upload **isi folder hasil ekstrak**, bukan ZIP-nya dan bukan folder pembungkus `termux-destian-induk` sebagai satu tingkat tambahan.
4. Pastikan file berikut ada di repo: `.github/workflows/build-dtp-apk.yml` (satu-satunya workflow). Folder `.github` tersembunyi pada sebagian file manager Android; tampilkan hidden files saat menyalin.
5. Jangan mengunggah `7zip-main` hanya karena folder itu masih ada di repository. Folder tersebut bukan input workflow ini.
6. Push file workflow lewat Git memerlukan Personal Access Token dengan scope **`workflow`**.
7. Commit hanya file project yang diperlukan. Jangan gunakan `git add -A` bila repository masih memiliki folder source lain yang tidak ingin diunggah.

Contoh Git:

```bash
git add .github app-generator config docs scripts tests README.md LICENSE NOTICE.md VERSION .gitignore .gitattributes
git commit -m "Add Termux Destian Induk"
git push
```

Langkah copy dan commit dari HP: [docs/UPLOAD-FROM-ANDROID.md](docs/UPLOAD-FROM-ANDROID.md).

## Hasil APK

APK terbaru selalu ada di cabang **`apk`** repo ini (hanya satu APK; yang sebelumnya dihapus total, riwayat cabang dibuat ulang tiap build). Rilis GitHub lama juga dihapus saat rilis baru dibuat. Skrip: `scripts/publish-apk-branch.sh`.

## Menjalankan build

1. Buka repository → tab **Actions**.
2. Pilih **Termux Destian DTP APK Sekali Jalan**.
3. Tekan **Run workflow**, isi input, lalu jalankan.
4. Tunggu selesai. Build dari source bisa memakan waktu berjam-jam dan ruang disk besar.
5. Buka hasil run → **Artifacts**:
   - `termux-dtp-apk-...` (APK TERMUX DTP) dan `dtp-bootstrap` (bootstrap, untuk dipakai ulang lewat input ID run).
   - `termux-destian-diagnosis-...` (laporan diagnosis HTML/Markdown/JSON dan salinan log konsol). Selalu dibuat, juga saat build gagal.

Lihat [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) bila build gagal.

## Mengubah Application ID

- Ubah `TERMUX_APP_PACKAGE` di `.github/workflows/build-dtp-apk.yml`.

Package ID harus konsisten dengan direktori data, prefix, dan konfigurasi native app. Jangan mengganti hanya satu sisi.

## Referensi upstream

- [termux-generator](https://github.com/robertkirkman/termux-generator)
- [Termux packages — build-bootstraps.sh (infra-improvs)](https://github.com/agnostic-apollo/termux-packages/blob/infra-improvs/scripts/build-bootstraps.sh)
- [Termux packages — properties.sh (infra-improvs)](https://github.com/agnostic-apollo/termux-packages/blob/infra-improvs/scripts/properties.sh)
- [Termux maintainer documentation](https://github.com/termux/termux-packages/wiki/For-maintainers)
