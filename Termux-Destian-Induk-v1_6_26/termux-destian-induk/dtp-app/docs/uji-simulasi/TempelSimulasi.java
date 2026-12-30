import android.os.Handler;
import com.destian.termux.terminal.*;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.Random;

/**
 * SIMULASI (bukan perangkat nyata) v1.4.3: tempel bertahap (TerminalSession.tempel), pembatalan Ctrl+C, dan
 * jaring pengaman "output terakhir selalu sampai". v1.6.7: dua pilihan Atur Termux (potong otomatis / tanpa potong). "Proses" = loopback FIFO (apa yang ditulis ke proses
 * langsung kembali sebagai output), jadi urutan, isi, dan jeda antar baris bisa diukur di sisi emulator.
 */
public class TempelSimulasi {

    static class Sesi {
        TerminalSession s;
        TerminalEmulator em;
        RandomAccessFile raf;
        String fifo;
    }

    static Sesi buka() throws Exception {
        Sesi x = new Sesi();
        x.fifo = "/tmp/fifo_tempel_" + System.nanoTime();
        new ProcessBuilder("mkfifo", x.fifo).inheritIO().start().waitFor();
        x.raf = new RandomAccessFile(x.fifo, "rw");
        JNI.FD = SesiSimulasi.fdDari(x.raf);
        JNI.KELUAR = new java.util.concurrent.CountDownLatch(1);
        Handler.Q.clear();
        x.s = new TerminalSession("/bin/sh", "/", new String[0], new String[0], 100, SesiSimulasi.klien());
        x.s.updateSize(80, 24, 1, 1);
        x.em = TerminalEmulator.TERAKHIR;
        x.em.rekam = true;
        return x;
    }

    static void tutup(Sesi x) {
        try { x.raf.close(); } catch (Exception e) { /* fd sudah ditutup oleh thread sesi */ }
        new java.io.File(x.fifo).delete();
    }

    /** Memompa "thread utama" sampai emulator menerima minimal {@code total} byte atau waktu habis. */
    static boolean tunggu(Sesi x, long total, long msMaks) throws Exception {
        long batas = System.nanoTime() + msMaks * 1_000_000L;
        while (x.em.total < total && System.nanoTime() < batas) Handler.pumpSatu(2);
        return x.em.total >= total;
    }

    static void pompa(Sesi x, long ms) throws Exception {
        long batas = System.nanoTime() + ms * 1_000_000L;
        while (System.nanoTime() < batas) Handler.pumpSatu(2);
    }

    static String isi(Sesi x) {
        synchronized (x.em.isi) { return new String(x.em.isi.toByteArray(), StandardCharsets.UTF_8); }
    }

    /** Waktu (ms) kedatangan byte ke-{@code indeks} (mulai 0) di emulator. */
    static double waktuMs(Sesi x, long indeks) {
        for (long[] j : x.em.jejak) if (j[1] > indeks) return j[0] / 1e6;
        return Double.NaN;
    }

    static int gagal = 0;

    static void cek(String nama, boolean ok, String ket) {
        if (!ok) gagal++;
        System.out.printf("%s  %-46s %s%n", ok ? "LULUS" : "GAGAL", nama, ket);
    }

