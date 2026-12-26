# Bootstrap `com.destian.termux` lewat termux-generator (GitHub Actions)

Alternatif tanpa VM. termux-generator (robertkirkman/termux-generator) membangun Termux dengan nama paket kustom di
GitHub Actions. Yang kita ambil hanya **bootstrap**-nya; kode TERMUX DTP tetap dibangun dari proyek ini.
Tidak ada kode atau rahasia proyek yang dikirim ke sana.

## 1. Jalankan workflow
1. Fork `robertkirkman/termux-generator` ke akun GitHub Anda, buka tab **Actions**, aktifkan.
2. Pilih workflow **Generate Termux application** -> **Run workflow**, lalu isi formnya (label sesuai tampilan di GitHub):
   - *Include additional packages in bootstrap archive*: **kosongkan** (paket tambahan memperlama build)
   - *Specify TERMUX_APP__PACKAGE_NAME name*: `com.destian.termux`
   - *Specify the Termux project to fork [f-droid, play-store]*: `f-droid` (varian `apt-android-7`, sama dengan bootstrap resmi yang dipakai proyek ini)
   - *Specify the bootstrap architectures to include*: `aarch64,arm,i686,x86_64` (APK universal butuh keempatnya)
   - *Disable the automatic execution of termux-bootstrap-second-stage.sh*: **jangan dicentang**
   - *Bundle an SSH server with the default password 'changeme'*: **jangan dicentang** (SSH dan kata sandi bawaan akan tertanam di bootstrap Anda)
3. Tunggu selesai (di repo asal, satu run memakan sekitar 1,5 sampai 5 jam; ada yang gagal, ulangi bila perlu).
4. Unduh **artifact** (berkas .zip) dari halaman run yang hijau.

## 2. Ambil bootstrap dari hasilnya
Di root proyek ini (Python 3.8+, tanpa pustaka tambahan):

```bash
python3 ambil-bootstrap.py ~/Download/<artifact>.zip
```

Menerima artifact .zip, berkas .apk, atau folder. Skrip memotong `bootstrap-<arch>.zip` dari
`lib/<abi>/libtermux-bootstrap.so`, memeriksa isinya, lalu menulis ke `app/src/main/cpp/` beserta `SHA256SUMS.txt`.

- Gagal otomatis bila bootstrap tidak berprefix `/data/data/com.destian.termux/` (artinya `name` salah saat generate); tidak ada berkas yang ditulis.
- Kode keluar 2 bila ada arsitektur yang belum ditemukan.
- ID lain: `--id <ID>`. Folder lain: `--ke <DIR>`.

## 3. Build aplikasi
```bash
bash build-rilis.sh          # APK universal + AAB (butuh keempat bootstrap)
# atau cepat, satu arsitektur:
./gradlew -PtermuxAbi=arm64-v8a assembleDebug
```

Cadangan: `setup-bootstrap-vm.sh` (VM) menghasilkan `bootstrap-*.zip` yang sama formatnya.
