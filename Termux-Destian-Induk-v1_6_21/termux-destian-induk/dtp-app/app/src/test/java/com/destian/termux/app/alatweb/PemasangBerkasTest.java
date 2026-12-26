package com.destian.termux.app.alatweb;

import junit.framework.TestCase;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

public class PemasangBerkasTest extends TestCase {

    private File folder;

    @Override
    protected void setUp() throws Exception {
        folder = Files.createTempDirectory("pemasang").toFile();
    }

    @Override
    protected void tearDown() throws Exception {
        hapus(folder);
    }

    private static void hapus(File f) {
        File[] anak = f.listFiles();
        if (anak != null) for (File a : anak) hapus(a);
        //noinspection ResultOfMethodCallIgnored
        f.delete();
    }

    private static byte[] b(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    public void testBerkasBaruDiBuatBesertaFolderInduk() throws Exception {
        File target = new File(folder, "a/b/skrip");
        assertTrue(PemasangBerkas.tulisJikaBerbeda(target, b("isi"), true));
        assertTrue(target.isFile());
        assertEquals("isi", new String(PemasangBerkas.bacaBerkas(target), StandardCharsets.UTF_8));
        assertTrue(target.canExecute());
    }

    public void testIsiSamaTidakDitulisUlang() throws Exception {
        File target = new File(folder, "skrip");
        assertTrue(PemasangBerkas.tulisJikaBerbeda(target, b("isi"), false));
        assertFalse(PemasangBerkas.tulisJikaBerbeda(target, b("isi"), false));
    }

    public void testIsiBerbedaMenimpa() throws Exception {
        File target = new File(folder, "skrip");
        PemasangBerkas.tulisJikaBerbeda(target, b("lama"), true);
        assertTrue(PemasangBerkas.tulisJikaBerbeda(target, b("baru"), true));
        assertEquals("baru", new String(PemasangBerkas.bacaBerkas(target), StandardCharsets.UTF_8));
    }

    public void testTidakAdaSisaBerkasSementara() throws Exception {
        File target = new File(folder, "skrip");
        PemasangBerkas.tulisJikaBerbeda(target, b("1"), true);
        PemasangBerkas.tulisJikaBerbeda(target, b("2"), true);
        String[] isi = folder.list();
        assertNotNull(isi);
        assertEquals(1, isi.length);
        assertEquals("skrip", isi[0]);
    }

    public void testBitEksekusiDipulihkanBilaIsiSama() throws Exception {
        File target = new File(folder, "skrip");
        PemasangBerkas.tulisJikaBerbeda(target, b("isi"), true);
        assertTrue(target.setExecutable(false, false));
        assertFalse(target.canExecute());
        assertFalse(PemasangBerkas.tulisJikaBerbeda(target, b("isi"), true));
        assertTrue(target.canExecute());
    }

    public void testBerkasBiasaTidakDiberiBitEksekusi() throws Exception {
        File target = new File(folder, "konf");
        PemasangBerkas.tulisJikaBerbeda(target, b("x"), false);
        assertFalse(target.canExecute());
    }

    public void testIndukBerupaBerkasMelempar() throws Exception {
        File berkas = new File(folder, "berkas");
        PemasangBerkas.tulisJikaBerbeda(berkas, b("x"), false);
        try {
            PemasangBerkas.tulisJikaBerbeda(new File(berkas, "anak"), b("y"), false);
            fail("seharusnya IOException");
        } catch (IOException diharapkan) {
            // ok
        }
    }

    public void testBerkasKosongDanBesar() throws Exception {
        File kosong = new File(folder, "kosong");
        assertTrue(PemasangBerkas.tulisJikaBerbeda(kosong, new byte[0], false));
        assertEquals(0, PemasangBerkas.bacaBerkas(kosong).length);
        byte[] besar = new byte[300000];
        for (int i = 0; i < besar.length; i++) besar[i] = (byte) (i * 31);
        File f = new File(folder, "besar");
        assertTrue(PemasangBerkas.tulisJikaBerbeda(f, besar, false));
        assertTrue(java.util.Arrays.equals(besar, PemasangBerkas.bacaBerkas(f)));
        assertFalse(PemasangBerkas.tulisJikaBerbeda(f, besar, false));
    }

}
