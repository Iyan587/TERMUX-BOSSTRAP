# Troubleshooting GitHub Actions

## Mulai dari laporan diagnosis

Setiap run punya laporan otomatis dari **Destian Doctor**: buka run → **Summary** (ringkasan penyebab utama dan cara memperbaiki), atau unduh artifact **`termux-destian-diagnosis-<nomor>`** dan buka `diagnosis-report.html`. Laporan menyebut lokasi error (log dan baris, paket/patch/task, serta `berkas:baris` kode), memisahkan penyebab dari akibat, dan memberi langkah perbaikan. Panduan: [ERROR-DETECTOR.md](ERROR-DETECTOR.md); daftar semua aturan: [ERROR-CATALOG.md](ERROR-CATALOG.md).

Untuk log yang diunduh sendiri: `python3 scripts/destian-doctor.py analyze arsip-log.zip`. Untuk memeriksa project sebelum push: `python3 scripts/destian-doctor.py scan`. Bagian di bawah menjelaskan kasus-kasus yang ditangani secara manual.

## `Daftar paket wajib inti tidak ditemukan: .../config/paket-wajib-inti.txt`

Kit ter-upload ke folder pembungkus di repo (mis. `Termux-Destian-Induk-v1_6_11 (2)/termux-destian-induk/`), jadi `config/` dan `scripts/` baru tidak ada di root. Dari 1.6.13 workflow memilih kit bersarang otomatis, tetapi repo tetap perlu dibersihkan: jalankan `bash kirim-ke-github.sh` dari folder kit (menimpa root dan menghapus folder pembungkus). Bila upload manual lewat web, unggah ISI folder `termux-destian-induk`, bukan folder pembungkusnya.

## Tab Actions kosong

Pastikan file workflow berada tepat di `.github/workflows/` pada root repository (satu-satunya: `build-dtp-apk.yml`). Jangan letakkan file di dalam `termux-destian-induk/.github/...` jika folder itu masih menjadi subfolder tambahan.

## Sidebar Actions menampilkan workflow selain "Termux Destian DTP APK Sekali Jalan"

Aturan 1 mutlak: hanya satu workflow. Workflow lain berasal dari berkas lama yang masih ada di repo GitHub, atau dari riwayat run workflow yang berkasnya sudah dihapus. Jalankan sekali dari folder kit:

```bash
bash scripts/satu-workflow.sh --repo Iyan587/TERMUX-BOSSTRAP
```

Atau kirim ulang kit dengan `bash kirim-ke-github.sh` (otomatis membersihkan). Lalu muat ulang tab Actions. Lihat [../ATURAN-1-MUTLAK.txt](../ATURAN-1-MUTLAK.txt).

## `Run workflow` tidak muncul

Pastikan file sudah di-commit ke branch default repository dan YAML valid. Buka tab Actions, pilih workflow yang benar, lalu jalankan workflow manual.

## `Docker tidak tersedia`

Job harus berjalan pada runner GitHub yang menyediakan Docker (workflow menggunakan `ubuntu-24.04`). Jangan ubah ke runner Android atau Windows tanpa menyesuaikan skrip upstream.

## `Could not resolve host: codeberg.org` / `Failed to download https://codeberg.org/dnkl/foot/...`

Resep `ncurses` memakai arsip source `foot` dari `codeberg.org`, dan hampir semua paket bergantung pada `ncurses`, jadi build berhenti di paket pertama yang membutuhkannya (sering terlihat sebagai `Failed to build package 'bash'`). `Could not resolve host` berarti DNS tidak mengenali domain tersebut; ini bukan kesalahan di repository kamu.

Kasus nyata: pada 18 November 2026 domain `codeberg.org` ditangguhkan registrar-nya sehingga tidak dapat di-resolve dari mana pun; delegasi dilaporkan dipulihkan di hari yang sama dengan jeda propagasi DNS.

1. Buka halaman ringkasan run: bagian **Penyebab kegagalan** menyebut host dan URL yang gagal.
2. Cek apakah situsnya sudah normal (buka `https://codeberg.org` di browser, atau lihat akun status Codeberg).
3. Jalankan ulang workflow setelah host pulih. Sejak 1.1.2, bila host masih mati build berhenti dalam sekitar 10 menit dengan pesan jelas (bukan 20 menit lebih lalu menyalahkan NDK).
4. Jangan menaikkan **Build attempts** untuk kasus ini; percobaan ulang tidak membantu selama host belum pulih.

