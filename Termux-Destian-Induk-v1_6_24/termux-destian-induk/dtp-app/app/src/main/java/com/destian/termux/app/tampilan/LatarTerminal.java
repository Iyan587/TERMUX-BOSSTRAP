package com.destian.termux.app.tampilan;

import android.content.Context;
import android.content.SharedPreferences;

import androidx.annotation.NonNull;
import androidx.preference.PreferenceManager;

import java.util.Properties;

/**
 * Pilihan latar (warna background) terminal yang bisa dipilih dari Pengaturan -> Tampilan.
 *
 * Setiap pilihan membawa warna latar, warna teks, warna aksen, dan penyesuaian palet ANSI supaya tulisan berwarna (mis. hasil
 * perintah ls) tetap terbaca di atas latar tersebut. Kontras palet diperiksa dengan rumus WCAG:
 * warna utama minimal 3:1 dan teks utama minimal 4,5:1 terhadap latar.
 *
 * Catatan: pilihan {@link #HITAM} sama dengan bawaan Termux, jadi {@link #terapkanKe(Properties)}
 * tidak mengubah apa pun dan file ~/.termux/colors.properties milik pengguna tetap dipakai.
 */
public enum LatarTerminal {

    PUTIH("putih", 0xFFFFFFFF, 0xFF000000, 0xFF1E88E5, new int[][]{
            // Palet gelap supaya terbaca di latar terang.
            {0, 0xFF000000}, {1, 0xFFB71C1C}, {2, 0xFF1B5E20}, {3, 0xFF7A5C00},
            {4, 0xFF0D47A1}, {5, 0xFF880E4F}, {6, 0xFF006064}, {7, 0xFF424242},
            {8, 0xFF616161}, {9, 0xFFD50000}, {10, 0xFF2E7D32}, {11, 0xFF8D6E00},
            {12, 0xFF1565C0}, {13, 0xFFAD1457}, {14, 0xFF00838F}, {15, 0xFF000000}
        }),

    HITAM("hitam", 0xFF000000, 0xFFFFFFFF, 0xFF00E5FF, null),

