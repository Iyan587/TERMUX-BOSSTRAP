package com.destian.termux.app.terminal.io;

import android.annotation.SuppressLint;
import android.app.AlertDialog;
import android.view.Gravity;
import android.view.View;

import androidx.annotation.NonNull;
import androidx.drawerlayout.widget.DrawerLayout;

import com.destian.termux.R;
import com.destian.termux.app.TermuxActivity;
import com.destian.termux.app.terminal.TermuxTerminalSessionActivityClient;
import com.destian.termux.app.terminal.TermuxTerminalViewClient;
import com.destian.termux.shared.logger.Logger;
import com.destian.termux.shared.termux.extrakeys.ExtraKeysConstants;
import com.destian.termux.shared.termux.extrakeys.ExtraKeysInfo;
import com.destian.termux.shared.termux.extrakeys.ExtraKeysView;
import com.destian.termux.shared.termux.settings.preferences.TermuxAppSharedPreferences;
import com.destian.termux.shared.termux.settings.properties.TermuxPropertyConstants;
import com.destian.termux.shared.termux.settings.properties.TermuxSharedProperties;
import com.destian.termux.shared.termux.terminal.io.TerminalExtraKeys;
import com.destian.termux.view.TerminalView;

import org.json.JSONException;

public class TermuxTerminalExtraKeys extends TerminalExtraKeys {

    private ExtraKeysInfo mExtraKeysInfo;

    final TermuxActivity mActivity;
    final TermuxTerminalViewClient mTermuxTerminalViewClient;
    final TermuxTerminalSessionActivityClient mTermuxTerminalSessionActivityClient;

    private static final String LOG_TAG = "TermuxTerminalExtraKeys";

    public TermuxTerminalExtraKeys(TermuxActivity activity, @NonNull TerminalView terminalView,
                                   TermuxTerminalViewClient termuxTerminalViewClient,
                                   TermuxTerminalSessionActivityClient termuxTerminalSessionActivityClient) {
        super(terminalView);

        mActivity = activity;
        mTermuxTerminalViewClient = termuxTerminalViewClient;
        mTermuxTerminalSessionActivityClient = termuxTerminalSessionActivityClient;

        setExtraKeys();
    }


    /**
     * Set the terminal extra keys and style.
     */
    private void setExtraKeys() {
        mExtraKeysInfo = null;

        try {
            // The mMap stores the extra key and style string values while loading properties
            // Check {@link #getExtraKeysInternalPropertyValueFromValue(String)} and
            // {@link #getExtraKeysStyleInternalPropertyValueFromValue(String)}
            String extrakeys = (String) mActivity.getProperties().getInternalPropertyValue(TermuxPropertyConstants.KEY_EXTRA_KEYS, true);
            String extraKeysStyle = (String) mActivity.getProperties().getInternalPropertyValue(TermuxPropertyConstants.KEY_EXTRA_KEYS_STYLE, true);

            ExtraKeysConstants.ExtraKeyDisplayMap extraKeyDisplayMap = ExtraKeysInfo.getCharDisplayMapForStyle(extraKeysStyle);
            if (ExtraKeysConstants.EXTRA_KEY_DISPLAY_MAPS.DEFAULT_CHAR_DISPLAY.equals(extraKeyDisplayMap) && !TermuxPropertyConstants.DEFAULT_IVALUE_EXTRA_KEYS_STYLE.equals(extraKeysStyle)) {
                Logger.logError(TermuxSharedProperties.LOG_TAG, "The style \"" + extraKeysStyle + "\" for the key \"" + TermuxPropertyConstants.KEY_EXTRA_KEYS_STYLE + "\" is invalid. Using default style instead.");
                extraKeysStyle = TermuxPropertyConstants.DEFAULT_IVALUE_EXTRA_KEYS_STYLE;
            }

            mExtraKeysInfo = new ExtraKeysInfo(extrakeys, extraKeysStyle, ExtraKeysConstants.CONTROL_CHARS_ALIASES);
        } catch (JSONException e) {
            Logger.showToast(mActivity, "Gagal memuat dan menerapkan properti \"" + TermuxPropertyConstants.KEY_EXTRA_KEYS + "\" dari file properti: " + e.toString(), true);
            Logger.logStackTraceWithMessage(LOG_TAG, "Could not load and set the \"" + TermuxPropertyConstants.KEY_EXTRA_KEYS + "\" property from the properties file: ", e);

            try {
                mExtraKeysInfo = new ExtraKeysInfo(TermuxPropertyConstants.DEFAULT_IVALUE_EXTRA_KEYS, TermuxPropertyConstants.DEFAULT_IVALUE_EXTRA_KEYS_STYLE, ExtraKeysConstants.CONTROL_CHARS_ALIASES);
            } catch (JSONException e2) {
                Logger.showToast(mActivity, "Gagal membuat extra keys bawaan",true);
                Logger.logStackTraceWithMessage(LOG_TAG, "Could create default extra keys: ", e);
                mExtraKeysInfo = null;
            }
        }
    }

