package com.destian.termux.shared.file;

import junit.framework.TestCase;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Random;
import java.util.zip.CRC32;

public class PenyalinStreamTest extends TestCase {

    private static byte[] acak(int n, long seed) {
        byte[] b = new byte[n];
        new Random(seed).nextBytes(b);
        return b;
    }

    private static void ujiUkuran(int n) throws Exception {
        byte[] sumber = acak(n, n);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        PenyalinStream p = new PenyalinStream();
        assertEquals(n, p.salin(new ByteArrayInputStream(sumber), out));
        byte[] hasil = out.toByteArray();
        assertEquals(n, hasil.length);
        CRC32 a = new CRC32();
        a.update(sumber, 0, n);
        CRC32 b = new CRC32();
        b.update(hasil, 0, hasil.length);
        assertEquals(a.getValue(), b.getValue());
        assertTrue(java.util.Arrays.equals(sumber, hasil));
    }

    public void testKosong() throws Exception {
        ujiUkuran(0);
    }

    public void testUkuranBerbeda() throws Exception {
        for (int n : new int[]{1, 4096, 32 * 1024 - 1, 32 * 1024, 32 * 1024 + 1, 64 * 1024, 1024 * 1024, 1024 * 1024 + 1, 10 * 1024 * 1024}) ujiUkuran(n);
    }

    public void testPenyanggaTumbuhHanyaBilaPenuhDanTidakMelewatiMaks() throws Exception {
        PenyalinStream p = new PenyalinStream();
        p.salin(new ByteArrayInputStream(acak(1000, 1)), new ByteArrayOutputStream());
        assertEquals(PenyalinStream.UKURAN_AWAL, p.ukuranSekarang()); // berkas kecil: tidak ada alokasi besar
        p.salin(new ByteArrayInputStream(acak(20 * 1024 * 1024, 2)), new ByteArrayOutputStream());
        assertEquals(PenyalinStream.UKURAN_MAKS, p.ukuranSekarang());
    }

    public void testInputYangMengembalikanPotonganKecil() throws Exception {
        final byte[] sumber = acak(100000, 3);
        InputStream pelit = new InputStream() {
            int pos = 0;
            @Override public int read() { return pos < sumber.length ? (sumber[pos++] & 0xFF) : -1; }
            @Override public int read(byte[] b, int off, int len) {
                if (pos >= sumber.length) return -1;
                int n = Math.min(Math.min(len, 777), sumber.length - pos);
                System.arraycopy(sumber, pos, b, off, n);
                pos += n;
                return n;
            }
        };
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        assertEquals(sumber.length, new PenyalinStream().salin(pelit, out));
        assertTrue(java.util.Arrays.equals(sumber, out.toByteArray()));
    }

    public void testErrorTulisDiteruskanKePemanggil() throws Exception {
        OutputStream penuh = new OutputStream() {
            int sisa = 50000;
            @Override public void write(int b) throws IOException { write(new byte[]{(byte) b}, 0, 1); }
            @Override public void write(byte[] b, int off, int len) throws IOException {
                if (len > sisa) throw new IOException("No space left on device");
                sisa -= len;
            }
        };
        try {
            new PenyalinStream().salin(new ByteArrayInputStream(acak(200000, 4)), penuh);
            fail("harus melempar IOException");
        } catch (IOException e) {
            assertEquals("No space left on device", e.getMessage());
        }
    }

    public void testErrorBacaDiteruskanKePemanggil() throws Exception {
        InputStream putus = new InputStream() {
            int n = 0;
            @Override public int read() throws IOException { throw new IOException("terputus"); }
            @Override public int read(byte[] b, int off, int len) throws IOException {
                if (n++ >= 2) throw new IOException("terputus");
                return Math.min(len, 100);
            }
        };
        try {
            new PenyalinStream().salin(putus, new ByteArrayOutputStream());
            fail("harus melempar IOException");
        } catch (IOException e) {
            assertEquals("terputus", e.getMessage());
        }
    }

    public void testInstanceDipakaiUlang() throws Exception {
        PenyalinStream p = new PenyalinStream();
        for (int i = 0; i < 20; i++) {
            byte[] s = acak(i * 123457, i);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            assertEquals(s.length, p.salin(new ByteArrayInputStream(s), out));
            assertTrue(java.util.Arrays.equals(s, out.toByteArray()));
        }
    }
}
