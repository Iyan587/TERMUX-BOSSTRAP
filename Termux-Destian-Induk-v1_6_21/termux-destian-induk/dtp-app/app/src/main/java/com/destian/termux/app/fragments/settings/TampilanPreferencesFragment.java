package com.destian.termux.app.fragments.settings;

import android.os.Bundle;

import androidx.annotation.Keep;
import androidx.preference.PreferenceFragmentCompat;

import com.destian.termux.R;

/**
 * Layar Pengaturan -> Tampilan. Berisi pilihan latar terminal (12 warna, lihat
 * {@link com.destian.termux.app.tampilan.LatarTerminal}).
 *
 * Pilihan disimpan di SharedPreferences bawaan dengan kunci
 * {@link com.destian.termux.app.tampilan.LatarTerminal#KUNCI_PREFERENSI} dan diterapkan oleh
 * TermuxTerminalSessionActivityClient saat pengguna kembali ke terminal.
 */
@Keep
public class TampilanPreferencesFragment extends PreferenceFragmentCompat {

    @Override
    public void onCreatePreferences(Bundle savedInstanceState, String rootKey) {
        setPreferencesFromResource(R.xml.tampilan_preferences, rootKey);
    }

}
