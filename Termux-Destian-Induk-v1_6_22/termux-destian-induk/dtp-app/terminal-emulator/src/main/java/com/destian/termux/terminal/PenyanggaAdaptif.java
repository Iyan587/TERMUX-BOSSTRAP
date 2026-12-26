package com.destian.termux.terminal;

/**
 * Penyangga byte yang ukurannya menyesuaikan beban, antara {@code awal} dan {@code maks} (target 1024 KB).
 * <p>
 * Aturan (v1.0.3):
 * <ul>
 * <li>Bila satu bacaan MEMENUHI seluruh penyangga, kemungkinan masih ada data: ukuran digandakan
 * (sampai {@code maks}) untuk bacaan berikutnya.</li>
 * <li>Bila {@link #AMBANG_SEPI} bacaan berturut-turut hanya memakai &lt;= 1/8 penyangga, ukuran
 * dibelah dua (sampai {@code awal}) agar RAM kembali saat beban reda.</li>
 * <li>{@link #turunkan()} membelah dua seketika (dipakai bila memproses satu potongan terlalu lama),
 * dan {@link #tahan()} menahan ukuran (dipakai bila pemrosesan sudah mendekati batas waktu).</li>
 * </ul>
 * Satu instance dipakai oleh satu thread saja (tidak thread-safe, sengaja).
 */
final class PenyanggaAdaptif {

    static final int AMBANG_SEPI = 32;

    private final int mAwal;
    private final int mMaks;
    private byte[] mData;
    private int mSepi;

    PenyanggaAdaptif(int awal, int maks) {
        if (awal <= 0) throw new IllegalArgumentException("awal <= 0");
        if (maks < awal) throw new IllegalArgumentException("maks < awal");
        mAwal = awal;
        mMaks = maks;
        mData = new byte[awal];
    }

    /** Array yang dipakai untuk bacaan berikutnya. */
    byte[] data() {
        return mData;
    }

    /**
     * Dipanggil setelah sebuah bacaan sebanyak {@code terbaca} byte ke {@link #data()}.
     *
     * @return array untuk bacaan berikutnya (bisa array baru; isi array lama TIDAK disalin).
     */
    byte[] sesuaikan(int terbaca) {
        if (terbaca >= mData.length) {
            mSepi = 0;
            if (mData.length < mMaks) mData = new byte[(int) Math.min(2L * mData.length, mMaks)];
        } else if (mData.length > mAwal && terbaca <= mData.length / 8) {
            if (++mSepi >= AMBANG_SEPI) {
                mSepi = 0;
                mData = new byte[Math.max(mAwal, mData.length / 2)];
            }
        } else {
            mSepi = 0;
        }
        return mData;
    }

    /** Pertahankan ukuran sekarang (tidak membesar, tidak menyusut); dipakai bila pemrosesan sudah mendekati batas waktu. */
    byte[] tahan() {
        mSepi = 0;
        return mData;
    }

    /** Belah dua ukuran sekarang juga (minimum {@code awal}). */
    byte[] turunkan() {
        mSepi = 0;
        if (mData.length > mAwal) mData = new byte[Math.max(mAwal, mData.length / 2)];
        return mData;
    }
}
