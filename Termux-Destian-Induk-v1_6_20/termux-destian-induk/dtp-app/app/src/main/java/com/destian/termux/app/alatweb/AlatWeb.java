package com.destian.termux.app.alatweb;

import android.content.Context;
import android.content.SharedPreferences;

import androidx.annotation.NonNull;
import androidx.preference.PreferenceManager;

import com.destian.termux.R;
import com.destian.termux.shared.logger.Logger;
import com.destian.termux.shared.termux.TermuxConstants;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/**
 * Alat Web (v1.5.0): perintah terminal ala Cloud Shell untuk membuka tautan, mengunduh berkas ke
 * HP, pratinjau port, dan terminal web. Rinciannya ada di {@code docs/ALAT-WEB.md}.
 *
 * Kelas ini memasang di dalam prefix Termux:
 * <ul>
 *   <li>{@code $PREFIX/bin/dtp} (skrip utama) dan singkatan {@code destian-open},
 *       {@code destian-download}, {@code destian-preview}, {@code destian-web};</li>
 *   <li>{@code $PREFIX/etc/destian/alat-web.conf}: sakelar "Buka tautan langsung" yang dibaca skrip
 *       setiap kali dijalankan (jadi perubahan di Pengaturan langsung berlaku);</li>
 *   <li>{@code $PREFIX/etc/profile.d/dtp-alat.sh}: mengatur {@code BROWSER=destian-open} di sesi
 *       BARU bila sakelar aktif dan pengguna belum mengatur BROWSER sendiri.</li>
 * </ul>
 *
 * Bootstrap tidak diubah. Aman dipanggil berkali-kali: berkas hanya ditulis ulang bila isinya
 * berbeda. Bila prefix belum ada (bootstrap belum selesai), tidak melakukan apa-apa dan akan dicoba
 * lagi pada pemanggilan berikutnya.
 */
public final class AlatWeb {

    /** Harus sama dengan app:key di alat_web_preferences.xml. */
    public static final String KUNCI_BUKA_LANGSUNG = "alat_web_buka_langsung";
    /** Harus sama dengan app:key di alat_web_preferences.xml. */
    public static final String KUNCI_KETUK_TAUTAN = "alat_web_ketuk_tautan";

    private static final String LOG_TAG = "AlatWeb";
    private static final Object KUNCI = new Object();

    private AlatWeb() {}

    /** Sakelar "Buka tautan langsung" (bawaan: mati). */
    public static boolean bukaLangsungAktif(@NonNull Context context) {
        final SharedPreferences preferensi = PreferenceManager.getDefaultSharedPreferences(context);
        return preferensi.getBoolean(KUNCI_BUKA_LANGSUNG, false);
    }

    /** Sakelar "Ketuk tautan di terminal untuk membuka" (bawaan: mati). */
    public static boolean ketukTautanAktif(@NonNull Context context) {
        final SharedPreferences preferensi = PreferenceManager.getDefaultSharedPreferences(context);
        return preferensi.getBoolean(KUNCI_KETUK_TAUTAN, false);
    }

    /** Terapkan sesuai pilihan yang tersimpan. */
    public static void terapkanDiLatarBelakang(@NonNull Context context) {
        terapkanDiLatarBelakang(context, bukaLangsungAktif(context));
    }

    /** Terapkan dengan nilai eksplisit (mis. dari listener sakelar yang nilainya belum tersimpan). */
    public static void terapkanDiLatarBelakang(@NonNull Context context, final boolean bukaLangsung) {
        final Context appContext = context.getApplicationContext();
        new Thread(() -> {
            synchronized (KUNCI) {
                try {
                    terapkan(appContext, bukaLangsung);
                } catch (Exception e) {
                    Logger.logStackTraceWithMessage(LOG_TAG, "Gagal memasang Alat Web", e);
                }
            }
        }, "AlatWeb").start();
    }

    private static void terapkan(@NonNull Context context, boolean bukaLangsung) throws IOException {
        final File folderBin = TermuxConstants.TERMUX_BIN_PREFIX_DIR;
        if (!folderBin.isDirectory()) return; // bootstrap belum selesai

        final String prefix = TermuxConstants.TERMUX_PREFIX_DIR_PATH;

        // Tiap langkah berdiri sendiri: gagal di satu berkas tidak membatalkan yang lain.
        tulisAman(new File(folderBin, SkripAlatWeb.NAMA_UTAMA),
            SkripAlatWeb.isi(bacaRaw(context, R.raw.dtp_alat), prefix, null), true);

        final String templatAlias = bacaRaw(context, R.raw.dtp_alias);
        for (String[] alias : SkripAlatWeb.ALIAS) {
            tulisAman(new File(folderBin, alias[0]), SkripAlatWeb.isi(templatAlias, prefix, alias[1]), true);
        }

        final File folderKonfigurasi = new File(TermuxConstants.TERMUX_ETC_PREFIX_DIR_PATH, SkripAlatWeb.NAMA_FOLDER_KONFIGURASI);
        tulisAman(new File(folderKonfigurasi, SkripAlatWeb.NAMA_KONFIGURASI), SkripAlatWeb.konfigurasi(bukaLangsung), false);

        final File folderProfil = new File(TermuxConstants.TERMUX_ETC_PREFIX_DIR_PATH, "profile.d");
        tulisAman(new File(folderProfil, SkripAlatWeb.NAMA_PROFIL),
            SkripAlatWeb.isi(bacaRaw(context, R.raw.dtp_profile), prefix, null), false);
    }

    private static void tulisAman(@NonNull File target, @NonNull String isi, boolean eksekusi) {
        if (SkripAlatWeb.masihAdaPenanda(isi)) {
            Logger.logError(LOG_TAG, "Penanda templat belum terganti, " + target.getName() + " tidak dipasang");
            return;
        }
        try {
            PemasangBerkas.tulisJikaBerbeda(target, isi.getBytes(StandardCharsets.UTF_8), eksekusi);
        } catch (IOException e) {
            Logger.logStackTraceWithMessage(LOG_TAG, "Gagal menulis " + target.getAbsolutePath(), e);
        }
    }

    @NonNull
    private static String bacaRaw(@NonNull Context context, int idRaw) throws IOException {
        try (InputStream masuk = context.getResources().openRawResource(idRaw)) {
            return new String(PemasangBerkas.bacaSemua(masuk), StandardCharsets.UTF_8);
        }
    }

}
