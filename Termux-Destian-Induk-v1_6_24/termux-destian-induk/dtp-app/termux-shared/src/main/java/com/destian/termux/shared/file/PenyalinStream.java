package com.destian.termux.shared.file;

import androidx.annotation.NonNull;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * Penyalin stream dengan penyangga ADAPTIF (v1.0.3): mulai {@link #UKURAN_AWAL}, digandakan bila satu
 * bacaan memenuhi penyangga, sampai batas {@link #UKURAN_MAKS} (1024 KB). Berkas kecil tidak membuat
 * alokasi 1 MiB; berkas besar mendapat penyangga besar. Isi disalin streaming (tidak pernah memuat
 * seluruh berkas ke RAM), dan instance bisa dipakai ulang (mis. untuk banyak entri zip) agar penyangga
 * yang sudah besar tidak dialokasikan lagi.
 * <p>
 * Tidak thread-safe: satu instance dipakai satu thread pada satu waktu.
 */
public final class PenyalinStream {

    public static final int UKURAN_AWAL = 32 * 1024;
    public static final int UKURAN_MAKS = 1024 * 1024;

    private final int mMaks;
    private byte[] mBuffer;

    public PenyalinStream() {
        this(UKURAN_AWAL, UKURAN_MAKS);
    }

    public PenyalinStream(int awal, int maks) {
        if (awal <= 0) throw new IllegalArgumentException("awal <= 0");
        if (maks < awal) throw new IllegalArgumentException("maks < awal");
        mMaks = maks;
        mBuffer = new byte[awal];
    }

    /** Ukuran penyangga saat ini (untuk uji dan diagnosis). */
    public int ukuranSekarang() {
        return mBuffer.length;
    }

    /**
     * Menyalin seluruh isi {@code in} ke {@code out}. TIDAK menutup stream dan TIDAK flush; pemanggil
     * yang mengurus (try-with-resources).
     *
     * @return jumlah byte yang disalin (0 untuk stream kosong).
     * @throws IOException bila baca atau tulis gagal (disk penuh, izin ditolak, stream terputus, dst.);
     *                     pemanggil bertanggung jawab membersihkan hasil yang setengah jadi.
     */
    public long salin(@NonNull InputStream in, @NonNull OutputStream out) throws IOException {
        long total = 0;
        int n;
        while ((n = in.read(mBuffer)) != -1) {
            if (n == 0) continue;
            out.write(mBuffer, 0, n);
            total += n;
            if (n == mBuffer.length && mBuffer.length < mMaks) {
                mBuffer = new byte[(int) Math.min(2L * mBuffer.length, mMaks)];
            }
        }
        return total;
    }
}