## `Failed to download ...` atau `curl: (28) Connection timed out`

Runner GitHub tidak dapat menghubungi server sumber (contoh: `git.kernel.org` untuk paket `dash`). Ini masalah jaringan atau server sumber, bukan konfigurasi project.

1. Buka `build.log` pada artifact dan cari `Failed to download` untuk melihat URL yang gagal.
2. Bila **Build attempts** bernilai 2 atau lebih, script sudah mencoba ulang otomatis. Bila tetap gagal, server sumber kemungkinan mati lebih lama dari batas tunggu.
3. Jalankan ulang workflow beberapa menit atau jam kemudian. Paket inti seperti `dash` tidak boleh dilewati.
4. Pesan `Host berikut masih tidak dapat dijangkau` berarti pemeriksaan koneksi menghentikan build sebelum membuang waktu berjam-jam.

Tidak ada alamat mirror pengganti yang dipasang otomatis karena arsip pengganti harus sama persis dengan yang diharapkan resep paket upstream.

## `ERROR: NDK not pointing at a directory!`

Image Docker builder (`ghcr.io/termux/package-builder:latest`) berisi NDK yang tidak sama dengan yang diharapkan source `infra-improvs`. Build berhenti seketika pada paket pertama (`bash`).

Sejak versi 1.0.2 script menangani ini otomatis pada mode **Builder image = auto**:

1. Sebelum build, NDK di image dibandingkan dengan `scripts/properties.sh`. Bila jelas tidak cocok, image dibangun dari `scripts/Dockerfile` source.
2. Bila ketidakcocokan baru terlihat saat build, image dibangun lalu build diulang satu kali.

Yang perlu diperiksa bila tetap gagal:

- Buka `image-build.log` pada artifact. Bila build image gagal, penyebabnya ada di sana (misalnya disk penuh atau server paket tidak terjangkau).
- Bila error NDK muncul lagi setelah image dibangun, source `infra-improvs` sendiri tidak konsisten dengan Dockerfile-nya. Coba ref lain pada `TERMUX_PACKAGES_REF` di workflow.
- Mode `pull` menonaktifkan pencocokan ini dan mengembalikan perilaku lama.

## `Expected exactly one TERMUX_APP__PACKAGE_NAME...`

Upstream mengubah format `scripts/properties.sh`. Build dihentikan dengan sengaja agar tidak menghasilkan bootstrap `com.termux` tanpa disadari. Periksa file upstream dan perbarui pola patch setelah memverifikasi deklarasi package ID baru.

## `No deb file found for package 'ncurses-ui-libs'` (semua paket sukses, gagal di perakitan)

Kasus nyata: run 16, 11 Desember 2026 (kit 1.5.3), profile `minimal` + `python,openssh,curl,tar,which,ca-certificates`. Log menunjukkan `Building 'python' exited with exit code 0` (juga `openssh`, `which`, `ca-certificates`), lalu perakitan bootstrap berhenti:

```
[*] python dependencies: gdbm ... ncurses ncurses-ui-libs openssl readline zlib
No deb file found for package 'ncurses-ui-libs'
```

Penyebab: opsi **Skip unneeded subpackages** aktif. Di awal log ada `Not building subpackage "ncurses-ui-libs" of package "ncurses" since its not a dependency of parent package ...`: `ncurses` dibangun untuk `bash` tanpa subpackage itu, dan ketika `python` (yang membutuhkannya) menyusul, `ncurses` sudah berstatus `built - skipping`. Ini bukan masalah jaringan, NDK, atau paket tambahan yang rusak.

Pesan `itcl4.2.4/configure: line ...: -I...: No such file or directory` yang muncul di tengah log (paket `tcl`, dependensi `python`) **bukan** penyebabnya: itu pesan kosmetik, `tcl` tetap selesai dibangun. Destian Doctor 1.5.3 salah menunjuknya sebagai penyebab utama (SHL-012); sejak 1.5.4 penyebab utamanya DTP-030 dan pesan itcl hanya catatan (DTP-031).

Cara memperbaiki:

1. Kit 1.5.4 ke atas: tidak perlu apa-apa, opsi skip dimatikan otomatis bila ada paket tambahan selain `7zip` (awal log: `dimatikan otomatis`).
2. Kit 1.5.3 atau lebih lama: jalankan ulang workflow dengan paket tambahan yang sama dan **matikan** kotak `skip_unneeded_subpackages` di dialog Run workflow.
3. Bila pesan yang sama muncul padahal skip sudah mati, penyebabnya lain: cari error paket induk subpackage itu di `build.log`.

