package com.destian.termux.app.alatweb;

import androidx.annotation.NonNull;

/**
 * Isi dan nama berkas Alat Web (v1.5.0). Templat skrip ada di {@code res/raw/dtp_*.sh}; kelas ini
 * hanya mengganti penanda dan menyusun berkas konfigurasi. Murni Java supaya bisa diuji di JVM.
 *
 * Penanda di templat:
 * <ul>
 *   <li>{@code @PREFIX@}: prefix Termux ({@code /data/data/<ID>/files/usr}), supaya skrip tidak
 *       menyimpan ID aplikasi secara tetap.</li>
 *   <li>{@code @SUB@}: subperintah {@code dtp} yang dipanggil singkatan (open, download, ...).</li>
 * </ul>
 */
public final class SkripAlatWeb {

    /** Perintah utama di {@code $PREFIX/bin}. */
    public static final String NAMA_UTAMA = "dtp";

    /** Singkatan di {@code $PREFIX/bin} -> subperintah {@code dtp}. */
    public static final String[][] ALIAS = {
        {"destian-open", "open"},
        {"destian-download", "download"},
        {"destian-preview", "preview"},
        {"destian-web", "web"},
    };

    /** Folder konfigurasi di {@code $PREFIX/etc}. */
    public static final String NAMA_FOLDER_KONFIGURASI = "destian";
    /** Berkas sakelar yang dibaca skrip (baris {@code BUKA_LANGSUNG=1} berarti aktif). */
    public static final String NAMA_KONFIGURASI = "alat-web.conf";
    /** Berkas di {@code $PREFIX/etc/profile.d} yang mengatur {@code BROWSER} di sesi baru. */
    public static final String NAMA_PROFIL = "dtp-alat.sh";

    private static final String PENANDA_PREFIX = "@PREFIX@";
    private static final String PENANDA_SUB = "@SUB@";

    private SkripAlatWeb() {}

    /** Ganti {@code @PREFIX@} (dan {@code @SUB@} bila {@code sub} tidak null) pada templat. */
    @NonNull
    public static String isi(@NonNull String templat, @NonNull String prefix, String sub) {
        String hasil = templat.replace(PENANDA_PREFIX, prefix);
        if (sub != null) hasil = hasil.replace(PENANDA_SUB, sub);
        return hasil;
    }

    /** True bila masih ada penanda yang belum terganti (templat salah atau argumen kurang). */
    public static boolean masihAdaPenanda(@NonNull String teks) {
        return teks.contains(PENANDA_PREFIX) || teks.contains(PENANDA_SUB);
    }

    /** Isi {@code alat-web.conf}. Skrip hanya mencari baris persis {@code BUKA_LANGSUNG=1}. */
    @NonNull
    public static String konfigurasi(boolean bukaLangsung) {
        return "# TERMUX DTP: ditulis aplikasi dari Pengaturan -> Alat Web. Jangan diedit.\n"
            + "BUKA_LANGSUNG=" + (bukaLangsung ? "1" : "0") + "\n";
    }

}
