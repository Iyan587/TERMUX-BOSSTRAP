package com.destian.termux.app.aturtermux;

import com.destian.termux.terminal.TerminalSession;

import junit.framework.TestCase;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * v1.6.7: pilihan Pengaturan -> Atur Termux. Bagian murni (tanpa Android) dan kecocokan dengan berkas XML-nya.
 * Tes berkas membaca res/ dengan jalur relatif terhadap folder app/ (folder kerja tes Gradle modul app).
 */
public class ModeKirimPerintahTest extends TestCase {

    @Override
    protected void tearDown() {
        TerminalSession.setModeKirim(TerminalSession.MODE_POTONG_OTOMATIS);
    }

    public void testNilaiTersimpanDikenali() {
        assertTrue(ModeKirimPerintah.dariNilai("potong_otomatis") == ModeKirimPerintah.POTONG_OTOMATIS);
        assertTrue(ModeKirimPerintah.dariNilai("tanpa_potong") == ModeKirimPerintah.TANPA_POTONG);
    }

    public void testNilaiTidakDikenalMenjadiBawaan() {
        assertTrue(ModeKirimPerintah.BAWAAN == ModeKirimPerintah.POTONG_OTOMATIS);
        assertTrue(ModeKirimPerintah.dariNilai(null) == ModeKirimPerintah.BAWAAN);
        assertTrue(ModeKirimPerintah.dariNilai("") == ModeKirimPerintah.BAWAAN);
        assertTrue(ModeKirimPerintah.dariNilai("Potong_Otomatis") == ModeKirimPerintah.BAWAAN);
        assertTrue(ModeKirimPerintah.dariNilai("lainnya") == ModeKirimPerintah.BAWAAN);
    }

    public void testTerapkanMeneruskanKeSesi() {
        ModeKirimPerintah.TANPA_POTONG.terapkan();
        assertEquals(TerminalSession.MODE_TANPA_POTONG, TerminalSession.getModeKirim());
        ModeKirimPerintah.POTONG_OTOMATIS.terapkan();
        assertEquals(TerminalSession.MODE_POTONG_OTOMATIS, TerminalSession.getModeKirim());
    }

    public void testBerkasXmlSamaDenganEnum() throws IOException {
        final String pengaturan = baca("src/main/res/xml/atur_termux_preferences.xml");
        assertTrue("kunci preferensi", pengaturan.contains("app:key=\"" + ModeKirimPerintah.KUNCI_PREFERENSI + "\""));
        assertTrue("nilai bawaan", pengaturan.contains("app:defaultValue=\"" + ModeKirimPerintah.BAWAAN.nilai + "\""));

        final List<String> nilaiXml = itemArray(baca("src/main/res/values/arrays.xml"), "atur_termux_mode_values");
        final ModeKirimPerintah[] enumMode = ModeKirimPerintah.values();
        assertEquals(enumMode.length, nilaiXml.size());
        for (int i = 0; i < enumMode.length; i++) assertEquals(enumMode[i].nilai, nilaiXml.get(i));

        final List<String> labelXml = itemArray(baca("src/main/res/values/arrays.xml"), "atur_termux_mode_entries");
        assertEquals(enumMode.length, labelXml.size());
    }

    public void testMenuTerdaftarDiPengaturanUtama() throws IOException {
        final String utama = baca("src/main/res/xml/root_preferences.xml");
        assertTrue(utama.contains("app:key=\"atur_termux\""));
        assertTrue(utama.contains("com.destian.termux.app.fragments.settings.AturTermuxPreferencesFragment"));
    }

    private static String baca(String jalur) throws IOException {
        return new String(Files.readAllBytes(Paths.get(jalur)), StandardCharsets.UTF_8);
    }

    private static List<String> itemArray(String xml, String nama) {
        final Matcher blok = Pattern.compile("<string-array name=\"" + Pattern.quote(nama) + "\">(.*?)</string-array>", Pattern.DOTALL).matcher(xml);
        assertTrue("array " + nama + " tidak ada", blok.find());
        final List<String> hasil = new ArrayList<>();
        final Matcher item = Pattern.compile("<item>(.*?)</item>", Pattern.DOTALL).matcher(blok.group(1));
        while (item.find()) hasil.add(item.group(1).trim());
        return hasil;
    }
}
