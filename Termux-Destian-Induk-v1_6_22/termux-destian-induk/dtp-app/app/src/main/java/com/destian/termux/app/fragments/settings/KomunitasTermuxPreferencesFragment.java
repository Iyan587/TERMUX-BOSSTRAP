package com.destian.termux.app.fragments.settings;

import android.content.Context;
import android.os.Bundle;

import androidx.annotation.Keep;
import androidx.annotation.NonNull;
import androidx.preference.Preference;
import androidx.preference.PreferenceFragmentCompat;

import com.destian.termux.R;
import com.destian.termux.shared.android.PackageUtils;
import com.destian.termux.shared.interact.ShareUtils;
import com.destian.termux.shared.termux.TermuxConstants;
import com.destian.termux.shared.termux.TermuxUtils;

/**
 * Layar Pengaturan -> Komunitas Termux (sebelumnya menu "Donate"). Saat ini berisi "Donasi".
 *
 * Alamat donasi ada di string {@code donasi_url} (app/src/main/res/values/strings.xml).
 */
@Keep
public class KomunitasTermuxPreferencesFragment extends PreferenceFragmentCompat {

    @Override
    public void onCreatePreferences(Bundle savedInstanceState, String rootKey) {
        Context context = getContext();
        if (context == null) return;

        setPreferencesFromResource(R.xml.komunitas_preferences, rootKey);

        new Thread() {
            @Override
            public void run() {
                configureDonasiPreference(context);
            }
        }.start();
    }

    private void configureDonasiPreference(@NonNull Context context) {
        Preference donasiPreference = findPreference("donasi");
        if (donasiPreference == null) return;

        String signingCertificateSHA256Digest = PackageUtils.getSigningCertificateSHA256DigestForPackage(context);
        if (signingCertificateSHA256Digest != null) {
            // Jika APK adalah rilis Google Play Store, jangan tampilkan tautan donasi karena
            // kebijakan Play Store tentang permintaan dana. APK buatan sendiri tetap menampilkannya.
            String apkRelease = TermuxUtils.getAPKRelease(signingCertificateSHA256Digest);
            if (apkRelease == null || apkRelease.equals(TermuxConstants.APK_RELEASE_GOOGLE_PLAYSTORE_SIGNING_CERTIFICATE_SHA256_DIGEST)) {
                donasiPreference.setVisible(false);
                return;
            }
        }

        donasiPreference.setOnPreferenceClickListener(preference -> {
            ShareUtils.openUrl(context, context.getString(R.string.donasi_url));
            return true;
        });
    }

}
