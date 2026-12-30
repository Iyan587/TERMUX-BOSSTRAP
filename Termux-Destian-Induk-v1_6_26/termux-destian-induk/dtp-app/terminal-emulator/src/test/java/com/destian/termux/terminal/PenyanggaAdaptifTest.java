package com.destian.termux.terminal;

import junit.framework.TestCase;

public class PenyanggaAdaptifTest extends TestCase {

    private static final int MAKS = 1024 * 1024;

    public void testMembesarBertahapSampaiMaksimumLaluBerhenti() {
        PenyanggaAdaptif p = new PenyanggaAdaptif(16 * 1024, MAKS);
        assertEquals(16 * 1024, p.data().length);
        int ukuran = 16 * 1024;
        int langkah = 0;
        while (ukuran < MAKS) {
            byte[] b = p.sesuaikan(p.data().length); // bacaan memenuhi penyangga
            assertEquals(ukuran * 2, b.length);
            ukuran = b.length;
            langkah++;
        }
        assertEquals(6, langkah); // 16 -> 32 -> 64 -> 128 -> 256 -> 512 -> 1024 KB
        assertEquals(MAKS, p.sesuaikan(MAKS).length); // tidak melewati maksimum
    }

    public void testTidakMembesarUntukBacaanKecil() {
        PenyanggaAdaptif p = new PenyanggaAdaptif(4 * 1024, MAKS);
        for (int i = 0; i < 1000; i++) assertEquals(4 * 1024, p.sesuaikan(100).length);
    }

    public void testMenyusutSetelahBanyakBacaanKecil() {
        PenyanggaAdaptif p = new PenyanggaAdaptif(4 * 1024, MAKS);
        while (p.data().length < 64 * 1024) p.sesuaikan(p.data().length);
        assertEquals(64 * 1024, p.data().length);
        for (int i = 0; i < PenyanggaAdaptif.AMBANG_SEPI - 1; i++) assertEquals(64 * 1024, p.sesuaikan(10).length);
        assertEquals(32 * 1024, p.sesuaikan(10).length);
        for (int i = 0; i < 100000 && p.data().length > 4 * 1024; i++) p.sesuaikan(10);
        assertEquals(4 * 1024, p.data().length);
    }

    public void testBacaanSedangMenyetelUlangPenghitungSepi() {
        PenyanggaAdaptif p = new PenyanggaAdaptif(4 * 1024, MAKS);
        while (p.data().length < 64 * 1024) p.sesuaikan(p.data().length);
        for (int ulang = 0; ulang < 10; ulang++) {
            for (int i = 0; i < PenyanggaAdaptif.AMBANG_SEPI - 1; i++) p.sesuaikan(10);
            p.sesuaikan(40 * 1024); // bukan sepi (> 1/8) dan tidak penuh
            assertEquals(64 * 1024, p.data().length);
        }
    }

    public void testTurunkanMembelahDuaSampaiBatasAwal() {
        PenyanggaAdaptif p = new PenyanggaAdaptif(16 * 1024, MAKS);
        while (p.data().length < MAKS) p.sesuaikan(p.data().length);
        assertEquals(512 * 1024, p.turunkan().length);
        for (int i = 0; i < 20; i++) p.turunkan();
        assertEquals(16 * 1024, p.data().length);
    }
}
