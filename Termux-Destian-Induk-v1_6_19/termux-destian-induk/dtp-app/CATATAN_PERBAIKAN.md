# Catatan Perbaikan TERMUX DTP

## Kit 1.6.9 — Notifikasi memakai ikon aplikasi dan selalu menyala; versi aplikasi 1.0.1 (20 Desember 2026)

Rincian, tes, dan batasan ada di `docs/CHANGELOG.md` (kit 1.6.9). **Versi aplikasi naik ke 1.0.1** (`versionCode 10001`).

- **`ic_service_notification.xml`**: ikon kecil notifikasi "TERMUX DTP — N session" kini jendela terminal + penguin (mengikuti logo aplikasi), bukan ">_" generik. `TermuxService` juga memasang logo berwarna aplikasi sebagai ikon besar.
- **`TermuxService.updateNotification()`**: layanan tidak lagi berhenti sendiri saat sesi terakhir ditutup; notifikasi tetap menyala ("0 sessions") sampai tombol Exit ditekan. Setelah Exit, notifikasi tidak diposting ulang.
- **`TermuxService.onStartCommand()`**: `START_STICKY` (sebelumnya `START_NOT_STICKY`); `startForeground()` dibungkus `try/catch`. Notifikasi ditandai `FLAG_NO_CLEAR`.
- **`app/build.gradle`**: `versionName "1.0.1"`, `versionCode 10001` (sebelumnya `1.0.0` / `10000`).
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.**

## Kit 1.6.7 — Ikon kirim panah dan menu Atur Termux (20 Desember 2026)

Rincian, tes, dan batasan ada di `docs/CHANGELOG.md` (kit 1.6.7). Versi aplikasi tetap 1.0.0.

- **`ic_enter_kirim.xml`**: ikon tombol kirim biru menjadi panah ke atas putih (garis, bukan isian), bukan pesawat kertas. Bentuk dan warna tombol tidak berubah.
- **Pengaturan -> Atur Termux (baru)**: dua pilihan cara teks banyak baris dikirim. (1) Potong perintah otomatis (bawaan, = tempel bertahap 1.4.3), (2) Tidak dipotong, menyesuaikan perintah (satu tulisan utuh, hanya waktunya disesuaikan). Berkas baru: `aturtermux/ModeKirimPerintah.java`, `fragments/settings/AturTermuxPreferencesFragment.java`, `res/xml/atur_termux_preferences.xml`. Berkas diubah: `TerminalSession.java`, `TerminalToolbarViewPager.java`, `TermuxApplication.java`, `root_preferences.xml`, `strings.xml`, `arrays.xml`.
- Tombol kirim: teks tanpa baris baru tidak berubah; teks dengan baris baru ikut pilihan di atas (`TerminalSession.kirimTeksBanyakBaris`).
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.**

## Kit 1.6.1 — Bootstrap buatan sendiri tidak lagi tertimpa bootstrap resmi (13 Desember 2026)

Rincian dan bukti ada di `docs/CHANGELOG.md` (kit 1.6.1). Kode aplikasi tidak berubah; yang diperbaiki konfigurasi build dan komentar.

- **`app/build.gradle`**: pembanding ID resmi di `downloadBootstrap` dan task `clean` ikut terganti dari `"com.termux"` menjadi `"com.destian.termux"` saat penggantian massal nama package pada kit 1.6.0. Akibatnya Gradle menghapus bootstrap buatan sendiri lalu mengunduh bootstrap RESMI (prefix `/data/data/com.termux/`), dan app gagal jalan dengan `exec(".../usr/bin/login"): No such file or directory`. Sekarang pembandingnya `project.ext.idResmiTermux` (`"com.termux"`); jangan diganti ke ID aplikasi ini.
- Komentar dan dokumen yang masih menyebut nama package atau jalur lama dikoreksi (`TermuxConstants`, `TermuxFileUtils`, `termux-shared/LICENSE.md`, `docs/uji-simulasi/README.txt`). Tautan upstream di komentar yang ikut terganti berlebihan dikembalikan.
- Sisa `com.termux` yang SAH: `import com.termux.am.Am;` dan `com.termux:termux-am-library` (pustaka pihak ketiga, paket Java-nya bukan milik aplikasi ini), serta `ext.idResmiTermux`. `scripts/validate-project.py` menjaga agar tidak ada sisa lain.

## v8.8 — Keterangan On/Off per sesi, batas 10 sesi (10 Desember 2026)

Versi aplikasi tetap 1.0.0. Rincian dan bukti uji ada di `docs/CHANGELOG.md` (kit 1.5.1).

- Daftar sesi (drawer): tiap baris menampilkan `● On` saat sedang menjalankan perintah dan `○ Off` saat selesai/menunggu di prompt. Kelas baru `com.destian.termux.app.terminal.StatusPerintah` (baca `/proc/<pid>/stat`: `tpgid != pgrp`). `TermuxSessionsListViewController` memakainya; `TermuxActivity` menyegarkan daftar tiap 1 detik hanya selama drawer terbuka.
- Batas sesi 8 -> **10** (`TermuxTerminalSessionActivityClient.MAX_SESSIONS`, publik). Pesan `msg_max_terminals_reached` kini memuat angka batas. `TermuxService.createTermuxSession` ikut menolak sesi ke-11 (jalur RUN_COMMAND/plugin) dengan Toast.
- Perintah bersamaan di banyak sesi: tidak ada kode yang diubah (memang sudah bisa); dibuktikan dengan uji pty.
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.**

## v8.7 — Alat Web: buka tautan, unduh ke HP, pratinjau port, terminal web (10 Desember 2026)

Versi aplikasi tetap 1.0.0. Rincian dan batasan ada di `docs/CHANGELOG.md` (kit 1.5.0) dan `docs/ALAT-WEB.md`.

- Pengaturan -> Alat Web (baru): sakelar "Buka tautan langsung" dan "Ketuk tautan di terminal untuk membuka" (keduanya mati bawaan).
- Perintah `dtp` + `destian-open`, `destian-download`, `destian-preview`, `destian-web`, dipasang aplikasi ke `$PREFIX/bin` (templat di `res/raw/dtp_*.sh`).
- Kelas baru `com.destian.termux.app.alatweb.{AlatWeb,PemasangBerkas,SkripAlatWeb}` dan `AlatWebPreferencesFragment`; `TermuxActivity` memanggil `AlatWeb.terapkanDiLatarBelakang`; `TermuxTerminalViewClient` ikut membaca sakelar ketuk-tautan.
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.**

## v8.6 — Tempel bertahap, Ctrl+C membatalkan sisa tempel, kolom input tanpa koreksi otomatis (9 Desember 2026)

Versi aplikasi tetap 1.0.0. Rincian, bukti uji pty, dan batasan ada di `docs/CHANGELOG.md` (kit 1.4.3).

- `TerminalOutput.tempel` (baru), `TerminalEmulator.paste`, `TerminalSession`: tempel 2..16 baris tanpa bracketed paste dikirim baris demi baris menunggu output sepi 150 ms (maks 1,5 dtk/baris); bracketed paste satu unit; Ctrl+C membatalkan sisa; jaring pengaman penjadwalan output.
- `view_terminal_toolbar_text_input.xml`: `textNoSuggestions` + `flagNoPersonalizedLearning`.
- Batas kernel 4095 karakter per baris pada prompt mode kanonik tidak bisa dilewati dengan memotong di aplikasi (dibuktikan di pty nyata).
- **Belum dikompilasi dengan Gradle dan belum diuji di HP.**

