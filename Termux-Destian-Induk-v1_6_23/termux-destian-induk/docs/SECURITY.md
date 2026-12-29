# Security notes

- Kedua workflow build memakai permission `contents: read` saja. Tidak membutuhkan Personal Access Token untuk berjalan.
- Checkout memakai `persist-credentials: false` karena workflow tidak melakukan push ke repository.
- Workflow App Generator meneruskan input lewat variabel lingkungan dan memvalidasinya (nama package, arsitektur, paket, lokasi, plugin) sebelum build; input tidak pernah disisipkan langsung ke dalam script shell.
- Build `app-generator/` mengunduh dan menjalankan source dari beberapa repository `termux/*`. Patch di `app-generator/` diterapkan ke source itu; tinjau perubahan patch sebelum memperbarui snapshot.
- Opsi `ssh_server` memasang password awal `changeme`. Jangan pasang APK hasilnya di perangkat yang terhubung ke jaringan tidak tepercaya sebelum password diganti.
- Push file workflow memerlukan Personal Access Token dengan scope `workflow`; simpan token di tempat aman dan jangan masukkan ke repository.
- Jangan menaruh token GitHub, password, private key, atau file `.env` ke repository atau input workflow.
- Input paket divalidasi sebagai nama paket sederhana dan diteruskan sebagai satu argumen ke script upstream; jangan mengubahnya menjadi perintah shell yang dievaluasi.
- Build upstream menjalankan source build scripts dari repository yang di-clone. Gunakan ref upstream yang dipercaya dan tinjau perubahan sebelum mengganti ref.
- Artifact menyimpan file bootstrap dan log selama 14 hari. Jangan memasukkan data pribadi ke bootstrap.
- Sebelum APK dirilis, periksa lisensi paket yang dibundel dan tampilkan notices yang diwajibkan oleh lisensi masing-masing.
