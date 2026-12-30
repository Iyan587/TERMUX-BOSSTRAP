package com.destian.termux.app.alatweb;

import androidx.annotation.NonNull;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;

/**
 * Menulis berkas kecil di dalam prefix Termux (skrip, konfigurasi) secara atomik: isi ditulis ke
 * berkas sementara tersembunyi di folder yang sama lalu di-rename, jadi pembaca (shell yang sedang
 * memuat {@code profile.d}, perintah yang sedang dijalankan) tidak pernah melihat berkas setengah jadi.
 *
 * Kelas ini murni Java (tanpa Android) supaya bisa diuji di JVM.
 */
public final class PemasangBerkas {

    private PemasangBerkas() {}

    /**
     * Tulis {@code isi} ke {@code target} hanya bila isinya berbeda atau berkas belum ada. Folder
     * induk dibuat bila belum ada. Bit eksekusi dipasang (untuk semua pengguna) bila {@code eksekusi}.
     *
     * @return {@code true} bila berkas ditulis, {@code false} bila isinya sudah sama.
     */
    public static boolean tulisJikaBerbeda(@NonNull File target, @NonNull byte[] isi, boolean eksekusi) throws IOException {
        if (target.isFile() && Arrays.equals(bacaBerkas(target), isi)) {
            if (eksekusi && !target.canExecute()) target.setExecutable(true, false);
            return false;
        }

        final File induk = target.getParentFile();
        if (induk == null) throw new IOException("Target tanpa folder induk: " + target.getPath());
        if (!induk.isDirectory() && !induk.mkdirs() && !induk.isDirectory()) {
            throw new IOException("Tidak bisa membuat folder " + induk.getAbsolutePath());
        }

        final File sementara = new File(induk, ".destian-" + target.getName() + ".tmp");
        try (FileOutputStream keluar = new FileOutputStream(sementara)) {
            keluar.write(isi);
        } catch (IOException e) {
            //noinspection ResultOfMethodCallIgnored
            sementara.delete();
            throw e;
        }
        if (eksekusi) sementara.setExecutable(true, false);

        if (!sementara.renameTo(target)) {
            //noinspection ResultOfMethodCallIgnored
            sementara.delete();
            throw new IOException("Tidak bisa memindahkan berkas ke " + target.getAbsolutePath());
        }
        return true;
    }

    @NonNull
    public static byte[] bacaBerkas(@NonNull File berkas) throws IOException {
        try (InputStream masuk = new FileInputStream(berkas)) {
            return bacaSemua(masuk);
        }
    }

    @NonNull
    public static byte[] bacaSemua(@NonNull InputStream masuk) throws IOException {
        final ByteArrayOutputStream keluar = new ByteArrayOutputStream();
        final byte[] penyangga = new byte[8192];
        int terbaca;
        while ((terbaca = masuk.read(penyangga)) != -1) keluar.write(penyangga, 0, terbaca);
        return keluar.toByteArray();
    }

}