    public ExtraKeysInfo getExtraKeysInfo() {
        return mExtraKeysInfo;
    }



    /**
     * Apply the saved lock mode state to a freshly (re)loaded {@link ExtraKeysView} and hook up the
     * long press on the lock button that opens the lock mode settings.
     *
     * If the extra keys layout has no LOCK button (for example a custom {@code extra-keys} in
     * termux.properties), the lock is released, otherwise the user could never unlock it.
     * Call this after every {@link ExtraKeysView#reload(ExtraKeysInfo, float)}.
     */
    public void syncLockState(ExtraKeysView extraKeysView) {
        if (extraKeysView == null) return;

        TermuxAppSharedPreferences preferences = mActivity.getPreferences();
        if (preferences == null) return;

        if (!extraKeysView.hasLockButton() && preferences.isTerminalLocked())
            preferences.setTerminalLocked(false);

        extraKeysView.setLockButtonLongPressListener(this::showLockSettingsDialog);
        extraKeysView.setInputLocked(preferences.isTerminalLocked());
    }

    /** Toggle the lock mode (called when the LOCK button is tapped). */
    private void toggleLockMode() {
        TermuxAppSharedPreferences preferences = mActivity.getPreferences();
        if (preferences == null) return;

        boolean locked = !preferences.isTerminalLocked();
        preferences.setTerminalLocked(locked);

        ExtraKeysView extraKeysView = mActivity.getExtraKeysView();
        if (extraKeysView != null)
            extraKeysView.setInputLocked(locked);

        int messageId;
        if (!locked)
            messageId = R.string.msg_lock_mode_off;
        else if (preferences.shouldBlockEnterWhenLocked())
            messageId = R.string.msg_lock_mode_on_enter_blocked;
        else
            messageId = R.string.msg_lock_mode_on_enter_allowed;
        Logger.showToast(mActivity, mActivity.getString(messageId), false);
    }

    /** Show the lock mode settings: whether Enter (so sending commands) works while locked. */
    private void showLockSettingsDialog() {
        TermuxAppSharedPreferences preferences = mActivity.getPreferences();
        if (preferences == null || mActivity.isFinishing()) return;

        CharSequence[] items = new CharSequence[]{
            mActivity.getString(R.string.lock_mode_enter_allowed),
            mActivity.getString(R.string.lock_mode_enter_blocked)
        };
        int checkedItem = preferences.shouldBlockEnterWhenLocked() ? 1 : 0;

        new AlertDialog.Builder(mActivity)
            .setTitle(R.string.title_lock_mode_settings)
            .setSingleChoiceItems(items, checkedItem, (dialog, which) -> {
                preferences.setBlockEnterWhenLocked(which == 1);
                dialog.dismiss();
            })
            .setNegativeButton(android.R.string.cancel, null)
            .show();
    }

    @SuppressLint("RtlHardcoded")
    @Override
    public void onTerminalExtraKeyButtonClick(View view, String key, boolean ctrlDown, boolean altDown, boolean shiftDown, boolean fnDown) {
        if (ExtraKeysConstants.KEY_LOCK.equals(key)) {
            toggleLockMode();
        } else if ("KEYBOARD".equals(key)) {
            if(mTermuxTerminalViewClient != null)
                mTermuxTerminalViewClient.onToggleSoftKeyboardRequest();
        } else if ("DRAWER".equals(key)) {
            DrawerLayout drawerLayout = mTermuxTerminalViewClient.getActivity().getDrawer();
            if (drawerLayout.isDrawerOpen(Gravity.LEFT))
                drawerLayout.closeDrawer(Gravity.LEFT);
            else
                drawerLayout.openDrawer(Gravity.LEFT);
        } else if ("PASTE".equals(key)) {
            if(mTermuxTerminalSessionActivityClient != null)
                mTermuxTerminalSessionActivityClient.onPasteTextFromClipboard(null);
        }  else if ("SCROLL".equals(key)) {
            TerminalView terminalView = mTermuxTerminalViewClient.getActivity().getTerminalView();
            if (terminalView != null && terminalView.mEmulator != null)
                terminalView.mEmulator.toggleAutoScrollDisabled();
        } else {
            super.onTerminalExtraKeyButtonClick(view, key, ctrlDown, altDown, shiftDown, fnDown);
        }
    }

}