    public static void main(String[] a) throws Exception {
        // 1. Tiga baris tanpa bracketed: isi utuh dan berurutan, tiap baris berselang >= ~150 ms.
        {
            Sesi x = buka();
            String teks = "satu\rdua\rtiga\r";
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            double t1 = waktuMs(x, 4), t2 = waktuMs(x, 8), t3 = waktuMs(x, 13);
            cek("3 baris bertahap: isi utuh & urut", sampai && isi(x).equals(teks), "isi=" + isi(x).replace("\r", "\\r"));
            cek("3 baris bertahap: jeda antar baris >= 140 ms", (t2 - t1) >= 140 && (t3 - t2) >= 140,
                String.format("jeda=%.0f ms dan %.0f ms", t2 - t1, t3 - t2));
            tutup(x);
        }
        // 2. 17 baris (di atas batas) dikirim sekaligus, cepat.
        {
            Sesi x = buka();
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < 17; i++) sb.append("baris").append(i).append('\r');
            String teks = sb.toString();
            long t0 = System.nanoTime();
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("17 baris (skrip): sekaligus, isi utuh", sampai && isi(x).equals(teks) && ms < 120, String.format("%.0f ms", ms));
            tutup(x);
        }
        // 3. Bracketed paste: satu unit utuh dengan penanda, tanpa jeda.
        {
            Sesi x = buka();
            String isiTempel = "a\rb\rc\r";
            String harap = "\033[200~" + isiTempel + "\033[201~";
            long t0 = System.nanoTime();
            x.s.tempel(isiTempel, true);
            boolean sampai = tunggu(x, harap.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("bracketed: penanda + isi utuh, tanpa jeda", sampai && isi(x).equals(harap) && ms < 120, String.format("%.0f ms", ms));
            tutup(x);
        }
        // 4. Ctrl+C membatalkan sisa tempel bertahap; Ctrl+C sendiri tetap terkirim.
        {
            Sesi x = buka();
            x.s.tempel("p1\rp2\rp3\rp4\rp5\r", false);
            tunggu(x, 3, 3000);          // baris pertama (3 byte) sudah sampai
            x.s.write(new byte[]{3}, 0, 1);
            pompa(x, 900);               // lebih dari cukup untuk baris lain bila tidak dibatalkan
            String harap = "p1\r\u0003";
            cek("Ctrl+C membatalkan sisa tempel", isi(x).equals(harap), "isi=" + isi(x).replace("\r", "\\r").replace("\u0003", "^C"));
            tutup(x);
        }
        // 5. Karakter multibyte tidak rusak.
        {
            Sesi x = buka();
            String teks = "héllo ✓ 😀\rdua\r";
            byte[] b = teks.getBytes(StandardCharsets.UTF_8);
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, b.length, 5000);
            cek("multibyte (é, ✓, emoji) utuh", sampai && isi(x).equals(teks), "");
            tutup(x);
        }
        // 6. Satu baris sangat panjang (100 KB, tanpa CR): tidak dipotong, tidak ditunda.
        {
            Sesi x = buka();
            char[] c = new char[100_000];
            new Random(7).ints(c.length, 'a', 'z' + 1).forEach(new java.util.function.IntConsumer() {
                int i = 0; public void accept(int v) { c[i++] = (char) v; }
            });
            String teks = new String(c);
            long t0 = System.nanoTime();
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("1 baris 100 KB: utuh, tanpa jeda", sampai && isi(x).equals(teks) && ms < 300, String.format("%.0f ms", ms));
            tutup(x);
        }
        // 7. Ketikan sesudah tempel bertahap tidak menyalip baris yang masih menunggu.
        {
            Sesi x = buka();
            x.s.tempel("a\rb\rc\r", false);
            x.s.write("X".getBytes(), 0, 1);
            boolean sampai = tunggu(x, 7, 5000);
            cek("urutan: ketikan sesudah tempel tetap di belakang", sampai && isi(x).equals("a\rb\rc\rX"), "isi=" + isi(x).replace("\r", "\\r"));
            tutup(x);
        }
        // 8. Jaring pengaman: prompt terakhir (tanpa baris baru) selalu sampai walau tidak ada output lain sesudahnya.
        {
            Sesi x = buka();
            x.em.rekam = false;
            Random r = new Random(99);
            byte[] prompt = "Enter keystore password: ".getBytes();
            int macet = 0;
            for (int i = 0; i < 300; i++) {
                long sebelum = x.em.total;
                int burst = r.nextInt(6000);
                byte[] data = new byte[burst];
                r.nextBytes(data);
                if (burst > 0) x.s.write(data, 0, burst);
                if (r.nextBoolean()) Thread.sleep(r.nextInt(3));
                if (r.nextBoolean()) Handler.pumpSatu(0);
                x.s.write(prompt, 0, prompt.length);
                if (!tunggu(x, sebelum + burst + prompt.length, 1500)) macet++;
            }
            cek("300x burst + prompt terakhir selalu sampai", macet == 0, "macet=" + macet);
            tutup(x);
        }
        // ---- v1.6.7: Pengaturan -> Atur Termux (TerminalSession.setModeKirim) ----
        // 9. Pilihan tidak dikenal = bawaan (potong otomatis).
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            boolean a1 = TerminalSession.getModeKirim() == TerminalSession.MODE_TANPA_POTONG;
            TerminalSession.setModeKirim(7);
            boolean a2 = TerminalSession.getModeKirim() == TerminalSession.MODE_POTONG_OTOMATIS;
            cek("setModeKirim: nilai asing = potong otomatis", a1 && a2, "");
        }
        // 10. Tanpa potong, proses sudah sepi: 3 baris SATU tulisan utuh, tanpa jeda antar baris.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            String teks = "satu\rdua\rtiga\r";
            long t0 = System.nanoTime();
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("tanpa potong, sepi: 3 baris utuh & sekaligus", sampai && isi(x).equals(teks) && ms < 120, String.format("%.0f ms", ms));
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        // 11. Tanpa potong, 40 baris (di atas 16): tetap utuh dan sekaligus.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < 40; i++) sb.append("baris").append(i).append('\r');
            String teks = sb.toString();
            long t0 = System.nanoTime();
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("tanpa potong: 40 baris utuh & sekaligus", sampai && isi(x).equals(teks) && ms < 120, String.format("%.0f ms", ms));
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        // 12. Tanpa potong, proses baru saja sibuk: SELURUH teks menunggu sepi (~150 ms) lalu datang sekaligus, tidak per baris.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            String teks = "satu\rdua\rtiga\r";
            x.s.write("X".getBytes(), 0, 1);          // tulisan baru: proses dianggap belum sepi
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, 1 + teks.length(), 5000);
            double tX = waktuMs(x, 0), tAwal = waktuMs(x, 1), tAkhir = waktuMs(x, teks.length());
            cek("tanpa potong, sibuk: isi utuh & urut", sampai && isi(x).equals("X" + teks), "isi=" + isi(x).replace("\r", "\\r"));
            cek("tanpa potong, sibuk: menunggu sepi >= 140 ms", (tAwal - tX) >= 140, String.format("tunggu=%.0f ms", tAwal - tX));
            cek("tanpa potong, sibuk: tidak dibagi per baris", (tAkhir - tAwal) < 40, String.format("awal ke akhir=%.0f ms", tAkhir - tAwal));
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        // 13. Tanpa potong: Ctrl+C membatalkan tulisan yang masih menunggu; Ctrl+C sendiri tetap terkirim.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            x.s.write("X".getBytes(), 0, 1);
            x.s.tempel("p1\rp2\rp3\r", false);
            x.s.write(new byte[]{3}, 0, 1);
            pompa(x, 700);
            cek("tanpa potong: Ctrl+C membatalkan yang menunggu", isi(x).equals("X\u0003"), "isi=" + isi(x).replace("\r", "\\r").replace("\u0003", "^C"));
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        // 14. Kolom ketik (kirimTeksBanyakBaris), potong otomatis: LF/CRLF jadi CR, ESC dibuang, dikirim bertahap.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
            Sesi x = buka();
            x.s.kirimTeksBanyakBaris("a\nb\r\nc\033d");
            String harap = "a\rb\rcd";
            boolean sampai = tunggu(x, harap.length(), 5000);
            double t1 = waktuMs(x, 2), t2 = waktuMs(x, 4);
            cek("kolom ketik, potong: dinormalkan & utuh", sampai && isi(x).equals(harap), "isi=" + isi(x).replace("\r", "\\r"));
            cek("kolom ketik, potong: bertahap >= 140 ms", (t2 - t1) >= 140, String.format("jeda=%.0f ms", t2 - t1));
            tutup(x);
        }
        // 15. Kolom ketik, tanpa potong: dinormalkan sama, tetapi sekaligus.
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            long t0 = System.nanoTime();
            x.s.kirimTeksBanyakBaris("a\nb\r\nc\033d");
            String harap = "a\rb\rcd";
            boolean sampai = tunggu(x, harap.length(), 5000);
            double ms = (System.nanoTime() - t0) / 1e6;
            cek("kolom ketik, tanpa potong: dinormalkan & sekaligus", sampai && isi(x).equals(harap) && ms < 120, String.format("%.0f ms", ms));
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        // 16. Tanpa potong, satu baris 100 KB: tetap utuh (batas 4095 itu di kernel, bukan di aplikasi).
        {
            TerminalSession.setModeKirim(TerminalSession.MODE_TANPA_POTONG);
            Sesi x = buka();
            char[] c = new char[100_000];
            for (int i = 0; i < c.length; i++) c[i] = (char) ('a' + (i * 7 % 26));
            String teks = new String(c) + "\rakhir\r";
            x.s.tempel(teks, false);
            boolean sampai = tunggu(x, teks.length(), 5000);
            cek("tanpa potong: 100 KB + baris kedua utuh", sampai && isi(x).equals(teks), "");
            tutup(x);
            TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
        }
        System.out.println(gagal == 0 ? "SEMUA LULUS" : "ADA YANG GAGAL: " + gagal);
        System.exit(gagal == 0 ? 0 : 1);
    }
}