## v8.5 — Animasi dihapus (9 Desember 2026)

Bagian Animasi di Pengaturan -> Tampilan dan seluruh animasi terminal (ikon, cincin, gelombang, animasi Memuat di samping kursor) dihapus. Versi aplikasi tetap 1.0.0. Rincian ada di `docs/CHANGELOG.md` (kit 1.4.0). Catatan v7.6, v7.8, dan v1.0.2 di bawah mengenai animasi kini hanya riwayat. **Belum dikompilasi.**

## v8.4 — Versi aplikasi menjadi 1.0.0 (5 Desember 2026)

- `app/build.gradle`: `versionName "1.0.0"`, `versionCode 10000` (sebelumnya `1.0.3` / `10003`). Hanya nomor versi; kode aplikasi tidak diubah.
- `versionCode` 10000 masih di atas `118` (0.118.0), jadi bisa memperbarui pemasangan lama bawaan generator. APK 1.0.1-1.0.3 (versionCode 10001-10003) tidak bisa ditimpa oleh 1.0.0 (Android menolak downgrade): uninstal dulu bila pernah memasangnya.

## v8.3 — Jalur bootstrap lewat termux-generator + perbaikan `clean` (16 November 2026)

Versi tetap **1.0.3**. Hanya alat build dan Gradle.

- Berkas baru `ambil-bootstrap.py`: mengambil `bootstrap-<arch>.zip` dari APK/artifact hasil termux-generator (bagian `.rodata` pada `lib/<abi>/libtermux-bootstrap.so`), memeriksa prefix `/data/data/<ID>/`, menulis ke `app/src/main/cpp/` + `SHA256SUMS.txt`. Panduan: `BOOTSTRAP_TERMUX_GENERATOR.md`.
- **Perbaikan bug v8.2**: `gradlew clean` (dipanggil `build-rilis.sh/.bat`) menghapus `app/src/main/cpp/bootstrap-*.zip`, sehingga bootstrap kustom hilang dan build berhenti. Sekarang `clean` hanya menghapus bootstrap bila ID masih `com.termux`.
- Diuji: ekstraksi pada `.so` nyata hasil gcc (x86_64, di-strip; hasil byte-identik dengan zip asal), ELF32 buatan tangan, `.so` tanpa tabel section, artifact bersarang, penolakan prefix salah. **Belum diuji**: APK asli hasil termux-generator (tanpa jaringan di lingkungan penyusunan). Label form workflow dicocokkan dengan tangkapan layar README. Second-stage bootstrap tidak perlu ditangani aplikasi: bootstrap membawa skrip fallback `profile.d` yang menjalankannya saat shell pertama.

## v8.2 — ID aplikasi baru `com.destian.termux` (16 November 2026)

Versi tetap **1.0.3** (`versionCode 10003`). Kode aplikasi tidak diubah selain konstanta ID.

- `app/build.gradle`: `applicationId` = `com.destian.termux` (variabel `ext.idAplikasi`), `manifestPlaceholders.TERMUX_PACKAGE_NAME` mengikuti. `namespace` saat itu tetap `com.termux` (paket Java/JNI tidak dipindah); sejak kit 1.6.0 namespace dan paket Java/JNI juga `com.destian.termux`.
- `TermuxConstants.TERMUX_PACKAGE_NAME`, entity di `app/.../strings.xml` dan `termux-shared/.../strings.xml`, `shortcuts.xml` (targetPackage + extra failsafe), `destian_kecepatan.sh`: diselaraskan ke ID baru. Prefix baru: `/data/data/com.destian.termux/files/usr`.
- `termux-packages/scripts/properties.sh`: `TERMUX_APP__PACKAGE_NAME="com.destian.termux"`.
- `downloadBootstrap`: untuk ID selain `com.termux`, bootstrap resmi TIDAK diunduh (prefix-nya `com.termux`). Build berhenti dengan pesan jelas bila `app/src/main/cpp/bootstrap-<arch>.zip` belum ada; berkas lokal dipakai apa adanya.
- Alur: `setup-bootstrap-vm.sh` (VM) atau termux-generator (lihat v8.3) -> salin `bootstrap-*.zip` ke `app/src/main/cpp/` -> `build-rilis.sh`. ABI `all` butuh empat bootstrap (`ARCHS=aarch64,arm,i686,x86_64`).
- Aplikasi lama ber-ID `com.termux` tidak tertimpa; data tidak ikut pindah. Plugin resmi `com.termux.*` tidak cocok.
- **Belum diuji**: kompilasi Gradle dan pemasangan di perangkat (tanpa Android SDK/jaringan di lingkungan penyusunan).

## v8.1 — Build rilis: APK universal, tanda tangan sendiri, AAB (16 November 2026)

Hanya konfigurasi build. Kode aplikasi, versi (**1.0.3**, `versionCode 10003`), package `com.termux`, dan bootstrap tidak diubah.

- `gradle.properties`: `termuxAbi=all` (sebelumnya `arm64-v8a`). Hasilnya satu APK **universal** berisi arm64-v8a, armeabi-v7a, x86, x86_64, dan bootstrap keempatnya. Untuk build debug cepat: `gradlew -PtermuxAbi=arm64-v8a assembleDebug`.
- `app/build.gradle`: `signingConfigs.release` membaca `keystore.properties` (atau variabel `TERMUX_KEYSTORE_FILE`, `TERMUX_KEYSTORE_PASSWORD`, `TERMUX_KEY_ALIAS`, `TERMUX_KEY_PASSWORD`). Build rilis **tidak lagi** memakai test key publik; tanpa keystore, build rilis digagalkan dengan pesan jelas. Wizard "Generate Signed Bundle / APK" Android Studio tetap bisa dipakai.
- `app/build.gradle`: `targetSdkVersion` bisa ditimpa lewat variabel `TERMUX_TARGET_SDK`. Default tetap 28 (lihat peringatan Play Store di `BUILD_RILIS_PLAY_STORE.md`).
- `app/build.gradle`: `lint.checkReleaseBuilds false` agar `lintVitalRelease` tidak menghentikan build rilis.
- Berkas baru: `buat-keystore.bat/.sh`, `build-rilis.bat/.sh`, `keystore.properties.contoh`, `BUILD_RILIS_PLAY_STORE.md`. `.gitignore` menambah `keystore.properties`, `.signing/`, `*.keystore`.
- Diuji: `buat-keystore.sh` dijalankan sungguhan (keystore PKCS12 terbentuk, menolak menimpa kunci lama). **Belum diuji**: skrip `.bat`, `gradlew assembleRelease bundleRelease`, dan pemasangan di perangkat (Android SDK/NDK dan jaringan tidak tersedia di lingkungan penyusunan).

## v8.0 — Buffer I/O adaptif sampai 1024 KB + tombol Enter biru (15 November 2026)

Versi aplikasi naik ke **1.0.3** (`versionCode 10003`, sebelumnya 10002).

### Yang sudah diimplementasikan

