package com.destian.termux.app.kinerja;

import android.content.Context;
import android.content.SharedPreferences;

import androidx.annotation.NonNull;
import androidx.preference.PreferenceManager;

import com.destian.termux.R;
import com.destian.termux.shared.logger.Logger;
import com.destian.termux.shared.termux.TermuxConstants;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

/**
 * Memasang dua berkas kecil di dalam prefix Termux (v7.6):
 *
 * 1. {@code $PREFIX/etc/apt/apt.conf.d/99-destian-cepat}: percobaan ulang dan batas waktu apt,
 *    supaya {@code pkg update/install} di koneksi tidak stabil lebih jarang gagal.
 * 2. {@code $PREFIX/bin/destian-kecepatan}: perintah untuk mengukur koneksi dari dalam Termux.
 *
 * Penting: ini TIDAK menaikkan kecepatan dasar internet (itu ditentukan operator, sinyal, dan
 * server). Bootstrap resmi tidak diubah, jadi verifikasi checksum bootstrap tetap utuh.
 *
 * Aman dipanggil berkali-kali: berkas hanya ditulis ulang jika isinya berbeda. Jika prefix belum
 * ada (bootstrap belum selesai), tidak melakukan apa-apa dan akan dicoba lagi pada pemanggilan
 * berikutnya.
 */
public final class PercepatJaringan {

    /** Kunci SharedPreferences bawaan. Harus sama dengan app:key di kinerja_preferences.xml. */
    public static final String KUNCI_PREFERENSI = "kinerja_jaringan_cepat";

    private static final String LOG_TAG = "PercepatJaringan";
    private static final String NAMA_BERKAS_APT = "99-destian-cepat";
    private static final String NAMA_SKRIP = "destian-kecepatan";

    private static final Object KUNCI = new Object();

    private PercepatJaringan() {}

    public static boolean aktifDariPreferensi(@NonNull Context context) {
        SharedPreferences preferensi = PreferenceManager.getDefaultSharedPreferences(context);
        return preferensi.getBoolean(KUNCI_PREFERENSI, true);
    }

    /** Terapkan sesuai pilihan yang tersimpan. */
    public static void terapkanDiLatarBelakang(@NonNull Context context) {
        terapkanDiLatarBelakang(context, aktifDariPreferensi(context));
    }

    /** Terapkan dengan nilai eksplisit (mis. dari listener sakelar yang nilainya belum tersimpan). */
    public static void terapkanDiLatarBelakang(@NonNull Context context, final boolean aktif) {
        final Context appContext = context.getApplicationContext();
        new Thread(() -> {
            synchronized (KUNCI) {
                try {
                    terapkan(appContext, aktif);
                } catch (Exception e) {
                    Logger.logStackTraceWithMessage(LOG_TAG, "Gagal memasang konfigurasi jaringan", e);
                }
            }
        }, "PercepatJaringan").start();
    }

    private static void terapkan(@NonNull Context context, boolean aktif) throws IOException {
        final File direktoriApt = new File(TermuxConstants.TERMUX_ETC_PREFIX_DIR_PATH, "apt");
        if (!direktoriApt.isDirectory()) return; // bootstrap belum selesai

        final File berkasApt = new File(direktoriApt, "apt.conf.d/" + NAMA_BERKAS_APT);
        if (aktif) {
            tulisJikaBerbeda(berkasApt, bacaRaw(context, R.raw.destian_apt_cepat), direktoriApt, false);
        } else if (berkasApt.exists() && !berkasApt.delete()) {
            Logger.logWarn(LOG_TAG, "Tidak bisa menghapus " + berkasApt.getAbsolutePath());
        }

        final File direktoriBin = TermuxConstants.TERMUX_BIN_PREFIX_DIR;
        if (direktoriBin.isDirectory()) {
            tulisJikaBerbeda(new File(direktoriBin, NAMA_SKRIP), bacaRaw(context, R.raw.destian_kecepatan), direktoriBin, true);
        }
    }

    /**
     * Tulis {@code isi} ke {@code target} hanya jika berbeda. Ditulis lewat berkas sementara di
     * {@code direktoriSementara} (satu filesystem dengan target) lalu di-rename, supaya apt tidak
     * pernah membaca berkas setengah jadi.
     */
    private static void tulisJikaBerbeda(@NonNull File target, @NonNull byte[] isi,
                                         @NonNull File direktoriSementara, boolean eksekusi) throws IOException {
        if (target.isFile() && Arrays.equals(bacaBerkas(target), isi)) {
            if (eksekusi && !target.canExecute()) target.setExecutable(true, false);
            return;
        }

        final File induk = target.getParentFile();
        if (induk != null && !induk.isDirectory() && !induk.mkdirs()) {
            throw new IOException("Tidak bisa membuat direktori " + induk.getAbsolutePath());
        }

        final File sementara = new File(direktoriSementara, ".destian-" + target.getName() + ".tmp");
        try (FileOutputStream keluar = new FileOutputStream(sementara)) {
            keluar.write(isi);
        }
        if (eksekusi) sementara.setExecutable(true, false);

        if (!sementara.renameTo(target)) {
            //noinspection ResultOfMethodCallIgnored
            sementara.delete();
            throw new IOException("Tidak bisa memindahkan berkas ke " + target.getAbsolutePath());
        }
    }

    @NonNull
    private static byte[] bacaRaw(@NonNull Context context, int idRaw) throws IOException {
        try (InputStream masuk = context.getResources().openRawResource(idRaw)) {
            return bacaSemua(masuk);
        }
    }

    @NonNull
    private static byte[] bacaBerkas(@NonNull File berkas) throws IOException {
        try (InputStream masuk = new FileInputStream(berkas)) {
            return bacaSemua(masuk);
        }
    }

    @NonNull
    private static byte[] bacaSemua(@NonNull InputStream masuk) throws IOException {
        final ByteArrayOutputStream keluar = new ByteArrayOutputStream();
        final byte[] penyangga = new byte[8192];
        int terbaca;
        while ((terbaca = masuk.read(penyangga)) != -1) keluar.write(penyangga, 0, terbaca);
        return keluar.toByteArray();
    }

}
