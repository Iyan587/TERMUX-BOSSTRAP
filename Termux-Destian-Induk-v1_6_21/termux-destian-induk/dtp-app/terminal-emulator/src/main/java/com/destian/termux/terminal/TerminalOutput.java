package com.destian.termux.terminal;

import java.nio.charset.StandardCharsets;

/** A client which receives callbacks from events triggered by feeding input to a {@link TerminalEmulator}. */
public abstract class TerminalOutput {

    /** Write a string using the UTF-8 encoding to the terminal client. */
    public final void write(String data) {
        if (data == null) return;
        byte[] bytes = data.getBytes(StandardCharsets.UTF_8);
        write(bytes, 0, bytes.length);
    }

    /** Write bytes to the terminal client. */
    public abstract void write(byte[] data, int offset, int count);

    /**
     * v1.4.3: tempel teks yang SUDAH dinormalkan oleh {@link TerminalEmulator#paste(String)} (ESC dan kode C1
     * dibuang, baris baru = CR). Bawaan: persis perilaku lama, yaitu satu tulisan utuh (dibungkus penanda
     * bracketed paste bila diminta). {@link TerminalSession} menimpanya untuk mengirim bertahap.
     */
    public void tempel(String text, boolean bracketed) {
        write(bracketed ? "\033[200~" + text + "\033[201~" : text);
    }

    /** Notify the terminal client that the terminal title has changed. */
    public abstract void titleChanged(String oldTitle, String newTitle);

    /** Notify the terminal client that text should be copied to clipboard. */
    public abstract void onCopyTextToClipboard(String text);

    /** Notify the terminal client that text should be pasted from clipboard. */
    public abstract void onPasteTextFromClipboard();

    /** Notify the terminal client that a bell character (ASCII 7, bell, BEL, \a, ^G)) has been received. */
    public abstract void onBell();

    public abstract void onColorsChanged();

}