## `use of undeclared identifier '$function'` di `libunbound_wrap.c` (gagal di `gpgv`)

Kasus nyata: run 20, 12 Desember 2026 (kit 1.6.0), profile `minimal` + `python,openssh,curl,tar,which,ca-certificates`. Build berjalan ±44 menit lalu berhenti:

```
Successfully installed swig-4.5.1
libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '$function'
[*] Building 'gpgv' exited with exit code 2
Failed to build package 'gpgv' for arch 'aarch64'
```

Penyebab: `gpgv` dibutuhkan `apt`, dan dependensinya memuat `libunbound`. Resep `libunbound` memasang `swig` dari PyPI tanpa batas versi, jadi build berubah sendiri saat SWIG baru terbit (di sini 4.5.1), dan `libunbound_wrap.c` berisi `$function` mentah. Ini bukan masalah jaringan, NDK, maupun paket tambahan: **semua profile** terkena, dengan atau tanpa paket tambahan. Peringatan NDK di awal log (percobaan 1, image dibangun ulang) sudah pulih dan bukan penyebabnya.

Cara memperbaiki:

1. Kit 1.6.2 ke atas: tidak perlu apa-apa. `scripts/patch-destian-upstream.py` menahan SWIG di seri 4.3 dan mengganti `$function` menjadi `$action`. Di awal `build.log` harus ada dua baris `[PATCH] libunbound: ...` (swig ditahan, dan `$function -> $action ... -> dipasang`).
2. Kit 1.6.0 atau lebih lama: perbarui kit ke 1.6.2 lalu (pastikan sudah ter-push ke repo), jalankan ulang. Mengosongkan paket tambahan atau mengganti profile tidak membantu.
3. Bila pesan yang sama muncul di kit 1.6.1 dan dua baris `[PATCH] libunbound` tidak ada (atau berisi `dilewati`), resep `libunbound` di ref upstream berubah bentuk; tambalan di `patch_libunbound_swig` perlu disesuaikan.

## `Package name not found for path: bin/...` (gagal di `command-not-found`)

`generate-db.js` tidak menemukan paket pemilik sebuah perintah. Kit 1.6.23 ke atas membungkusnya; di awal `build.log` harus ada `[PATCH] command-not-found: pembungkus generate-db -> dipasang`.

- Baris `[destian] generate-db gagal; diulang TANPA berkas .alternatives`: build tetap jalan, hanya alias seperti `editor` yang tidak disarankan.
- Bila tetap gagal dan lanjut-saat-error aktif, `command-not-found` dikeluarkan dari bootstrap (tercatat di `skipped_packages` pada `build-info.json`).

## Build hijau tetapi app gagal jalan: `exec(".../usr/bin/login"): No such file or directory`

Gejala: workflow selesai hijau dan APK terpasang, tetapi terminal tidak terbuka. Penyebab yang sudah ditemukan (kit 1.6.0): `dtp-app/app/build.gradle` membandingkan ID aplikasi dengan `"com.destian.termux"` padahal pembandingnya harus ID RESMI `"com.termux"` (hasil penggantian massal nama package). Gradle lalu menghapus bootstrap buatan sendiri dan mengunduh bootstrap RESMI berprefix `/data/data/com.termux/` ke dalam APK. Di Gradle log ada baris `Deleting local bootstrap with wrong SHA-256` dan `Downloading https://github.com/termux/termux-packages/releases/download/bootstrap-...`.

Sejak kit 1.6.1:

1. `build.gradle` memakai `ext.idResmiTermux = "com.termux"` sebagai pembanding (`python3 scripts/validate-project.py` dan `python3 scripts/destian-doctor.py scan` memeriksanya; PRJ-GRADLE-001).
2. Langkah **Verify APK embeds the built bootstrap** membongkar APK dan membandingkan bootstrap di dalamnya dengan `dist/bootstrap-<arch>.zip`. Bila berbeda, langkah gagal (DTP-033), APK tidak dikumpulkan, dan `apk-bootstrap.log` di artifact diagnosis menjelaskan apakah itu bootstrap resmi.
3. `verify-bootstrap.sh` menolak bootstrap yang berkas intinya masih berprefix `com.termux` atau yang tidak memuat prefix `com.destian.termux` sama sekali (DTP-034).

