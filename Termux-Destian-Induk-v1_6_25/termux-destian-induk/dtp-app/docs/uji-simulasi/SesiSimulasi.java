import android.os.Handler;
import com.destian.termux.terminal.*;
import java.io.RandomAccessFile;
import java.lang.reflect.*;
import java.util.Random;
import java.util.zip.CRC32;

/**
 * SIMULASI (bukan perangkat nyata): TerminalSession asli dijalankan di JVM desktop dengan "proses" echo
 * (FIFO Linux dibuka O_RDWR: apa yang ditulis thread penulis keluar lagi di thread pembaca). Handler
 * thread utama adalah antrean tiruan yang meniru Looper (pesan dikeluarkan dari antrean sebelum handleMessage).
 */
public class SesiSimulasi {

    static TerminalSessionClient klien() {
        return (TerminalSessionClient) Proxy.newProxyInstance(SesiSimulasi.class.getClassLoader(),
            new Class<?>[]{TerminalSessionClient.class}, (p, m, a) -> {
                Class<?> r = m.getReturnType();
                if (r == boolean.class) return false;
                if (r == int.class) return 0;
                return null;
            });
    }

    static int fdDari(RandomAccessFile f) throws Exception {
        Field ff = f.getFD().getClass().getDeclaredField("fd");
        ff.setAccessible(true);
        return ff.getInt(f.getFD());
    }

    /** Menjalankan satu skenario; mengembalikan teks hasil. */
    static String skenario(String nama, byte[][] kiriman, long emulatorLambatNs, boolean keluarDiAkhir) throws Exception {
        String fifo = "/tmp/fifo_sesi_" + System.nanoTime();
        new ProcessBuilder("mkfifo", fifo).inheritIO().start().waitFor();
        RandomAccessFile raf = new RandomAccessFile(fifo, "rw");
        JNI.FD = fdDari(raf);
        JNI.KELUAR = new java.util.concurrent.CountDownLatch(1);
        Handler.Q.clear();
        Handler.dikirim = 0;

        TerminalSession s = new TerminalSession("/bin/sh", "/", new String[0], new String[0], 100, klien());
        s.updateSize(80, 24, 1, 1);
        TerminalEmulator em = TerminalEmulator.TERAKHIR;
        em.lambatNsPerKB = emulatorLambatNs;

        CRC32 harapan = new CRC32();
        long totalHarapan = 0;
        long writeTerlamaNs = 0;
        long mulai = System.nanoTime();
        for (byte[] k : kiriman) {
            harapan.update(k, 0, k.length);
            totalHarapan += k.length;
            long t = System.nanoTime();
            s.write(k, 0, k.length); // thread "utama": tidak boleh tertahan
            writeTerlamaNs = Math.max(writeTerlamaNs, System.nanoTime() - t);
            Handler.pumpSatu(0); // beri kesempatan UI mengerjakan pesan di antara tulisan
        }
        long batas = System.nanoTime() + 120_000_000_000L;
        while (em.total < totalHarapan && System.nanoTime() < batas) Handler.pumpSatu(5);
        long selesai = System.nanoTime();
        boolean ok = em.total == totalHarapan && em.crc.getValue() == harapan.getValue();

        String ekstra = "";
        if (keluarDiAkhir) {
            JNI.KELUAR.countDown();
            long b2 = System.nanoTime() + 5_000_000_000L;
            while (s.isRunning() && System.nanoTime() < b2) Handler.pumpSatu(5);
            ekstra = " keluarBersih=" + (!s.isRunning());
        }
        // pastikan thread selesai
        try { raf.close(); } catch (Exception e) { /* fd sudah ditutup oleh thread sesi */ }
        new java.io.File(fifo).delete();
        double detik = (selesai - mulai) / 1e9;
        double mb = totalHarapan / 1048576.0;
        return String.format("%-34s %s  total=%.2f MB  waktu=%.3f dtk  %.1f MB/dtk  pesanKeThreadUtama=%d  appendEmulator=%d  potonganTerbesar=%d KB  potonganTerlama=%.1f ms  writeTerlama=%.2f ms%s",
            nama, ok ? "OK " : "GAGAL", mb, detik, mb / detik, Handler.dikirim, em.jumlahAppend, em.potonganTerbesar / 1024, em.appendTerlamaNs / 1e6, writeTerlamaNs / 1e6, ekstra);
    }

    static byte[] acak(int n, long seed) { byte[] b = new byte[n]; new Random(seed).nextBytes(b); return b; }

    public static void main(String[] a) throws Exception {
        System.out.println(skenario("prompt kecil (3 ketikan)", new byte[][]{"l".getBytes(), "s".getBytes(), "\r".getBytes()}, 0, false));
        System.out.println(skenario("paste 4 KB", new byte[][]{acak(4 * 1024, 1)}, 0, false));
        System.out.println(skenario("paste 64 KB", new byte[][]{acak(64 * 1024, 2)}, 0, false));
        System.out.println(skenario("paste 1 MB", new byte[][]{acak(1024 * 1024, 3)}, 0, false));
        System.out.println(skenario("paste 8 MB", new byte[][]{acak(8 * 1024 * 1024, 4)}, 0, false));
        System.out.println(skenario("paste 32 MB", new byte[][]{acak(32 * 1024 * 1024, 5)}, 0, false));
        System.out.println(skenario("paste 8 MB + ketikan menyusul", new byte[][]{acak(8 * 1024 * 1024, 6), "AB".getBytes(), "C".getBytes(), acak(70000, 7), "\r".getBytes()}, 0, false));
        System.out.println(skenario("emulator ~50 MB/dtk, 8 MB", new byte[][]{acak(8 * 1024 * 1024, 8)}, 20_000L, false));
        System.out.println(skenario("emulator ~5 MB/dtk, 4 MB", new byte[][]{acak(4 * 1024 * 1024, 9)}, 200_000L, false));
        System.out.println(skenario("emulator ~1 MB/dtk, 1 MB", new byte[][]{acak(1024 * 1024, 12)}, 1_000_000L, false));
        System.out.println(skenario("ketikan 2000 x 1 byte", java.util.stream.IntStream.range(0, 2000).mapToObj(i -> new byte[]{(byte) ('a' + i % 26)}).toArray(byte[][]::new), 0, false));
        System.out.println(skenario("paste 2 MB lalu proses keluar", new byte[][]{acak(2 * 1024 * 1024, 10)}, 0, true));
        System.exit(0);
    }
}
