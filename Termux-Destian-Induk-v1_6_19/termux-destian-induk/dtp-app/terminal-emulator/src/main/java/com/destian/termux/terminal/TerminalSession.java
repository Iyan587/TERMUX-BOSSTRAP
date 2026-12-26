package com.destian.termux.terminal;

import android.annotation.SuppressLint;
import android.os.Handler;
import android.os.Message;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;

import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * A terminal session, consisting of a process coupled to a terminal interface.
 * <p>
 * The subprocess will be executed by the constructor, and when the size is made known by a call to
 * {@link #updateSize(int, int, int, int)} terminal emulation will begin and threads will be spawned to handle the subprocess I/O.
 * All terminal emulation and callback methods will be performed on the main thread.
 * <p>
 * The child process may be exited forcefully by using the {@link #finishIfRunning()} method.
 * <p>
 * NOTE: The terminal session may outlive the EmulatorView, so be careful with callbacks!
 */
public final class TerminalSession extends TerminalOutput {

    private static final int MSG_NEW_INPUT = 1;
    private static final int MSG_PROCESS_EXITED = 4;

    /**
     * v1.0.3: target kapasitas I/O besar = 1024 KB (1 MiB). Ini BATAS ATAS, bukan ukuran yang langsung
     * dialokasikan: antrean dan penyangga dimulai kecil dan membesar bertahap hanya bila data menumpuk,
     * lalu menyusut lagi saat sepi (lihat {@link ByteQueue} dan {@link PenyanggaAdaptif}).
     * Riwayat: 4 KB (asli) -> 32 KB (v7.6) -> 64 KB tetap (v7.9) -> adaptif sampai 1024 KB (v1.0.3).
     */
    static final int UKURAN_PENYANGGA_MAKS = 1024 * 1024;
    /** Ukuran awal jalur output (proses -> terminal): antrean, penyangga baca, penyangga terima. */
    static final int UKURAN_AWAL_OUTPUT = 16 * 1024;
    /** Ukuran awal jalur input (terminal -> proses): ketikan kecil, membesar saat paste. */
    static final int UKURAN_AWAL_INPUT = 4 * 1024;
    /** Bila memproses satu potongan output di thread utama lebih lama dari ini, penyangga terima dikecilkan. */
    static final long BATAS_DURASI_PESAN_NS = 12000000L;

    /**
     * v1.4.3: tempel BERTAHAP (baris demi baris) hanya untuk tempel 2..16 baris yang TIDAK memakai bracketed paste,
     * yaitu dialog interaktif (password, pertanyaan ya/tidak, dst.). Lebih dari itu dianggap skrip dan dikirim sekaligus.
     */
    static final int BARIS_TEMPEL_BERTAHAP_MAKS = 16;
    /** Baris berikut dikirim setelah output proses sepi DAN tidak ada tulisan ke proses selama ini. */
    static final long JEDA_TEMPEL_SEPI_MS = 150L;
    /** Batas tunggu per baris; lewat ini baris berikut tetap dikirim (proses sibuk/diam, kernel yang menyangga). */
    static final long JEDA_TEMPEL_MAKS_MS = 1500L;

    /**
     * v1.6.7 (Pengaturan -> Atur Termux): cara teks banyak baris dikirim ke proses.
     * <ul>
     * <li>{@link #MODE_POTONG_OTOMATIS} (bawaan, perilaku 1.4.3): 2..{@value #BARIS_TEMPEL_BERTAHAP_MAKS} baris dipotong per
     * baris dan dikirim bertahap.</li>
     * <li>{@link #MODE_TANPA_POTONG}: tidak ada yang dipotong; seluruh teks SATU tulisan utuh, hanya waktunya yang disesuaikan
     * (lihat {@link #tempelUtuh}).</li>
     * </ul>
     * Statis karena pilihannya berlaku untuk semua sesi, termasuk yang sudah berjalan.
     */
    public static final int MODE_POTONG_OTOMATIS = 0;
    public static final int MODE_TANPA_POTONG = 1;
    private static volatile int sModeKirim = MODE_POTONG_OTOMATIS;

    /** Nilai selain {@link #MODE_TANPA_POTONG} dianggap {@link #MODE_POTONG_OTOMATIS} (bawaan). */
    public static void setModeKirim(int mode) {
        sModeKirim = mode == MODE_TANPA_POTONG ? MODE_TANPA_POTONG : MODE_POTONG_OTOMATIS;
    }

    public static int getModeKirim() {
        return sModeKirim;
    }

    public final String mHandle = UUID.randomUUID().toString();

    /*
     * v1.6.3: waktu sesi untuk daftar sesi. Disimpan di objek sesi (milik TermuxService), bukan di Activity,
     * supaya tidak kembali ke nol saat layar dibuat ulang (ganti tema, rotasi, kembali dari Pengaturan).
     * Dua jam dipakai sengaja: jam dinding untuk TANGGAL yang dibaca pengguna, dan elapsedRealtime untuk LAMA
     * berjalan, karena jam dinding bisa melompat (zona waktu/jam HP diubah) sehingga lamanya jadi salah/minus.
     */
    private final long mWaktuMulaiMs = System.currentTimeMillis();
    private final long mMulaiRealtimeMs = SystemClock.elapsedRealtime();
    /** 0 selama proses masih hidup; diisi sekali saat selesai supaya lamanya berhenti bertambah. */
    private volatile long mSelesaiRealtimeMs = 0L;

    TerminalEmulator mEmulator;

    /**
     * A queue written to from a separate thread when the process outputs, and read by main thread to process by
     * terminal emulator.
     */
    final ByteQueue mProcessToTerminalIOQueue = new ByteQueue(UKURAN_AWAL_OUTPUT, UKURAN_PENYANGGA_MAKS);
    /**
     * A queue written to from the main thread due to user interaction, and read by another thread which forwards by
     * writing to the {@link #mTerminalFileDescriptor}.
     * v1.0.3: adaptif 4 KB -> 1024 KB (aslinya tetap 4 KB). Paste yang tidak muat di antrean tidak
     * memblokir thread utama: sisanya diteruskan thread pengumpan (lihat {@link #kirimKeProses}).
     */
    final ByteQueue mTerminalToProcessIOQueue = new ByteQueue(UKURAN_AWAL_INPUT, UKURAN_PENYANGGA_MAKS);

    /** True selama ada pesan MSG_NEW_INPUT yang sudah dijadwalkan tetapi belum ditangani (penggabungan pesan). */
    private final AtomicBoolean mPesanMasukMenunggu = new AtomicBoolean(false);
    /** Jumlah potongan input besar yang masih menunggu diteruskan pengumpan (>0 = semua tulisan lewat pengumpan agar urutan terjaga). */
    private final AtomicInteger mInputTertunda = new AtomicInteger(0);
    private final Object mKunciPengumpan = new Object();
    /** Satu thread pengumpan per sesi, dibuat hanya saat ada paste yang tidak muat di antrean. */
    private ExecutorService mPengumpanInput;
    /** v1.4.3: waktu (uptimeMillis) output terakhir dari proses; ditulis thread pembaca. */
    private volatile long mOutputTerakhirMs = 0L;
    /** v1.4.3: waktu (uptimeMillis) tulisan terakhir ke proses lewat write() atau tempel bertahap. */
    private volatile long mTulisTerakhirMs = 0L;
    /** v1.4.3: naik setiap Ctrl+C; sisa tempel bertahap yang menunggu giliran dibatalkan bila generasinya berubah. */
    private final AtomicInteger mGenerasiTempel = new AtomicInteger(0);
    /** Buffer to write translate code points into utf8 before writing to mTerminalToProcessIOQueue */
    private final byte[] mUtf8InputBuffer = new byte[5];

    /** Callback which gets notified when a session finishes or changes title. */
    TerminalSessionClient mClient;

    /** The pid of the shell process. 0 if not started and -1 if finished running. */
    int mShellPid;

    /** The exit status of the shell process. Only valid if ${@link #mShellPid} is -1. */
    int mShellExitStatus;

    /**
     * The file descriptor referencing the master half of a pseudo-terminal pair, resulting from calling
     * {@link JNI#createSubprocess(String, String, String[], String[], int[], int, int, int, int)}.
     */
    private int mTerminalFileDescriptor;

    /** Set by the application for user identification of session, not by terminal. */
    public String mSessionName;

    final Handler mMainThreadHandler = new MainThreadHandler();

    private final String mShellPath;
    private final String mCwd;
    private final String[] mArgs;
    private final String[] mEnv;
    private final Integer mTranscriptRows;


    private static final String LOG_TAG = "TerminalSession";

    public TerminalSession(String shellPath, String cwd, String[] args, String[] env, Integer transcriptRows, TerminalSessionClient client) {
        this.mShellPath = shellPath;
        this.mCwd = cwd;
        this.mArgs = args;
        this.mEnv = env;
        this.mTranscriptRows = transcriptRows;
        this.mClient = client;
    }

    /**
     * @param client The {@link TerminalSessionClient} interface implementation to allow
     *               for communication between {@link TerminalSession} and its client.
     */
    public void updateTerminalSessionClient(TerminalSessionClient client) {
        mClient = client;

        if (mEmulator != null)
            mEmulator.updateTerminalSessionClient(client);
    }

    /** Inform the attached pty of the new size and reflow or initialize the emulator. */
    public void updateSize(int columns, int rows, int cellWidthPixels, int cellHeightPixels) {
        if (mEmulator == null) {
            initializeEmulator(columns, rows, cellWidthPixels, cellHeightPixels);
        } else {
            JNI.setPtyWindowSize(mTerminalFileDescriptor, rows, columns, cellWidthPixels, cellHeightPixels);
            mEmulator.resize(columns, rows, cellWidthPixels, cellHeightPixels);
        }
    }

    /** The terminal title as set through escape sequences or null if none set. */
    public String getTitle() {
        return (mEmulator == null) ? null : mEmulator.getTitle();
    }

    /**
     * Set the terminal emulator's window size and start terminal emulation.
     *
     * @param columns The number of columns in the terminal window.
     * @param rows    The number of rows in the terminal window.
     */
    public void initializeEmulator(int columns, int rows, int cellWidthPixels, int cellHeightPixels) {
        mEmulator = new TerminalEmulator(this, columns, rows, cellWidthPixels, cellHeightPixels, mTranscriptRows, mClient);

        int[] processId = new int[1];
        mTerminalFileDescriptor = JNI.createSubprocess(mShellPath, mCwd, mArgs, mEnv, processId, rows, columns, cellWidthPixels, cellHeightPixels);
        mShellPid = processId[0];
        mClient.setTerminalShellPid(this, mShellPid);

        final FileDescriptor terminalFileDescriptorWrapped = wrapFileDescriptor(mTerminalFileDescriptor, mClient);

        new Thread("TermSessionInputReader[pid=" + mShellPid + "]") {
            @Override
            public void run() {
                try (InputStream termIn = new FileInputStream(terminalFileDescriptorWrapped)) {
                    // v1.0.3: penyangga baca adaptif (16 KB -> 1024 KB, hanya membesar bila satu bacaan
                    // memenuhinya). read() tetap mengembalikan data yang ada tanpa menunggu penuh, jadi
                    // output kecil (ketikan, prompt) tidak jadi lebih lambat.
                    final PenyanggaAdaptif penyangga = new PenyanggaAdaptif(UKURAN_AWAL_OUTPUT, UKURAN_PENYANGGA_MAKS);
                    byte[] buffer = penyangga.data();
                    while (true) {
                        int read = termIn.read(buffer);
                        if (read == -1) return;
                        mOutputTerakhirMs = SystemClock.uptimeMillis();
                        if (!mProcessToTerminalIOQueue.write(buffer, 0, read)) return;
                        // Data ditulis SEBELUM bendera diperiksa; handler menurunkan bendera SEBELUM
                        // membaca antrean, jadi data yang tiba kapan pun tetap memicu pembacaan.
                        kirimPesanMasuk();
                        buffer = penyangga.sesuaikan(read);
                    }
                } catch (Exception e) {
                    // Ignore, just shutting down.
                }
            }
        }.start();

        new Thread("TermSessionOutputWriter[pid=" + mShellPid + "]") {
            @Override
            public void run() {
                final PenyanggaAdaptif penyangga = new PenyanggaAdaptif(UKURAN_AWAL_INPUT, UKURAN_PENYANGGA_MAKS);
                byte[] buffer = penyangga.data();
                try (FileOutputStream termOut = new FileOutputStream(terminalFileDescriptorWrapped)) {
                    while (true) {
                        int bytesToWrite = mTerminalToProcessIOQueue.read(buffer, true);
                        if (bytesToWrite == -1) return;
                        termOut.write(buffer, 0, bytesToWrite);
                        buffer = penyangga.sesuaikan(bytesToWrite);
                    }
                } catch (IOException e) {
                    // Ignore.
                }
            }
        }.start();

        new Thread("TermSessionWaiter[pid=" + mShellPid + "]") {
            @Override
            public void run() {
                int processExitCode = JNI.waitFor(mShellPid);
                mMainThreadHandler.sendMessage(mMainThreadHandler.obtainMessage(MSG_PROCESS_EXITED, processExitCode));
            }
        }.start();

    }

    /** Write data to the shell process. */
    @Override
    public void write(byte[] data, int offset, int count) {
        if (mShellPid > 0) {
            // v1.4.3: Ctrl+C membatalkan sisa tempel bertahap yang masih menunggu giliran (urutan: sisa dibuang
            // dulu oleh pengumpan, baru Ctrl+C itu sendiri terkirim).
            if (mInputTertunda.get() > 0 && adaCtrlC(data, offset, count)) mGenerasiTempel.incrementAndGet();
            mTulisTerakhirMs = SystemClock.uptimeMillis();
            kirimKeProses(data, offset, count);
            catatInput(data, offset, count);
        }
    }

    private static boolean adaCtrlC(byte[] data, int offset, int count) {
        for (int i = offset; i < offset + count; i++) if (data[i] == 3) return true;
        return false;
    }

    /**
     * v1.4.3: tempel teks (sudah dinormalkan: baris baru = CR).
     * <ul>
     * <li>Bracketed paste: penanda awal + isi + penanda akhir = SATU tulisan utuh (tidak bisa terpisah atau disisipi).</li>
     * <li>Tanpa bracketed paste dan 2..{@value #BARIS_TEMPEL_BERTAHAP_MAKS} baris (dialog interaktif, mis. password
     * yang diminta dua kali): baris pertama langsung, tiap baris berikut menunggu output proses sepi
     * {@value #JEDA_TEMPEL_SEPI_MS} ms (maksimum {@value #JEDA_TEMPEL_MAKS_MS} ms). Program yang membuang input
     * yang sudah masuk saat mengganti mode terminal (prompt password memakai TCSAFLUSH) tidak lagi kehilangan baris
     * yang datang terlalu cepat. Ctrl+C membatalkan sisanya.</li>
     * <li>Selain itu: satu tulisan, seperti sebelumnya.</li>
     * <li>v1.6.7: bila mode {@link #MODE_TANPA_POTONG} dipilih (Pengaturan -> Atur Termux), poin bertahap di atas TIDAK
     * dipakai: teks banyak baris tetap satu tulisan utuh lewat {@link #tempelUtuh}.</li>
     * </ul>
     * Tidak ada pemotongan isi: setiap byte tetap terkirim, berurutan.
     */
    @Override
    public void tempel(String text, boolean bracketed) {
        if (text == null || text.isEmpty()) return;
        if (bracketed) {
            write("\033[200~" + text + "\033[201~");
            return;
        }
        final List<byte[]> baris = pisahBarisTempel(text);
        if (baris.size() < 2) {
            write(text);
            return;
        }
        if (sModeKirim == MODE_TANPA_POTONG) {
            // v1.6.7: pilihan "Tidak dipotong, menyesuaikan perintah": satu tulisan utuh, waktunya disesuaikan.
            tempelUtuh(text);
            return;
        }
        if (baris.size() > BARIS_TEMPEL_BERTAHAP_MAKS) {
            write(text);
            return;
        }
        if (mShellPid <= 0) return;

        final int generasi = mGenerasiTempel.get();
        final byte[] pertama = baris.get(0);
        mTulisTerakhirMs = SystemClock.uptimeMillis();
        kirimKeProses(pertama, 0, pertama.length);
        catatInput(pertama, 0, pertama.length);
        for (int i = 1; i < baris.size(); i++) {
            final byte[] berikut = baris.get(i);
            mInputTertunda.incrementAndGet();
            try {
                ambilPengumpan().execute(() -> {
                    try {
                        if (tungguGiliranTempel(generasi)) {
                            mTulisTerakhirMs = SystemClock.uptimeMillis();
                            mTerminalToProcessIOQueue.write(berikut, 0, berikut.length);
                        }
                    } finally {
                        mInputTertunda.decrementAndGet();
                    }
                });
            } catch (RejectedExecutionException e) {
                // Sesi sudah selesai: tidak ada proses yang menerima input lagi.
                mInputTertunda.decrementAndGet();
                return;
            }
        }
    }

    /**
     * v1.6.7: mode {@link #MODE_TANPA_POTONG}. Isi TIDAK dipotong dan TIDAK dibagi per baris: seluruh teks satu tulisan utuh.
     * Yang disesuaikan hanya WAKTU. Bila proses baru saja mengeluarkan output atau baru menerima tulisan (prompt belum selesai
     * tergambar, atau program sedang mengganti mode terminal sehingga input yang sudah masuk dibuang), tulisan menunggu
     * output sepi {@value #JEDA_TEMPEL_SEPI_MS} ms (maksimum {@value #JEDA_TEMPEL_MAKS_MS} ms) lalu dikirim sekaligus.
     * Bila sudah sepi, langsung dikirim. Ctrl+C membatalkan tulisan yang masih menunggu.
     */
    private void tempelUtuh(String text) {
        if (mShellPid <= 0) return;
        final byte[] semua = text.getBytes(StandardCharsets.UTF_8);
        final long acuan = Math.max(mOutputTerakhirMs, mTulisTerakhirMs);
        if (mInputTertunda.get() == 0 && SystemClock.uptimeMillis() - acuan >= JEDA_TEMPEL_SEPI_MS) {
            write(semua, 0, semua.length);
            return;
        }
        final int generasi = mGenerasiTempel.get();
        mInputTertunda.incrementAndGet();
        try {
            ambilPengumpan().execute(() -> {
                try {
                    if (tungguGiliranTempel(generasi)) {
                        mTulisTerakhirMs = SystemClock.uptimeMillis();
                        mTerminalToProcessIOQueue.write(semua, 0, semua.length);
                    }
                } finally {
                    mInputTertunda.decrementAndGet();
                }
            });
        } catch (RejectedExecutionException e) {
            // Sesi sudah selesai: tidak ada proses yang menerima input lagi.
            mInputTertunda.decrementAndGet();
        }
    }

    /**
     * v1.6.7: dipakai kolom ketik bar bawah (tombol kirim biru dan tombol kirim papan ketik) untuk teks yang memuat baris
     * baru. Dinormalkan sama seperti {@link TerminalEmulator#paste(String)}: ESC dan kode C1 dibuang, baris baru = CR. Tanpa
     * penanda bracketed paste supaya perilakunya tetap seperti mengetik. Selanjutnya mengikuti mode pilihan lewat
     * {@link #tempel(String, boolean)}.
     */
    public void kirimTeksBanyakBaris(String text) {
        if (text == null || text.isEmpty()) return;
        tempel(text.replaceAll("(\u001B|[\u0080-\u009F])", "").replaceAll("\r?\n", "\r"), false);
    }

    /** Memecah di tiap CR (CR ikut di barisnya). Berhenti lebih awal bila barisnya sudah melebihi batas bertahap. */
    static List<byte[]> pisahBarisTempel(String text) {
        final List<byte[]> hasil = new ArrayList<>();
        final int n = text.length();
        int mulai = 0;
        for (int i = 0; i < n; i++) {
            if (text.charAt(i) == '\r') {
                hasil.add(text.substring(mulai, i + 1).getBytes(StandardCharsets.UTF_8));
                mulai = i + 1;
                if (hasil.size() > BARIS_TEMPEL_BERTAHAP_MAKS) return hasil;
            }
        }
        if (mulai < n) hasil.add(text.substring(mulai).getBytes(StandardCharsets.UTF_8));
        return hasil;
    }

    /**
     * Berjalan di thread pengumpan. @return true bila baris boleh dikirim sekarang, false bila dibatalkan
     * (Ctrl+C, sesi selesai, atau thread diinterupsi).
     */
    private boolean tungguGiliranTempel(int generasi) {
        final long mulai = SystemClock.uptimeMillis();
        while (true) {
            if (mGenerasiTempel.get() != generasi || mShellPid <= 0) return false;
            final long sekarang = SystemClock.uptimeMillis();
            final long acuan = Math.max(mOutputTerakhirMs, mTulisTerakhirMs);
            if (sekarang - acuan >= JEDA_TEMPEL_SEPI_MS || sekarang - mulai >= JEDA_TEMPEL_MAKS_MS) return true;
            try {
                Thread.sleep(10L);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return false;
            }
        }
    }

    /**
     * v1.0.3: kirim input ke proses TANPA memblokir thread utama dan TANPA mengubah urutan byte.
     * <ol>
     * <li>Selama tidak ada sisa paste yang tertunda, tulis langsung ke antrean (non-blocking, antrean
     * membesar sampai 1024 KB bila perlu).</li>
     * <li>Bila sebagian tidak muat (paste lebih besar dari sisa ruang antrean), SISANYA disalin sekali
     * dan diteruskan thread pengumpan yang menulis ke antrean dengan backpressure.</li>
     * <li>Selama pengumpan belum selesai, semua tulisan berikutnya (ketikan, balasan emulator) ikut
     * lewat pengumpan (FIFO) supaya tidak menyusul paste yang belum habis.</li>
     * </ol>
     */
    private void kirimKeProses(byte[] data, int offset, int count) {
        if (count <= 0) return;
        if (mInputTertunda.get() == 0) {
            final int ditulis = mTerminalToProcessIOQueue.tryWrite(data, offset, count);
            if (ditulis < 0 || ditulis == count) return; // antrean ditutup atau semuanya sudah masuk
            offset += ditulis;
            count -= ditulis;
        }
        // Pemanggil boleh memakai ulang array-nya (mis. mUtf8InputBuffer), jadi sisanya disalin.
        final byte[] sisa = Arrays.copyOfRange(data, offset, offset + count);
        mInputTertunda.incrementAndGet();
        try {
            ambilPengumpan().execute(() -> {
                try {
                    mTerminalToProcessIOQueue.write(sisa, 0, sisa.length);
                } finally {
                    mInputTertunda.decrementAndGet();
                }
            });
        } catch (RejectedExecutionException e) {
            // Sesi sudah selesai (pengumpan dimatikan): tidak ada proses yang menerima input lagi.
            mInputTertunda.decrementAndGet();
        }
    }

    private ExecutorService ambilPengumpan() {
        synchronized (mKunciPengumpan) {
            if (mPengumpanInput == null) {
                final int pid = mShellPid;
                mPengumpanInput = Executors.newSingleThreadExecutor(r -> {
                    Thread t = new Thread(r, "TermSessionInputFeeder[pid=" + pid + "]");
                    t.setDaemon(true);
                    return t;
                });
            }
            return mPengumpanInput;
        }
    }

    /** Jadwalkan pembacaan antrean di thread utama, digabung bila sudah ada pesan yang menunggu. */
    private void kirimPesanMasuk() {
        if (mPesanMasukMenunggu.compareAndSet(false, true)) {
            if (!mMainThreadHandler.sendEmptyMessage(MSG_NEW_INPUT)) mPesanMasukMenunggu.set(false);
        }
    }

    // ------------------------------------------------------------------ v7.8: status "menunggu output"

    /**
     * v7.8: waktu (SystemClock.uptimeMillis) saat pengguna terakhir menekan Enter dan SESUDAH itu belum
     * ada output nyata dari proses. 0 = tidak sedang menunggu. Animasi memuat di app sudah dihapus (v1.4.0);
     * penanda ini dibiarkan karena tidak berbahaya. Ditulis di thread utama (input pengguna dan penanganan
     * output), dibaca di thread utama; volatile hanya untuk jaga-jaga.
     */
    public volatile long mMenungguOutputSejak = 0L;

    /** Status penyaring urutan escape untuk {@link #adaTeksNyata}: 0 biasa, 1 setelah ESC, 2 dalam CSI, 3 dalam OSC/DCS, 4 ESC di dalam OSC/DCS. */
    private int mStatusEscOutput = 0;

    /**
     * Enter (CR atau LF) dalam data yang dikirim = perintah dikirim: mulai menunggu output.
     * Input lain (huruf, Ctrl+C, tab, balasan emulator, dst.) = bukan lagi "menunggu perintah": batalkan.
     */
    private void catatInput(byte[] data, int offset, int count) {
        boolean adaBaris = false;
        for (int i = offset; i < offset + count; i++) {
            final byte b = data[i];
            if (b == 13 || b == 10) {
                adaBaris = true;
                break;
            }
        }
        mMenungguOutputSejak = adaBaris ? SystemClock.uptimeMillis() : 0L;
    }

    /**
     * Apakah potongan output ini memuat teks yang benar-benar tampak? Spasi, CR/LF, tab, backspace,
     * bel, dan urutan escape (mis. bash mengirim ESC[?2004l tepat saat Enter) TIDAK dihitung, karena itu
     * ikut keluar saat perintah baru dikirim dan belum berarti perintahnya sudah menjawab. Memakai
     * status antar-potongan sehingga urutan escape yang terbelah di dua pembacaan tetap benar.
     */
    private boolean adaTeksNyata(byte[] buf, int panjang) {
        boolean nyata = false;
        for (int i = 0; i < panjang; i++) {
            final int c = buf[i] & 0xFF;
            switch (mStatusEscOutput) {
                case 0:
                    if (c == 27) mStatusEscOutput = 1;
                    else if (c > 32 && c != 127) nyata = true;
                    break;
                case 1:
                    if (c == '[') mStatusEscOutput = 2;
                    else if (c == ']' || c == 'P' || c == 'X' || c == '^' || c == '_') mStatusEscOutput = 3;
                    else if (c >= 0x20 && c <= 0x2F) { /* byte perantara, tetap di status 1 */ }
                    else mStatusEscOutput = 0;
                    break;
                case 2:
                    if (c >= 0x40 && c <= 0x7E) mStatusEscOutput = 0;
                    break;
                case 3:
                    if (c == 7) mStatusEscOutput = 0;
                    else if (c == 27) mStatusEscOutput = 4;
                    break;
                default:
                    mStatusEscOutput = (c == '\\') ? 0 : 3;
                    break;
            }
        }
        return nyata;
    }

    /** Write the Unicode code point to the terminal encoded in UTF-8. */
    public void writeCodePoint(boolean prependEscape, int codePoint) {
        if (codePoint > 1114111 || (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
            // 1114111 (= 2**16 + 1024**2 - 1) is the highest code point, [0xD800,0xDFFF] is the surrogate range.
            throw new IllegalArgumentException("Invalid code point: " + codePoint);
        }

        int bufferPosition = 0;
        if (prependEscape) mUtf8InputBuffer[bufferPosition++] = 27;

        if (codePoint <= /* 7 bits */0b1111111) {
            mUtf8InputBuffer[bufferPosition++] = (byte) codePoint;
        } else if (codePoint <= /* 11 bits */0b11111111111) {
            /* 110xxxxx leading byte with leading 5 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b11000000 | (codePoint >> 6));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | (codePoint & 0b111111));
        } else if (codePoint <= /* 16 bits */0b1111111111111111) {
            /* 1110xxxx leading byte with leading 4 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b11100000 | (codePoint >> 12));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | ((codePoint >> 6) & 0b111111));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | (codePoint & 0b111111));
        } else { /* We have checked codePoint <= 1114111 above, so we have max 21 bits = 0b111111111111111111111 */
            /* 11110xxx leading byte with leading 3 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b11110000 | (codePoint >> 18));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | ((codePoint >> 12) & 0b111111));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | ((codePoint >> 6) & 0b111111));
            /* 10xxxxxx continuation byte with following 6 bits */
            mUtf8InputBuffer[bufferPosition++] = (byte) (0b10000000 | (codePoint & 0b111111));
        }
        write(mUtf8InputBuffer, 0, bufferPosition);
    }

    public TerminalEmulator getEmulator() {
        return mEmulator;
    }

    /** Notify the {@link #mClient} that the screen has changed. */
    protected void notifyScreenUpdate() {
        mClient.onTextChanged(this);
    }

    /** Reset state for terminal emulator state. */
    public void reset() {
        mEmulator.reset();
        notifyScreenUpdate();
    }

    /** Finish this terminal session by sending SIGKILL to the shell. */
    public void finishIfRunning() {
        if (isRunning()) {
            try {
                Os.kill(mShellPid, OsConstants.SIGKILL);
            } catch (ErrnoException e) {
                Logger.logWarn(mClient, LOG_TAG, "Failed sending SIGKILL: " + e.getMessage());
            }
        }
    }

    /** Cleanup resources when the process exits. */
    void cleanupResources(int exitStatus) {
        synchronized (this) {
            mShellPid = -1;
            mShellExitStatus = exitStatus;
            mSelesaiRealtimeMs = SystemClock.elapsedRealtime();
        }
        mMenungguOutputSejak = 0L; // v7.8: proses selesai, tidak ada lagi yang ditunggu

        // Stop the reader and writer threads, and close the I/O streams
        mTerminalToProcessIOQueue.close();
        mProcessToTerminalIOQueue.close();
        synchronized (mKunciPengumpan) {
            // Pengumpan yang sedang menunggu ruang bangun karena antrean ditutup; interupsi menjamin selesai.
            if (mPengumpanInput != null) mPengumpanInput.shutdownNow();
        }
        JNI.close(mTerminalFileDescriptor);
    }

    @Override
    public void titleChanged(String oldTitle, String newTitle) {
        mClient.onTitleChanged(this);
    }

    /** v1.6.3: saat sesi dibuat (milidetik sejak 1970). */
    public long getWaktuMulaiMs() {
        return mWaktuMulaiMs;
    }

    /** v1.6.3: lama sesi hidup dalam milidetik; berhenti di angka terakhir bila proses sudah selesai. */
    public long getLamaBerjalanMs() {
        final long akhir = mSelesaiRealtimeMs != 0L ? mSelesaiRealtimeMs : SystemClock.elapsedRealtime();
        return akhir - mMulaiRealtimeMs;
    }

    public synchronized boolean isRunning() {
        return mShellPid != -1;
    }

    /** Only valid if not {@link #isRunning()}. */
    public synchronized int getExitStatus() {
        return mShellExitStatus;
    }

    @Override
    public void onCopyTextToClipboard(String text) {
        mClient.onCopyTextToClipboard(this, text);
    }

    @Override
    public void onPasteTextFromClipboard() {
        mClient.onPasteTextFromClipboard(this);
    }

    @Override
    public void onBell() {
        mClient.onBell(this);
    }

    @Override
    public void onColorsChanged() {
        mClient.onColorsChanged(this);
    }

    public int getPid() {
        return mShellPid;
    }

    /** Returns the shell's working directory or null if it was unavailable. */
    public String getCwd() {
        if (mShellPid < 1) {
            return null;
        }
        try {
            final String cwdSymlink = String.format("/proc/%s/cwd/", mShellPid);
            String outputPath = new File(cwdSymlink).getCanonicalPath();
            String outputPathWithTrailingSlash = outputPath;
            if (!outputPath.endsWith("/")) {
                outputPathWithTrailingSlash += '/';
            }
            if (!cwdSymlink.equals(outputPathWithTrailingSlash)) {
                return outputPath;
            }
        } catch (IOException | SecurityException e) {
            Logger.logStackTraceWithMessage(mClient, LOG_TAG, "Error getting current directory", e);
        }
        return null;
    }

    private static FileDescriptor wrapFileDescriptor(int fileDescriptor, TerminalSessionClient client) {
        FileDescriptor result = new FileDescriptor();
        try {
            Field descriptorField;
            try {
                descriptorField = FileDescriptor.class.getDeclaredField("descriptor");
            } catch (NoSuchFieldException e) {
                // For desktop java:
                descriptorField = FileDescriptor.class.getDeclaredField("fd");
            }
            descriptorField.setAccessible(true);
            descriptorField.set(result, fileDescriptor);
        } catch (NoSuchFieldException | IllegalAccessException | IllegalArgumentException e) {
            Logger.logStackTraceWithMessage(client, LOG_TAG, "Error accessing FileDescriptor#descriptor private field", e);
            System.exit(1);
        }
        return result;
    }

    @SuppressLint("HandlerLeak")
    class MainThreadHandler extends Handler {

        /** Penyangga terima di thread utama: 16 KB -> 1024 KB, dikecilkan bila satu potongan terlalu lama diproses. */
        final PenyanggaAdaptif mTerima = new PenyanggaAdaptif(UKURAN_AWAL_OUTPUT, UKURAN_PENYANGGA_MAKS);

        /**
         * Membaca satu potongan dari antrean lalu memberikannya ke emulator.
         *
         * @return true bila potongan memenuhi penyangga (mungkin masih ada data di antrean).
         */
        private boolean prosesSatuPotongan() {
            final byte[] penyangga = mTerima.data();
            final int bytesRead = mProcessToTerminalIOQueue.read(penyangga, false);
            if (bytesRead <= 0) return false;

            final long mulai = System.nanoTime();
            mEmulator.append(penyangga, bytesRead);
            // v7.8: output nyata = perintah sudah menjawab, berhenti "menunggu".
            if (mMenungguOutputSejak != 0L && adaTeksNyata(penyangga, bytesRead)) mMenungguOutputSejak = 0L;
            notifyScreenUpdate();
            final long durasiNs = System.nanoTime() - mulai;

            // Penyangga terima ikut kecepatan emulator di perangkat ini: lambat -> dikecilkan supaya satu
            // pesan tidak menahan thread utama lama; mendekati batas -> ditahan; cepat -> boleh membesar.
            if (durasiNs > BATAS_DURASI_PESAN_NS) mTerima.turunkan();
            else if (durasiNs * 2 > BATAS_DURASI_PESAN_NS) mTerima.tahan();
            else mTerima.sesuaikan(bytesRead);
            return bytesRead >= penyangga.length;
        }

        @Override
        public void handleMessage(Message msg) {
            // Turunkan bendera SEBELUM membaca antrean: data yang tiba sesudah titik ini memicu pesan baru,
            // data yang tiba sebelumnya ikut terbaca di bawah. Tidak ada data yang bisa "terlewat".
            mPesanMasukMenunggu.set(false);
            final boolean mungkinMasihAda = prosesSatuPotongan();

            if (msg.what == MSG_PROCESS_EXITED) {
                // Kuras sisa output sebelum antrean ditutup (antrean bisa jauh lebih besar dari satu potongan).
                int pengaman = 0;
                boolean lagi = mungkinMasihAda;
                while (lagi && pengaman++ < 256) lagi = prosesSatuPotongan();

                int exitCode = (Integer) msg.obj;
                cleanupResources(exitCode);

                String exitDescription = "\r\n[Process completed";
                if (exitCode > 0) {
                    // Non-zero process exit.
                    exitDescription += " (code " + exitCode + ")";
                } else if (exitCode < 0) {
                    // Negated signal.
                    exitDescription += " (signal " + (-exitCode) + ")";
                }
                exitDescription += " - press Enter]";

                byte[] bytesToWrite = exitDescription.getBytes(StandardCharsets.UTF_8);
                mEmulator.append(bytesToWrite, bytesToWrite.length);
                notifyScreenUpdate();

                mClient.onSessionFinished(TerminalSession.this);
            } else if (mungkinMasihAda || (mShellPid > 0 && mProcessToTerminalIOQueue.size() > 0)) {
                // Antrean bisa menampung lebih dari satu potongan: jadwalkan pesan berikutnya (bukan loop)
                // supaya thread utama sempat menangani sentuhan/penggambaran di antara potongan.
                // v1.4.3: jaring pengaman: bila setelah satu potongan antrean MASIH berisi (mis. prompt yang tiba
                // tepat di sela), pesan berikutnya selalu dijadwalkan sehingga baris terakhir tidak menunggu output lain.
                kirimPesanMasuk();
            }
        }

    }

}
