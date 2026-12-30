# Notice

Repository induk ini berisi dua bagian:

1. **Workflow dan skrip bootstrap Termux Destian** (`scripts/`, `tests/`, `config/`, `docs/`, `.github/`, `ATURAN-1-MUTLAK.txt`): dilisensikan MIT, lihat `LICENSE`.
2. **`app-generator/`**: salinan [termux-generator](https://github.com/robertkirkman/termux-generator) oleh robertkirkman (snapshot 30 Oktober 2026, commit `4e0dda0e2b328285744f827bc400b3cdba2378b9`) dengan perubahan kecil yang tercantum di `docs/APP-GENERATOR.md`. Hak cipta dan lisensi bagian ini mengikuti repository upstream; arsip yang diterima tidak menyertakan file lisensi, jadi periksa repository upstream sebelum mendistribusikan ulang.

Source `termux-packages`, `termux-app`, addon Termux, `termux-x11`, dan 7-Zip tidak disalin ke repository ini; semuanya diambil dari repository upstream saat GitHub Actions berjalan.

Bootstrap dan APK hasil build berisi perangkat lunak pihak ketiga. Lisensi dan kewajiban atribusi setiap paket tetap berlaku pada binary yang didistribusikan. Periksa lisensi paket dan dokumen upstream sebelum mendistribusikan APK atau bootstrap.
