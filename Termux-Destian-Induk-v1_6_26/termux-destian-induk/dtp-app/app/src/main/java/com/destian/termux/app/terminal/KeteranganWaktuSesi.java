package com.destian.termux.app.terminal;

import java.util.Calendar;
import java.util.GregorianCalendar;
import java.util.Locale;
import java.util.TimeZone;

/**
 * v1.6.3: teks tanggal, jam, dan lama sesi untuk daftar sesi.
 *
 * <p>Nama hari/bulan ditulis sendiri (bukan lewat Locale HP) supaya selalu berbahasa Indonesia, sama seperti
 * antarmuka lain di aplikasi ini, walaupun bahasa HP bukan Indonesia. Kalender selalu Gregorian supaya tahun
 * tidak berubah menjadi tahun Buddha/Jepang pada HP dengan pengaturan wilayah tertentu.</p>
 */
public final class KeteranganWaktuSesi {

    private static final String[] HARI = {"Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"};
    private static final String[] BULAN = {"Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
        "Jul", "Agu", "Sep", "Okt", "Nov", "Des"};

    private KeteranganWaktuSesi() {}

    /** Contoh: {@code Sen, 14 Des 2026 \u00B7 19:41}. */
    public static String tanggalJam(long waktuMs, TimeZone zona) {
        final Calendar k = new GregorianCalendar(zona, Locale.ROOT);
        k.setTimeInMillis(waktuMs);
        return String.format(Locale.ROOT, "%s, %d %s %d \u00B7 %02d:%02d",
            HARI[k.get(Calendar.DAY_OF_WEEK) - Calendar.SUNDAY],
            k.get(Calendar.DAY_OF_MONTH), BULAN[k.get(Calendar.MONTH)], k.get(Calendar.YEAR),
            k.get(Calendar.HOUR_OF_DAY), k.get(Calendar.MINUTE));
    }

    /** Contoh: {@code 00:12:05}, atau {@code 2 hari 03:12:05}. Nilai negatif dianggap nol. */
    public static String lama(long lamaMs) {
        final long detik = Math.max(0L, lamaMs) / 1000L;
        final long hari = detik / 86400L;
        final String jam = String.format(Locale.ROOT, "%02d:%02d:%02d",
            (detik % 86400L) / 3600L, (detik % 3600L) / 60L, detik % 60L);
        return hari > 0 ? hari + " hari " + jam : jam;
    }
}
