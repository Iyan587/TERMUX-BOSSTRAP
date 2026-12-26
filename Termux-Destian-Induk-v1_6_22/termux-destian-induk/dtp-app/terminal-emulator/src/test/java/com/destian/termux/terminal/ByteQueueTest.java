package com.destian.termux.terminal;

import junit.framework.TestCase;

import java.util.Random;
import java.util.concurrent.atomic.AtomicReference;
import java.util.zip.CRC32;

public class ByteQueueTest extends TestCase {

	private static void assertArrayEquals(byte[] expected, byte[] actual) {
		if (expected.length != actual.length) {
			fail("Difference array length");
		}
		for (int i = 0; i < expected.length; i++) {
			if (expected[i] != actual[i]) {
				fail("Inequals at index=" + i + ", expected=" + (int) expected[i] + ", actual=" + (int) actual[i]);
			}
		}
	}

	public void testCompleteWrites() throws Exception {
		ByteQueue q = new ByteQueue(10);
		assertTrue(q.write(new byte[]{1, 2, 3}, 0, 3));

		byte[] arr = new byte[10];
		assertEquals(3, q.read(arr, true));
		assertArrayEquals(new byte[]{1, 2, 3}, new byte[]{arr[0], arr[1], arr[2]});

		assertTrue(q.write(new byte[]{1, 2, 3, 4, 5, 6, 7, 8, 9, 10}, 0, 10));
		assertEquals(10, q.read(arr, true));
		assertArrayEquals(new byte[]{1, 2, 3, 4, 5, 6, 7, 8, 9, 10}, arr);
	}

	public void testQueueWraparound() throws Exception {
		ByteQueue q = new ByteQueue(10);

		byte[] origArray = new byte[]{1, 2, 3, 4, 5, 6};
		byte[] readArray = new byte[origArray.length];
		for (int i = 0; i < 20; i++) {
			q.write(origArray, 0, origArray.length);
			assertEquals(origArray.length, q.read(readArray, true));
			assertArrayEquals(origArray, readArray);
		}
	}

	public void testWriteNotesClosing() throws Exception {
		ByteQueue q = new ByteQueue(10);
		q.close();
		assertFalse(q.write(new byte[]{1, 2, 3}, 0, 3));
	}

	public void testReadNonBlocking() throws Exception {
		ByteQueue q = new ByteQueue(10);
		assertEquals(0, q.read(new byte[128], false));
	}


    // ------------------------------------------------------------------ v1.0.3: antrean adaptif sampai 1024 KB

    private static final int MAKS = 1024 * 1024;

    public void testAdaptifMulaiKecilLaluMembesarSampaiMaks() throws Exception {
        ByteQueue q = new ByteQueue(16 * 1024, MAKS);
        assertEquals(16 * 1024, q.capacity());
        assertEquals(MAKS, q.maxCapacity());
        // 100 KB masuk sekaligus: kapasitas harus membesar (kelipatan dua), tanpa menunggu.
        byte[] data = new byte[100 * 1024];
        new Random(1).nextBytes(data);
        assertTrue(q.write(data, 0, data.length));
        assertEquals(128 * 1024, q.capacity());
        assertEquals(data.length, q.size());
        byte[] out = new byte[data.length];
        assertEquals(data.length, q.read(out, true));
        assertArrayEquals(data, out);
        // Satu tulisan 1 MiB penuh: kapasitas tepat MAKS, tidak lebih.
        byte[] besar = new byte[MAKS];
        new Random(2).nextBytes(besar);
        assertTrue(q.write(besar, 0, besar.length));
        assertEquals(MAKS, q.capacity());
        byte[] out2 = new byte[MAKS];
        assertEquals(MAKS, q.read(out2, true));
        assertArrayEquals(besar, out2);
    }

    public void testMembesarSaatIsiMelilitJagaUrutan() throws Exception {
        // Posisi head di tengah dan isi melilit (wrap) lalu antrean membesar: urutan FIFO harus utuh.
        ByteQueue q = new ByteQueue(8, 64);
        byte[] tmp = new byte[8];
        assertTrue(q.write(new byte[]{1, 2, 3, 4, 5, 6}, 0, 6));
        assertEquals(6, q.read(tmp, true)); // head sekarang di posisi kosong -> reset ke 0
        assertTrue(q.write(new byte[]{10, 11, 12, 13, 14}, 0, 5));
        byte[] satu = new byte[3];
        assertEquals(3, q.read(satu, true)); // 10,11,12 keluar; sisa 13,14, head=3
        assertTrue(q.write(new byte[]{20, 21, 22, 23, 24, 25}, 0, 6)); // melilit di array 8
        assertEquals(8, q.capacity());
        assertTrue(q.write(new byte[]{30, 31, 32, 33, 34, 35, 36, 37, 38, 39}, 0, 10)); // memaksa membesar
        assertTrue(q.capacity() > 8);
        byte[] out = new byte[64];
        int n = q.read(out, true);
        byte[] harapan = {13, 14, 20, 21, 22, 23, 24, 25, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39};
        assertEquals(harapan.length, n);
        byte[] dapat = new byte[n];
        System.arraycopy(out, 0, dapat, 0, n);
        assertArrayEquals(harapan, dapat);
    }

