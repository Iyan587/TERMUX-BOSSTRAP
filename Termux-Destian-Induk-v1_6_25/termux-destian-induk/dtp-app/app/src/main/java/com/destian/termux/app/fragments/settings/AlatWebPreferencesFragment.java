package com.destian.termux.app.fragments.settings;

import android.content.Context;
import android.os.Bundle;

import androidx.annotation.Keep;
import androidx.preference.PreferenceFragmentCompat;
import androidx.preference.SwitchPreferenceCompat;

import com.destian.termux.R;
import com.destian.termux.app.alatweb.AlatWeb;

/**
 * Layar Pengaturan -> Alat Web: sakelar buka tautan langsung dan ketuk tautan di terminal, serta
 * ringkasan perintah (destian-open, destian-download, destian-preview, destian-web).
 */
@Keep
public class AlatWebPreferencesFragment extends PreferenceFragmentCompat {

    @Override
    public void onCreatePreferences(Bundle savedInstanceState, String rootKey) {
        final Context context = getContext();
        if (context == null) return;

        setPreferencesFromResource(R.xml.alat_web_preferences, rootKey);

        // Skrip membaca berkas konfigurasi, jadi nilai baru harus ditulis segera.
        final SwitchPreferenceCompat sakelar = findPreference(AlatWeb.KUNCI_BUKA_LANGSUNG);
        if (sakelar != null) {
            sakelar.setOnPreferenceChangeListener((preferensi, nilaiBaru) -> {
                AlatWeb.terapkanDiLatarBelakang(context, Boolean.TRUE.equals(nilaiBaru));
                return true;
            });
        }
    }

}
