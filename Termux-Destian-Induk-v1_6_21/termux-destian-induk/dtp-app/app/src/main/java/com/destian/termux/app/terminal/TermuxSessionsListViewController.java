package com.destian.termux.app.terminal;

import android.annotation.SuppressLint;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.TextUtils;
import android.text.style.ForegroundColorSpan;
import android.text.style.RelativeSizeSpan;
import android.text.style.StyleSpan;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.ListView;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.core.content.ContextCompat;

import com.destian.termux.R;
import com.destian.termux.app.TermuxActivity;
import com.destian.termux.shared.termux.shell.command.runner.terminal.TermuxSession;
import com.destian.termux.shared.theme.NightMode;
import com.destian.termux.shared.theme.ThemeUtils;
import com.destian.termux.terminal.TerminalSession;

import java.util.List;
import java.util.TimeZone;

public class TermuxSessionsListViewController extends ArrayAdapter<TermuxSession> implements AdapterView.OnItemClickListener, AdapterView.OnItemLongClickListener {

    final TermuxActivity mActivity;

    final StyleSpan boldSpan = new StyleSpan(Typeface.BOLD);
    final StyleSpan italicSpan = new StyleSpan(Typeface.ITALIC);

    public TermuxSessionsListViewController(TermuxActivity activity, List<TermuxSession> sessionList) {
        super(activity.getApplicationContext(), R.layout.item_terminal_sessions_list, sessionList);
        this.mActivity = activity;
    }

