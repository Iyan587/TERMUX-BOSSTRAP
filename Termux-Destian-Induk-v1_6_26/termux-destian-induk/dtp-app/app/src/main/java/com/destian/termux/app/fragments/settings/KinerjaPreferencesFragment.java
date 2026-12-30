package com.destian.termux.app.fragments.settings;

import android.content.Context;
import android.os.Bundle;

import androidx.annotation.Keep;
import androidx.preference.PreferenceFragmentCompat;
import androidx.preference.SwitchPreferenceCompat;

import com.destian.termux.R;
import com.destian.termux.app.kinerja.PercepatJaringan;

/**
 * Layar Pengaturan -> Kinerja: mode jaringan stabil (konfigurasi apt) dan info uji koneksi.
 */
@Keep
public class KinerjaPreferencesFragment extends PreferenceFragmentCompat {

    @Override
    public void onCreatePreferences(Bundle savedInstanceState, String rootKey) {
        final Context context = getContext();
        if (context == null) return;

        setPreferencesFromResource(R.xml.kinerja_preferences, rootKey);

        final SwitchPreferenceCompat sakelar = findPreference(PercepatJaringan.KUNCI_PREFERENSI);
        if (sakelar != null) {
            sakelar.setOnPreferenceChangeListener((preferensi, nilaiBaru) -> {
                PercepatJaringan.terapkanDiLatarBelakang(context, Boolean.TRUE.equals(nilaiBaru));
                return true;
            });
        }
    }

}
