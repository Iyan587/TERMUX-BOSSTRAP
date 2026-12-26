# Detail proses build (jalur A — Bootstrap Generator)

Dokumen ini menjelaskan jalur A. Untuk jalur B (APK + bootstrap) lihat [APP-GENERATOR.md](APP-GENERATOR.md).

## Alur kerja

1. GitHub Actions checkout hanya repository generator.
2. Script memvalidasi Application ID, arsitektur, profile, paket, dan opsi.
3. Script memeriksa bahwa `github.com`, `codeberg.org`, `git.kernel.org`, dan `mirrors.kernel.org` dapat dihubungi (menunggu sampai 10 menit bila belum). `codeberg.org` diperlukan karena `ncurses` mengunduh source `foot` dari sana.
4. Script clone repository `agnostic-apollo/termux-packages` pada ref `infra-improvs` (diulang sampai 3 kali bila gagal).
5. Script mengganti tepat satu deklarasi `TERMUX_APP__PACKAGE_NAME="com.termux"` menjadi `com.destian.termux`. Jika pola upstream berubah, build dihentikan.
6. Script mencocokkan image Docker builder dengan NDK yang diharapkan source (mode **Builder image**, lihat bagian Image Docker builder).
7. Docker menjalankan `clean.sh` supaya hasil build dari package ID lain tidak tercampur.
8. `build-bootstraps.sh` dijalankan dengan opsi arsitektur, format Android 10+, paket tambahan, dan skip subpackage opsional. Bila gagal karena download/jaringan, langkah ini diulang (lihat bagian Retry).
9. ZIP diverifikasi dengan `unzip -t`, `bin/bash`, `SYMLINKS.txt`, dan `bin/7zz` saat profile memasukkan 7zip.
10. Checksum SHA-256 dan `build-info.json` dibuat. Actions mengunggah folder `dist/` sebagai artifact.

## Retry dan cek koneksi

Build dari source mengunduh ratusan arsip dari banyak server. Satu server yang tidak dapat dihubungi dapat menggagalkan build yang sudah berjalan lebih dari satu jam. Contoh nyata (17 November 2026): `dash` gagal diunduh dari `git.kernel.org` dengan `curl: (28) Connection timed out` setelah semua percobaan internal upstream habis.

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `TERMUX_BUILD_ATTEMPTS` | `2` | Maksimum percobaan build (1-5). Input workflow **Build attempts** mengisinya. |
| `TERMUX_BUILD_RETRY_DELAY` | `180` | Detik menunggu sebelum percobaan ulang (0-3600). |
| `TERMUX_PREFLIGHT_WAIT_SECONDS` | `600` | Batas tunggu sampai semua host sumber dapat dihubungi (0-3600). `0` menonaktifkan pemeriksaan. |
| `TERMUX_PREFLIGHT_POLL_SECONDS` | `30` | Jeda antar pemeriksaan (1-300). |
| `TERMUX_PREFLIGHT_HOSTS` | github.com, codeberg.org, git.kernel.org, mirrors.kernel.org | Daftar URL `https` dipisah spasi. Host dari baris `Failed to download` / `Could not resolve host` ditambahkan otomatis sebelum percobaan ulang. |

Aturan retry:

- Build hanya diulang bila 200 baris terakhir log memuat pola seperti `Failed to download`, `Could not resolve host`, `Connection timed out`, atau `Connection reset by peer`. Kegagalan kompilasi dan kegagalan konfigurasi tidak diulang karena hasilnya akan sama.
- Sebelum percobaan ulang, script menambahkan host yang gagal (dibaca dari log) ke daftar cek, lalu menunggu semua host pulih. Bila belum pulih dalam batas tunggu, percobaan ulang dibatalkan. Jeda `TERMUX_BUILD_RETRY_DELAY` dijalankan setelah host pulih.
- Bila build gagal, penyebabnya ditentukan dari log percobaan terakhir (NDK, DNS, jaringan/server, checksum, atau lainnya) dan ditulis ke `dist/failure-summary.txt`; isinya juga tampil di halaman ringkasan run.
- Percobaan ulang tidak menjalankan `clean.sh`. Bila container Docker upstream masih menyimpan paket yang sudah selesai, paket tersebut dapat dilewati sehingga percobaan ulang jauh lebih cepat. Ini ditentukan upstream dan belum diuji pada GitHub Actions sungguhan; bila tidak berlaku, percobaan ulang membangun dari awal.
- Semua percobaan ditulis berurutan ke `dist/build.log`. Jumlah percobaan yang dipakai tercatat di `build-info.json` (`build_attempts_used`).
- Pemeriksaan di awal hanya menangkap server yang sudah mati sejak build dimulai. Gangguan yang muncul di tengah build, seperti kasus `dash` di atas, hanya tertolong oleh percobaan ulang.