    public void testKapasitasTetapTidakBerubah() throws Exception {
        ByteQueue q = new ByteQueue(10);
        assertEquals(10, q.capacity());
        assertEquals(10, q.maxCapacity());
        assertEquals(10, q.tryWrite(new byte[20], 0, 20)); // hanya 10 yang muat
        assertEquals(0, q.tryWrite(new byte[5], 0, 5));    // penuh
        assertEquals(10, q.capacity());
    }

    public void testTryWriteParsialTanpaMenunggu() throws Exception {
        ByteQueue q = new ByteQueue(4, 16);
        byte[] data = new byte[40];
        for (int i = 0; i < data.length; i++) data[i] = (byte) i;
        assertEquals(16, q.tryWrite(data, 0, 40)); // membesar sampai 16 lalu berhenti
        assertEquals(0, q.tryWrite(data, 16, 24)); // penuh pada kapasitas maksimum
        byte[] out = new byte[40];
        assertEquals(16, q.read(out, true));
        for (int i = 0; i < 16; i++) assertEquals(i, out[i]);
        q.close();
        assertEquals(-1, q.tryWrite(data, 0, 1));
    }

    public void testBackpressurePenulisMenungguLaluLanjut() throws Exception {
        final ByteQueue q = new ByteQueue(4, 8);
        final byte[] data = new byte[32];
        for (int i = 0; i < data.length; i++) data[i] = (byte) (i + 1);
        final AtomicReference<Boolean> hasil = new AtomicReference<>();
        Thread penulis = new Thread(() -> hasil.set(q.write(data, 0, data.length)));
        penulis.start();
        Thread.sleep(150);
        assertTrue("penulis harus tertahan (antrean 8 byte penuh)", penulis.isAlive());
        assertEquals(8, q.size());
        byte[] out = new byte[32];
        int total = 0;
        while (total < 32) {
            byte[] kecil = new byte[5];
            int n = q.read(kecil, true);
            assertTrue(n > 0);
            System.arraycopy(kecil, 0, out, total, n);
            total += n;
        }
        penulis.join(5000);
        assertFalse(penulis.isAlive());
        assertTrue(hasil.get());
        assertArrayEquals(data, out);
    }

    public void testCloseMembangunkanPenulisYangMenunggu() throws Exception {
        final ByteQueue q = new ByteQueue(4, 4);
        final AtomicReference<Boolean> hasil = new AtomicReference<>();
        Thread penulis = new Thread(() -> hasil.set(q.write(new byte[100], 0, 100)));
        penulis.start();
        Thread.sleep(100);
        assertTrue(penulis.isAlive());
        q.close();
        penulis.join(5000);
        assertFalse("penulis harus bangun saat close()", penulis.isAlive());
        assertFalse(hasil.get());
    }

    public void testCloseMembangunkanPembacaYangMenunggu() throws Exception {
        final ByteQueue q = new ByteQueue(16, 64);
        final AtomicReference<Integer> hasil = new AtomicReference<>();
        Thread pembaca = new Thread(() -> hasil.set(q.read(new byte[8], true)));
        pembaca.start();
        Thread.sleep(100);
        assertTrue(pembaca.isAlive());
        q.close();
        pembaca.join(5000);
        assertFalse(pembaca.isAlive());
        int nilai = hasil.get();
        assertEquals(-1, nilai);
    }

    public void testInterupsiMembangunkanPembacaDanPenulis() throws Exception {
        final ByteQueue kosong = new ByteQueue(16, 64);
        final AtomicReference<Integer> hasilBaca = new AtomicReference<>();
        final AtomicReference<Boolean> statusBaca = new AtomicReference<>();
        Thread pembaca = new Thread(() -> {
            hasilBaca.set(kosong.read(new byte[8], true));
            statusBaca.set(Thread.currentThread().isInterrupted());
        });
        pembaca.start();
        Thread.sleep(100);
        pembaca.interrupt();
        pembaca.join(5000);
        assertFalse("pembaca harus keluar setelah interupsi", pembaca.isAlive());
        int nilaiBaca = hasilBaca.get();
        assertEquals(-1, nilaiBaca);
        assertTrue("status interupsi dipulihkan", statusBaca.get());

        final ByteQueue penuh = new ByteQueue(4, 4);
        final AtomicReference<Boolean> hasilTulis = new AtomicReference<>();
        Thread penulis = new Thread(() -> hasilTulis.set(penuh.write(new byte[50], 0, 50)));
        penulis.start();
        Thread.sleep(100);
        penulis.interrupt();
        penulis.join(5000);
        assertFalse(penulis.isAlive());
        assertFalse(hasilTulis.get());
    }