- **Tombol Enter biru dengan ikon panah** di halaman input teks bar bawah (halaman kedua; geser bar tombol ekstra ke kiri). Persegi panjang biru bersudut membulat (`#1A73E8`, lebih gelap saat ditekan) berisi panah kirim putih, di kanan kolom ketik. Tombol ini memakai jalur yang sama persis dengan tombol kirim keyboard HP (`TerminalToolbarViewPager.kirimInputTeks`): kolom berisi teks = teks dikirim; kolom kosong = Enter (`\r`) dikirim; sesi sudah selesai = sesi ditutup; mode kunci dengan Enter diblokir = tidak mengirim apa pun dan teks tetap di kolom. Tombol tidak mengambil fokus, jadi keyboard tetap terbuka. Berkas: `view_terminal_toolbar_text_input.xml`, `bg_tombol_enter_biru.xml`, `ic_enter_kirim.xml`, `colors.xml`, `strings.xml`, `TerminalToolbarViewPager.java`.
- **Buffer I/O: target 1024 KB (1 MiB) sebagai batas atas ADAPTIF, bukan alokasi tetap.** Semua jalur di bawah mulai kecil, membesar dua kali lipat hanya bila datanya memang menumpuk, dan (khusus yang hidup lama) menyusut lagi saat sepi.

| Jalur | v7.9 | v8.0 awal | v8.0 maks | Cara menyesuaikan |
|---|---|---|---|---|
| Antrean proses -> terminal (`ByteQueue`) | 64 KB tetap | 16 KB | 1024 KB | membesar saat tulisan tidak muat; menyusut setengah tiap 16 pengosongan sepi berturut-turut |
| Antrean terminal -> proses (`ByteQueue`) | 64 KB tetap | 4 KB | 1024 KB | sama |
| Penyangga baca output (thread pembaca) | 64 KB | 16 KB | 1024 KB | `PenyanggaAdaptif`: ganda bila satu bacaan memenuhi penyangga; dibelah dua setelah 32 bacaan sepi |
| Penyangga tulis input (thread penulis) | 64 KB | 4 KB | 1024 KB | sama |
| Penyangga terima di thread utama (handler) | 64 KB | 16 KB | 1024 KB | sama, DITAMBAH batas waktu: potongan yang diproses > 12 ms memaksa ukuran dibelah dua, 6-12 ms menahan ukuran |
| Ekstraksi bootstrap (`TermuxInstaller`) | 64 KB | 32 KB | 1024 KB | `PenyalinStream` baru, satu instance untuk semua entri zip |
| Penerimaan berkas (`FileReceiverActivity`) | 64 KB | 32 KB | 1024 KB | `PenyalinStream` |

  - **Memori per sesi saat prompt biasa**: 5 array x 64 KB = **320 KB** (v7.9) -> 16+4+16+4+16 = **56 KB** (v8.0). **Puncak teoretis per sesi** saat output sangat deras dan paste sangat besar bersamaan: sisi output 3 x 1024 KB (antrean, penyangga baca, penyangga terima) + sisi input 2 x 1024 KB (antrean, penyangga tulis) + salinan sisa paste yang tidak muat di antrean. Angka ini batas atas; pada pemakaian normal jauh di bawahnya, dan setelah beban reda antrean dan penyangga menyusut sendiri.
  - **Backpressure dipertahankan**: antrean yang penuh pada kapasitas maksimum membuat penulis menunggu pembaca (tidak ada pertumbuhan tanpa batas).
- **Perbaikan alur pesan ke thread utama (`TerminalSession`)**: v7.9 memakai `hasMessages(MSG_NEW_INPUT)` dan mengandalkan antrean sama besar dengan penyangga terima. Dengan antrean sampai 1024 KB itu tidak aman (data bisa tertinggal di antrean tanpa pesan yang menunggu). Diganti `AtomicBoolean`: pembaca menulis data lalu `compareAndSet(false, true)` sebelum mengirim pesan; handler menurunkan bendera SEBELUM membaca antrean; bila satu potongan memenuhi penyangga, handler menjadwalkan pesan berikutnya (bukan loop di thread utama) supaya sentuhan/penggambaran tetap dilayani. Saat proses keluar, sisa output dikuras dulu sebelum antrean ditutup (v7.9 bisa membuang sisa output di antrean).
- **Paste besar tidak memblokir thread utama (`TerminalSession.kirimKeProses`)**: tulis langsung non-blocking ke antrean (`ByteQueue.tryWrite`); sisa yang tidak muat disalin sekali dan diteruskan thread pengumpan (satu per sesi, dibuat hanya saat dibutuhkan, dimatikan saat sesi selesai). Selama pengumpan belum selesai, semua tulisan berikutnya (ketikan, balasan emulator) ikut lewat pengumpan sehingga urutan byte terjaga. `write` dengan panjang 0 sekarang diabaikan (sebelumnya `IllegalArgumentException` dari `ByteQueue`).
- **`ByteQueue`**: `notifyAll` pada `close()`/tulis/baca (sebelumnya `notify`); interupsi tidak lagi ditelan (thread keluar seperti antrean tertutup dan status interupsi dipulihkan); `tryWrite`, `capacity()`, `size()` ditambahkan. Konstruktor lama `ByteQueue(int)` tetap berarti kapasitas tetap.
- **`PenyalinStream`** (`termux-shared`): penyalin stream dengan penyangga adaptif, streaming (tidak memuat seluruh berkas ke RAM).
- **Penerimaan berkas dari aplikasi lain**: ditulis ke berkas sementara `.terima_*.part` di folder tujuan lalu di-rename; bila gagal di tengah jalan (disk penuh, stream terputus), berkas sementara dihapus dan berkas tujuan lama tidak rusak.
- **Halaman Kinerja**: teks "dibaca per 32 KB" yang sudah usang diganti penjelasan buffer adaptif. Tidak ada sakelar baru (tidak ada pengaturan yang perlu dipilih pengguna; menambah sakelar yang tidak berfungsi dilarang instruksi).
- Berkas diubah: `ByteQueue.java`, `PenyanggaAdaptif.java` (baru), `TerminalSession.java`, `PenyalinStream.java` (baru), `TermuxInstaller.java`, `FileReceiverActivity.java`, `TerminalToolbarViewPager.java`, `view_terminal_toolbar_text_input.xml`, `bg_tombol_enter_biru.xml` (baru), `ic_enter_kirim.xml` (baru), `colors.xml`, `strings.xml`, `app/build.gradle`, `ByteQueueTest.java`, `PenyanggaAdaptifTest.java` (baru), `PenyalinStreamTest.java` (baru).

### Pengujian unit/simulasi yang berhasil (BUKAN uji di perangkat)