## Image Docker builder

`run-docker.sh` memakai image `ghcr.io/termux/package-builder:latest`, yang berubah mengikuti `master` upstream (termasuk versi NDK). Branch `infra-improvs` tidak ikut berubah, sehingga NDK yang dicari source dapat berbeda dari NDK di image. Akibatnya build berhenti dengan `NDK not pointing at a directory`.

| Mode (`TERMUX_BUILDER_IMAGE_MODE`) | Perilaku |
|---|---|
| `auto` (bawaan) | Mengunduh image, membandingkan NDK-nya dengan `scripts/properties.sh`. Tidak cocok: image dibangun dari `scripts/Dockerfile` source. Tidak bisa dipastikan: image upstream dipakai, dan bila error NDK muncul, image dibangun lalu build diulang satu kali. |
| `pull` | Image upstream apa adanya. |
| `local` | Selalu membangun image dari Dockerfile source (sekitar 15-25 menit). |

Image lokal dibangun dari commit asli source (tanpa patch package ID) dan diberi tag yang sama dengan image upstream. Container lama dihapus lebih dulu karena container yang sudah ada tetap memakai image lamanya. Log build image disimpan di `dist/image-build.log`.

## Mengapa `infra-improvs`

Dokumentasi maintainer Termux yang diperiksa menyarankan menggunakan `build-bootstraps.sh` pada branch `agnostic-apollo/termux-packages` `infra-improvs` ketika script di `termux/termux-packages` `master` masih memiliki masalah. Ini adalah kondisi dokumentasi saat paket ini disusun, bukan jaminan bahwa branch tersebut akan selamanya menjadi pilihan terbaik.

Pada pemeriksaan 16 November 2026, resep `7zip` di branch `infra-improvs` yang dipakai kit ini masih menunjukkan versi `25.01`, sedangkan resep `7zip` pada `termux/termux-packages` `master` menunjukkan versi `26.06`. Dokumentasi maintainer juga menyebut branch `infra-improvs` sebaiknya di-rebase terhadap `master` bila ingin paket lebih baru. Kit ini **tidak melakukan rebase otomatis** karena konflik source dapat menghasilkan build yang tidak konsisten. Artinya, build default di kit ini mengutamakan builder bootstrap yang direkomendasikan upstream, bukan jaminan versi paket terbaru.

Sebelum mengganti branch atau memperbarui resep paket, cek dokumentasi maintainer dan pastikan script target mendukung opsi yang dipakai di sini:

- `--architectures`
- `--android10`
- `--no-build-unneeded-subpackages`
- `--packages-post-additional`

Script builder sengaja memeriksa deklarasi package ID secara ketat. Jangan hapus pemeriksaan itu hanya untuk memaksa build berjalan.

## Android 10+ format

Opsi `--android10` meminta format bootstrap untuk Android 10+ pada mode packaging APK. Untuk perangkat Android 10 atau lebih baru, biarkan pilihan workflow aktif. Opsi ini bukan pilihan ABI dan tidak mengubah arsitektur CPU.

## Subpackage opsional

`--no-build-unneeded-subpackages` dapat mengurangi waktu build karena subpackage yang tidak dibutuhkan tidak dibangun. Dokumentasi upstream memperingatkan bahwa beberapa dependensi paket tambahan bisa terlewati, dan itu terbukti pada run 16 (11 Desember 2026): `ncurses` dibangun lebih dulu untuk `bash` tanpa subpackage `ncurses-ui-libs`; ketika `python` menyusul, `ncurses` sudah berstatus `built - skipping`, sehingga perakitan bootstrap berhenti dengan `No deb file found for package 'ncurses-ui-libs'` walau semua paket sukses dibangun.

Sejak 1.5.4 `scripts/build-bootstrap.sh` **mematikan opsi ini otomatis** bila daftar paket (profile + tambahan) memuat paket selain `7zip`. Awal log build mencatat `Skip subpackage tak terpakai: false (dimatikan otomatis; diminta: true)` beserta paket pemicunya, dan `build-info.json` menyimpan nilai efektif (`skip_unneeded_subpackages`) dan nilai yang diminta (`skip_unneeded_subpackages_requested`). Biayanya kecil: subpackage hanya mengemas ulang berkas yang sudah dikompilasi bersama paket induknya. Opsi tetap berlaku penuh untuk bootstrap dasar (profile `minimal` tanpa paket tambahan).

## Mengapa build dapat lama atau gagal

Paket dikompilasi dari source, bukan hanya diunduh sebagai ZIP siap pakai. Build dapat memerlukan banyak CPU, RAM, jaringan, ruang disk, dan waktu. Beberapa paket dalam profile developer secara khusus memiliki dependency toolchain besar. Workflow disetel sampai enam jam; itu batas waktu job, bukan jaminan build selesai dalam enam jam.