    public void testMenyusutSetelahSepi() throws Exception {
        ByteQueue q = new ByteQueue(4 * 1024, MAKS);
        byte[] besar = new byte[512 * 1024];
        assertTrue(q.write(besar, 0, besar.length));
        assertEquals(512 * 1024, q.capacity());
        assertEquals(besar.length, q.read(new byte[besar.length], true));
        // Beban rendah berulang: tiap putaran isi 10 byte lalu dikosongkan.
        byte[] kecil = new byte[10];
        byte[] baca = new byte[64];
        int putaran = 0;
        while (q.capacity() > 4 * 1024 && putaran < 100000) {
            assertTrue(q.write(kecil, 0, kecil.length));
            assertEquals(10, q.read(baca, true));
            putaran++;
        }
        assertEquals(4 * 1024, q.capacity());
        // 512 KB -> 4 KB = 7 kali dibelah, tiap belahan butuh AMBANG_KOSONG_SEPI pengosongan sepi.
        assertTrue("putaran=" + putaran, putaran <= 7 * ByteQueue.AMBANG_KOSONG_SEPI + 1);
        // Setelah menyusut, antrean tetap berfungsi dan bisa membesar lagi.
        assertTrue(q.write(besar, 0, 100 * 1024));
        assertTrue(q.capacity() >= 100 * 1024);
    }

    public void testTidakMenyusutSelamaBebanTinggi() throws Exception {
        ByteQueue q = new ByteQueue(4 * 1024, MAKS);
        byte[] blok = new byte[200 * 1024];
        assertTrue(q.write(blok, 0, blok.length));
        int kapasitas = q.capacity();
        byte[] baca = new byte[blok.length];
        for (int i = 0; i < 200; i++) {
            assertEquals(blok.length, q.read(baca, true));
            assertEquals(kapasitas, q.capacity());
            assertTrue(q.write(blok, 0, blok.length));
        }
    }

    public void testBacaPenyanggaKecilBerulangTanpaKehilanganByte() throws Exception {
        ByteQueue q = new ByteQueue(16, 4096);
        byte[] data = new byte[3000];
        new Random(7).nextBytes(data);
        assertTrue(q.write(data, 0, data.length));
        byte[] hasil = new byte[data.length];
        int total = 0;
        byte[] kecil = new byte[37];
        while (total < data.length) {
            int n = q.read(kecil, false);
            assertTrue(n > 0);
            System.arraycopy(kecil, 0, hasil, total, n);
            total += n;
        }
        assertArrayEquals(data, hasil);
        assertEquals(0, q.read(kecil, false));
    }

    /** Aliran acak, produsen dan konsumen bersamaan; jumlah byte, urutan, dan CRC32 harus sama persis. */
    private static void ujiProdusenKonsumen(final int initial, final int maks, final long totalBytes, final long seed) throws Exception {
        final ByteQueue q = new ByteQueue(initial, maks);
        final CRC32 crcMasuk = new CRC32();
        final CRC32 crcKeluar = new CRC32();
        final AtomicReference<Long> diterima = new AtomicReference<>(0L);
        final AtomicReference<Throwable> galat = new AtomicReference<>();

        Thread konsumen = new Thread(() -> {
            try {
                Random r = new Random(seed + 1);
                long total = 0;
                while (true) {
                    byte[] buf = new byte[1 + r.nextInt(300 * 1024)];
                    int n = q.read(buf, true);
                    if (n == -1) break;
                    crcKeluar.update(buf, 0, n);
                    total += n;
                }
                diterima.set(total);
            } catch (Throwable t) {
                galat.set(t);
            }
        });
        konsumen.start();

        Random r = new Random(seed);
        long terkirim = 0;
        while (terkirim < totalBytes) {
            int ukuran = (int) Math.min(totalBytes - terkirim, r.nextInt(8) == 0 ? 1 + r.nextInt(2 * 1024 * 1024) : 1 + r.nextInt(5000));
            byte[] blok = new byte[ukuran];
            r.nextBytes(blok);
            crcMasuk.update(blok, 0, ukuran);
            assertTrue(q.write(blok, 0, ukuran));
            terkirim += ukuran;
        }
        // Tunggu sampai habis dibaca, baru ditutup (close() menjatuhkan data yang belum terbaca, sengaja).
        while (q.size() > 0) Thread.sleep(1);
        Thread.sleep(20);
        q.close();
        konsumen.join(60000);
        assertFalse(konsumen.isAlive());
        if (galat.get() != null) throw new AssertionError(galat.get());
        assertEquals(totalBytes, (long) diterima.get());
        assertEquals(crcMasuk.getValue(), crcKeluar.getValue());
    }

    public void testProdusenKonsumenKecil() throws Exception {
        ujiProdusenKonsumen(16 * 1024, MAKS, 1L * 1024 * 1024, 11);
    }

    public void testProdusenKonsumen64MB() throws Exception {
        ujiProdusenKonsumen(16 * 1024, MAKS, 64L * 1024 * 1024, 22);
    }

    public void testProdusenKonsumenKapasitasTetap64KB() throws Exception {
        ujiProdusenKonsumen(64 * 1024, 64 * 1024, 32L * 1024 * 1024, 33);
    }

    public void testProdusenKonsumen256MB() throws Exception {
        ujiProdusenKonsumen(16 * 1024, MAKS, 256L * 1024 * 1024, 44);
    }

}
