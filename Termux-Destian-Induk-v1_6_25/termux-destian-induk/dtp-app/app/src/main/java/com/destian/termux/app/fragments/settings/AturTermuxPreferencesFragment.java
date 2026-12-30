package com.destian.termux.app.fragments.settings;

import android.os.Bundle;

import androidx.annotation.Keep;
import androidx.preference.ListPreference;
import androidx.preference.PreferenceFragmentCompat;

import com.destian.termux.R;
import com.destian.termux.app.aturtermux.ModeKirimPerintah;

/**
 * Layar Pengaturan -> Atur Termux (v1.6.7): pilihan cara perintah banyak baris dikirim ke terminal, lihat
 * {@link ModeKirimPerintah}. Pilihan berlaku seketika untuk semua sesi, tanpa perlu membuka ulang aplikasi.
 */
@Keep
public class AturTermuxPreferencesFragment extends PreferenceFragmentCompat {

    @Override
    public void onCreatePreferences(Bundle savedInstanceState, String rootKey) {
        setPreferencesFromResource(R.xml.atur_termux_preferences, rootKey);

        final ListPreference pilihanMode = findPreference(ModeKirimPerintah.KUNCI_PREFERENSI);
        if (pilihanMode != null) {
            pilihanMode.setOnPreferenceChangeListener((preferensi, nilaiBaru) -> {
                // Diterapkan dari nilai barunya (belum tersimpan saat listener dipanggil).
                ModeKirimPerintah.dariNilai(String.valueOf(nilaiBaru)).terapkan();
                return true;
            });
        }
    }

}
