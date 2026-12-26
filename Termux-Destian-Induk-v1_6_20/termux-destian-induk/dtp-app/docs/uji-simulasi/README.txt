Uji simulasi v8.0 (JVM desktop, BUKAN perangkat Android; tidak ikut build Gradle)

Isi: stub Android/JUnit buatan sendiri (stub-src), Runner (penjalan tes), SesiSimulasi (TerminalSession asli
dengan "proses" echo lewat FIFO), BenchQueue (benchmark ByteQueue). Butuh JDK 17+ dan Linux (mkfifo).

  M=terminal-emulator/src/main/java/com/destian/termux/terminal
  X=terminal-emulator/src/test/java/com/destian/termux/terminal
  S=docs/uji-simulasi
  javac -d /tmp/out $(find $S/stub-src -name '*.java') \
    $M/{TerminalSession,TerminalOutput,TerminalSessionClient,Logger,ByteQueue,PenyanggaAdaptif}.java \
    $X/{ByteQueueTest,PenyanggaAdaptifTest}.java \
    termux-shared/src/main/java/com/destian/termux/shared/file/PenyalinStream.java \
    termux-shared/src/test/java/com/destian/termux/shared/file/PenyalinStreamTest.java \
    $S/SesiSimulasi.java $S/BenchQueue.java $S/Runner.java
  java -cp /tmp/out Runner com.destian.termux.terminal.ByteQueueTest com.destian.termux.terminal.PenyanggaAdaptifTest com.destian.termux.shared.file.PenyalinStreamTest
  java --add-opens java.base/java.io=ALL-UNNAMED -cp /tmp/out SesiSimulasi
  java -cp /tmp/out BenchQueue

v1.4.3: TempelSimulasi (tempel bertahap, Ctrl+C membatalkan sisa, bracketed satu unit, prompt terakhir selalu sampai).
  javac -d /tmp/out $(find $S/stub-src -name '*.java') $M/{TerminalSession,TerminalOutput,TerminalSessionClient,Logger,ByteQueue,PenyanggaAdaptif}.java \
    $S/SesiSimulasi.java $S/TempelSimulasi.java
  java --add-opens java.base/java.io=ALL-UNNAMED -cp /tmp/out TempelSimulasi

v1.5.0: tes Alat Web (PemasangBerkasTest, SkripAlatWebTest). Runner kini memanggil setUp/tearDown seperti JUnit.
  Jalankan dari folder app/ (tes membaca src/main/res/raw/dtp_*.sh dengan jalur relatif):
  javac -d /tmp/out $(find docs/uji-simulasi/stub-src/androidx docs/uji-simulasi/stub-src/junit -name '*.java') docs/uji-simulasi/Runner.java \
    app/src/main/java/com/destian/termux/app/alatweb/{PemasangBerkas,SkripAlatWeb}.java app/src/test/java/com/destian/termux/app/alatweb/*.java
  (cd app && java -cp /tmp/out Runner com.destian.termux.app.alatweb.PemasangBerkasTest com.destian.termux.app.alatweb.SkripAlatWebTest)
  Skrip shell: bash tests/test-alat-web.sh (dari akar proyek).

v1.5.1: tes StatusPerintah (keterangan On/Off sesi). Butuh TerminalSession asli untuk dikompilasi.
  M=terminal-emulator/src/main/java/com/destian/termux/terminal; S=docs/uji-simulasi   (dari folder dtp-app/)
  javac -d /tmp/out $(find $S/stub-src -name '*.java') $M/{TerminalSession,TerminalOutput,TerminalSessionClient,Logger,ByteQueue,PenyanggaAdaptif}.java $S/Runner.java \
    app/src/main/java/com/destian/termux/app/terminal/StatusPerintah.java app/src/test/java/com/destian/termux/app/terminal/StatusPerintahTest.java
  java -cp /tmp/out Runner com.destian.termux.app.terminal.StatusPerintahTest

v1.6.7: Atur Termux (potong otomatis / tanpa potong). TempelSimulasi kini memuat pemeriksaan kedua pilihan (perintah kompilasi
  dan jalannya sama dengan v1.4.3 di atas). Tes pilihan (ModeKirimPerintahTest) dijalankan dari folder app/ karena membaca res/:
  javac -d /tmp/out $(find $S/stub-src -name '*.java') $M/{TerminalSession,TerminalOutput,TerminalSessionClient,Logger,ByteQueue,PenyanggaAdaptif}.java $S/Runner.java \
    app/src/main/java/com/destian/termux/app/aturtermux/ModeKirimPerintah.java app/src/test/java/com/destian/termux/app/aturtermux/ModeKirimPerintahTest.java
  (cd app && java -cp /tmp/out Runner com.destian.termux.app.aturtermux.ModeKirimPerintahTest)