Dijalankan di JVM desktop (OpenJDK 21) dengan penjalan uji sederhana dan stub `junit.framework.TestCase` buatan sendiri, bukan lewat Gradle:
- `ByteQueueTest` (19 tes, 4 lama + 15 baru) lulus: pembesaran sampai 1024 KB, isi melilit lalu membesar, kapasitas tetap, `tryWrite`, backpressure, `close()` membangunkan penulis dan pembaca, interupsi, penyusutan setelah sepi, tidak menyusut saat beban tinggi, produsen-konsumen bersamaan dengan jumlah byte + urutan + CRC32 sama persis (1 MB, 64 MB, 256 MB; kapasitas 64 KB tetap 32 MB).
- `PenyanggaAdaptifTest` (5 tes) dan `PenyalinStreamTest` (7 tes: berkas 0 byte sampai 10 MB, potongan bacaan kecil, error baca/tulis diteruskan, instance dipakai ulang) lulus.
- **Simulasi `TerminalSession` asli** (kelas yang sama dengan di aplikasi, dikompilasi dengan stub Android; "proses" = loopback FIFO Linux; `Handler` tiruan meniru urutan Looper): 12 skenario, semuanya byte-persis (jumlah + CRC32): prompt kecil, paste 4 KB, 64 KB, 1 MB, 8 MB, 32 MB, paste 8 MB diikuti ketikan (urutan terjaga), 2000 ketikan 1 byte, emulator lambat (50/5/1 MB/dtk), paste 2 MB lalu proses keluar (sisa output terkuras sebelum sesi ditutup). Pada paste 32 MB, panggilan `write` terlama di thread utama 34 ms (satu salinan memori sisa paste). Dengan emulator tiruan 5 MB/dtk, potongan terbesar yang diproses di thread utama turun sendiri ke 32 KB (terlama 6,4 ms); pada 1 MB/dtk mentok di batas bawah 16 KB (16 ms, di atas target 12 ms karena tidak bisa lebih kecil dari ukuran awal).

### Benchmark simulasi `ByteQueue` (JVM desktop, BUKAN HP)

Satu produsen dan satu konsumen, 1 GB data, median 5 kali, penyangga baca konsumen = kapasitas maksimum. Hanya mengukur serah-terima memori antar thread, tanpa emulator, pty, atau layar.

| Kapasitas | Produsen 4 KB/tulis: MB/dtk | Bacaan konsumen | Produsen 64 KB/tulis: MB/dtk | Bacaan konsumen |
|---|---|---|---|---|
| 64 KB tetap | 5929 | 18202 | 6681 | 16384 |
| 256 KB tetap | 8174 | 4703 | 8457 | 5526 |
| 1024 KB tetap | 8730 | 1025 | 7262 | 1053 |
| Adaptif 16->1024 KB | 7905 | 1040 | 6688 | 1302 |

Yang bisa disimpulkan: jumlah serah-terima (proksi jumlah pesan ke thread utama) turun sekitar 94% dari 64 KB ke 1024 KB. Selisih MB/dtk antar baris kecil dan berisik, dan tidak boleh dibaca sebagai percepatan terminal di HP: di terminal nyata, kecepatan dibatasi pty kernel (satu `read` pty biasanya hanya mengembalikan beberapa KB), emulator, dan penggambaran layar. Hasil 1024 KB tidak lebih cepat secara konsisten pada benchmark ini; alasan memakainya adalah mengurangi jumlah serah-terima dan menampung lonjakan, dengan biaya RAM yang dikendalikan oleh strategi adaptif.

### Belum dilakukan / batasan jujur

- **Belum dibangun dan belum diuji di perangkat**: tidak ada Android SDK, Gradle, atau jaringan di lingkungan penyusunan. `./gradlew testDebugUnitTest`, `lintDebug`, `assembleDebug`, `assembleRelease` **tidak dijalankan**. Yang dicek: `ByteQueue`, `PenyanggaAdaptif`, `PenyalinStream`, `TerminalSession` dikompilasi dengan javac terhadap stub Android buatan sendiri (stub hanya memeriksa tanda tangan metode); `TermuxInstaller`, `FileReceiverActivity`, `TerminalToolbarViewPager` hanya diperiksa sintaksnya; semua XML baru valid. **Tidak ada APK yang dihasilkan dan diuji.**
- **Tampilan tombol Enter belum dilihat di HP**: ukuran 52 dp, margin, dan warna adalah perkiraan. Ikon yang dipakai panah kirim (pesawat kertas) seperti tombol kirim keyboard di screenshot; bila yang diinginkan panah bengkok Enter (arah kiri-bawah), ganti `pathData` di `ic_enter_kirim.xml`. Tombol hanya ada di halaman input teks, bukan di halaman tombol ekstra.
- **Benchmark nyata di HP belum ada.** Angka percepatan di perangkat tidak diketahui. Perubahan buffer tidak mempercepat internet.
- **Belum dikerjakan dari daftar audit**: penyimpanan berkas dari aplikasi lain masih berjalan di thread UI (alurnya sinkron di callback dialog); `TermuxInstaller.loadZipBytes()` masih memuat seluruh zip bootstrap ke RAM (bawaan upstream, ukuran tetap dan terbatas); audit rendering `TerminalView`/`TerminalRenderer`, scrollback, `PercepatJaringan`, logging, dan startup tidak dilakukan; tidak ada uji UI otomatis (scroll, seleksi, keyboard, orientasi).
- Thread pengumpan paste dan antrean 1024 KB belum diuji pada HP dengan RAM kecil dan banyak sesi sekaligus; puncak memori teoretis per sesi dijelaskan di atas.

## v7.9 — Tombol HAPUS nama sesi, nama sesi permanen, buffer 64 KB (15 November 2026)

Versi aplikasi tetap **1.0.2** (`versionCode 10002`), sama seperti v7.8.

- **Dialog "Atur nama sesi" kini punya 3 tombol: BATAL, ATUR, HAPUS** (`TextInputDialogUtils.textInputWithDelete`, dipakai `TermuxTerminalSessionActivityClient.renameSession`).
  - **BATAL** menutup tanpa mengubah apa pun. **ATUR** menyimpan nama (juga lewat tombol aksi di keyboard). **HAPUS** menghapus nama sesi (tulisan merah; nonaktif bila sesi memang belum bernama).
  - **Letak tombol**: AlertDialog Android hanya punya tiga slot dan tata letak bawaannya menaruh slot "netral" di kiri, "negatif" dan "positif" di kanan. Maka BATAL di kiri, ATUR dan HAPUS di kanan (urutan BATAL, ATUR, HAPUS). Konsekuensinya HAPUS menempati posisi kanan yang dulu ditempati ATUR, jadi tombolnya dibuat merah supaya tidak tertekan karena kebiasaan. Bila lebih suka HAPUS di kiri (ATUR tetap di posisi lama), tukar pemetaan slot di `textInputWithDelete`.
  - Mengisi kolom dengan teks kosong lalu menekan ATUR = sama dengan HAPUS. Spasi di awal/akhir nama dipangkas.
- **Nama sesi disimpan permanen.**
  - **Cara kerja**: nama disimpan di SharedPreferences aplikasi (`shared_prefs`) per **nomor urut sesi** (kunci `session_name_slot_<nomor>`, ditulis dengan `commit()` sinkron). Itu berkas data aplikasi, bukan folder cache, sehingga **tidak hilang** karena Hapus cache, restart aplikasi, keluar dari aplikasi (tombol Exit di notifikasi), atau memperbarui APK. **Hanya hilang** bila data aplikasi dihapus (Hapus semua data) atau dengan tombol HAPUS.
  - **Pemulihan**: sesi baru yang dibuat di nomor urut N (lewat Sesi baru, pintasan, atau sesi pertama saat aplikasi dibuka) otomatis memakai nama yang tersimpan untuk nomor N. Nama yang diketik saat membuat sesi bernama (tekan lama Sesi baru) juga disimpan.
  - **Batasan jujur**: (1) yang tersimpan adalah **nama per nomor urut**, bukan isi atau riwayat sesi. Proses shell yang sudah mati tidak bisa dihidupkan lagi, hanya namanya yang kembali. (2) Karena per nomor urut, menutup sesi di tengah (mis. [1]) membuat sesi di belakangnya bergeser nomor, tetapi nama tersimpannya tetap menempel di nomor lamanya. Bila nama tersimpan sedang dipakai sesi lain yang masih hidup, nama itu tidak dipakai lagi untuk sesi baru (tidak ada dua sesi bernama sama). (3) Sesi yang dibuat oleh Termux:Tasker/`RunCommand` tidak disentuh.
