package com.destian.termux.terminal;

/**
 * v1.4.3: perilaku bawaan {@link TerminalOutput#tempel(String, boolean)} (dipakai MockTerminalOutput dan semua
 * TerminalOutput yang tidak menimpanya) harus persis sama dengan perilaku paste lama: normalisasi baris baru,
 * pembuangan ESC/C1, dan penanda bracketed paste sebagai satu unit utuh.
 * Tempel bertahap milik TerminalSession diuji di docs/uji-simulasi/TempelSimulasi.java.
 */
public class PasteTest extends TerminalTestCase {

	public void testMultilineBecomesCarriageReturns() {
		withTerminalSized(5, 5);
		mTerminal.paste("a\nb\r\nc");
		assertEquals("a\rb\rc", mOutput.getOutputAndClear());
	}

	public void testBracketedMultilineIsOneUnit() {
		withTerminalSized(5, 5);
		enterString("\033[?2004h");
		mTerminal.paste("a\nb\n");
		assertEquals("\033[200~" + "a\rb\r" + "\033[201~", mOutput.getOutputAndClear());
	}

	public void testEscapeAndC1AreStripped() {
		withTerminalSized(5, 5);
		mTerminal.paste("x\033y\u0085z");
		assertEquals("xyz", mOutput.getOutputAndClear());
	}

	public void testLongSingleLineIsNotTruncated() {
		withTerminalSized(5, 5);
		StringBuilder sb = new StringBuilder();
		for (int i = 0; i < 10000; i++) sb.append((char) ('a' + i % 26));
		mTerminal.paste(sb.toString());
		assertEquals(sb.toString(), mOutput.getOutputAndClear());
	}
}
