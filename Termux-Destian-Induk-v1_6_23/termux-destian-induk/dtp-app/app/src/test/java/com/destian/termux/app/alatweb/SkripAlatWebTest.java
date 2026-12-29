package com.destian.termux.app.alatweb;

import junit.framework.TestCase;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;

public class SkripAlatWebTest extends TestCase {

    private static String raw(String nama) throws Exception {
        // Unit test Gradle berjalan dengan direktori kerja = folder modul (app/).
        File f = new File("src/main/res/raw/" + nama);
        return new String(PemasangBerkas.bacaBerkas(f), StandardCharsets.UTF_8);
    }

    public void testGantiPrefixSemuaKemunculan() {
        String hasil = SkripAlatWeb.isi("a @PREFIX@/bin b @PREFIX@/etc", "/data/data/x/files/usr", null);
        assertEquals("a /data/data/x/files/usr/bin b /data/data/x/files/usr/etc", hasil);
    }

    public void testGantiSub() {
        assertEquals("dtp open \"$@\"", SkripAlatWeb.isi("dtp @SUB@ \"$@\"", "/p", "open"));
    }

    public void testSubNullTidakMenyentuhPenanda() {
        String hasil = SkripAlatWeb.isi("@PREFIX@ @SUB@", "/p", null);
        assertEquals("/p @SUB@", hasil);
        assertTrue(SkripAlatWeb.masihAdaPenanda(hasil));
    }

    public void testPrefixDiperlakukanHurufDemiHuruf() {
        // Bukan regex: simbol $ dan \ pada prefix tidak boleh ditafsirkan.
        String hasil = SkripAlatWeb.isi("@PREFIX@/bin", "/a$1\\b", null);
        assertEquals("/a$1\\b/bin", hasil);
    }

    public void testMasihAdaPenanda() {
        assertTrue(SkripAlatWeb.masihAdaPenanda("x @PREFIX@ y"));
        assertTrue(SkripAlatWeb.masihAdaPenanda("x @SUB@ y"));
        assertFalse(SkripAlatWeb.masihAdaPenanda("tidak ada"));
    }

    public void testKonfigurasi() {
        assertEquals("# TERMUX DTP: ditulis aplikasi dari Pengaturan -> Alat Web. Jangan diedit.\nBUKA_LANGSUNG=1\n",
            SkripAlatWeb.konfigurasi(true));
        assertTrue(SkripAlatWeb.konfigurasi(false).endsWith("BUKA_LANGSUNG=0\n"));
        // Skrip mencari baris persis "BUKA_LANGSUNG=1": komentar tidak boleh memuat baris itu.
        for (String baris : SkripAlatWeb.konfigurasi(false).split("\n")) {
            assertFalse("BUKA_LANGSUNG=1".equals(baris));
        }
    }

    public void testAliasUnikDanBernamaBenar() {
        Set<String> nama = new HashSet<>();
        Set<String> sub = new HashSet<>();
        for (String[] a : SkripAlatWeb.ALIAS) {
            assertEquals(2, a.length);
            assertTrue(a[0].startsWith("destian-"));
            assertTrue(nama.add(a[0]));
            assertTrue(sub.add(a[1]));
            assertFalse(SkripAlatWeb.NAMA_UTAMA.equals(a[0]));
        }
        assertEquals(4, SkripAlatWeb.ALIAS.length);
    }

    public void testTemplatNyataSelarasDenganKelas() throws Exception {
        String utama = raw("dtp_alat.sh");
        assertTrue(utama.startsWith("#!@PREFIX@/bin/bash\n"));
        assertFalse(SkripAlatWeb.masihAdaPenanda(SkripAlatWeb.isi(utama, "/p", null)));
        // Nama berkas konfigurasi yang ditulis Java harus sama dengan yang dibaca skrip.
        assertTrue(utama.contains("$PREFIX/etc/" + SkripAlatWeb.NAMA_FOLDER_KONFIGURASI + "/" + SkripAlatWeb.NAMA_KONFIGURASI));
        assertTrue(utama.contains("BUKA_LANGSUNG=1"));

        String alias = raw("dtp_alias.sh");
        for (String[] a : SkripAlatWeb.ALIAS) {
            String isi = SkripAlatWeb.isi(alias, "/p", a[1]);
            assertFalse(SkripAlatWeb.masihAdaPenanda(isi));
            assertTrue(isi.contains("exec \"/p/bin/" + SkripAlatWeb.NAMA_UTAMA + "\" " + a[1] + " \"$@\""));
            // Subperintah yang dipanggil alias harus dikenal skrip utama.
            assertTrue(a[1], utama.contains("\n    " + a[1] + ")") || utama.contains("\n    " + a[1] + "|"));
        }

        String profil = raw("dtp_profile.sh");
        assertFalse(SkripAlatWeb.masihAdaPenanda(SkripAlatWeb.isi(profil, "/p", null)));
        assertTrue(profil.contains("/etc/" + SkripAlatWeb.NAMA_FOLDER_KONFIGURASI + "/" + SkripAlatWeb.NAMA_KONFIGURASI));
        assertTrue(profil.contains("destian-open"));
    }

    public void testTemplatTanpaCRLF() throws Exception {
        for (String n : new String[] {"dtp_alat.sh", "dtp_alias.sh", "dtp_profile.sh"}) {
            assertFalse(n, raw(n).contains("\r"));
        }
    }

}