- **Performa: buffer 32 KB -> 64 KB dan sekitarnya** (`TerminalSession`, satu konstanta `UKURAN_PENYANGGA = 64 KB`).
  - Penyangga baca output proses: 32 KB -> **64 KB**.
  - Antrean dan penyangga **tulis input ke proses**: 4 KB -> **64 KB**. Menempel (paste) teks lebih dari 4 KB tidak lagi menahan thread utama sampai proses selesai membacanya.
  - **Pesan ke thread utama digabung**: bila pesan "ada output" masih menunggu, pembaca tidak mengirim satu lagi (data tetap terbaca semua oleh pesan yang menunggu itu). Pada uji tiruan dengan antrean byte asli (15 putaran x 30 MB), jumlah pesan turun sekitar **78-91%** dan tidak ada satu byte pun hilang atau berubah urutan. Efeknya: lebih sedikit pengerjaan dan penggambaran ulang layar di thread utama saat output deras (`cat` berkas besar, log, `pkg install`).
  - Penyalin berkas: ekstraksi bootstrap awal 8096 byte -> 64 KB (`TermuxInstaller`), penerimaan berkas dari aplikasi lain 4 KB -> 64 KB (`FileReceiverActivity`).
  - **Batasan jujur**: ini mempercepat **output deras, paste panjang, dan penyalinan berkas**. Perintah yang lambat karena jaringan, CPU, atau penyimpanan HP tidak berubah, dan ketikan/prompt biasa sudah cepat sebelumnya. Angka percepatan di perangkat **belum diukur**; angka di atas hanya jumlah pesan pada uji tiruan, bukan waktu nyata.
- Berkas diubah: `TerminalSession.java`, `TextInputDialogUtils.java`, `TermuxTerminalSessionActivityClient.java`, `TermuxAppSharedPreferences.java`, `TermuxPreferenceConstants.java`, `TermuxInstaller.java`, `FileReceiverActivity.java`, `strings.xml`.
- **Status uji (jujur)**: belum dibangun dan belum diuji di perangkat (tidak ada Android SDK/Gradle di lingkungan penyusunan). Yang sudah diperiksa: `TerminalSession` dan `TextInputDialogUtils` dikompilasi dengan javac terhadap stub Android buatan sendiri (stub hanya memeriksa tanda tangan metode, bukan perilaku nyata); `TermuxTerminalSessionActivityClient`, `TermuxAppSharedPreferences`, `TermuxPreferenceConstants`, `TermuxInstaller`, `FileReceiverActivity` hanya diperiksa sintaksnya, kodenya dibaca ulang manual; pola penggabungan pesan diuji dengan `ByteQueue` asli dan Handler tiruan. **Belum teruji**: tampilan nyata dialog 3 tombol di berbagai tema dan ukuran layar (bila tiga tombol tidak muat satu baris, Android menumpuknya ke bawah), dan penyimpanan nama setelah Hapus cache/restart di HP sungguhan.

## v7.8 — Bagian bawah hitam penuh + animasi Memuat khas (15 November 2026)

Versi aplikasi tetap **1.0.2** (`versionCode 10002`). Memasang APK ini di atas v7.7 yang berkode sama diperbolehkan Android (yang ditolak hanya kode yang lebih kecil).

- **Bagian bawah wajib hitam penuh, apa pun latar terminal** (gambar 2).
  - **Penyebab (dari kode, bukan dugaan)**: Termux mengisi latar *jendela* dengan warna latar terminal (`TermuxTerminalSessionActivityClient.updateBackgroundColor`). Bar extra keys sendiri sudah hitam, tetapi margin kiri-kanan 3dp di sampingnya (`activity_termux.xml`), garis 1dp di bawahnya, dan area bar navigasi memperlihatkan latar jendela itu. Di tema berwarna (mis. Biru) bar hitam jadi tampak berbingkai biru. Cocok dengan screenshot: bingkai biru setebal ±8 px di kiri-kanan blok hitam = 3dp x 2,75.
  - **Perbaikan**: `TermuxActivityRootView.onDraw` mengisi hitam dari tepi atas bar extra keys (atau dari dasar terminal bila bar disembunyikan) sampai dasar layar, selebar penuh, sebelum anak-anak digambar. Terminal, tombol, dan layout tidak berubah. Berlaku untuk halaman extra keys maupun halaman input teks, dan untuk semua 12 tema serta warna kustom `colors.properties`.
  - **Tidak diubah (sengaja)**: bagian atas (area status bar) dan tepi kiri-kanan terminal tetap mengikuti warna tema, karena yang diminta hanya bagian bawah.
- **Animasi Memuat khas** (gambar 3: `cs` sudah di-Enter tetapi layar kosong menunggu jaringan).
  - **Bentuk**: pil kecil di kanan kursor berisi cincin komet berputar + satelit kecil berlawanan arah (gerak yang sama dengan ikon aplikasi), tulisan **Memuat**, dan tiga titik yang berdenyut bergantian. Muncul/menghilang dengan memudar (±0,2 dtk).
  - **Menyesuaikan semua latar**: latar pil = latar terminal yang *sedang tampil*, tulisan = warna teks terminal, cincin/titik = warna aksen tema. Bila aksen kurang kontras terhadap latar (< 3:1, bisa terjadi hanya pada warna kustom), dipakai warna teks terminal. Ke-12 tema bawaan memakai aksen (kontras 3,59 sampai 15,4 : 1, dihitung dengan rumus WCAG).
  - **Kapan muncul**: setelah Enter dikirim, belum ada **teks nyata** sesudahnya, dan sudah ≥ 0,7 dtk. Spasi, CR/LF, dan urutan escape tidak dihitung sebagai teks nyata (bash mengirim `ESC[?2004l` tepat saat Enter; kalau dihitung, pemuat tidak akan pernah muncul). **Hilang** begitu ada teks nyata, begitu Anda mengetik apa pun (termasuk Ctrl+C), saat proses selesai, atau saat layar alternatif aktif (vim, nano, htop, dst.).
  - **Batasan jujur**: (1) hanya mendeteksi *sebelum output pertama*; perintah yang sudah mengeluarkan teks lalu diam lama tidak memunculkannya. Ini disengaja agar prompt interaktif (mis. `Do you want to continue? [Y/n]`) tidak salah ditandai "memuat". (2) Program yang diam tanpa output setelah Enter, mis. `cat` tanpa argumen, akan memunculkannya sampai Anda mengetik atau menekan Ctrl+C. (3) Hanya terpicu oleh Enter lewat keyboard/extra keys/halaman input teks; proses yang dijalankan lewat `RunCommand`/intent tidak. (4) Status menunggu disimpan per sesi, tetapi hanya sesi yang tampil yang menggambar pemuat.
  - **Sakelar baru**: Pengaturan -> Tampilan -> **Animasi memuat** (bawaan menyala). Berlaku untuk semua gaya animasi (juga Mati) dan **tidak** ikut mode hemat daya; bila skala animasi sistem = 0, pemuat tampil diam. Saat tidak ada yang digambar, view hanya mengecek tiap 250 ms (bukan 40 kali per detik).
  - **Letak**: sisi atas pil sejajar sisi atas baris kursor sehingga memanjang ke bawah (baris di bawah kursor biasanya kosong). Bila kursor di baris paling bawah, pil digeser ke atas secukupnya dan bisa menutupi sebagian baris di atasnya selama pemuat tampil. Konstanta tampilan ada di bagian "Animasi memuat" `AnimasiLatarView.java` (`MEMUAT_*`).