    HIJAU("hijau", 0xFF1B5E20, 0xFFFFFFFF, 0xFF69F0AE, new int[][]{
            {1, 0xFFFFA2A2}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF93BBFF}, {5, 0xFFEF9CFD}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB0BEC5}, {9, 0xFFFFA199}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF94BCFF}, {13, 0xFFEF9CFD}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    BIRU("biru", 0xFF0D47A1, 0xFFFFFFFF, 0xFF82B1FF, new int[][]{
            {1, 0xFFFF9494}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF84B2FF}, {5, 0xFFEC8CFD}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB0BEC5}, {9, 0xFFFF938A}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF84B3FF}, {13, 0xFFEC8DFC}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    UNGU("ungu", 0xFF4A148C, 0xFFFFFFFF, 0xFFEA80FC, new int[][]{
            {1, 0xFFFF6060}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF5796FF}, {5, 0xFFE45BFC}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB0BEC5}, {9, 0xFFFF8A80}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF82B1FF}, {13, 0xFFEA80FC}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    KUNING("kuning", 0xFFFFF176, 0xFF000000, 0xFFD84315, new int[][]{
            {0, 0xFF000000}, {1, 0xFFB71C1C}, {2, 0xFF1B5E20}, {3, 0xFF5D4037},
            {4, 0xFF0D47A1}, {5, 0xFF880E4F}, {6, 0xFF006064}, {7, 0xFF424242},
            {8, 0xFF616161}, {9, 0xFFD50000}, {10, 0xFF2E7D32}, {11, 0xFF6D4C41},
            {12, 0xFF1565C0}, {13, 0xFFAD1457}, {14, 0xFF00838F}, {15, 0xFF000000}
        }),

    MERAH("merah", 0xFFB71C1C, 0xFFFFFFFF, 0xFFFFAB91, new int[][]{
            {1, 0xFFFFBABA}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFFADCCFF}, {5, 0xFFF3B6FD}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFC1CCD2}, {9, 0xFFFFB9B3}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFFACCCFF}, {13, 0xFFF3B5FD}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    ORANYE("oranye", 0xFFBF360C, 0xFFFFFFFF, 0xFFFFD180, new int[][]{
            {1, 0xFFFFCFCF}, {2, 0xFF75F1B4}, {3, 0xFFFFEA00}, {4, 0xFFC7DCFF}, {5, 0xFFF7CDFE}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFD4DCE0}, {9, 0xFFFFD0CC}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFFC8DDFF}, {13, 0xFFF7CCFE}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    CYAN("cyan", 0xFF006064, 0xFFFFFFFF, 0xFF84FFFF, new int[][]{
            {1, 0xFFFFACAC}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF9EC2FF}, {5, 0xFFF1A7FD}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB5C2C8}, {9, 0xFFFFABA4}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF9BC1FF}, {13, 0xFFF0A4FD}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    MERAH_MUDA("merah_muda", 0xFF880E4F, 0xFFFFFFFF, 0xFFFF80AB, new int[][]{
            {1, 0xFFFF8686}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF78ABFF}, {5, 0xFFEB81FC}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB0BEC5}, {9, 0xFFFF8A80}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF82B1FF}, {13, 0xFFEA80FC}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    ABU_ABU("abu_abu", 0xFF263238, 0xFFECEFF1, 0xFF80CBC4, new int[][]{
            {1, 0xFFFF5252}, {2, 0xFF69F0AE}, {3, 0xFFFFEA00}, {4, 0xFF488CFF}, {5, 0xFFE144FB}, {6, 0xFF18FFFF}, {7, 0xFFEEEEEE}, {8, 0xFFB0BEC5}, {9, 0xFFFF8A80}, {10, 0xFFB9F6CA}, {11, 0xFFFFFF8D}, {12, 0xFF82B1FF}, {13, 0xFFEA80FC}, {14, 0xFF84FFFF}, {15, 0xFFFFFFFF}
        }),

    MATRIX("matrix", 0xFF000000, 0xFF00FF41, 0xFF00FF41, null);

    /** Kunci penyimpanan di SharedPreferences bawaan. Harus sama dengan app:key di tampilan_preferences.xml. */
    public static final String KUNCI_PREFERENSI = "tampilan_latar";

    @NonNull private final String mNilai;
    private final int mWarnaLatar;
    private final int mWarnaTeks;
    private final int mWarnaAksen;
    private final int[][] mPenyesuaianPalet;

    LatarTerminal(@NonNull String nilai, int warnaLatar, int warnaTeks, int warnaAksen, int[][] penyesuaianPalet) {
        mNilai = nilai;
        mWarnaLatar = warnaLatar;
        mWarnaTeks = warnaTeks;
        mWarnaAksen = warnaAksen;
        mPenyesuaianPalet = penyesuaianPalet;
    }

    @NonNull
    public String getNilai() {
        return mNilai;
    }

    public int getWarnaLatar() {
        return mWarnaLatar;
    }

    public int getWarnaTeks() {
        return mWarnaTeks;
    }

    /** Warna aksen tema. */
    public int getWarnaAksen() {
        return mWarnaAksen;
    }

    /** Cari pilihan dari nilai yang disimpan. Nilai tidak dikenal atau kosong -> {@link #HITAM}. */
    @NonNull
    public static LatarTerminal dariNilai(String nilai) {
        if (nilai != null) {
            for (LatarTerminal latar : values()) {
                if (latar.mNilai.equals(nilai)) return latar;
            }
        }
        return HITAM;
    }

    /** Baca pilihan latar yang sedang tersimpan. */
    @NonNull
    public static LatarTerminal dariPreferensi(@NonNull Context context) {
        SharedPreferences preferensi = PreferenceManager.getDefaultSharedPreferences(context);
        return dariNilai(preferensi.getString(KUNCI_PREFERENSI, HITAM.mNilai));
    }

    /**
     * Timpa warna latar, teks, kursor, dan palet ANSI di {@code props} (format colors.properties
     * milik Termux). Tidak melakukan apa-apa untuk {@link #HITAM} (bawaan Termux).
     */
    public void terapkanKe(@NonNull Properties props) {
        if (this == HITAM) return;

        props.setProperty("background", warnaHex(mWarnaLatar));
        props.setProperty("foreground", warnaHex(mWarnaTeks));
        props.setProperty("cursor", warnaHex(mWarnaTeks));

        if (mPenyesuaianPalet != null) {
            for (int[] pasangan : mPenyesuaianPalet) {
                props.setProperty("color" + pasangan[0], warnaHex(pasangan[1]));
            }
        }
    }

    @NonNull
    private static String warnaHex(int argb) {
        return String.format("#%06X", argb & 0xFFFFFF);
    }

}
