# Upload project ke GitHub dari Android

> **Aturan 1 mutlak:** repo hanya boleh punya satu workflow (`.github/workflows/build-dtp-apk.yml`). Hapus workflow lain di repo sebelum atau sesudah upload (`bash scripts/satu-workflow.sh --repo PEMILIK/REPO`). Lihat `ATURAN-1-MUTLAK.txt`.

Panduan ini memakai Termux untuk menyalin file dan Git untuk commit. Ini cara yang lebih aman untuk repository yang masih berisi folder `7zip-main`, karena hanya file project yang dipilih untuk commit.

## 1. Siapkan file ZIP

1. Download `Termux-Destian-Induk-v1_1_0.zip`.
2. Ekstrak ZIP dengan ZArchiver, 7-Zip, atau aplikasi ekstrak lain.
3. Pastikan hasil ekstrak berisi folder `.github`, `app-generator`, `config`, `docs`, `scripts`, dan `tests` serta file `README.md`.
4. Aktifkan tampilan hidden files agar folder `.github` terlihat.

## 2. Siapkan Git di Termux

```bash
pkg update
pkg install git unzip -y
```

Beri izin storage bila ingin membaca ZIP dari folder Download:

```bash
termux-setup-storage
```

## 3. Clone repository milikmu

Ganti `USERNAME` dan `NAMA_REPO` dengan alamat repository sendiri:

```bash
cd ~
git clone https://github.com/USERNAME/NAMA_REPO.git
```

Jika repository sudah pernah di-clone, masuk ke folder repository yang sudah ada dan jangan clone ulang.

## 4. Salin isi project

Misalnya folder hasil ekstrak berada di `~/storage/downloads/termux-destian-induk` dan repo hasil clone berada di `~/NAMA_REPO`:

```bash
SRC=~/storage/downloads/termux-destian-induk
DST=~/NAMA_REPO

mkdir -p "$DST/.github/workflows" "$DST/app-generator" "$DST/config" "$DST/docs" "$DST/scripts" "$DST/tests"
cp -r "$SRC/.github/workflows/." "$DST/.github/workflows/"
cp "$SRC/.github/dependabot.yml" "$DST/.github/dependabot.yml"
cp -r "$SRC/app-generator/." "$DST/app-generator/"
cp -r "$SRC/config/." "$DST/config/"
cp -r "$SRC/docs/." "$DST/docs/"
cp -r "$SRC/scripts/." "$DST/scripts/"
cp -r "$SRC/tests/." "$DST/tests/"
cp "$SRC/README.md" "$SRC/LICENSE" "$SRC/NOTICE.md" "$SRC/VERSION" "$SRC/.gitignore" "$DST/"
```

Sesuaikan `SRC` dan `DST` sesuai lokasi sebenarnya. Perintah ini tidak menyalin folder `7zip-main`. Folder `app-generator/.github` tidak ada dan tidak perlu dibuat; workflow-nya sudah berada di `.github/workflows/build-termux-app.yml`.

Bila ZIP diekstrak di penyimpanan Android (bukan di dalam Termux), bit eksekusi file tidak terjaga. Itu tidak masalah: workflow memanggil script lewat `bash ...`.

## 5. Periksa daftar file sebelum commit

```bash
cd ~/NAMA_REPO
git status --short
```

Pastikan file workflow muncul sebagai file baru/berubah. Pastikan `7zip-main/` tidak muncul sebagai file baru yang akan ikut diunggah. Jangan menjalankan `git add -A` bila ada source lain yang belum ingin dikirim.

Stage hanya file project:

```bash
git add .github app-generator config docs scripts tests README.md LICENSE NOTICE.md VERSION .gitignore
git status --short
```

Bila repository sebelumnya sudah mempunyai `.gitignore`, periksa perubahannya sebelum commit karena perintah copy di atas menggantinya.

Opsional, jalankan pemeriksaan lokal sebelum commit:

```bash
python3 scripts/validate-project.py
bash tests/test-kit.sh
bash tests/test-app-generator.sh
```

## 6. Commit dan push

```bash
git commit -m "Add Termux Destian Induk"
git push
```

Saat Git meminta autentikasi HTTPS, gunakan username GitHub dan Personal Access Token yang memiliki akses ke repository tersebut. Karena commit ini menambah/mengubah file di `.github/workflows/`, token harus memiliki scope **`workflow`**; tanpa itu GitHub menolak push. Jangan menaruh token di perintah, URL remote, file project, screenshot, atau chat.

## 7. Jalankan Actions

1. Buka repository di GitHub.
2. Pilih **Actions**.
3. Jalur A: jalankan **Termux Destian Bootstrap Generator**. Untuk Redmi Note 9 pilih `aarch64`, profile `standard`, Android 10+ aktif, **Build attempts** `2`, **Builder image** `auto`.
4. Jalur B: jalankan **Termux Destian App Generator**. Untuk Redmi Note 9 biarkan nilai bawaan (`com.destian.termux`, `f-droid`, `aarch64`).
5. Setelah job selesai, unduh artifact pada bagian Artifacts.

## Jika folder `.github` tidak ada di repository

Periksa kembali folder hasil ekstrak dan pastikan hidden files ditampilkan. File workflow wajib berada pada lokasi persis:

```text
.github/workflows/termux-generator.yml
.github/workflows/build-termux-app.yml
.github/workflows/project-checks.yml
```

Jika file berada di `termux-destian-induk/.github/workflows/`, pindahkan isinya ke root repository agar GitHub Actions mendeteksinya.
