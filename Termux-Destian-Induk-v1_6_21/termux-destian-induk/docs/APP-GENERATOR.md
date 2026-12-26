# Jalur B — App Generator (APK + bootstrap)

Folder `app-generator/` berisi [termux-generator](https://github.com/robertkirkman/termux-generator) (snapshot 30 Oktober 2026, commit `4e0dda0e2b328285744f827bc400b3cdba2378b9`). Script ini mengunduh source Termux (`termux-packages`, `termux-app`, addon, `termux-x11`), mengganti nama package dari `com.termux` ke nama yang dipilih, menerapkan patch, membangun bootstrap, lalu membangun APK.

Workflow: **Termux Destian App Generator** (`.github/workflows/build-termux-app.yml`).

## Input workflow

| Input | Bawaan | Fungsi |
|---|---|---|
| `name` | `com.destian.termux` | Application ID. Tanpa garis bawah atau strip; tidak boleh memuat `com.termux`. |
| `type` | `f-droid` | Proyek yang di-fork: `f-droid` atau `play-store`. |
| `architectures` | `aarch64` | Arsitektur bootstrap, dipisah koma: `aarch64,arm,x86_64,i686`. Semua arsitektur memakan waktu dan disk jauh lebih besar. |
| `add` | kosong | Paket tambahan di bootstrap, koma tanpa spasi. |
| `user_path` | kosong | Pengganti `/data/data` (misal `/data/user/10`). |
| `plugin` | kosong | Nama folder di `app-generator/plugins/`. |
| `bootstrap_second_stage` | aktif | Menjalankan `termux-bootstrap-second-stage.sh` otomatis (hanya tipe `f-droid`). |
| `ssh_server` | mati | Menyertakan SSH server dengan password awal `changeme`. Ganti segera dengan `passwd`. |
| `bootstrap`, `terminal`, `tasker`, `float`, `widget`, `api`, `boot`, `styling`, `gui`, `x11` | aktif | Komponen yang dibangun. Matikan yang tidak dibutuhkan untuk mempercepat build. |

Semua input divalidasi sebelum build dimulai; nilai yang tidak valid menghentikan job dalam hitungan detik.

## Hasil build

- Artifact `termux-destian-app-<nomor run>`: file `*.apk` (aplikasi terminal dan addon yang dipilih). Bila `terminal` dimatikan, ZIP bootstrap ikut diunggah sebagai file terpisah; bila `terminal` aktif, bootstrap sudah berada di dalam APK terminal.
- Artifact `termux-destian-app-log-<nomor run>`: log lengkap build, selalu diunggah walau build gagal.

Nama file memakai pola `<name>-<type>-<file asli>`. Tidak ada checksum otomatis; hitung sendiri dengan `sha256sum`.

## Perbedaan dengan upstream

Perubahan terhadap salinan upstream dibatasi pada hal berikut:

1. `build-termux.sh`: `return 1` di luar fungsi pada opsi `--architectures` yang kehilangan argumen diganti `exit 1`.
2. `scripts/termux_generator_utils.sh`: `apply_patches` mencetak nama setiap patch sebelum diterapkan, sehingga patch yang gagal mudah dikenali di log.
3. `play-store-patches/bootstrap-patches/build-bootstraps.patch`: satu baris konteks kehilangan spasi awal; dikembalikan agar patch berformat valid.
4. Workflow upstream `build-termux.yml` tidak disalin ke `app-generator/` (GitHub hanya membaca workflow di root). Penggantinya `build-termux-app.yml` memperbaiki bug input `user-path` (upstream menimpa nama package), meneruskan input lewat variabel lingkungan alih-alih menyisipkannya ke script, dan menyimpan log.

Patch dan script lain tidak diubah.

## Menjalankan lokal

Memerlukan Docker, Android SDK, OpenJDK 17, `git`, `patch`, dan `bash`. Dari folder `app-generator/`:

```bash
bash build-termux.sh --name com.destian.termux --architectures aarch64
```

Menjalankan ulang tanpa `--dirty` menghapus semua hasil sebelumnya (`termux*`, `*.apk`, `*.deb`, `*.xz`, `*.zip` di folder `app-generator/`).

## Memperbarui app-generator

Ganti isi `app-generator/` dengan snapshot upstream yang lebih baru, lalu:

1. Terapkan kembali perubahan nomor 1–3 di atas bila masih diperlukan.
2. Jalankan `python3 scripts/validate-project.py` dan `bash tests/test-app-generator.sh`. Validasi memeriksa bahwa setiap opsi CLI baru di `build-termux.sh` juga diteruskan oleh workflow, dan bahwa semua patch utuh.
3. Jalankan build di GitHub Actions; hanya build sungguhan yang membuktikan patch cocok dengan `termux-packages` terbaru.
