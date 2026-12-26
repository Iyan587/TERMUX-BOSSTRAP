package com.destian.termux.app.aturtermux;

import android.content.Context;
import android.content.SharedPreferences;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.preference.PreferenceManager;

import com.destian.termux.terminal.TerminalSession;

/**
 * v1.6.7 - Pengaturan -> Atur Termux: cara teks banyak baris (tempelan atau isi kolom ketik) dikirim ke terminal.
 *
 * <ul>
 * <li>{@link #POTONG_OTOMATIS} (bawaan): tempel 2..16 baris dipotong per baris dan dikirim bertahap; baris berikutnya
 * menunggu output sebelumnya sepi. Ini perilaku sejak 1.4.3.</li>
 * <li>{@link #TANPA_POTONG}: tidak ada yang dipotong. Seluruh teks satu tulisan utuh; aplikasi hanya menyesuaikan
 * waktunya (menunggu output sepi bila terminal baru saja sibuk) supaya tidak dibuang program.</li>
 * </ul>
 *
 * Pilihan disimpan di SharedPreferences bawaan (kunci {@link #KUNCI_PREFERENSI}, harus sama dengan app:key di
 * atur_termux_preferences.xml) dan diteruskan ke {@link TerminalSession#setModeKirim(int)} saat proses aplikasi mulai
 * dan seketika saat pilihan diganti.
 */
public enum ModeKirimPerintah {

    POTONG_OTOMATIS("potong_otomatis", TerminalSession.MODE_POTONG_OTOMATIS),
    TANPA_POTONG("tanpa_potong", TerminalSession.MODE_TANPA_POTONG);

    /** Harus sama dengan app:key di atur_termux_preferences.xml. */
    public static final String KUNCI_PREFERENSI = "atur_termux_mode_kirim";

    /** Harus sama dengan app:defaultValue di atur_termux_preferences.xml. */
    public static final ModeKirimPerintah BAWAAN = POTONG_OTOMATIS;

    /** Nilai yang disimpan; harus sama dengan atur_termux_mode_values di arrays.xml. */
    public final String nilai;
    /** Konstanta {@code TerminalSession.MODE_*} yang sesuai. */
    public final int modeSesi;

    ModeKirimPerintah(String nilai, int modeSesi) {
        this.nilai = nilai;
        this.modeSesi = modeSesi;
    }

    /** Nilai tersimpan yang tidak dikenal (atau null) menjadi {@link #BAWAAN}. */
    @NonNull
    public static ModeKirimPerintah dariNilai(@Nullable String nilai) {
        for (ModeKirimPerintah mode : values()) {
            if (mode.nilai.equals(nilai)) return mode;
        }
        return BAWAAN;
    }

    @NonNull
    public static ModeKirimPerintah dariPreferensi(@NonNull Context context) {
        SharedPreferences preferensi = PreferenceManager.getDefaultSharedPreferences(context);
        return dariNilai(preferensi.getString(KUNCI_PREFERENSI, BAWAAN.nilai));
    }

    /** Dipanggil saat proses aplikasi mulai, supaya semua sesi (termasuk dari RUN_COMMAND) memakai pilihan tersimpan. */
    public static void terapkanDariPreferensi(@NonNull Context context) {
        dariPreferensi(context).terapkan();
    }

    /** Berlaku seketika untuk semua sesi, termasuk yang sudah berjalan. */
    public void terapkan() {
        TerminalSession.setModeKirim(modeSesi);
    }

}
