package com.destian.termux.terminal;
import java.util.zip.CRC32;
/** Stub: hanya mencatat jumlah byte + CRC32 + urutan (untuk uji simulasi jalur I/O). */
public class TerminalEmulator {
    public static volatile TerminalEmulator TERAKHIR;
    public final CRC32 crc = new CRC32();
    public long total = 0;
    public int jumlahAppend = 0;
    public int potonganTerbesar = 0;
    public long lambatNsPerKB = 0; // simulasi emulator lambat: biaya sebanding jumlah byte
    public long appendTerlamaNs = 0;
    /** v1.4.3: bila true, catat isi dan waktu kedatangan tiap potongan (untuk uji tempel bertahap). */
    public volatile boolean rekam = false;
    public final java.io.ByteArrayOutputStream isi = new java.io.ByteArrayOutputStream();
    /** Tiap elemen: {nanoTime kedatangan, total byte kumulatif setelah potongan itu}. */
    public final java.util.List<long[]> jejak = new java.util.concurrent.CopyOnWriteArrayList<>();
    public TerminalEmulator(TerminalOutput o, int c, int r, int cw, int ch, Integer t, TerminalSessionClient cl) { TERAKHIR = this; }
    public void updateTerminalSessionClient(TerminalSessionClient c) {}
    public void resize(int c, int r, int cw, int ch) {}
    public String getTitle() { return null; }
    public void reset() {}
    public void append(byte[] b, int n) {
        crc.update(b, 0, n); total += n; jumlahAppend++; if (n > potonganTerbesar) potonganTerbesar = n;
        if (rekam) { synchronized (isi) { isi.write(b, 0, n); } jejak.add(new long[]{System.nanoTime(), total}); }
        long mulai = System.nanoTime();
        if (lambatNsPerKB > 0) { long t = mulai + lambatNsPerKB * n / 1024; while (System.nanoTime() < t) {} }
        appendTerlamaNs = Math.max(appendTerlamaNs, System.nanoTime() - mulai);
    }
}
