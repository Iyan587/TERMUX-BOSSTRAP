# Alat Web TERMUX DTP

Perintah terminal ala Cloud Shell: buka tautan, unduh berkas ke HP, pratinjau port, dan terminal web.
Ditambahkan di kit 1.5.0. Dipasang otomatis oleh aplikasi; tidak ada yang perlu diinstal manual
kecuali `ttyd` untuk terminal web.

Ketik `dtp bantuan` di terminal untuk ringkasan ini.

## Pengaturan

**Pengaturan -> Alat Web**, dua sakelar (keduanya MATI secara bawaan):

| Sakelar | Aktif | Mati |
| --- | --- | --- |
| Buka tautan langsung | `destian-open` dan `dtp open` langsung membuka browser. Sesi terminal BARU memakai `destian-open` sebagai `$BROWSER` (kecuali Anda sudah mengatur `BROWSER` sendiri). | Tautan ditampilkan lalu ditanya `[y/N]`. Dipanggil tanpa terminal (alat lain di latar): hanya ditampilkan, tidak dibuka. |
| Ketuk tautan di terminal untuk membuka | Mengetuk tautan http/https di layar terminal membukanya di browser. | Mengetuk hanya memunculkan/menyembunyikan keyboard. |

Tautan yang sekadar muncul di output **tidak pernah dibuka otomatis**.

## Perintah

| Perintah | Singkatan | Fungsi |
| --- | --- | --- |
| `dtp open <tautan\|berkas>` | `destian-open` | Buka tautan di browser HP, atau berkas di aplikasi pemirsa. |
| `dtp download <berkas\|folder\|tautan>... [--bagikan]` | `destian-download` | Simpan ke folder Download HP. |
| `dtp preview <port> [/jalur]` | `destian-preview` | Buka `http://127.0.0.1:PORT/jalur` (seperti Web Preview). |
| `dtp web [--port N] [--lan] [--latar]`, `dtp web stop` | `destian-web` | Terminal di browser lewat `ttyd`. |

### open

```
destian-open https://example.com
destian-open localhost:8080/admin      # menjadi http://localhost:8080/admin
destian-open github.com/user/repo      # menjadi https://github.com/user/repo
destian-open laporan.pdf               # dibuka di aplikasi pemirsa
```

Hanya `http(s)`. `javascript:`, `file:`, `intent:`, dan teks berspasi ditolak. Folder ditolak
(untuk mengambil folder ke HP pakai `download`).

### download

```
destian-download laporan.pdf
destian-download proyek/               # dijadikan proyek.zip
destian-download https://example.com/data.zip
destian-download hasil.txt --bagikan   # lalu buka menu Bagikan Android
```

- Tujuan: `~/storage/downloads`, lalu `/storage/emulated/0/Download`, lalu `/sdcard/Download`.
- Nama yang sudah ada tidak ditimpa: `laporan.pdf` menjadi `laporan (1).pdf`.
- Karakter yang ditolak penyimpanan Android (`: * ? " < > | \`) diganti `_`.
- Ukuran hasil salinan dibandingkan dengan sumber.
- Belum ada izin penyimpanan: dijalankan `termux-setup-storage`; pilih Izinkan lalu ulangi perintahnya.

### preview

```
python -m http.server 8080 &
destian-preview 8080
destian-preview 3000 /admin
```

Tidak membuka bila belum ada server di port itu.

### web (terminal di browser)

```
pkg install ttyd        # sekali saja; destian-web juga menawarkan saat pertama dipakai
destian-web             # buka terminal di browser HP; Ctrl+C untuk berhenti
destian-web --latar     # jalan di latar belakang; hentikan: destian-web stop
destian-web --port 9000
destian-web --lan       # buka untuk perangkat lain di Wi-Fi yang sama
```

- Pengguna selalu `dtp`; sandi acak 12 karakter dibuat dan ditampilkan tiap dijalankan.
- Bawaan hanya mendengarkan `127.0.0.1` (HP ini). Aplikasi lain di HP yang punya izin internet masih
  bisa menjangkau port itu, makanya sandi selalu dipakai.
- `--lan` memakai HTTP polos: sandi bisa disadap di jaringan itu. Hanya untuk jaringan tepercaya.
- Bila `ttyd` gagal mengikat alamat: `DTP_WEB_IFACE=lo destian-web`.

## Yang dipasang aplikasi

| Berkas | Isi |
| --- | --- |
| `$PREFIX/bin/dtp` | Skrip utama (templat: `dtp-app/app/src/main/res/raw/dtp_alat.sh`). |
| `$PREFIX/bin/destian-open`, `-download`, `-preview`, `-web` | Singkatan (`raw/dtp_alias.sh`). |
| `$PREFIX/etc/destian/alat-web.conf` | Sakelar "Buka tautan langsung" (`BUKA_LANGSUNG=1` atau `0`). |
| `$PREFIX/etc/profile.d/dtp-alat.sh` | Mengatur `BROWSER` di sesi baru bila sakelar aktif (`raw/dtp_profile.sh`). |

Semua ditimpa saat aplikasi dibuka; jangan diedit. Nama `dtp` dan `destian-*` di `$PREFIX/bin`
dianggap milik aplikasi. Bootstrap tidak diubah.

## Pengujian

```
bash tests/test-alat-web.sh
```

Berjalan di Linux biasa dengan `termux-open-url`, `termux-open`, `am`, dan `ttyd` tiruan. Ini bukan
uji di HP. Batasan lengkap ada di `docs/CHANGELOG.md` (1.5.0).
