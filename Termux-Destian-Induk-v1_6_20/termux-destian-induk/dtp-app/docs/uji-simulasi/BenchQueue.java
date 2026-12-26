import java.util.Arrays;
import java.util.Random;
import java.util.zip.CRC32;

/** SIMULASI di JVM desktop (bukan HP): throughput ByteQueue pada kapasitas tetap 64/256/1024 KB vs adaptif. */
public class BenchQueue {
    static java.lang.reflect.Constructor<?> C2;
    static Object baru(int awal, int maks) throws Exception {
        Class<?> c = Class.forName("com.destian.termux.terminal.ByteQueue");
        java.lang.reflect.Constructor<?> k = c.getDeclaredConstructor(int.class, int.class);
        k.setAccessible(true);
        return k.newInstance(awal, maks);
    }
    static java.lang.reflect.Method M_WRITE, M_READ, M_CLOSE, M_SIZE;
    static {
        try {
            Class<?> c = Class.forName("com.destian.termux.terminal.ByteQueue");
            M_WRITE = c.getDeclaredMethod("write", byte[].class, int.class, int.class); M_WRITE.setAccessible(true);
            M_READ = c.getDeclaredMethod("read", byte[].class, boolean.class); M_READ.setAccessible(true);
            M_CLOSE = c.getDeclaredMethod("close"); M_CLOSE.setAccessible(true);
            M_SIZE = c.getDeclaredMethod("size"); M_SIZE.setAccessible(true);
        } catch (Exception e) { throw new RuntimeException(e); }
    }

    /** @return {detik, jumlahBacaan, crcOk} */
    static double[] jalankan(int awal, int maks, int bufBaca, long total, int chunkProdusen) throws Exception {
        final Object q = baru(awal, maks);
        final long[] bacaan = {0};
        final long[] crcK = {0};
        final long[] jml = {0};
        Thread k = new Thread(() -> {
            try {
                byte[] b = new byte[bufBaca]; CRC32 crc = new CRC32(); long t = 0;
                while (true) {
                    int n = (Integer) M_READ.invoke(q, b, true);
                    if (n == -1) break;
                    crc.update(b, 0, n); t += n; bacaan[0]++;
                }
                crcK[0] = crc.getValue(); jml[0] = t;
            } catch (Exception e) { throw new RuntimeException(e); }
        });
        k.start();
        byte[] blok = new byte[chunkProdusen]; new Random(5).nextBytes(blok);
        CRC32 crcP = new CRC32();
        long t0 = System.nanoTime(); long kirim = 0;
        while (kirim < total) {
            M_WRITE.invoke(q, blok, 0, chunkProdusen); crcP.update(blok, 0, chunkProdusen); kirim += chunkProdusen;
        }
        while ((Integer) M_SIZE.invoke(q) > 0) Thread.onSpinWait();
        long t1 = System.nanoTime();
        Thread.sleep(10);
        M_CLOSE.invoke(q); k.join();
        return new double[]{(t1 - t0) / 1e9, bacaan[0], (crcK[0] == crcP.getValue() && jml[0] == kirim) ? 1 : 0};
    }

    public static void main(String[] a) throws Exception {
        long total = 1024L * 1024 * 1024; // 1 GB
        int[][] konfig = {{64 * 1024, 64 * 1024}, {256 * 1024, 256 * 1024}, {1024 * 1024, 1024 * 1024}, {16 * 1024, 1024 * 1024}};
        String[] nama = {"tetap 64 KB", "tetap 256 KB", "tetap 1024 KB", "adaptif 16->1024 KB"};
        for (int chunk : new int[]{4096, 65536}) {
            System.out.println("--- produsen menulis per " + chunk / 1024 + " KB, total 1 GB, buffer baca = kapasitas maks ---");
            for (int i = 0; i < konfig.length; i++) {
                double[][] hasil = new double[5][];
                for (int r = 0; r < 5; r++) hasil[r] = jalankan(konfig[i][0], konfig[i][1], konfig[i][1], total, chunk);
                Arrays.sort(hasil, (x, y) -> Double.compare(x[0], y[0]));
                double[] med = hasil[2];
                System.out.printf("%-22s median %.3f dtk = %7.0f MB/dtk   jumlahBacaanKonsumen=%9.0f   data utuh=%s%n", nama[i], med[0], 1024 / med[0], med[1], med[2] == 1 ? "ya" : "TIDAK");
            }
        }
    }
}