Setelah memasang APK baru: **uninstall APK lama dulu** (atau Hapus data). Isi `/data/data/com.destian.termux/files/usr` yang sudah terlanjur terpasang dari bootstrap yang salah tidak dibuat ulang saat APK hanya diperbarui.

## `No package file found` atau subpackage hilang

Matikan input **Skip unneeded subpackages** dan ulangi build. Opsi ini lebih cepat tetapi dapat melewatkan subpackage tertentu yang dibutuhkan paket tambahan. Sejak 1.5.4 kit mematikannya otomatis bila ada paket tambahan selain `7zip`.

## Paket tidak ditemukan

Pastikan ejaan nama paket benar dan paket tersedia pada ref upstream. Coba dahulu profile `minimal` atau `standard`; gunakan custom untuk menambah paket satu per satu.

## Build berhenti karena timeout atau disk penuh

Pilih satu arsitektur saja (`aarch64` untuk Redmi Note 9), gunakan profile `minimal` atau `standard`, dan hindari profile developer bila tidak diperlukan. Runner GitHub memiliki batas waktu dan kapasitas disk; workflow tidak dapat menjamin semua source package selesai dikompilasi.

## ZIP tidak ada di artifact

Buka `build.log` dan `clean.log` dari artifact. Jika build gagal sebelum menghasilkan ZIP, workflow tetap mencoba mengunggah log. Cari baris `Failed to build package`, `No package file found`, atau pesan error Docker.

## `Wrong checksum for <url>` (misalnya arsip `foot` dari codeberg.org)

Build berhenti di paket yang mengunduh source, dengan baris `Expected:` dan `Actual:`. Jalankan ulang sekali; bila `Actual` sama persis pada run berikutnya, arsip di server memang berubah (Codeberg membuat ulang `archive/<tag>.tar.gz`) dan resep upstream belum diperbarui.

Lihat dulu ukuran unduhan di baris progres `curl` tepat di atas pesan itu. Bila yang terunduh hanya beberapa KB (angka tanpa huruf `k`/`M`, misalnya `12477`), ini **bukan** arsip yang berubah, melainkan halaman web: baca bagian "unduhan sangat kecil" di bawah, dan jangan jalankan ulang.

Perbaikan yang didukung kit: tambahkan satu baris ke `config/source-checksum-overrides.txt`:

```
<sha256-Expected> <sha256-Actual> <url-arsip>
```

Script memasangnya hanya bila checksum `Expected` memang ada di resep, arsip yang diunduh dari URL itu berupa tar.gz valid dan sha256-nya sama persis dengan `Actual`. Periksa dulu isi arsipnya (`tar -tzf`) sebelum menambah baris. Override yang terpasang tercatat di `dist/build-info.json` (`source_checksum_overrides`). Matikan dengan `TERMUX_SOURCE_CHECKSUM_OVERRIDES=off`. Kasus `foot` 1.23.1 sudah ada di berkas bawaan sejak 1.3.3.

## `curl: (22) ... error: 404` lalu `Failed to download <url>` (misalnya `dos2unix`)

Ini **bukan** gangguan jaringan: server menjawab 404, artinya berkas source sudah dihapus atau dipindah dan resep upstream belum diperbarui. Menjalankan ulang tidak akan berhasil, jadi kit berhenti mengulang untuk HTTP 404/410 dan ringkasan kegagalan menyebut paket yang gagal. Kasus nyata (5 Desember 2026): profil `minimal` memuat `7zip`, yang butuh `dos2unix`; resep `dos2unix` di `infra-improvs` memakai 7.5.2 dari `waterlan.home.xs4all.nl` yang sudah 404.

Perbaikan yang didukung kit: tambahkan satu baris ke `config/source-url-overrides.txt`:

```
<paket> <versi> <sha256> <url-arsip>
```

Ambil nilainya dari resep upstream terbaru (`packages/<paket>/build.sh`: `TERMUX_PKG_VERSION`, `TERMUX_PKG_SRCURL`, `TERMUX_PKG_SHA256`) atau halaman rilis resmi, dan hitung sendiri `sha256sum` arsipnya. Script memasangnya hanya bila resep memakai bentuk sederhana, sumber lama terbukti mati (HTTP 404/410, atau sejak 1.5.2 juga HTTP 200 yang isinya bukan arsip: lihat bagian "unduhan sangat kecil" di bawah; timeout dan 5xx tidak dihitung), dan arsip pengganti cocok persis dengan sha256 itu; selain itu resep dibiarkan dan build berjalan seperti biasa. Override yang terpasang tercatat di `dist/build-info.json` (kunci `source_url_overrides`) dan di log build. Nonaktifkan dengan `TERMUX_SOURCE_URL_OVERRIDES=off`. Alternatifnya, pakai `TERMUX_PACKAGES_REF` yang resepnya sudah diperbarui.

