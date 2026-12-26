package com.destian.termux.terminal;

/**
 * A circular byte buffer allowing one producer and one consumer thread.
 * <p>
 * v1.0.3: kapasitas ADAPTIF. Antrean dimulai kecil ({@code kapasitasAwal}) dan membesar dua kali lipat
 * (atau sebesar yang dibutuhkan) sampai batas {@code kapasitasMaks} (target 1024 KB) hanya bila data
 * benar-benar menumpuk. Setelah beban reda dan antrean berulang kali kosong, kapasitas disusutkan
 * setengah demi setengah sampai kembali ke {@code kapasitasAwal}, sehingga sesi yang hanya menampilkan
 * prompt tidak menahan 1 MiB RAM.
 * <p>
 * Yang TIDAK berubah: urutan byte dijaga persis (FIFO), tidak ada byte hilang atau ganda, dan
 * backpressure tetap ada: bila antrean sudah penuh pada kapasitas maksimum, penulis menunggu sampai
 * pembaca mengambil data.
 */
final class ByteQueue {

    /** Jumlah pengosongan "sepi" berturut-turut sebelum kapasitas disusutkan setengahnya. */
    static final int AMBANG_KOSONG_SEPI = 16;

    private byte[] mBuffer;
    private final int mKapasitasAwal;
    private final int mKapasitasMaks;
    private int mHead;
    private int mStoredBytes;
    private boolean mOpen = true;

    /** Puncak isi antrean sejak pengosongan terakhir (untuk keputusan menyusutkan). */
    private int mPuncak;
    /** Jumlah pengosongan berturut-turut dengan puncak <= seperempat kapasitas. */
    private int mKosongSepi;

    /** Antrean berkapasitas tetap (perilaku lama). */
    public ByteQueue(int size) {
        this(size, size);
    }

    /**
     * Antrean adaptif.
     *
     * @param kapasitasAwal kapasitas awal dan batas bawah penyusutan, harus &gt; 0.
     * @param kapasitasMaks kapasitas maksimum (backpressure berlaku di sini), harus &gt;= kapasitasAwal.
     */
    public ByteQueue(int kapasitasAwal, int kapasitasMaks) {
        if (kapasitasAwal <= 0) throw new IllegalArgumentException("kapasitasAwal <= 0");
        if (kapasitasMaks < kapasitasAwal) throw new IllegalArgumentException("kapasitasMaks < kapasitasAwal");
        mKapasitasAwal = kapasitasAwal;
        mKapasitasMaks = kapasitasMaks;
        mBuffer = new byte[kapasitasAwal];
    }

    /** Kapasitas array saat ini (berubah bila antrean adaptif). */
    public synchronized int capacity() {
        return mBuffer.length;
    }

    /** Jumlah byte yang sedang menunggu dibaca. */
    public synchronized int size() {
        return mStoredBytes;
    }

    public int maxCapacity() {
        return mKapasitasMaks;
    }

    public synchronized void close() {
        mOpen = false;
        // notifyAll (bukan notify): penulis dan pembaca bisa sama-sama menunggu saat antrean ditutup.
        notifyAll();
    }

    /**
     * Membaca sebanyak-banyaknya {@code buffer.length} byte.
     *
     * @return jumlah byte terbaca; 0 bila kosong dan {@code block == false}; -1 bila antrean ditutup
     * atau thread yang menunggu diinterupsi (status interupsi dipulihkan).
     */
    public synchronized int read(byte[] buffer, boolean block) {
        while (mStoredBytes == 0 && mOpen) {
            if (block) {
                try {
                    wait();
                } catch (InterruptedException e) {
                    // v1.0.3: jangan menelan interupsi (thread bisa tertahan selamanya); pulihkan
                    // status dan keluar seperti antrean tertutup.
                    Thread.currentThread().interrupt();
                    return -1;
                }
            } else {
                return 0;
            }
        }
        if (!mOpen) return -1;

        int totalRead = 0;
        int bufferLength = mBuffer.length;
        boolean wasFull = bufferLength == mStoredBytes;
        int length = buffer.length;
        int offset = 0;
        while (length > 0 && mStoredBytes > 0) {
            int oneRun = Math.min(bufferLength - mHead, mStoredBytes);
            int bytesToCopy = Math.min(length, oneRun);
            System.arraycopy(mBuffer, mHead, buffer, offset, bytesToCopy);
            mHead += bytesToCopy;
            if (mHead >= bufferLength) mHead = 0;
            mStoredBytes -= bytesToCopy;
            length -= bytesToCopy;
            offset += bytesToCopy;
            totalRead += bytesToCopy;
        }
        if (mStoredBytes == 0) {
            mHead = 0; // antrean kosong: mulai dari awal supaya tulisan berikut tidak terbelah
            if (!wasFull) cobaMenyusut();
        }
        if (wasFull) notifyAll();
        return totalRead;
    }

