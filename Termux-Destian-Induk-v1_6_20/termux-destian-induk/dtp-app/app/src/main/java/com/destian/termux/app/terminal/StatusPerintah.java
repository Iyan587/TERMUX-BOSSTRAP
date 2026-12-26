package com.destian.termux.app.terminal;

import androidx.annotation.Nullable;

import com.destian.termux.terminal.TerminalSession;

import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * v8.8: menentukan apakah sebuah sesi terminal sedang menjalankan perintah (On) atau sedang menunggu
 * di prompt (Off), untuk keterangan di daftar sesi.
 *
 * <p>Caranya: baca {@code /proc/<pid shell>/stat}. Di sana ada {@code pgrp} (grup proses shell) dan
 * {@code tpgid} (grup proses yang sedang memegang terminal di latar depan). Shell interaktif memberi
 * setiap perintah latar depan grup prosesnya sendiri, jadi {@code tpgid != pgrp} berarti ada perintah
 * yang sedang berjalan. Perintah latar belakang ({@code cmd &}) tidak dihitung. Tidak butuh kode native
 * dan tidak mengganggu sesi.</p>
 */
public final class StatusPerintah {

    private StatusPerintah() {}

    /** true bila shell pada sesi ini sedang menjalankan perintah di latar depan. */
    public static boolean sedangBerjalan(@Nullable TerminalSession sesi) {
        if (sesi == null || !sesi.isRunning()) return false;
        final int pid = sesi.getPid();
        if (pid <= 0) return false;
        return perintahDiLatarDepan(bacaStat(pid));
    }

    /** Isi {@code /proc/<pid>/stat}, atau null bila tidak terbaca (proses sudah hilang, dsb.). */
    @Nullable
    static String bacaStat(int pid) {
        try (FileInputStream in = new FileInputStream("/proc/" + pid + "/stat")) {
            final byte[] buf = new byte[1024];
            final int n = in.read(buf);
            return n <= 0 ? null : new String(buf, 0, n, StandardCharsets.ISO_8859_1);
        } catch (IOException | SecurityException e) {
            return null;
        }
    }

    /**
     * Bagian murni (tanpa Android/berkas) supaya bisa diuji. Format stat:
     * {@code pid (comm) state ppid pgrp session tty_nr tpgid ...}. Nama {@code comm} boleh memuat spasi
     * dan tanda kurung, jadi kolom dihitung dari tanda kurung tutup TERAKHIR.
     */
    static boolean perintahDiLatarDepan(@Nullable String stat) {
        if (stat == null) return false;
        final int tutup = stat.lastIndexOf(')');
        if (tutup < 0 || tutup + 2 >= stat.length()) return false;
        final String[] kolom = stat.substring(tutup + 2).trim().split("\\s+");
        // kolom[0]=state [1]=ppid [2]=pgrp [3]=session [4]=tty_nr [5]=tpgid
        if (kolom.length < 6) return false;
        try {
            final int pgrp = Integer.parseInt(kolom[2]);
            final int tpgid = Integer.parseInt(kolom[5]);
            return tpgid > 0 && tpgid != pgrp;
        } catch (NumberFormatException e) {
            return false;
        }
    }
}
