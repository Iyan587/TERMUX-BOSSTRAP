package com.destian.termux.app.terminal.io;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;

import androidx.annotation.NonNull;
import androidx.viewpager.widget.PagerAdapter;
import androidx.viewpager.widget.ViewPager;

import com.destian.termux.R;
import com.destian.termux.app.TermuxActivity;
import com.destian.termux.shared.termux.extrakeys.ExtraKeysView;
import com.destian.termux.terminal.TerminalSession;

public class TerminalToolbarViewPager {

    public static class PageAdapter extends PagerAdapter {

        final TermuxActivity mActivity;
        String mSavedTextInput;

        public PageAdapter(TermuxActivity activity, String savedTextInput) {
            this.mActivity = activity;
            this.mSavedTextInput = savedTextInput;
        }

        @Override
        public int getCount() {
            return 2;
        }

        @Override
        public boolean isViewFromObject(@NonNull View view, @NonNull Object object) {
            return view == object;
        }

        @NonNull
        @Override
        public Object instantiateItem(@NonNull ViewGroup collection, int position) {
            LayoutInflater inflater = LayoutInflater.from(mActivity);
            View layout;
            if (position == 0) {
                layout = inflater.inflate(R.layout.view_terminal_toolbar_extra_keys, collection, false);
                ExtraKeysView extraKeysView = (ExtraKeysView) layout;
                extraKeysView.setExtraKeysViewClient(mActivity.getTermuxTerminalExtraKeys());
                extraKeysView.setButtonTextAllCaps(mActivity.getProperties().shouldExtraKeysTextBeAllCaps());
                mActivity.setExtraKeysView(extraKeysView);
                extraKeysView.reload(mActivity.getTermuxTerminalExtraKeys().getExtraKeysInfo(),
                    mActivity.getTerminalToolbarDefaultHeight());
                mActivity.getTermuxTerminalExtraKeys().syncLockState(extraKeysView);

                // apply extra keys fix if enabled in prefs
                if (mActivity.getProperties().isUsingFullScreen() && mActivity.getProperties().isUsingFullScreenWorkAround()) {
                    FullScreenWorkAround.apply(mActivity);
                }

            } else {
                layout = inflater.inflate(R.layout.view_terminal_toolbar_text_input, collection, false);
                final EditText editText = layout.findViewById(R.id.terminal_toolbar_text_input);

                if (mSavedTextInput != null) {
                    editText.setText(mSavedTextInput);
                    mSavedTextInput = null;
                }

                // Tombol kirim di keyboard HP dan tombol Enter biru di bar ini memakai jalur yang sama.
                editText.setOnEditorActionListener((v, actionId, event) -> {
                    kirimInputTeks(editText);
                    return true;
                });

                final View enterButton = layout.findViewById(R.id.terminal_toolbar_enter_button);
                if (enterButton != null) enterButton.setOnClickListener(v -> kirimInputTeks(editText));
            }
            collection.addView(layout);
            return layout;
        }

        /**
         * Kirim isi kolom ketik ke sesi aktif (kolom kosong = kirim Enter). Dipakai tombol kirim keyboard
         * dan tombol Enter biru. Mode kunci dengan Enter diblokir: tidak ada yang dikirim, teks tetap di kolom.
         */
        private void kirimInputTeks(EditText editText) {
            if (mActivity.getTermuxTerminalViewClient() != null && mActivity.getTermuxTerminalViewClient().isEnterKeyBlocked()) {
                mActivity.getTermuxTerminalViewClient().onEnterKeyBlocked();
                return;
            }

            TerminalSession session = mActivity.getCurrentSession();
            if (session != null) {
                if (session.isRunning()) {
                    String textToSend = editText.getText().toString();
                    if (textToSend.length() == 0) {
                        session.write("\r");
                    } else if (textToSend.indexOf('\n') >= 0 || textToSend.indexOf('\r') >= 0) {
                        // v1.6.7: teks banyak baris mengikuti pilihan Pengaturan -> Atur Termux
                        // (dipotong bertahap, atau dikirim utuh dengan waktu yang disesuaikan).
                        session.kirimTeksBanyakBaris(textToSend);
                    } else {
                        session.write(textToSend);
                    }
                } else {
                    mActivity.getTermuxTerminalSessionClient().removeFinishedSession(session);
                }
                editText.setText("");
            }
        }

        @Override
        public void destroyItem(@NonNull ViewGroup collection, int position, @NonNull Object view) {
            collection.removeView((View) view);
        }

    }



    public static class OnPageChangeListener extends ViewPager.SimpleOnPageChangeListener {

        final TermuxActivity mActivity;
        final ViewPager mTerminalToolbarViewPager;

        public OnPageChangeListener(TermuxActivity activity, ViewPager viewPager) {
            this.mActivity = activity;
            this.mTerminalToolbarViewPager = viewPager;
        }

        @Override
        public void onPageSelected(int position) {
            if (position == 0) {
                mActivity.getTerminalView().requestFocus();
            } else {
                final EditText editText = mTerminalToolbarViewPager.findViewById(R.id.terminal_toolbar_text_input);
                if (editText != null) editText.requestFocus();
            }
        }

    }

}