    /**
     * Attempt to write the specified portion of the provided buffer to the queue.
     * <p/>
     * Returns whether the output was totally written, false if it was closed before (or the writing
     * thread was interrupted while waiting for space; its interrupt status is restored).
     */
    public boolean write(byte[] buffer, int offset, int lengthToWrite) {
        if (lengthToWrite + offset > buffer.length) {
            throw new IllegalArgumentException("length + offset > buffer.length");
        } else if (lengthToWrite <= 0) {
            throw new IllegalArgumentException("length <= 0");
        }

        synchronized (this) {
            while (lengthToWrite > 0) {
                // Menunggu HANYA bila penuh pada kapasitas maksimum (backpressure).
                while (mStoredBytes == mBuffer.length && mBuffer.length >= mKapasitasMaks && mOpen) {
                    try {
                        wait();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        return false;
                    }
                }
                if (!mOpen) return false;

                if (lengthToWrite > mBuffer.length - mStoredBytes && mBuffer.length < mKapasitasMaks) {
                    perbesar((long) mStoredBytes + lengthToWrite);
                }

                final boolean wasEmpty = mStoredBytes == 0;
                final int bytesToWriteBeforeWaiting = Math.min(lengthToWrite, mBuffer.length - mStoredBytes);
                salinMasuk(buffer, offset, bytesToWriteBeforeWaiting);
                offset += bytesToWriteBeforeWaiting;
                lengthToWrite -= bytesToWriteBeforeWaiting;
                if (wasEmpty) notifyAll();
            }
        }
        return true;
    }

    /**
     * Menulis TANPA menunggu: menyalin sebanyak yang muat (membesarkan kapasitas sampai batas maksimum
     * bila perlu) lalu langsung kembali. Dipakai jalur input agar thread utama tidak tertahan.
     *
     * @return jumlah byte yang diterima (0 bila penuh pada kapasitas maksimum), atau -1 bila antrean ditutup.
     */
    public synchronized int tryWrite(byte[] buffer, int offset, int length) {
        if (offset < 0 || length < 0 || length + offset > buffer.length) {
            throw new IllegalArgumentException("offset/length di luar buffer");
        }
        if (!mOpen) return -1;
        if (length == 0) return 0;

        if (length > mBuffer.length - mStoredBytes && mBuffer.length < mKapasitasMaks) {
            perbesar((long) mStoredBytes + length);
        }
        final int n = Math.min(length, mBuffer.length - mStoredBytes);
        if (n > 0) {
            final boolean wasEmpty = mStoredBytes == 0;
            salinMasuk(buffer, offset, n);
            if (wasEmpty) notifyAll();
        }
        return n;
    }

    /** Menyalin {@code n} byte ke ekor antrean. Pemanggil menjamin ruang cukup dan memegang kunci. */
    private void salinMasuk(byte[] sumber, int offset, int n) {
        final byte[] buf = mBuffer;
        final int bufferLength = buf.length;
        while (n > 0) {
            int tail = mHead + mStoredBytes;
            int oneRun;
            if (tail >= bufferLength) {
                // Buffer: [.............]
                // ________________H_______T
                // =>
                // Buffer: [.............]
                // ___________T____H
                // onRun= _____----_
                tail = tail - bufferLength;
                oneRun = mHead - tail;
            } else {
                oneRun = bufferLength - tail;
            }
            int bytesToCopy = Math.min(oneRun, n);
            System.arraycopy(sumber, offset, buf, tail, bytesToCopy);
            offset += bytesToCopy;
            n -= bytesToCopy;
            mStoredBytes += bytesToCopy;
        }
        if (mStoredBytes > mPuncak) mPuncak = mStoredBytes;
    }

    /** Membesarkan kapasitas (kelipatan dua, maksimum {@link #mKapasitasMaks}) agar muat {@code dibutuhkan} byte. */
    private void perbesar(long dibutuhkan) {
        long baru = mBuffer.length;
        while (baru < dibutuhkan && baru < mKapasitasMaks) baru = Math.min(baru * 2, (long) mKapasitasMaks);
        if (baru <= mBuffer.length) return;

        final byte[] lama = mBuffer;
        final byte[] besar = new byte[(int) baru];
        // Luruskan isi antrean (urutan FIFO dijaga) ke awal array baru.
        final int bagianPertama = Math.min(mStoredBytes, lama.length - mHead);
        System.arraycopy(lama, mHead, besar, 0, bagianPertama);
        System.arraycopy(lama, 0, besar, bagianPertama, mStoredBytes - bagianPertama);
        mBuffer = besar;
        mHead = 0;
    }

    /** Dipanggil saat antrean baru saja kosong: susutkan setengah bila beban sudah lama rendah. */
    private void cobaMenyusut() {
        if (mBuffer.length <= mKapasitasAwal) {
            mPuncak = 0;
            mKosongSepi = 0;
            return;
        }
        if (mPuncak <= mBuffer.length / 4) mKosongSepi++;
        else mKosongSepi = 0;
        mPuncak = 0;
        if (mKosongSepi >= AMBANG_KOSONG_SEPI) {
            mBuffer = new byte[Math.max(mKapasitasAwal, mBuffer.length / 2)];
            mHead = 0; // antrean kosong, tidak ada yang perlu disalin
            mKosongSepi = 0;
        }
    }
}