- **Gambar 1 (Tambah / Hapus)**: **belum dikerjakan**. Permintaannya hanya tertulis "Tambah" dan "Hapus" tanpa menyebut apa yang ditambah/dihapus.
- Berkas diubah: `TermuxActivityRootView.java`, `TerminalSession.java` (`mMenungguOutputSejak`, penyaring output), `TerminalView.java` (`ambilPosisiKursor`), `AnimasiLatarView.java`, `AnimasiLatar.java`, `TermuxActivity.java` (satu baris `hubungkan`), `tampilan_preferences.xml`, `strings.xml`.
- **Status uji (jujur)**: belum dibangun dan belum diuji di perangkat (tidak ada Android SDK/Gradle di lingkungan penyusunan). Yang sudah diperiksa: `AnimasiLatarView`, `AnimasiLatar`, `LatarTerminal` dikompilasi dengan javac terhadap stub Android buatan sendiri (stub hanya memeriksa tanda tangan metode yang saya tulis, bukan perilaku nyata); empat berkas Java lain hanya diperiksa sintaksnya; penyaring escape diuji terpisah (11 kasus lulus, termasuk urutan escape yang terbelah dua bacaan); kontras 12 tema dihitung. **Belum teruji**: tampilan nyata pil (ukuran/posisi di berbagai ukuran font), apakah bar hitam sudah menutup seluruh area di semua versi Android dan bentuk layar (bar navigasi gestur, mode layar penuh), dan apakah `cs` Anda benar-benar tidak mengeluarkan teks sebelum 0,7 dtk. Bila pil terlalu besar/kecil atau muncul terlalu cepat, ubah `MEMUAT_*` di `AnimasiLatarView.java`.

## v7.7 — Versi aplikasi 1.0.2, animasi menyala otomatis, ikon di animasi, Tentang biru + pengembang (15 November 2026)

- **Versi aplikasi: 1.0.2** (`versionName "1.0.2"`, `versionCode 10002`). versionCode naik dari 118 karena Android menolak pemasangan dengan versionCode lebih kecil. Angka di installer, halaman Tentang (VERSION_NAME), dan APK ikut berubah. **Catatan build**: `.github/workflows/debug_build.yml` menimpa versionName menjadi `1.0.2+<hash commit>` lewat `TERMUX_APP_VERSION_NAME`; untuk tampilan tepat `1.0.2`, bangun dengan Android Studio/Gradle biasa atau hapus variabel itu dari workflow. Versi pustaka (`termux-shared`, `terminal-view`, `terminal-emulator` = `0.118.0`) sengaja tidak diubah.
- **Animasi menyala otomatis** (`AnimasiLatar.pastikanBawaanAktif`, dipanggil dari `TermuxApplication.onCreate`):
  - **Temuan jujur**: di v7.6 nilai bawaan sudah Denyut (kode dan XML) dan tidak ada kode yang menulis "mati" sendiri. Jadi "Mati" di layar Pengaturan berasal dari nilai yang tersimpan (kemungkinan dipilih saat uji coba), bukan dari bawaan. Penyebab pastinya di perangkat Anda **tidak bisa dibuktikan dari kode**.
  - Perbaikan: pada peluncuran pertama v1.0.2, nilai ditulis **eksplisit** `denyut` jika kosong, dan pilihan **Mati yang sudah tersimpan dikembalikan ke Denyut satu kali** (konstanta `RESET_MATI_SEKALI`; set `false` jika tidak mau menimpa pilihan Mati pengguna lama). Setelah itu pilihan pengguna dihormati. Pindai/Partikel tidak disentuh.
  - Penyebab lain animasi "tidak terlihat" padahal Denyut: **mode hemat daya Android** (bila "Hemat baterai" aplikasi aktif, bawaan) atau **skala durasi animasi sistem = 0**. Baris baru **Status animasi** di Pengaturan -> Tampilan menyebutkan alasannya.
- **Ikon aplikasi di animasi** (sakelar baru **Ikon aplikasi di animasi**, bawaan aktif; berlaku untuk gaya Denyut, Pindai, dan Partikel, tidak untuk Mati). Ikon launcher digambar di tengah terminal dengan gerak khas:
  - **Diam**: ikon bernapas dan melayang pelan (siklus 5 dtk), cincin cahaya "komet" berputar santai (10 dtk/putaran), satu gelombang lembut memancar tiap ~6 dtk.
  - **Berjalan** (ada output baru): ikon lebih terang dan bergoyang, cincin berputar cepat dengan tiga titik orbit berlawanan arah, dua gelombang radar memancar rapat (~1,25 dtk). Peralihan dihaluskan memakai nilai "aktif" yang sama dengan animasi lain, jadi tidak melompat.
  - Warna cincin/halo/gelombang mengikuti warna aksen tema. Ikon dipotong dari bingkai transparan agar ukurannya pas; bila gagal dimuat, ikon dilewati dan animasi lain tetap jalan.
  - Semua angka tampilan (ukuran, transparansi, kecepatan) ada sebagai konstanta di bagian atas `AnimasiLatarView.java` bertanda "tombol penyetelan".
- **Layar Tentang jadi biru**: tema baru `Theme.TermuxApp.DayNight.Laporan` dipasang ke `ReportActivity`. Karena `ReportActivity` dipakai bersama, layar **Laporkan Masalah** dan **laporan crash** ikut biru. Dialog di layar Pengaturan (mis. judul "Gaya animasi") **masih merah**; itu gaya dialog global dan belum diubah.
- **Bagian "Pengembang Aplikasi" di Tentang** (paling atas): DESTIAN TRI PERMANA sebagai Developer aplikasi, Programmer, Desainer, Backend, Frontend, dan Dan lain-lain. Memakai daftar berpoin karena Markwon di aplikasi tidak memuat plugin tabel. Teks ada di `strings.xml` (`pengembang_*`).
- Berkas diubah: `app/build.gradle`, `AnimasiLatar.java`, `AnimasiLatarView.java`, `TermuxApplication.java`, `SettingsActivity.java`, `TampilanPreferencesFragment.java`, `tampilan_preferences.xml`, `strings.xml`, `themes.xml`, `AndroidManifest.xml`, `README_DESTIAN.md`.
- **Status uji (jujur)**: belum dibangun dan belum diuji di perangkat (Android SDK/Gradle tidak ada di lingkungan penyusunan). `AnimasiLatar` dan `AnimasiLatarView` dikompilasi dengan javac terhadap stub Android tanpa error tipe (stub hanya memeriksa tanda tangan metode, bukan perilaku); Java lain yang diubah hanya diperiksa sintaksnya; semua XML valid dan semua string yang dirujuk ada. **Belum teruji**: tampilan nyata ikon/cincin (ukuran, transparansi, keterbacaan teks di bawah ikon), kinerja animasi di HP kelas bawah, dan apakah Tentang benar-benar biru di semua versi Android. Jika ikon terlalu samar atau mengganggu teks, ubah `IKON_ALFA_*` / `IKON_RASIO`, atau matikan sakelarnya.