Bedakan dari kasus lain: timeout, DNS, atau 5xx memang sementara dan diulang otomatis (lihat bagian mirror di bawah bila host itu langganan gangguan); `Wrong checksum` ditangani `config/source-checksum-overrides.txt` (bagian di atas).

## `Wrong checksum` dengan unduhan sangat kecil: server sumber mengalihkan ke halaman web (misalnya `dos2unix`)

Kasus nyata (9 Desember 2026, run 12, ±40 menit terbuang): override `dos2unix` dari 1.3.4 sudah ada, tetapi tidak terpasang dan build mati di `dos2unix` dengan

```
Wrong checksum for https://waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz
Expected: 264742446608442eb48f96c20af6da303cb3a92b364e72cb7e24f88239c4bf3a
Actual:   b900ed9a92ef9b2548a6ac708ec81f724c59f2c089ed90f8e39a4e1287b28c1f
```

Cirinya ada di baris progres `curl` di atasnya: pengalihan kecil (162 byte, lalu 138 byte) disusul badan akhir 12.477 byte dengan status 200. Itu terlalu kecil untuk tarball source, jadi yang terunduh hampir pasti bukan arsip. Pada 5 Desember URL yang sama menjawab 404 (override 1.3.4 menanganinya); pada 9 Desember server lama itu tampaknya mengalihkan ke halaman web yang menjawab 200. Catatan kejujuran: isi berkas 12.477 byte itu tidak tercatat di log, jadi "halaman web" adalah kesimpulan dari ukuran dan rantai pengalihan, bukan dari isi yang dilihat langsung.

Kit 1.3.4 sampai 1.5.1 menganggap "HTTP 200" berarti "sumber masih bisa diunduh", sehingga override tidak dipasang dengan alasan "masih bisa diunduh (checksum arsip berbeda dari resep)". Mengulang run tidak berguna: hasilnya selalu sama.

Sejak 1.5.2, sumber dianggap mati juga bila memenuhi **ketiganya**: menjawab HTTP 200, URL-nya berakhiran arsip (`.tar.gz`, `.tgz`, `.tar.xz`, `.tar.bz2`, `.zip`, dan sejenisnya), dan isinya tidak berawalan tanda tangan format arsip (gzip, xz, bzip2, zstd, zip, 7z, lzip, tar) dengan sha256 berbeda dari resep. Setelah itu aturan override berjalan seperti biasa: arsip pengganti tetap harus ber-sha256 sama persis dengan kolom `<sha256>` di `config/source-url-overrides.txt`. Yang tidak berubah:

- Arsip valid dengan sha256 berbeda tetap urusan `config/source-checksum-overrides.txt`, bukan override URL.
- URL tanpa ekstensi arsip (misalnya `.../archive/<tag>` atau halaman unduhan) tidak pernah dinilai "bukan arsip".
- Bila arsip pengganti ternyata juga halaman web, override tidak dipasang dan resep dibiarkan.

`source-mirrors.txt` memakai penilaian yang sama: sumber utama yang menjawab halaman web dialihkan ke mirror bila ada, dan mirror yang menyajikan halaman web dilewati.

Bila build tetap berhenti dengan unduhan kecil (misalnya paket lain yang belum punya baris override): ringkasan kegagalan dan Destian Doctor (aturan `DTP-027`, judul "Unduhan source hanya N byte") sekarang menyebut paketnya, menyarankan memeriksa isi unduhan (`curl -sL <url> | head -c 300`), lalu menambah baris `<paket> <versi> <sha256> <url-baru>` ke `config/source-url-overrides.txt` (atau mirror ke `config/source-mirrors.txt`) alih-alih menyuruh menjalankan ulang. Penilaian ini hanya dugaan dari ukuran (di bawah 100.000 byte pada baris progres terakhir yang sudah 100%): arsip source yang memang kecil dan checksumnya berubah punya ciri yang sama, dan penyelesaiannya `config/source-checksum-overrides.txt`. Unduhan yang wajar (misalnya `1458k`) tidak pernah dituduh halaman web.

