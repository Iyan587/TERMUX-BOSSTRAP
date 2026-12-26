package com.destian.termux.app.terminal;

import junit.framework.TestCase;

public class StatusPerintahTest extends TestCase {

    public void testPromptIdleAdalahOff() {
        // pgrp 100 == tpgid 100: shell sendiri yang memegang terminal
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (bash) S 99 100 100 34816 100 4194560 1 0 0"));
    }

    public void testPerintahBerjalanAdalahOn() {
        // tpgid 250 != pgrp 100: ada perintah di latar depan
        assertTrue(StatusPerintah.perintahDiLatarDepan("100 (bash) S 99 100 100 34816 250 4194560 1 0 0"));
    }

    public void testNamaProsesBerspasiDanBerkurungTetapTerbaca() {
        assertTrue(StatusPerintah.perintahDiLatarDepan("100 (a) b (c)) S 99 100 100 34816 250 4194560"));
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (a) b (c)) S 99 100 100 34816 100 4194560"));
    }

    public void testTanpaTerminalPengendaliAdalahOff() {
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (bash) S 99 100 100 0 -1 4194560"));
    }

    public void testDataRusakAtauNullAdalahOff() {
        assertFalse(StatusPerintah.perintahDiLatarDepan(null));
        assertFalse(StatusPerintah.perintahDiLatarDepan(""));
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (bash)"));
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (bash) S 99 100"));
        assertFalse(StatusPerintah.perintahDiLatarDepan("100 (bash) S 99 x 100 34816 y 4194560"));
    }

    public void testBacaStatProsesYangTidakAdaAdalahNull() {
        // Proses yang sudah hilang tidak boleh membuat daftar sesi gagal: hasilnya null -> Off.
        assertTrue(StatusPerintah.bacaStat(-1) == null);
        assertFalse(StatusPerintah.perintahDiLatarDepan(StatusPerintah.bacaStat(-1)));
    }
}