## v7.6 — Animasi ikut warna tema, 12 warna latar, kontras diperbaiki, kinerja (15 November 2026)

- **Animasi saat terminal berjalan** (Settings -> Tampilan -> Animasi). Lapisan tipis `AnimasiLatarView` di atas terminal, tidak menangkap sentuhan dan tidak mengubah isi terminal. Gaya: **Denyut** (bawaan; cahaya tepi atas/bawah yang "bernapas" + garis penanda berjalan saat ada output), **Pindai** (pita cahaya menyapu dari atas ke bawah), **Partikel** (titik cahaya naik pelan), **Mati**.
  - **Warna animasi mengikuti tema**: tiap tema punya warna aksen (`LatarTerminal.getWarnaAksen()`), jadi ganti tema = ganti warna animasi.
  - **Terminal "bangun" saat ada output**: animasi makin cepat dan terang selama ada output baru, lalu pelan lagi beberapa detik setelah berhenti. Perpindahannya dihaluskan. Sinyal "berjalan" = ada output baru di terminal yang tampil; aplikasi **tidak** mendeteksi proses yang diam tanpa output.
  - **Ganti tema tidak lagi mendadak**: warna lama menyusut dari tengah layar (+/- 0,5 detik).
  - **Hemat baterai**: animasi berhenti sendiri saat jendela tidak terlihat, saat Android di mode hemat daya (opsi "Hemat baterai", aktif bawaan), dan saat skala animasi sistem = 0. Digambar sekitar 30-40 kali per detik dan hanya lapisan ini yang digambar ulang. Tetap ada biaya baterai kecil selama animasi menyala; pilih **Mati** untuk menghilangkannya.
- **Warna latar bertambah jadi 12**: Putih, Hitam, Hijau, Biru, Ungu, Kuning (tetap) + **Merah, Oranye, Cyan, Merah Muda, Abu-abu, Matrix** (latar hitam, teks hijau neon). Nilai tersimpan lama (`putih`, `hitam`, dst.) tetap valid.
- **Perbaikan bug v7.5 (kontras warna)**: di tema **Hijau, Biru, dan Ungu** versi 7.5, teks merah (mis. pesan error) hampir tak terbaca (rasio kontras 1,35 - 2,0 : 1; batas baca yang wajar 3 : 1), begitu juga magenta dan biru terang di sebagian tema. Palet ANSI ketiga tema itu dibuat ulang. Semua 12 tema kini diperiksa dengan rumus WCAG: warna utama (merah, hijau, kuning, biru, magenta, cyan + versi terang) minimal 3 : 1, teks utama minimal 4,5 : 1. Catatan: di latar berwarna jenuh (mis. Merah, Oranye), "merah" ANSI tampil sebagai merah muda pucat supaya terbaca, jadi tidak semerah di latar hitam.
- **Menu baru Kinerja** (Settings -> Kinerja):
  - **Mode jaringan stabil** (aktif bawaan): memasang `$PREFIX/etc/apt/apt.conf.d/99-destian-cepat` (percobaan ulang 3x, batas waktu 30 dtk, lewati berkas bahasa). Ini membuat `pkg`/`apt` **lebih jarang gagal** di koneksi tidak stabil. **Tidak menaikkan kecepatan dasar internet** (ditentukan operator, sinyal, dan server), dan pengaruh ke kecepatan `apt update` belum terukur. Matikan lewat sakelar yang sama (berkas dihapus).
  - **Perintah baru `destian-kecepatan`** (dipasang ke `$PREFIX/bin`): mengukur DNS, waktu sambung, dan waktu respons sumber paket, plus kecepatan unduh 5 MB dari server uji Cloudflare. Hanya membaca, tidak mengubah pengaturan. Perlu `curl` (ada di bootstrap Termux).
  - Bootstrap resmi **tidak diubah**, jadi verifikasi checksum bootstrap tetap utuh. Kedua berkas dipasang aplikasi setelah bootstrap ada dan ditulis ulang hanya jika isinya berbeda.
- **Output terminal**: penyangga baca output di `TerminalSession` dibesarkan 4 KB -> 32 KB, sehingga output besar (mis. `cat` file panjang, log) butuh lebih sedikit panggilan baca dan pesan ke thread utama. Manfaatnya terasa di output yang deras; untuk perintah yang lambat karena jaringan/CPU tidak ada bedanya. Belum diukur di perangkat.
- **Yang tidak bisa saya lakukan dari kode aplikasi**: menambah bandwidth internet, mempercepat server mirror, atau mempercepat proses `pkg install` yang lambat karena unduhan/CPU. Untuk unduhan panjang, aktifkan **Wakelock** dari notifikasi Termux (menahan CPU dan Wi-Fi tetap aktif); jika sumber paket lambat, jalankan `termux-change-repo`.
- Layout: `TerminalView` kini dibungkus `FrameLayout` (`terminal_content_frame`) bersama `AnimasiLatarView`; id `terminal_view` tidak berubah.
- Berkas baru: `tampilan/AnimasiLatar.java`, `tampilan/AnimasiLatarView.java`, `kinerja/PercepatJaringan.java`, `fragments/settings/KinerjaPreferencesFragment.java`, `res/xml/kinerja_preferences.xml`, `res/raw/destian_apt_cepat.conf`, `res/raw/destian_kecepatan.sh`. Diubah: `LatarTerminal.java`, `TermuxActivity.java`, `TermuxTerminalSessionActivityClient.java`, `TerminalSession.java`, `activity_termux.xml`, `arrays.xml`, `strings.xml`, `root_preferences.xml`, `tampilan_preferences.xml`.
- **Status uji (jujur)**: belum dibangun dan belum diuji di perangkat (Android SDK/Gradle tidak ada di lingkungan penyusunan). Yang sudah diperiksa: kelas baru (`LatarTerminal`, `AnimasiLatar`, `AnimasiLatarView`, `PercepatJaringan`) dikompilasi dengan javac terhadap stub Android tanpa error tipe; file besar yang diubah (`TermuxActivity`, client sesi, `TerminalSession`) hanya diperiksa sintaksnya; semua XML valid; nilai enum cocok dengan array; semua string yang dirujuk ada; skrip `destian-kecepatan` lulus `sh -n` dan diuji dengan `curl` palsu (kasus sukses dan gagal). **Belum teruji**: tampilan animasi sebenarnya, transisi lingkaran, perilaku di Android 7-16, dan efek nyata ke kecepatan.

## v7.5 — Settings biru, menu Tampilan, Bahasa Indonesia, Komunitas Termux, build lebih cepat (15 November 2026)