## `curl: (28) ... Timeout was reached` lalu `Failed to download <url>` (misalnya `nano`)

Server sumber tidak merespons dari runner GitHub Actions. Kasus nyata (5 Desember 2026, run 5): `nano-editor.org` timeout di port 443 selama ±18 menit, tepat setelah 28 paket pertama selesai dibangun (±34 menit). Kit lama hanya menunggu host pulih 10 menit lalu menyerah, dan seluruh run terbuang.

Sejak 1.3.5 kit mengalihkan sumber ke mirror resmi bila ada. Daftarnya di `config/source-mirrors.txt`:

```
<paket> <url-mirror>
```

`${VERSION}` di `<url-mirror>` diganti versi dari resep. Mirror dipasang hanya bila arsipnya ber-sha256 **sama persis dengan `TERMUX_PKG_SHA256` di resep upstream itu sendiri** (berkas ini tidak menyimpan hash apa pun), berada di host berbeda, dan memakai nama berkas yang sama. Hanya baris `TERMUX_PKG_SRCURL` yang berubah; versi dan sha256 tetap. Pemasangan terjadi dua kali: sebelum build (bila sumber di resep tidak bisa diunduh) dan setelah percobaan build gagal karena unduhan (host yang gagal langsung dialihkan dan percobaan ulang jalan tanpa menunggu host pulih). Mirror yang terpasang tercatat di `dist/build-info.json` (`source_mirrors`). Nonaktifkan dengan `TERMUX_SOURCE_MIRRORS=off`.

Bila host yang gagal belum punya mirror: tambahkan barisnya (cari arsip yang sama di mirror resmi proyek itu), atau jalankan ulang beberapa menit/jam kemudian. Bedakan dari `source-url-overrides.txt`: berkas itu mengganti versi + URL + sha256 dan hanya aktif untuk HTTP 404/410.

## `The requested URL returned error: 403` saat mengunduh source (misalnya `less` dari greenwoodsoftware.com)

Kasus nyata (6 Desember 2026, run 8): `bash` membutuhkan `less`, dan `https://www.greenwoodsoftware.com/less/less-679.tar.gz` dijawab HTTP 403 pada kedua percobaan (tubuh balasan 239 byte). Run 7 beberapa jam sebelumnya mengunduh arsip yang sama dengan sukses, jadi ini pembatasan per IP runner yang sementara. Percobaan ke-2 membangun ulang semua paket dulu (±11 menit) sebelum gagal di titik yang sama.

Yang dilakukan kit sejak 1.3.8: `config/source-mirrors.txt` punya mirror untuk `less`; bila arsipnya di sana ber-sha256 sama dengan resep, URL dialihkan otomatis (sebelum build atau sesudah percobaan gagal). Yang bisa kamu lakukan sendiri, dari yang paling cepat:

1. **Pakai ulang bootstrap dari run yang sudah berhasil membangunnya.** Jalankan workflow "Termux Destian DTP APK Sekali Jalan" dengan `reuse_bootstrap_run_id` berisi ID run itu (angka di URL: `.../actions/runs/<ID>`, bukan nomor run). Unduhan source dilewati, jadi masalah ini tidak muncul dan hanya APK yang dibangun. Artifact `dtp-bootstrap` disimpan 30 hari. Jangan pakai ID dari run yang gagal: bootstrap-nya tidak lengkap.
2. Jalankan ulang beberapa jam kemudian (IP runner berganti).
3. Tambahkan mirror lain di `config/source-mirrors.txt` (lihat bagian di atas).

## Log menulis `Finished successfully (bootstrap-aarch64.zip)` tetapi build tetap `Build gagal setelah 1 percobaan`

Kasus nyata (6 Desember 2026, run 6, kit 1.3.5): semua paket selesai dan arsip bootstrap jadi, lalu kit melaporkan gagal dan langkah APK dilewati. Penyebabnya EXIT trap `build_bootstrap_trap` di `scripts/build-bootstraps.sh` upstream, yang selalu keluar dengan kode 1 di bawah `set -e` (`kill "-" $$` dengan sinyal kosong). Ini bukan paket rusak dan bukan jaringan.

