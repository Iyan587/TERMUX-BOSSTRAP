package com.destian.termux.app.terminal;

import junit.framework.TestCase;

import java.util.TimeZone;

public class KeteranganWaktuSesiTest extends TestCase {

    private static final TimeZone WIB = TimeZone.getTimeZone("GMT+07:00");

    public void testTanggalJamBerbahasaIndonesia() {
        // 14 Des 2026 12:41:00 UTC = 19:41 WIB, hari Senin.
        assertEquals("Sen, 14 Des 2026 \u00B7 19:41", KeteranganWaktuSesi.tanggalJam(1797252060000L, WIB));
    }

    public void testLewatTengahMalamGantiTahun() {
        // 31 Des 2026 17:00:00 UTC = 1 Jan 2027 00:00 WIB.
        assertEquals("Jum, 1 Jan 2027 \u00B7 00:00", KeteranganWaktuSesi.tanggalJam(1798736400000L, WIB));
    }

    public void testLamaSesi() {
        assertEquals("00:00:00", KeteranganWaktuSesi.lama(-5000L));
        assertEquals("00:00:59", KeteranganWaktuSesi.lama(59999L));
        assertEquals("01:02:03", KeteranganWaktuSesi.lama(3723000L));
        assertEquals("2 hari 03:00:05", KeteranganWaktuSesi.lama((2 * 86400L + 3 * 3600L + 5) * 1000L));
    }
}