- **Layar "TERMUX DTP Settings" kini biru** (toolbar `#1E88E5`, status bar `#0D47A1`). Hanya layar Settings yang berubah: tema baru `Theme.TermuxApp.DayNight.Settings` dipasang di `SettingsActivity`. Layar lain (terminal, dialog, About, dll.) tidak diubah.
- **Menu baru Tampilan** (Settings -> Tampilan -> Latar terminal): Putih, Hitam, Hijau, Biru, Ungu, Kuning. Pilihan berlaku untuk latar terminal; warna teks, kursor, dan palet warna ANSI (mis. hasil `ls`) ikut disesuaikan agar tetap terbaca. Berlaku saat kembali dari Settings ke terminal, tanpa membuka ulang aplikasi. Pilihan **Hitam** = bawaan Termux, sehingga `~/.termux/colors.properties` tetap dipakai; pilihan warna lain menimpa warna dari file itu. Kode: `app/.../tampilan/LatarTerminal.java`, `TampilanPreferencesFragment.java`.
- **Bahasa Indonesia**: seluruh teks antarmuka di `app`, `termux-shared`, dan `terminal-view` (`values/strings.xml`) diterjemahkan, termasuk toast, judul halaman About, dan halaman Laporkan Masalah. Karena tidak ada folder `values-xx`, semua bahasa HP memakai teks Indonesia ini. Yang **tidak** ikut berubah: output program di dalam terminal (bash, apt, pkg, dll.) dan pesan log/debug teknis di kode `termux-shared` yang hanya muncul di laporan galat.
- **"Donate" diganti "Komunitas Termux"**; di dalamnya ada **Donasi**. Alamat donasi ada di string `donasi_url` (`app/src/main/res/values/strings.xml`), saat ini masih `https://termux.dev/donate`; ganti dengan alamat donasi Anda sendiri bila perlu. Menu Komunitas selalu tampil; Donasi hanya disembunyikan untuk APK rilis Google Play.
- **Build lebih cepat** (hasil nyata bergantung perangkat dan koneksi, bukan angka pasti):
  - Default hanya membangun **arm64-v8a** (`termuxAbi=arm64-v8a` di `gradle.properties`): kompilasi native 4 arsitektur jadi 1, dan hanya bootstrap `aarch64` yang diunduh (bukan 4 file). Untuk APK semua arsitektur: `termuxAbi=all`. APK arm64 tidak bisa dipasang di HP 32-bit atau emulator x86.
  - `org.gradle.parallel=true`, `org.gradle.caching=true`, daemon aktif, heap Gradle 3 GB.
  - Buffer unduhan/hash bootstrap dibesarkan (8 KB -> 256 KB).
  - Kecepatan internet dan output perintah di dalam Termux **tidak** diubah: itu bergantung pada koneksi/server dan tidak bisa dipercepat dari kode aplikasi.
- Belum diuji build/di perangkat. Sintaks file Java dan Gradle yang diubah hanya diperiksa keseimbangan tanda kurungnya, dan semua file XML sudah divalidasi; `javac`, Gradle, dan Android SDK tidak tersedia di lingkungan penyusunan ini.

## v7.4 — Mode kunci 🔒 dan pengaturan Enter (15 November 2026)

- Tombol baru **LOCK** di baris extra keys (kolom paling kanan baris pertama). Ikonnya 🔓 saat bebas dan 🔒 saat terkunci.
- Saat terkunci, semua tombol extra keys lain (ESC, CTRL, ALT, panah, HOME, END, PGUP, PGDN, dst.) tidak bisa ditekan dan tampil redup. Hanya tombol 🔒 yang tetap aktif untuk membuka kunci.
- **Tekan lama tombol 🔒** membuka pengaturan: *Enter boleh (bisa kirim perintah)* atau *Enter diblokir (tidak bisa kirim perintah)*.
- Enter yang diblokir mencakup: Enter di keyboard HP, tombol kirim di halaman input teks (gambar 3), Enter keyboard fisik, dan Enter dari extra keys. Teks yang sudah diketik di halaman input tetap tersimpan.
- Status kunci dan pilihan Enter disimpan (`terminal_locked`, `block_enter_when_locked`), jadi tetap berlaku setelah aplikasi dibuka ulang. Kunci dilepas otomatis jika layout `extra-keys` tidak memuat `LOCK`, supaya tidak terkunci selamanya.
- Sesi terminal tidak diubah: sesi tetap hidup sampai ditutup manual dan tidak dihapus otomatis.
- Jika `~/.termux/termux.properties` punya `extra-keys` sendiri, tambahkan `'LOCK'` ke daftarnya agar tombol 🔒 muncul.
- Belum diuji build/di perangkat. Sintaks Java diperiksa dengan javac (tanpa Android SDK).

## v7.3 — APK release bisa dipasang (7 November 2026)

- `buildTypes.release` sekarang memakai `signingConfigs.debug` (test key bawaan). Sebelumnya release tidak ditandatangani sehingga APK-nya ditolak saat dipasang.

## v7.2 — perbaikan build AGP 9.4 (7 November 2026)

- `getDefaultProguardFile('proguard-android.txt')` diganti `proguard-android-optimize.txt` di `app`, `termux-shared`, `terminal-view`, dan `terminal-emulator` (AGP 9.x tidak lagi mendukung file lama).

## v7.1 — kompatibilitas Android Studio Quail 4 (7 November 2026)

- Android Gradle Plugin: `9.4.0`.
- Gradle Wrapper: `9.6.0`.
- `android.newDsl=false` menjaga kompatibilitas sementara dengan API DSL lama yang masih digunakan (`applicationVariants` dan `android.dependencies`).
- `android.builtInKotlin=false` karena project ini Java-only.
- `minSdkVersion=24` agar sesuai dengan bootstrap default `apt-android-7` (Android 7+); konfigurasi sebelumnya mengizinkan Android 5/6 memasang APK yang memakai bootstrap Android 7.
- NDK `29.0.14206865` tetap dipatok.
- Download bootstrap menggunakan timeout, file sementara, penutupan stream, dan pemeriksaan SHA-256 sebelum dipindahkan ke nama file final.
- Panduan build dan instalasi diperbarui untuk Android Studio Quail 4.

Status validasi: file ZIP asli dapat dibuka; konfigurasi dan sintaks shell wrapper diperiksa. Build APK penuh dan pemasangan di perangkat belum dapat dijalankan di lingkungan penyusunan ini karena Android SDK/NDK dan akses jaringan build tidak tersedia.

## Dasar source v7

Source dibangun ulang dari `termux-app-master` resmi. Perubahan khusus TERMUX DTP:

- Nama aplikasi `TERMUX DTP`.
- Ikon launcher.
- Pengecekan path proyek yang mengandung spasi.

Bagian sensitif tetap dipertahankan dari source Termux, termasuk `TermuxInstaller.java`, `com.termux`, prefix `/data/data/com.termux/files/usr`, dan bootstrap yang diverifikasi checksum.

## Riwayat versi sebelumnya

- v6: bootstrap diverifikasi checksum upstream.
- v5: package kembali ke `com.termux`.
- v4: pernah menggunakan prefix `com.destian.termux`; perubahan itu dibuang karena tidak sesuai dengan bootstrap resmi.