Sejak 1.3.6 kit memeriksa buktinya, bukan hanya kode keluar: baris `Building bootstraps completed in`, tidak ada `Failed to build package`, baris `Finished successfully (bootstrap-<arch>.zip)` untuk tiap arsitektur, dan ZIP yang lolos `unzip -t`. Bila semuanya ada, build dianggap berhasil (log: `Dianggap BERHASIL`; `dist/build-info.json`: `upstream_exit_code_ignored`). Bila ada satu saja yang hilang, build tetap gagal seperti biasa. Bila kamu masih melihat gejala ini, pastikan repo sudah memakai kit 1.3.6 atau lebih baru (`VERSION`), lalu jalankan ulang workflow; arsip dari run lama tidak tersimpan di artifact.

## `SDK location not found` di langkah `Build APK with Gradle` (bootstrap sudah jadi)

Kasus nyata (6 Desember 2026, run 9, kit 1.3.8): bootstrap aarch64 selesai dan artifact `dtp-bootstrap` terunggah, lalu `Build APK with Gradle` gagal dalam 39 detik dengan `A problem occurred configuring project ':app'. > SDK location not found`. Di `sdk.log` tertulis `ANDROID_HOME=/usr/local/lib/android/sdk` dan `[WARN] sdkmanager tidak ditemukan`.

Penyebabnya ada di kit sendiri, bukan di runner atau image Docker: percobaan pertama bootstrap berhenti di `NDK not pointing at a directory`, kit membangun ulang image builder, dan sebelum itu `free_runner_space` di `scripts/build-bootstrap.sh` membersihkan runner (disk 13 GB di awal job → 44 GB sesudahnya). Pembersihan itu, hampir pasti, ikut menghapus `/usr/local/lib/android`, yaitu SDK Android bawaan runner (log tidak mencetak cabang mana yang jalan; ini kesimpulan dari SDK yang hilang dan kenaikan disk 31 GB). Langkah Gradle masih menganggap folder itu ada.

Sejak 1.3.9 langkah `Prepare Android SDK and NDK` menjalankan `scripts/prepare-android-sdk.sh`: bila SDK runner ada dan bisa ditulis, dipakai; bila tidak, cmdline-tools diunduh dari `dl.google.com`, lalu `platform-tools`, `platforms;android-36`, `build-tools;36.0.0`, dan NDK sesuai `dtp-app/gradle.properties` dipasang, `ANDROID_HOME` diekspor, dan `dtp-app/local.properties` ditulis.

- Bila run berikutnya gagal di langkah itu sendiri (`[ERROR] Android SDK tidak bisa disiapkan: ...`), lihat DTP-029 di `docs/ERROR-CATALOG.md` dan buka `sdk.log` di artifact diagnosis.
- Jangan membangun bootstrap lagi hanya karena langkah Gradle gagal: pakai `reuse_bootstrap_run_id` berisi ID run yang artifact `dtp-bootstrap`-nya sudah jadi (untuk run 9: `47621693856`, angka di URL artifact `.../actions/runs/47621693856/...`). Artifact disimpan 30 hari.

## `cannot find symbol` / `R.string.xxx` di berkas yang sudah dihapus dari kit (mis. `AnimasiLatarView.java`)

Kasus nyata (10 Desember 2026, run 13, kit 1.5.2): bootstrap aarch64 selesai (±55 menit) dan artifact `dtp-bootstrap` terunggah, lalu `Build APK with Gradle` gagal dalam 1 menit 28 detik dengan satu error kompilasi:

```
dtp-app/app/src/main/java/com/termux/app/tampilan/AnimasiLatarView.java:841: error: cannot find symbol
  symbol:   variable animasi_memuat
  location: class string
```

Penyebabnya bukan kode kit: `AnimasiLatarView.java` sudah dihapus dari kit sejak 1.4.0 (bersama string `animasi_memuat`), tetapi kode dikirim ke repo dengan menimpa berkas dari zip. Berkas yang sudah tidak ada di zip tetap tinggal di repo, ikut dikompilasi, dan menunjuk resource yang sudah tidak ada. Cirinya: nama resource di error (`R.string.xxx`, `R.id.xxx`, ...) tidak ada di `res/`, dan berkas yang disebut tidak ada di zip kit.

Sejak 1.5.3 langkah **Remove stale files** (tepat sesudah `Checkout project`) menjalankan `scripts/prune-removed-files.sh`, yang menghapus semua jalur di `config/removed-files.txt` dari pohon kerja build sebelum bootstrap dan Gradle jalan.