    @SuppressLint("SetTextI18n")
    @NonNull
    @Override
    public View getView(int position, View convertView, @NonNull ViewGroup parent) {
        View sessionRowView = convertView;
        if (sessionRowView == null) {
            LayoutInflater inflater = mActivity.getLayoutInflater();
            sessionRowView = inflater.inflate(R.layout.item_terminal_sessions_list, parent, false);
            // v1.6.3: latar tema gelap dipasang SEKALI saat baris dibuat. Dulu dipasang setiap getView; dengan
            // penyegaran tiap detik itu memutus efek sentuh (ripple) di tengah jalan.
            if (ThemeUtils.shouldEnableDarkTheme(mActivity, NightMode.getAppNightMode().getName())) {
                sessionRowView.setBackground(
                    ContextCompat.getDrawable(mActivity, R.drawable.session_background_black_selected));
            }
        }

        TextView sessionTitleView = sessionRowView.findViewById(R.id.session_title);

        TerminalSession sessionAtRow = getItem(position).getTerminalSession();
        if (sessionAtRow == null) {
            sessionTitleView.setText("sesi kosong");
            return sessionRowView;
        }

        boolean shouldEnableDarkTheme = ThemeUtils.shouldEnableDarkTheme(mActivity, NightMode.getAppNightMode().getName());

        String name = sessionAtRow.mSessionName;
        String sessionTitle = sessionAtRow.getTitle();

        String numberPart = "[" + (position + 1) + "] ";
        String sessionNamePart = (TextUtils.isEmpty(name) ? "" : name);
        // v8.8: keterangan On/Off selalu ada di baris pertama, jadi judul sesi selalu turun ke baris kedua.
        String sessionTitlePart = (TextUtils.isEmpty(sessionTitle) ? "" : ("\n" + sessionTitle));

        // v8.8: keterangan On (sedang menjalankan perintah) / Off (menunggu di prompt atau sudah selesai).
        final boolean perintahBerjalan = StatusPerintah.sedangBerjalan(sessionAtRow);
        final String statusPart = perintahBerjalan ? "  \u25CF On" : "  \u25CB Off";
        final int statusColor = perintahBerjalan
            ? (shouldEnableDarkTheme ? 0xFF66BB6A : 0xFF2E7D32)
            : (shouldEnableDarkTheme ? 0xFF9E9E9E : 0xFF757575);

        // v1.6.3: baris 2 = tanggal dan jam sesi dibuat, baris 3 = lama berjalan (atau lama sampai selesai).
        final String waktuPart = "\n" + KeteranganWaktuSesi.tanggalJam(sessionAtRow.getWaktuMulaiMs(), TimeZone.getDefault())
            // Sengaja bukan "Aktif": di sebelah keterangan Off kata itu terbaca seperti saling bertentangan.
            + "\n" + (sessionAtRow.isRunning() ? "Lama sesi " : "Selesai, lama ")
            + KeteranganWaktuSesi.lama(sessionAtRow.getLamaBerjalanMs());

        String fullSessionTitle = numberPart + sessionNamePart + statusPart + waktuPart + sessionTitlePart;
        final int akhirNama = numberPart.length() + sessionNamePart.length();
        final int akhirStatus = akhirNama + statusPart.length();
        SpannableString fullSessionTitleStyled = new SpannableString(fullSessionTitle);
        fullSessionTitleStyled.setSpan(boldSpan, 0, akhirNama, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        fullSessionTitleStyled.setSpan(new StyleSpan(Typeface.BOLD), akhirNama, akhirStatus, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        fullSessionTitleStyled.setSpan(new ForegroundColorSpan(statusColor), akhirNama, akhirStatus, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        // v1.6.3: waktu sedikit lebih kecil dan abu-abu supaya nomor, nama, dan On/Off tetap paling menonjol.
        final int akhirWaktu = akhirStatus + waktuPart.length();
        fullSessionTitleStyled.setSpan(new RelativeSizeSpan(0.86f), akhirStatus, akhirWaktu, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        fullSessionTitleStyled.setSpan(new ForegroundColorSpan(shouldEnableDarkTheme ? 0xFFB0B0B0 : 0xFF616161),
            akhirStatus, akhirWaktu, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        if (akhirWaktu < fullSessionTitle.length())
            fullSessionTitleStyled.setSpan(italicSpan, akhirWaktu, fullSessionTitle.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);

        sessionTitleView.setText(fullSessionTitleStyled);

        boolean sessionRunning = sessionAtRow.isRunning();

        if (sessionRunning) {
            sessionTitleView.setPaintFlags(sessionTitleView.getPaintFlags() & ~Paint.STRIKE_THRU_TEXT_FLAG);
        } else {
            sessionTitleView.setPaintFlags(sessionTitleView.getPaintFlags() | Paint.STRIKE_THRU_TEXT_FLAG);
        }
        int defaultColor = shouldEnableDarkTheme ? Color.WHITE : Color.BLACK;
        int color = sessionRunning || sessionAtRow.getExitStatus() == 0 ? defaultColor : Color.RED;
        sessionTitleView.setTextColor(color);
        return sessionRowView;
    }

    /**
     * v1.6.3: perbarui isi baris yang sedang TERLIHAT saja, tanpa notifyDataSetChanged(). Lama sesi berubah tiap
     * detik; menyusun ulang seluruh daftar tiap detik bisa membuat geseran tersendat saat sesi banyak.
     * Tambah/hapus/ganti nama sesi tetap memakai notifyDataSetChanged() seperti biasa.
     */
    public void segarkanBarisTerlihat(@NonNull ListView daftar) {
        final int pertama = daftar.getFirstVisiblePosition();
        for (int i = 0; i < daftar.getChildCount(); i++) {
            final int posisi = pertama + i;
            if (posisi >= getCount()) break;
            getView(posisi, daftar.getChildAt(i), daftar);
        }
    }

    @Override
    public void onItemClick(AdapterView<?> parent, View view, int position, long id) {
        TermuxSession clickedSession = getItem(position);
        mActivity.getTermuxTerminalSessionClient().setCurrentSession(clickedSession.getTerminalSession());
        mActivity.getDrawer().closeDrawers();
    }

    @Override
    public boolean onItemLongClick(AdapterView<?> parent, View view, int position, long id) {
        final TermuxSession selectedSession = getItem(position);
        mActivity.getTermuxTerminalSessionClient().renameSession(selectedSession.getTerminalSession());
        return true;
    }

}