- Berkas sisa lain: tambahkan jalurnya, satu per baris, ke `config/removed-files.txt` (hanya berkas di bawah `dtp-app/`, tanpa pola `*`, baris berawalan `#` = komentar). Destian Doctor (GRD-008) menyebut jalur lengkap berkasnya dan perintah `git rm`-nya.
- Membersihkan repo itu sendiri (opsional, build sudah jalan tanpa ini): di folder repo jalankan `bash scripts/prune-removed-files.sh && git add -A && git commit -m "Hapus berkas sisa" && git push`. Selama berkas sisa masih ada di repo, ringkasan run memuat peringatan `berkas sisa versi lama dihapus dari pohon kerja build ini`.
- Jangan membangun bootstrap lagi hanya karena Gradle gagal: pakai `reuse_bootstrap_run_id` berisi ID run yang artifact `dtp-bootstrap`-nya sudah jadi (untuk run 13: `48545506889`, angka di URL artifact `.../actions/runs/48545506889/...`). Artifact disimpan 30 hari.

## Verifikasi checksum setelah download

Jalankan dari folder yang berisi file ZIP dan `SHA256SUMS`:

```bash
sha256sum -c SHA256SUMS
```

## `bin/7zz` tidak ditemukan

Pastikan profile yang dipilih mengandung `7zip`, build package berhasil, dan artifact berasal dari run terbaru. Profile minimal, standard, dan developer menyertakan `7zip`; profile custom hanya membangun paket yang kamu tulis sendiri.

# Troubleshooting jalur B (App Generator)

## Job berhenti di langkah `Validate inputs`

Pesan `[ERROR]` menyebut input yang salah. Aturan: Application ID hanya huruf dan angka dipisahkan titik (tanpa `_` atau `-`, tidak memuat `com.termux`); arsitektur salah satu dari `aarch64,arm,x86_64,i686` dipisah koma; paket tambahan dipisah koma tanpa spasi; `user_path` diawali `/`; plugin harus ada di `app-generator/plugins/`.

## `Hunk #N FAILED` atau `patch: **** ...` pada langkah build

Sebuah patch di `app-generator/` tidak cocok dengan source upstream yang diunduh (upstream berubah sejak snapshot 30 Oktober 2026). Cari baris `[*] Applying patch:` terakhir di artifact log untuk mengetahui patch mana yang gagal. Perbaikannya: perbarui snapshot `app-generator/` dari termux-generator upstream (lihat `docs/APP-GENERATOR.md`), atau perbarui patch yang bersangkutan. Jangan menghapus patch begitu saja; hasil build bisa tidak konsisten.

## Job mati dengan `exit code 143` / `The runner has received a shutdown signal`

Bukan error kompilasi. Biasanya RAM runner habis karena daemon Gradle menumpuk (tiap aplikasi Termux memakai versi Gradle berbeda). Sejak 1.1.1 Gradle dijalankan tanpa daemon dan dibersihkan tiap aplikasi. Bila masih terjadi, buka log dan lihat baris `[*] Sumber daya (...)` terakhir: kolom `available` pada `free -m` yang mendekati 0 berarti RAM habis, `Avail` pada `df -h` yang mendekati 0 berarti disk habis. Matikan addon yang tidak dibutuhkan (`gui`, `x11`, `float`, `boot`, `api`, `widget`, `styling`, `tasker`) untuk menguranginya, lalu jalankan ulang.

## Artifact hanya berisi log / `No files were found`

Langkah build gagal sebelum menghasilkan APK. Buka `termux-destian-app-log-<nomor run>` dan cari error pertama (bukan yang terakhir). Penyebab umum: patch gagal (di atas), Gradle kehabisan memori atau disk, atau server sumber tidak terjangkau.

## ZIP bootstrap tidak ada di artifact

Dengan `terminal` aktif, bootstrap dimasukkan ke dalam APK terminal dan tidak diunggah terpisah. Untuk mendapatkan ZIP terpisah, matikan `terminal` atau gunakan jalur A.

## Build gagal karena download/jaringan

Jalur B tidak mengulang otomatis. Jalankan ulang workflow beberapa saat kemudian, atau gunakan jalur A bila hanya bootstrap yang dibutuhkan.

## Disk penuh atau timeout

Pilih satu arsitektur (`aarch64`), matikan addon yang tidak dibutuhkan (`tasker`, `float`, `widget`, `api`, `boot`, `styling`, `gui`, `x11`), dan hindari paket tambahan yang besar. Batas job adalah enam jam.
