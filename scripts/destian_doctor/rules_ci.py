"""Aturan khusus project (DTP), GitHub Actions (GHA), Git/push (GIT), dan Termux (TMX)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

from .model import (ERROR, HIGH, INFO, LOW, MEDIUM, NOTE, ROOT, SYMPTOM, WARNING, Rule,
                    install_hint)

TS = "docs/TROUBLESHOOTING.md"


def _hosts_from_following(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    hosts = []
    lines = [text] + [t for _, t in getattr(occ, "after", [])]
    for line in lines:
        for host in re.findall(r"https?://[A-Za-z0-9.-]+", line):
            if host not in hosts:
                hosts.append(host)
    return {"groups": {"hosts": ", ".join(hosts)}} if hosts else None


def _refine_missing_command(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    cmd = g.get("cmd", "")
    return {"groups": {"install": install_hint(cmd)}} if cmd else None


def _refine_failed_after_success(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    """"Build gagal" padahal upstream sudah menulis `Finished successfully (bootstrap-<arch>.zip)` pada percobaan yang sama.

    Itu bukan kegagalan build: kodenya keluar 1 dari EXIT trap upstream (lihat `bootstrap_completed_despite_exit_code`
    di scripts/build-bootstrap.sh). Hanya kit <= 1.3.5 yang masih menganggapnya gagal.
    """
    done = str(getattr(occ, "ctx", {}).get("bootstrap_done", "") or "")
    if not done:
        return None
    return {
        "severity": ERROR, "role": ROOT,
        "title": "Bootstrap sudah berhasil dibangun, tetapi kit menganggapnya gagal (kode keluar upstream 1)",
        "cause": ("Log menulis `[*] Finished successfully ({bootstrap_done})`, artinya arsip bootstrap sudah jadi, tetapi proses upstream tetap keluar dengan kode 1 "
                  "lalu kit mencatat “Build gagal”. Penyebabnya ada di `scripts/build-bootstraps.sh` upstream: EXIT trap `build_bootstrap_trap` memanggil "
                  "`build_bootstrap_killtree \"\" $$`, sehingga `kill \"-\" $$` (sinyal kosong) gagal dan di bawah `set -e` trap itu keluar dengan kode 1 "
                  "SEBELUM sampai ke `exit $build_bootstrap_trap_exit_code`. Akibat lanjutannya, langkah APK (Prepare Android SDK and NDK, Build APK with Gradle) ikut dilewati. "
                  "Tidak ada paket yang rusak."),
        "fixes": ("Pakai kit 1.3.6 atau lebih baru: `scripts/build-bootstrap.sh` kini menerima kode keluar bukan nol bila log upstream menulis "
                  "`Finished successfully` dan `Building bootstraps completed in`, tanpa `Failed to build package`, dan arsip ZIP lolos `unzip -t`.",
                  "Jalankan ulang workflow dengan kit yang diperbarui. Arsip bootstrap dari run ini tidak ikut tersimpan di artifact karena kit berhenti sebelum menyalinnya ke `dist/`."),
    }


# Baris progress curl: `<% total> <total> <% diterima> <diterima> ...`. Ukuran di bawah 100000 byte ditulis polos;
# sesudahnya memakai akhiran k/M/G/T/P (mis. `100 1458k  100 1458k`).
_RX_CURL_PROGRESS = re.compile(r"^\s*(\d{1,3})\s+(\d+[kMGTP]?)\s+(\d{1,3})\s+(\d+[kMGTP]?)\s")


def _refine_checksum(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    """`Wrong checksum for <url>` tepat setelah progress curl yang hanya menerima di bawah 100 KB: kemungkinan besar bukan arsip.

    Arsip source sekecil itu kemungkinan besar halaman web: server asal memindahkan atau menghapus berkas lalu mengalihkan
    alamat lama ke halaman biasa yang tetap menjawab HTTP 200, sehingga curl menganggap unduhan sukses. Kasus nyata:
    run 12 (9 Desember 2026), `dos2unix-7.5.2.tar.gz`, 12477 byte. Menjalankan ulang tidak akan mengubah hasilnya.
    Tanpa baris progress yang terbaca (atau ukurannya wajar) aturan dasar yang dipakai.
    """
    size = ""
    for _n, line in reversed(getattr(occ, "before", None) or []):
        m = _RX_CURL_PROGRESS.match(line)
        if m:  # hanya baris progress TERAKHIR yang dinilai, dan hanya bila sudah 100%
            if m.group(1) == "100" and m.group(3) == "100":
                size = m.group(4)
            break
    if not size.isdigit() or int(size) >= 100000:
        return None
    url = re.search(r"https?://[^\s'\"]+", text)
    return {
        "title": "Unduhan source hanya {size} byte: kemungkinan besar halaman web, bukan arsip (checksum tidak cocok)",
        "cause": ("Progress `curl` tepat di atas pesan ini menunjukkan unduhan hanya {size} byte, jauh lebih kecil dari arsip source pada umumnya, "
                  "jadi yang tersimpan kemungkinan besar halaman web, bukan tar.gz. Penyebab yang biasa: server asal memindahkan atau menghapus berkasnya lalu "
                  "mengalihkan (redirect) alamat lama ke halaman biasa yang tetap menjawab HTTP 200, sehingga curl menganggap unduhan sukses. "
                  "Bila dugaan ini benar, `Actual:` di bawah pesan ini adalah checksum halaman web itu, bukan checksum arsip yang berubah, dan menjalankan ulang akan menghasilkan hal yang sama "
                  "(kasus nyata: run 12, 9 Desember 2026, `dos2unix-7.5.2.tar.gz` dari `waterlan.home.xs4all.nl`, 12477 byte). "
                  "Ini dugaan dari ukuran, bukan dari isi berkas: arsip source yang memang kecil juga bisa sampai di sini, karena itu periksa isinya dulu (langkah pertama)."),
        "fixes": ("Periksa isi unduhan: `curl -sL <URL di baris Wrong checksum> | head -c 300`, atau buka URL itu di browser. Halaman HTML (`<!DOCTYPE`, `<html`) = kasus ini, lanjut ke langkah berikutnya. "
                  "Arsip valid yang isinya berubah (`curl -sL <URL> | tar -tz | head` menampilkan daftar berkas) = kasus checksum berubah: pakai `config/source-checksum-overrides.txt` (lihat saran DTP-027 yang umum).",
                  "Jangan jalankan ulang: server menjawab halaman yang sama dan build berhenti di paket yang sama setelah puluhan menit.",
                  "Kit 1.5.2 atau lebih baru menganggap sumber yang menjawab HTTP 200 tetapi bukan arsip sebagai mati, lalu memakai `config/source-url-overrides.txt` "
                  "(baris: `<paket> <versi> <sha256> <url-arsip>`) bila paketnya ada di sana. Bila log ini dari kit yang lebih lama, perbarui kit.",
                  "Bila paketnya belum ada di berkas itu, tambahkan barisnya dari resep upstream terbaru (`TERMUX_PKG_VERSION`, `TERMUX_PKG_SRCURL`, `TERMUX_PKG_SHA256`) "
                  "setelah memeriksa arsipnya, atau daftarkan mirror dengan nama berkas yang sama di `config/source-mirrors.txt` (sha256 arsip mirror harus sama dengan resep).",
                  "Atau pakai ref upstream yang resepnya sudah diperbarui (`TERMUX_PACKAGES_REF`)."),
        "groups": {"size": size, "url": url.group(0) if url else ""},
    }


DTP = [
    Rule(
        "DTP-001", ERROR, "Jaringan/Sumber", "Server sumber tidak dapat dijangkau dari runner",
        "Pemeriksaan koneksi menemukan host sumber yang tidak bisa dihubungi, jadi build dihentikan di awal "
        "supaya tidak membuang berjam-jam. Host: {hosts|lihat baris di bawah pesan ini}.",
        ("Cek apakah host tersebut sedang bermasalah (buka di browser atau lihat halaman status penyedianya).",
         "Jalankan ulang workflow setelah host pulih: Actions → pilih run → **Re-run all jobs**.",
         "Jangan menaikkan **Build attempts** untuk kasus ini; percobaan ulang tidak membantu selama host mati.",
         "Hanya bila yakin pemeriksaan ini keliru: set `TERMUX_PREFLIGHT_WAIT_SECONDS=0` untuk melewatinya."),
        patterns=(r"Host berikut masih tidak dapat dijangkau", r"Server sumber tidak dapat dijangkau dari runner"),
        sample="[2026-11-18 07:49:12 UTC] Host berikut masih tidak dapat dijangkau (sebelum build):\n  - https://codeberg.org",
        lookahead=4, refine=_hosts_from_following, refs=(TS,)),
    Rule(
        "DTP-002", ERROR, "Docker/NDK", "NDK di image Docker tidak sama dengan yang diharapkan source",
        "Image builder `ghcr.io/termux/package-builder:latest` berisi NDK yang berbeda dari yang dicari source "
        "upstream, sehingga build berhenti seketika pada paket pertama (biasanya `bash`).",
        ("Biarkan **Builder image = auto** (bawaan): kit membangun image dari `scripts/Dockerfile` source lalu mengulang build.",
         "Bila sudah `auto` dan error tetap muncul, buka `image-build.log` di artifact; build image biasanya gagal karena disk penuh atau server paket tidak terjangkau.",
         "Bila error NDK muncul lagi setelah image dibangun, source `infra-improvs` tidak konsisten dengan Dockerfile-nya: coba ref lain lewat `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml`.",
         "Mode `pull` mematikan pencocokan otomatis ini; jangan dipakai bila error ini muncul."),
        patterns=(r"(?:ERROR:\s*|^)NDK not pointing at a directory(?:!|$)",),
        sample="ERROR: NDK not pointing at a directory!", refs=(TS,)),
    Rule(
        "DTP-003", ERROR, "Konfigurasi", "Format properties.sh upstream berubah (package ID tidak bisa diganti dengan aman)",
        "Kit hanya mengganti `TERMUX_APP__PACKAGE_NAME=\"com.termux\"` bila deklarasinya persis satu. Build dihentikan "
        "dengan sengaja supaya tidak menghasilkan bootstrap `com.termux` tanpa disadari.",
        ("Buka `scripts/properties.sh` pada ref upstream yang dipakai dan cari deklarasi `TERMUX_APP__PACKAGE_NAME`.",
         "Setelah memastikan deklarasi package ID yang baru, perbarui pola penggantian di blok Python “Fail closed” pada `scripts/build-bootstrap.sh`.",
         "Atau pakai `TERMUX_PACKAGES_REF` lain yang formatnya masih cocok. Jangan menonaktifkan pemeriksaan ini."),
        patterns=(r"Expected exactly one TERMUX_APP__PACKAGE_NAME",),
        sample='Expected exactly one TERMUX_APP__PACKAGE_NAME="com.termux" line; found 0. Upstream changed; refusing to build for an uncertain package ID.',
        refs=(TS,)),
    Rule(
        "DTP-004", ERROR, "Konfigurasi", "Alias TERMUX_APP_PACKAGE tidak ditemukan di properties.sh upstream",
        "Upstream mengubah cara `TERMUX_APP_PACKAGE` diturunkan dari `TERMUX_APP__PACKAGE_NAME`, sehingga penggantian package ID tidak lagi terjamin.",
        ("Baca `scripts/properties.sh` upstream dan pastikan `TERMUX_APP_PACKAGE=\"$TERMUX_APP__PACKAGE_NAME\"` masih ada.",
         "Perbarui pemeriksaan di `scripts/build-bootstrap.sh` setelah memahami perubahannya, atau pakai ref upstream yang lebih lama."),
        patterns=(r"Expected TERMUX_APP_PACKAGE compatibility alias not found",),
        sample="Expected TERMUX_APP_PACKAGE compatibility alias not found; review upstream properties.sh."),
    Rule(
        "DTP-005", ERROR, "Input", "Application ID tidak valid",
        "Application ID (package) ditolak. Jalur B: huruf dan angka dipisahkan titik (tanpa `_` atau `-`) dan tidak memuat `com.termux` "
        "selain `com.termux` itu sendiri. Jalur A: huruf, angka, dan `_` dipisahkan titik, maksimum 33 karakter.",
        ("Ganti nilai `name` (jalur B) atau `TERMUX_APP_PACKAGE` (jalur A) dengan ID yang valid.",
         "Tiap bagian dipisah titik harus diawali huruf; minimal dua bagian (mis. `com.destian.termux`).",
         "Package ID harus konsisten dengan data dir, prefix, dan konfigurasi aplikasi; jangan mengganti hanya satu sisi."),
        patterns=(r"Application ID (?:tidak valid|terlalu panjang|tidak boleh mengandung)",
                  r"Package name must not contain underscores, dashes, or invalid patterns",
                  r"please choose a unique custom name that does not contain 'com\.termux'"),
        sample="[ERROR] Application ID tidak valid: 'com.my_app'. Gunakan huruf dan angka dipisahkan titik, tanpa garis bawah atau strip.",
        example="com.destian.termux", refs=(TS,)),
    Rule(
        "DTP-006", ERROR, "Input", "Arsitektur tidak valid",
        "Nilai arsitektur bukan salah satu dari `aarch64`, `arm`, `i686`, `x86_64` (atau `all` untuk jalur A).",
        ("Isi arsitektur dengan nilai yang didukung, dipisahkan koma tanpa spasi.",
         "Redmi Note 9 (ARM 64-bit) memakai `aarch64`; pilih `arm` hanya untuk APK 32-bit `armeabi-v7a`."),
        patterns=(r"Arsitektur (?:tidak valid|tidak didukung|tidak dikenal)", r"Daftar arsitektur kosong"),
        sample="[ERROR] Arsitektur tidak didukung: 'mips'. Gunakan aarch64, arm, i686, x86_64, atau all.",
        example="aarch64"),
    Rule(
        "DTP-007", ERROR, "Input", "Daftar paket tambahan tidak valid",
        "Nama paket hanya boleh huruf, angka, `+`, `_`, `.`, `-`, dipisahkan koma TANPA spasi; maksimum 100 paket.",
        ("Perbaiki isian paket tambahan: contoh benar `7zip,git,python`; contoh salah `7zip, git` (ada spasi).",
         "Bila ragu, mulai dengan profile `minimal` atau `standard` lalu tambah paket satu per satu."),
        patterns=(r"Nama paket tidak valid", r"Paket tambahan tidak valid", r"TERMUX_EXTRA_PACKAGES tidak valid",
                  r"Maksimum 100 paket"),
        sample="[ERROR] TERMUX_EXTRA_PACKAGES tidak valid. Gunakan nama paket dipisahkan koma tanpa spasi.",
        example="7zip,git,python"),
    Rule(
        "DTP-008", ERROR, "Input", "Nilai konfigurasi/input workflow tidak valid",
        "Salah satu input atau variabel konfigurasi berada di luar nilai yang diizinkan (angka di luar rentang, "
        "bukan true/false, profile atau plugin yang tidak ada, dan sebagainya).",
        ("Baca pesan `[ERROR]` tepat di atas/di bawah baris ini: pesan itu menyebut nama input dan nilai yang ditolak.",
         "Perbaiki nilainya pada form **Run workflow** lalu jalankan ulang; validasi ini berjalan sebelum build sehingga tidak ada waktu terbuang.",
         "Aturan lengkap tiap input ada di `docs/TROUBLESHOOTING.md` bagian “Job berhenti di langkah Validate inputs”."),
        patterns=(r"harus berupa angka \d+ sampai \d+", r"\bTERMUX_[A-Z0-9_]+ harus (?:true atau false|auto, pull, atau local)",
                  r"Profile tidak dikenal", r"File profile tidak ditemukan", r"Opsi tidak dikenal",
                  r"TERMUX_PREFLIGHT_HOSTS hanya boleh", r"Tipe tidak dikenal", r"Nilai IN_[A-Z0-9_]+ harus true atau false",
                  r"Lokasi instalasi tidak valid", r"Nama plugin tidak valid", r"Plugin tidak ditemukan"),
        sample="[ERROR] TERMUX_BUILD_ATTEMPTS harus berupa angka 1 sampai 5 (nilai: '9').", refs=(TS,)),
    Rule(
        "DTP-009", ERROR, "Verifikasi bootstrap", "File ZIP bootstrap hilang, kosong, atau rusak",
        "Verifikasi pasca-build tidak menemukan `{file|bootstrap-<arsitektur>.zip}` atau ZIP-nya tidak bisa dibaca.",
        ("Buka `build.log` dan cari error pertama sebelum langkah verifikasi; ZIP hanya dibuat bila build upstream selesai.",
         "Pastikan arsitektur yang diminta benar-benar dibangun (input arsitektur).",
         "Unduh ulang artifact; ZIP yang terpotong saat diunduh juga dilaporkan sebagai rusak (cek dengan `unzip -t file.zip`)."),
        patterns=(r"File tidak ada/kosong: (?P<file>\S+)", r"ZIP rusak: (?P<file>\S+)", r"Daftar isi ZIP tidak dapat dibaca: (?P<file>\S+)"),
        sample="[VERIFY ERROR] ZIP rusak: dist/bootstrap-aarch64.zip", refs=(TS,)),
    Rule(
        "DTP-010", ERROR, "Verifikasi bootstrap", "bin/bash tidak ada di dalam bootstrap",
        "ZIP bootstrap tidak berisi `bin/bash`, jadi Termux tidak akan bisa memulai shell.",
        ("Cari error pertama di `build.log` (paket `bash` mungkin gagal dibangun).",
         "Jalankan ulang build penuh; jangan memakai ZIP ini."),
        patterns=(r"bin/bash tidak ditemukan di (?P<file>\S+)",),
        sample="[VERIFY ERROR] bin/bash tidak ditemukan di dist/bootstrap-aarch64.zip"),
    Rule(
        "DTP-011", ERROR, "Verifikasi bootstrap", "SYMLINKS.txt tidak ada di dalam bootstrap",
        "Bootstrap Termux mencatat symlink di `SYMLINKS.txt`; tanpa file itu instalasi pertama akan gagal.",
        ("Pastikan build memakai script `build-bootstraps.sh` upstream yang sama dengan yang dipakai kit (jangan mengubah format ZIP).",
         "Bila baru berganti ref upstream, kembalikan ref ke yang terakhir berhasil."),
        patterns=(r"SYMLINKS\.txt tidak ditemukan di (?P<file>\S+)",),
        sample="[VERIFY ERROR] SYMLINKS.txt tidak ditemukan di dist/bootstrap-aarch64.zip"),
    Rule(
        "DTP-012", ERROR, "Verifikasi bootstrap", "Binary 7zip tidak ada padahal paket 7zip diminta",
        "Profile meminta paket `7zip`, tetapi `bin/7zz`, `7z`, `7za`, atau `7zr` tidak ada di ZIP.",
        ("Pastikan profile (`minimal`, `standard`, `developer`) atau input paket tambahan memuat `7zip`.",
         "Cari di `build.log` apakah paket `7zip` gagal dibangun atau dilewati (mis. karena Skip unneeded subpackages).",
         "Coba matikan **Skip unneeded subpackages** lalu jalankan ulang."),
        patterns=(r"Binary 7zip .{0,60}tidak ditemukan",),
        sample="[VERIFY ERROR] Binary 7zip (bin/7zz, 7z, 7za, atau 7zr) tidak ditemukan di dist/bootstrap-aarch64.zip meskipun profile meminta paket 7zip",
        refs=(TS,)),
    Rule(
        "DTP-013", ERROR, "Verifikasi bootstrap", "Path traversal ditemukan di dalam ZIP",
        "Ada entri ZIP yang memakai `../`. ZIP seperti ini berbahaya bila diekstrak dan ditolak oleh verifikasi.",
        ("Jangan pasang ZIP ini. Cari tahu paket mana yang menghasilkan entri tersebut di `build.log`.",
         "Jalankan ulang build dari source bersih; bila tetap muncul, laporkan ke upstream."),
        patterns=(r"Ditemukan path traversal di (?P<file>\S+)",),
        sample="[VERIFY ERROR] Ditemukan path traversal di dist/bootstrap-aarch64.zip"),
    Rule(
        "DTP-014", ERROR, "Build", "Build selesai tetapi bootstrap tidak ada atau kosong",
        "Script upstream tidak menghasilkan `bootstrap-{arch|<arsitektur>}.zip` (atau ukurannya nol).",
        ("Cari error pertama di `build.log` (bukan yang terakhir).",
         "Pastikan arsitektur yang diminta didukung oleh ref upstream."),
        patterns=(r"Bootstrap tidak ditemukan atau kosong untuk arsitektur (?P<arch>\S+)",),
        sample="[ERROR] Bootstrap tidak ditemukan atau kosong untuk arsitektur aarch64: /x/bootstrap-aarch64.zip"),
    Rule(
        "DTP-015", ERROR, "Git/Sumber", "Gagal meng-clone source upstream setelah 3 percobaan",
        "Repository `{repo|upstream}` (ref `{ref|?}`) tidak dapat di-clone: URL atau ref salah, atau server tidak terjangkau.",
        ("Cek `TERMUX_PACKAGES_REPO` dan `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml`.",
         "Pastikan ref ada: `git ls-remote --heads <URL>` menampilkan daftar branch yang tersedia.",
         "Bila penyebabnya jaringan, jalankan ulang beberapa menit kemudian."),
        patterns=(r"Gagal meng-clone (?P<repo>\S+) \((?P<ref>[^)]+)\) setelah 3 percobaan",),
        sample="[ERROR] Gagal meng-clone https://github.com/agnostic-apollo/termux-packages.git (infra-improvs) setelah 3 percobaan."),
    Rule(
        "DTP-016", WARNING, "Jaringan/Sumber", "Percobaan clone/pull gagal sekali (diulang otomatis)",
        "Kit mencoba ulang clone atau `docker pull` sampai 3 kali. Satu kegagalan biasanya sementara dan tidak perlu tindakan.",
        ("Abaikan bila build akhirnya berhasil. Bila ketiga percobaan gagal, ikuti saran pada temuan error terkait.",),
        patterns=(r"Clone gagal \(percobaan (?P<n>\d+) dari 3\)", r"docker pull gagal \(percobaan (?P<n>\d+) dari 3\)"),
        sample="[2026-11-18 07:40:00 UTC] docker pull gagal (percobaan 1 dari 3).", role=NOTE, confidence=HIGH),
    Rule(
        "DTP-017", ERROR, "Docker/Image", "Image Docker builder tidak dapat disiapkan",
        "Image builder gagal diunduh atau dibangun dari Dockerfile source.",
        ("Buka `image-build.log` di artifact: error pertama di sana adalah penyebabnya (sering disk penuh atau server paket tidak terjangkau).",
         "Coba mode **Builder image = pull** bila source dan image upstream memang cocok, atau `local` untuk memaksa build dari Dockerfile.",
         "Bila disk penuh, kurangi cakupan build (satu arsitektur, profile minimal)."),
        patterns=(r"Gagal membangun image Docker builder", r"Image \S+ tidak dapat diunduh dan tidak ada di lokal",
                  r"Image \S+ tidak ada setelah build", r"Dockerfile builder tidak ditemukan", r"Build image Docker gagal"),
        sample="[ERROR] Gagal membangun image Docker builder dari Dockerfile source. Lihat image-build.log pada artifact.",
        refs=(TS,)),
    Rule(
        "DTP-018", ERROR, "Lingkungan", "Docker tidak tersedia atau daemon tidak dapat diakses",
        "Build bootstrap memerlukan Docker yang berjalan. Di Termux Docker tidak tersedia.",
        ("Di GitHub Actions pakai runner `ubuntu-24.04` (sudah menyediakan Docker); jangan ubah ke runner Android/Windows.",
         "Di Cloud Shell/Linux: pastikan daemon berjalan (`docker info`) dan akunmu boleh memakainya.",
         "Di Termux: jalankan build lewat GitHub Actions, bukan lokal."),
        patterns=(r"Docker tidak tersedia atau daemon tidak dapat diakses",),
        sample="[ERROR] Docker tidak tersedia atau daemon tidak dapat diakses.", refs=(TS,)),
    Rule(
        "DTP-019", ERROR, "Lingkungan", "Perintah wajib tidak ditemukan",
        "Script kit memerlukan perintah `{cmd}` tetapi tidak ada di PATH. {install}",
        ("Pasang perintah tersebut (lihat saran pada penyebab), lalu jalankan ulang.",
         "Di GitHub Actions perintah ini seharusnya sudah ada di `ubuntu-24.04`; bila hilang, cek apakah runner diganti."),
        patterns=(r"Perintah wajib tidak ditemukan: (?P<cmd>\S+)", r"(?P<cmd>unzip) tidak tersedia"),
        sample="[ERROR] Perintah wajib tidak ditemukan: unzip", refine=_refine_missing_command),
    Rule(
        "DTP-020", ERROR, "Build", "Build bootstrap gagal setelah semua percobaan",
        "Pesan penutup dari script build. Ini AKIBAT, bukan penyebab: penyebabnya ada pada error yang lebih awal di log.",
        ("Cari error pertama (bukan yang terakhir) di `build.log`; lihat temuan lain di laporan ini.",
         "Bila daftar “URL yang gagal diunduh” ada di failure-summary, cek host tersebut dulu."),
        patterns=(r"Build gagal setelah (?P<n>\d+) percobaan",),
        sample="[ERROR] Build gagal setelah 2 percobaan. Cari 'Failed to build package' dan 'Failed to download' di build.log.",
        role=SYMPTOM, refs=(TS,), refine=_refine_failed_after_success),
    Rule(
        "DTP-021", ERROR, "Build", "Paket gagal dibangun",
        "Upstream melaporkan paket `{pkg}` ({arch}) gagal dibangun. Itu paket yang sedang dibangun saat error terjadi, "
        "belum tentu paket yang rusak: sering paket pertama yang membutuhkan sumber yang tidak bisa diunduh.",
        ("Cari baris error TEPAT SEBELUM pesan ini di `build.log` (biasanya `Failed to download`, error kompilasi, atau checksum).",
         "Bila penyebabnya download, lihat temuan jaringan di laporan ini dan jalankan ulang setelah host pulih."),
        patterns=(r"Failed to build package '(?P<pkg>[^']+)' for arch '(?P<arch>[^']+)'",),
        sample="Failed to build package 'bash' for arch 'aarch64'", role=SYMPTOM, refs=(TS,)),
    Rule(
        "DTP-022", ERROR, "Build", "Langkah build paket keluar dengan kode error",
        "Script bootstrap upstream mencatat `{pkg}` keluar dengan exit code {code}.",
        ("Lihat error yang mendahului baris ini; baris ini hanya penutup.",),
        # Hanya kode BUKAN nol. Upstream juga mencetak "exited with exit code 0" untuk setiap paket yang sukses
        # (7 baris pada log run 5, 5 Des 2026) dan itu dulu salah dilaporkan sebagai ERROR.
        patterns=(r"\[\*\] Building '(?P<pkg>[^']+)' exited with exit code (?P<code>[1-9]\d*)",),
        sample="[*] Building 'apt' exited with exit code 1", role=SYMPTOM),
    Rule(
        "DTP-023", ERROR, "Build", "Paket hasil build tidak ditemukan (No package file found)",
        "Upstream tidak menemukan berkas `.deb` hasil build. Biasanya karena build subpackage dilewati atau paket tidak menghasilkan keluaran.",
        ("Matikan input **Skip unneeded subpackages** lalu ulangi build.",
         "Pastikan nama paket tambahan benar dan tersedia pada ref upstream; coba profile `minimal` dulu."),
        patterns=(r"No package file found",),
        sample="[*] No package file found for 'xkeyboard-config'", confidence=MEDIUM, refs=(TS,)),
    Rule(
        "DTP-024", ERROR, "Build", "Hasil build (APK/DEB/bootstrap) tidak ditemukan saat dipindahkan",
        "Langkah `mv` tidak menemukan `{path}`: build sebelumnya tidak menghasilkan keluaran itu (gagal diam-diam atau addon dimatikan).",
        ("Cari error pertama di log build di atas langkah ini.",
         "Pastikan addon yang diminta memang aktif; bila `terminal` dimatikan, bootstrap tidak ikut dimasukkan ke APK.",
         "Jalankan ulang setelah penyebab di atas diperbaiki."),
        patterns=(r"mv: cannot stat '(?P<path>[^']*(?:\.apk|\.deb|bootstrap-[^']*|xz-[^']*)[^']*)': No such file or directory",),
        sample="mv: cannot stat 'termux-apps-main/*/app/build/outputs/apk/debug/*.apk': No such file or directory",
        confidence=MEDIUM, role=SYMPTOM, refs=(TS,)),
    Rule(
        "DTP-025", INFO, "Docker", "Image builder lama tidak dihapus (normal)",
        "Pesan peringatan bawaan generator: image lama tidak bisa dihapus karena belum diunduh atau sedang dipakai container lain. Normal pada runner baru.",
        ("Tidak perlu tindakan.",),
        patterns=(r"\[\*\] Warning: not removing Docker package builder image",),
        sample='[*] Warning: not removing Docker package builder image for "F-Droid" Termux, likely because it is either not downloaded yet',
        role=NOTE),
    Rule(
        "DTP-026", INFO, "Build", "Build tidak diulang otomatis",
        "Kit hanya mengulang build untuk kegagalan jaringan/download. Pesan ini menjelaskan kenapa percobaan ulang tidak dilakukan atau dibatalkan.",
        ("Perbaiki penyebab utama (lihat temuan error) lalu jalankan ulang manual.",),
        patterns=(r"Kegagalan tidak tampak seperti masalah download/jaringan", r"Percobaan ulang dibatalkan",
                  r"Server sumber belum pulih"),
        sample="[2026-11-18 08:10:00 UTC] Kegagalan tidak tampak seperti masalah download/jaringan (tidak ada pola itu di 200 baris terakhir log). Build tidak diulang.",
        role=NOTE),
    Rule(
        "DTP-027", ERROR, "Build/Checksum", "Checksum arsip source tidak cocok dengan resep paket",
        "Checksum arsip source tidak sama dengan yang dicatat resep paket. Artinya unduhan rusak/terpotong, isi arsip di server sumber berubah, atau yang terunduh bukan arsip sama sekali (dugaan). "
        "Arsip `archive/<tag>.tar.gz` dari Codeberg/Forgejo dibuat ulang di server, jadi checksumnya bisa berubah walau tag sama. "
        "Server yang memindahkan berkas juga bisa mengalihkan alamat lama ke halaman web yang menjawab HTTP 200: curl menganggapnya sukses padahal isinya HTML "
        "(cirinya: ukuran unduhan hanya puluhan KB di baris progress curl tepat di atas pesan ini).",
        ("Lihat baris progress `curl` tepat di atas pesan ini. Bila ukuran yang diterima hanya puluhan KB (angka polos di bawah 100000, bukan berakhiran `k`/`M`), "
         "yang terunduh halaman web, bukan arsip: jangan jalankan ulang, pakai `config/source-url-overrides.txt` atau mirror (Doctor menampilkan langkahnya bila ukuran itu terbaca). "
         "Bila ukurannya wajar: jalankan ulang sekali, unduhan yang rusak sementara akan terunduh ulang dengan benar.",
         "Bila gagal konsisten pada arsip yang sama, salin baris `Expected:` dan `Actual:` di bawah pesan ini. Untuk checksum yang berubah kit tidak mengganti sumber ke mirror (`config/source-mirrors.txt` hanya untuk server yang tidak bisa dijangkau); "
         "yang didukung adalah `config/source-checksum-overrides.txt` (baris: `<sha256-lama> <sha256-baru> <url-arsip>`). "
         "Script hanya memasangnya bila arsip yang disajikan server sekarang berupa tar.gz valid dengan sha256 persis sama dengan nilai baru, "
         "dan checksum lama memang ada di resep. Periksa dulu isi arsip sebelum menambah baris.",
         "Atau pakai ref upstream yang resepnya sudah diperbarui (`TERMUX_PACKAGES_REF`) atau tunggu upstream memperbarui checksum."),
        patterns=(r"wrong checksum", r"checksum mismatch", r"checksum.{0,60}(?:does not match|differ)"),
        sample="Wrong checksum for foot-1.23.1.tar.gz: Expected: aaaa1111 Actual: bbbb2222",
        confidence=MEDIUM, refs=(TS,), refine=_refine_checksum),
    Rule(
        "DTP-028", INFO, "Build", "Kode keluar upstream bukan nol diabaikan karena bootstrap sudah selesai",
        "Upstream keluar dengan kode {code}, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP lolos pemeriksaan, jadi kit menganggap build BERHASIL. "
        "Penyebab kode itu: EXIT trap `build_bootstrap_trap` di `scripts/build-bootstraps.sh` upstream selalu keluar dengan kode 1 di bawah `set -e` (lihat docs/CHANGELOG.md 1.3.6).",
        ("Tidak perlu tindakan. `dist/build-info.json` mencatat nilainya di `upstream_exit_code_ignored`.",),
        patterns=(r"Upstream keluar dengan kode (?P<code>\d+), tetapi log-nya menyatakan semua bootstrap selesai",),
        sample="[2026-12-06 03:29:51 UTC] Upstream keluar dengan kode 1, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP utuh. Dianggap BERHASIL (EXIT trap upstream melaporkan kode 1 walau build sukses).",
        role=NOTE),
    Rule(
        "DTP-029", ERROR, "Lingkungan", "Android SDK/NDK tidak bisa disiapkan sebelum Gradle",
        "`scripts/prepare-android-sdk.sh` berhenti sebelum Gradle dijalankan: {msg|lihat baris di atas pesan ini}. "
        "Skrip ini dibutuhkan karena `free_runner_space` di `scripts/build-bootstrap.sh` menghapus SDK bawaan runner saat disk sempit, jadi SDK harus dipasang ulang.",
        ("Buka `sdk.log` di artifact `termux-destian-diagnosis-N` (folder `logs/`) dan cari baris `[WARN]` pertama: unduhan cmdline-tools dari dl.google.com, `sdkmanager --install`, atau verifikasi akhir.",
         "Bila penyebabnya jaringan atau server Google sesaat, jalankan ulang tanpa membangun bootstrap lagi: isi `reuse_bootstrap_run_id` dengan ID run yang artifact `dtp-bootstrap`-nya sudah jadi (angka di URL `.../actions/runs/<ID>`).",
         "Bila dl.google.com memang tidak terjangkau dari runner, tambahkan `ANDROID_CMDLINE_TOOLS_URL` (zip cmdline-tools dari sumber lain) pada `env:` langkah \"Prepare Android SDK and NDK\" di `.github/workflows/build-dtp-apk.yml`.",
         "Bila pesannya soal disk, lihat baris `Ruang disk kosong` di `sdk.log`; NDK butuh sekitar 4 GB setelah diekstrak."),
        patterns=(r"\[ERROR\] Android SDK tidak bisa disiapkan: (?P<msg>.*)",),
        sample="[2026-12-06 07:57:41 UTC] [ERROR] Android SDK tidak bisa disiapkan: sdkmanager gagal memasang platform-tools platforms;android-36 build-tools;36.0.0 setelah 3 percobaan.",
        refs=(TS,)),
    Rule(
        "DTP-030", ERROR, "Build", "Subpackage dependensi tidak ditemukan saat merakit bootstrap",
        "Semua paket sudah selesai dibangun, tetapi perakitan bootstrap tidak menemukan berkas `.deb` untuk `{pkg}`, dependensi dari paket lain "
        "(mis. `python` membutuhkan `ncurses-ui-libs`). Penyebab yang umum: opsi **Skip unneeded subpackages** aktif. Upstream memutuskan subpackage "
        "mana yang dibangun saat paket induknya (`ncurses`) pertama kali dibangun untuk paket dasar seperti `bash`; ketika paket tambahan yang "
        "membutuhkan subpackage itu menyusul, induknya sudah berstatus `built - skipping` sehingga subpackage tidak pernah dibuat. Ini bukan masalah "
        "jaringan, NDK, maupun kerusakan paket tambahan itu sendiri.",
        ("Jalankan ulang dengan input **Skip unneeded subpackages** DIMATIKAN (kotak `skip_unneeded_subpackages` di dialog Run workflow). Daftar paket tambahan tidak perlu diubah.",
         "Kit 1.5.4 ke atas mematikan opsi itu otomatis bila ada paket tambahan selain `7zip` (lihat baris `dimatikan otomatis` di awal log build). "
         "Bila pesan ini tetap muncul di kit tersebut, penyebabnya lain: cari baris `Not building subpackage \"{pkg}\"` dan error paket induknya di `build.log`.",
         "Cek dulu di `build.log` apakah baris `Not building subpackage \"{pkg}\" ... since its not a dependency of parent package` memang ada; itu tanda pasti penyebabnya skip subpackage."),
        patterns=(r"No deb file found for package '(?P<pkg>[^']+)'",),
        sample="No deb file found for package 'ncurses-ui-libs'", refs=(TS,)),
    Rule(
        "DTP-031", INFO, "Build", "Pesan configure bawaan paket tcl (itcl) yang tidak menghentikan build",
        "Skrip `configure` milik itcl (bagian dari paket `tcl`, dibangun sebagai dependensi `python`) mencoba menjalankan `-I<folder>` sebagai perintah lalu mencetak "
        "\"No such file or directory\". Itu pesan kosmetik upstream: build `tcl` tetap berlanjut dan menghasilkan paketnya (terbukti pada run 16, 11 Des 2026, "
        "yang sesudahnya masih membangun `python`, `openssh`, dan `which` dengan sukses).",
        ("Tidak perlu tindakan. Jangan menjadikan baris ini penyebab kegagalan; cari error pertama yang BUKAN baris ini (mis. `Failed to build package`, `No deb file found`).",),
        patterns=(r"pkgs/itcl[\d.]*/configure: line \d+: -I\S*: No such file or directory",),
        sample="/home/builder/.termux-build/tcl/src/pkgs/itcl4.2.4/configure: line 9259: -I/home/builder/.termux-build/tcl/src/pkgs/itcl4.2.4: No such file or directory",
        role=NOTE, confidence=MEDIUM),
    Rule(
        "DTP-032", ERROR, "Build", "libunbound gagal dikompilasi: SWIG terbaru meninggalkan $function mentah",
        "Paket `libunbound` (dependensi `gnupg`, jadi dibutuhkan `apt` lewat `gpgv` pada SEMUA profile) gagal dikompilasi: berkas hasil SWIG "
        "`libunbound_wrap.c` memuat `$function` mentah (`use of undeclared identifier '$function'`). Resep upstream memasang `swig` dari PyPI tanpa "
        "batas versi, sehingga hasil build berubah sendiri saat SWIG baru terbit (run 20, 12 Des 2026: swig 4.5.1, padahal run-run sebelumnya lulus). "
        "Ini bukan masalah jaringan, NDK, maupun paket tambahan: build yang sama gagal juga bila daftar paket tambahan dikosongkan.",
        ("Pakai kit 1.6.2 ke atas: `scripts/patch-destian-upstream.py` menahan SWIG di seri 4.3 (SWIG 4.4+ menghapus `$function`) dan mengganti `$function` menjadi `$action` pada `libunbound/python/*.i`.",
         "Bila pesan ini tetap muncul di kit itu, cari dua baris `[PATCH] libunbound` di awal `build.log` (swig ditahan, dan `$function -> $action ... dipasang`). "
         "Bila tidak ada, resep libunbound di ref upstream berubah bentuk dan tambalan perlu disesuaikan.",
         "Jangan mengosongkan paket tambahan atau mengganti profile: `libunbound` tetap dibangun. Jalankan ulang tanpa membangun bootstrap lagi hanya setelah kit diperbarui."),
        patterns=(r"use of undeclared identifier '\$function'",),
        sample="libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '$function'", refs=(TS,)),
    Rule(
        "DTP-033", ERROR, "APK", "APK memuat bootstrap yang berbeda dari bootstrap buatan workflow",
        "Langkah `Verify APK embeds the built bootstrap` membongkar `libtermux-bootstrap.so` di APK dan membandingkannya dengan `dist/bootstrap-{arch}.zip`: "
        "isinya BERBEDA. Penyebab yang pernah terjadi (kit 1.6.0): `downloadBootstrap` di `dtp-app/app/build.gradle` membandingkan ID aplikasi dengan "
        "`com.destian.termux` (hasil penggantian massal nama package) padahal pembandingnya harus ID RESMI `com.termux`. Akibatnya Gradle menghapus bootstrap "
        "buatan sendiri lalu menimpanya dengan bootstrap resmi berprefix `/data/data/com.termux/`; build tetap hijau, tetapi app gagal jalan dengan "
        "`exec(\".../usr/bin/login\"): No such file or directory`.",
        ("JANGAN memasang APK ini. Workflow sengaja tidak mengumpulkannya.",
         "Di `dtp-app/app/build.gradle` pastikan ada `ext.idResmiTermux = \"com.termux\"` dan bahwa `downloadBootstrap` serta task `clean` membandingkan "
         "`project.ext.idAplikasi` dengan `project.ext.idResmiTermux` (bukan dengan `\"com.destian.termux\"`). `python3 scripts/validate-project.py` memeriksa ini.",
         "Buka `gradle.log` di artifact diagnosis (folder `logs/`) dan cari `Deleting local bootstrap` atau `Downloading bootstrap`; keduanya tanda Gradle menimpa bootstrap.",
         "Bila pesan menyebut bootstrap yang BERBEDA tetapi bukan bootstrap resmi, bandingkan `dist/SHA256SUMS` dengan isi APK pada `apk-bootstrap.log`."),
        patterns=(r"APK memuat bootstrap yang BERBEDA dari dist/bootstrap-(?P<arch>[a-z0-9_]+)\.zip",),
        sample="[ERROR] app-debug.apk (arm64-v8a): APK memuat bootstrap yang BERBEDA dari dist/bootstrap-aarch64.zip (2 berkas beda isi, 0 hanya di APK, 0 hanya di dist).",
        refs=(TS,)),
    Rule(
        "DTP-034", ERROR, "Verifikasi bootstrap", "Bootstrap bukan untuk com.destian.termux (prefix lama di berkas inti atau prefix baru tidak ada)",
        "`scripts/verify-bootstrap.sh` menolak `{archive}`: berkas inti (`SYMLINKS.txt`, `bin/login`, `bin/apt`, `etc/apt/*`, dan sejenisnya) masih memuat prefix "
        "`/data/data/com.termux/`, atau tidak ada satu pun berkas yang memuat prefix `/data/data/{app}/`. Bootstrap seperti itu dibangun untuk ID lain; bila dipasang, "
        "shell tidak bisa dijalankan (`exec(\".../usr/bin/login\"): No such file or directory`).",
        ("Bangun ulang bootstrap. Pastikan di awal `build.log` ada `[PATCH] TERMUX_APP__NAMESPACE: 1 baris diubah` dan `TERMUX_APP__PACKAGE_NAME` terpasang untuk `{app}` "
         "(kit menolak build bila tidak).",
         "Jangan menukar dengan bootstrap resmi Termux atau bootstrap dari generator lain: prefix-nya `com.termux`.",
         "Daftar berkas bermasalah ada di `validation.log` (artifact `dtp-bootstrap`/diagnosis). Sebutan di dokumentasi hanya diberi peringatan; hanya berkas inti yang menggagalkan."),
        patterns=(r"Bootstrap (?P<archive>\S+) berprefix com\.termux, bukan (?P<app>[\w.]+)",
                  r"Tidak ada satu pun berkas di (?P<archive>\S+) yang memuat prefix \S+: bootstrap ini bukan untuk (?P<app>[\w.]+)"),
        sample="[VERIFY ERROR] Bootstrap dist/bootstrap-aarch64.zip berprefix com.termux, bukan com.destian.termux. App akan gagal jalan (exec login: No such file or directory). Bangun ulang bootstrap; jangan memakai bootstrap resmi Termux.",
        refs=(TS,)),
    Rule(
        "DTP-035", ERROR, "Struktur repo", "Kit tidak ada di root repo (daftar paket wajib inti tidak ditemukan)",
        "Build berhenti di preflight karena `{path}` tidak ada. Penyebab paling umum: kit TIDAK masuk utuh ke root repo. Bisa karena isi zip "
        "ter-upload ke folder pembungkus (mis. `Termux-Destian-Induk-v1_6_11 (2)/termux-destian-induk/...`), atau upload lewat web GitHub hanya "
        "membawa sebagian berkas (satu upload dibatasi 100 berkas, sedangkan kit ribuan berkas). Hasilnya root berisi campuran versi lama dan baru.",
        ("Dari folder kit di Cloud Shell/Termux jalankan: `bash kirim-ke-github.sh`. Skrip itu menimpa root dengan kit baru dan menghapus folder pembungkus.",
         "Dari 1.6.13 workflow memilih kit bersarang secara otomatis (peringatan `Kit ... ada di folder pembungkus`), tetapi file workflow di repo harus versi 1.6.13 atau lebih baru.",
         "Bila upload manual lewat web GitHub: unggah ISI folder `termux-destian-induk`, bukan folder pembungkusnya, lalu hapus folder pembungkus di repo.",
         "Dari 1.6.15 workflow juga mengekstrak zip kit (`Termux-Destian-Induk*.zip`) yang ikut ter-upload ke repo, dan pesan error-nya menyebut berkas kit yang hilang. Cara paling pasti tetap `bash kirim-ke-github.sh` (upload web terbatas 100 berkas per kali)."),
        patterns=(r"Daftar paket wajib inti tidak ditemukan: (?P<path>\S+)",),
        sample="[ERROR] Daftar paket wajib inti tidak ditemukan: /home/runner/work/R/R/config/paket-wajib-inti.txt"),
    Rule(
        "DTP-036", ERROR, "Build", "command-not-found gagal membuat daftar perintah (generate-db)",
        "`generate-db.js` milik command-not-found tidak menemukan paket pemilik `{path}`. Dugaan: build memakai prefix `com.destian.termux`, sedangkan daftar isi "
        "(Contents) repo resmi yang dibacanya berprefix `com.termux`. Paket ini hanya pelengkap (saran paket saat perintah tak dikenal). "
        "Ini bukan masalah jaringan, NDK, maupun paket tambahan.",
        ("Pakai kit 1.6.23 ke atas: generate-db dibungkus (lihat baris `[PATCH] command-not-found` di awal `build.log`).",
         "Bila tetap muncul di kit itu, biarkan lanjut-saat-error AKTIF: `command-not-found` dikeluarkan dari bootstrap dan build dilanjutkan."),
        patterns=(r"Package name not found for path: (?P<path>\S+)",),
        sample="Package name not found for path: bin/xfce4-session", confidence=MEDIUM, key_groups=(), refs=(TS,)),
    Rule(
        "DTP-037", ERROR, "Build", "APK tidak jadi karena bootstrap belum ada",
        "Langkah APK tetap berjalan walau build bootstrap gagal, jadi `{file|bootstrap-<arch>.zip}` / folder APK tidak ada. Ini akibat, bukan penyebab.",
        ("Perbaiki dulu error build bootstrap di laporan ini (biasanya sebelum `Failed to build package`), lalu jalankan ulang.",),
        patterns=(r"Could not find incbin file '(?P<file>bootstrap-[\w-]+\.zip)'",
                  r"Folder APK tidak ada: (?P<dir>dtp-app/\S+)"),
        sample="termux-bootstrap-zip.S:10:14: error: Could not find incbin file 'bootstrap-aarch64.zip'", role=SYMPTOM, refs=(TS,)),
]


GHA = [
    Rule(
        "GHA-001", ERROR, "GitHub Actions", "File workflow tidak valid",
        "GitHub menolak file workflow `{file|.github/workflows/...}` pada baris {line|?}, kolom {col|?}: {msg|periksa sintaks YAML}.",
        ("Buka file di baris tersebut dan periksa indentasi (hanya spasi), tanda `:`, kutip, dan nama kunci.",
         "Jalankan `python3 scripts/destian-doctor.py scan` untuk menemukan kesalahan YAML sebelum push.",
         "Kunci `on:` yang tidak dikutip kadang dibaca sebagai boolean oleh pemeriksa lain; kit memakai `'on':`."),
        patterns=(r"(?P<file>\.github/workflows/[\w.-]+\.ya?ml)\s*\(Line:\s*(?P<line>\d+),\s*Col:\s*(?P<col>\d+)\):\s*(?P<msg>.*)",
                  r"Invalid workflow file:?\s*(?P<file>\.github/workflows/[\w.-]+\.ya?ml)(?:#L(?P<line>\d+))?",
                  r"You have an error in your yaml syntax on line (?P<line>\d+)",
                  r"Unrecognized named-value: '(?P<msg>[^']+)'",
                  r"The workflow is not valid"),
        sample="The workflow is not valid. .github/workflows/termux-generator.yml (Line: 14, Col: 9): Unexpected value 'optionz'",
        refs=(TS,)),
    Rule(
        "GHA-002", ERROR, "GitHub Actions", "Action atau versi action tidak ditemukan",
        "GitHub tidak menemukan action `{action}` (versi `{ver|?}`): nama atau tag versinya salah, atau repository action-nya tidak ada.",
        ("Cek nama dan versi di halaman Releases/Tags action tersebut lalu perbaiki di file workflow.",
         "Kit memakai `actions/checkout@v7` dan `actions/upload-artifact@v7`; bila GitHub mengubah versi yang tersedia, ganti ke tag mayor yang ada."),
        patterns=(r"Unable to resolve action [`'\"]?(?P<action>[\w./-]+@[\w./-]+)[`'\"]?,? unable to find version [`'\"]?(?P<ver>[\w./-]+)",
                  r"Unable to resolve action [`'\"]?(?P<action>[\w./-]+@[\w./-]+)[`'\"]?,? repository not found"),
        sample="Unable to resolve action `actions/checkout@v99`, unable to find version `v99`"),
    Rule(
        "GHA-003", ERROR, "GitHub Actions", "Token workflow tidak punya izin",
        "`GITHUB_TOKEN` atau token yang dipakai tidak punya izin untuk operasi ini (Resource not accessible).",
        ("Tambahkan izin yang dibutuhkan pada blok `permissions:` di workflow (prinsipnya: sekecil mungkin).",
         "Pada pull request dari fork, token bersifat read-only secara bawaan; operasi tulis tidak akan berhasil.",
         "Untuk personal access token: periksa scope/permission token itu."),
        patterns=(r"Resource not accessible by (?:integration|personal access token)",),
        sample="Error: Resource not accessible by integration"),
    Rule(
        "GHA-004", ERROR, "GitHub Actions", "Kuota penyimpanan artifact penuh",
        "Akun/organisasi mencapai kuota penyimpanan Actions, sehingga artifact baru tidak bisa diunggah.",
        ("Hapus artifact lama: Actions → pilih run lama → hapus artifact, atau hapus run lama.",
         "Turunkan `retention-days` di workflow untuk file besar (bootstrap/APK).",
         "Penggunaan kuota dihitung ulang berkala (sekitar 6–12 jam), jadi hasilnya tidak langsung terlihat setelah menghapus."),
        patterns=(r"(?:Artifact )?storage quota has been hit", r"Failed to CreateArtifact: .*quota"),
        sample="Error: Failed to CreateArtifact: Artifact storage quota has been hit. Unable to upload any new artifacts"),
    Rule(
        "GHA-005", WARNING, "GitHub Actions", "Tidak ada file untuk diunggah sebagai artifact",
        "Langkah upload tidak menemukan file di path `{path|yang ditentukan}`: build tidak menghasilkan keluaran itu.",
        ("Cari penyebabnya di langkah build SEBELUM upload (error pertama di log build).",
         "Pada jalur B, ZIP bootstrap terpisah tidak dibuat bila `terminal` aktif (bootstrap masuk ke APK)."),
        patterns=(r"No files were found with the provided path:? (?P<path>.*?)\.? No artifacts will be uploaded",
                  r"No files were found with the provided path"),
        sample="Warning: No files were found with the provided path: dist/. No artifacts will be uploaded.",
        role=SYMPTOM, confidence=MEDIUM),
    Rule(
        "GHA-006", WARNING, "GitHub Actions", "Job/run dibatalkan",
        "Run dibatalkan oleh pengguna, oleh batas waktu, atau oleh aturan concurrency.",
        ("Bila bukan kamu yang membatalkan, cek apakah ada run baru yang memakai `concurrency` yang sama.",
         "Workflow kit memakai `cancel-in-progress: false`, jadi run baru menunggu, bukan membatalkan run lama."),
        patterns=(r"The (?:job|run) was canceled", r"##\[error\]The operation was canceled",
                  r"Canceling since a higher priority waiting request"),
        sample="##[error]The operation was canceled.", role=NOTE, confidence=MEDIUM),
    Rule(
        "GHA-007", INFO, "GitHub Actions", "Peringatan deprecation versi Node.js pada action",
        "GitHub memberi tahu bahwa action yang dipakai berjalan di versi Node.js yang akan dihentikan.",
        ("Perbarui versi action ke rilis mayor terbaru.",),
        patterns=(r"Node\.js \d+ actions are deprecated",),
        sample="##[warning]Node.js 20 actions are deprecated. Please update the following actions to use Node.js 24",
        role=NOTE),
    Rule(
        "GHA-008", ERROR, "GitHub Actions", "Proses git/shell di dalam action gagal",
        "Sebuah action menjalankan proses `{cmd}` yang keluar dengan kode {code}. Penyebab sebenarnya ada di baris error sebelumnya.",
        ("Lihat baris tepat di atas pesan ini; untuk `actions/checkout` biasanya masalah jaringan atau izin repository.",),
        patterns=(r"The process '(?P<cmd>[^']+)' failed with exit code (?P<code>\d+)",),
        sample="The process '/usr/bin/git' failed with exit code 128", role=SYMPTOM, confidence=MEDIUM),
]


GIT = [
    Rule(
        "GIT-001", ERROR, "Git/Push", "Push ditolak: token tidak punya izin `workflow`",
        "GitHub menolak mengubah file workflow `{wf|.github/workflows/*}` karena token tidak punya izin workflow.",
        ("Token klasik: buat token baru dengan scope **`repo`** dan **`workflow`** (Settings → Developer settings → Personal access tokens).",
         "Token fine-grained: beri izin repository **Workflows: Read and write** dan **Contents: Read and write**.",
         "Pakai GitHub CLI: `gh auth refresh -h github.com -s workflow`.",
         "Alternatif tanpa token: unggah file `.github/workflows/*` lewat web GitHub (Add file → Upload files), lalu push sisanya."),
        patterns=(r"""refusing to allow (?:an? )?[\w ]+? to create or update workflow\s*[`'"]?(?P<wf>\.github/workflows/[\w./-]+)?""",),
        sample="! [remote rejected] main -> main (refusing to allow a Personal Access Token to create or update workflow `.github/workflows/termux-generator.yml` without `workflow` scope)",
        refs=("README.md",)),
    Rule(
        "GIT-002", ERROR, "Git/Push", "Akses tulis ke repository ditolak (403 / Permission denied)",
        "Akun/token yang dipakai tidak punya hak tulis ke repository{repo| ini}.",
        ("Pastikan remote menunjuk ke repository milikmu: `git remote -v`.",
         "Token klasik butuh scope `repo`; token fine-grained butuh **Contents: Read and write** pada repository itu.",
         "Pastikan akun yang login adalah pemilik/kolaborator dengan akses tulis; pada organisasi dengan SSO, otorisasi token untuk SSO.",
         "Pakai `gh auth status` untuk melihat akun yang sedang aktif."),
        patterns=(r"Permission to (?P<repo>[\w.-]+/[\w.-]+?)(?:\.git)? denied to (?P<user>[\w.-]+)",
                  r"unable to access '(?P<url>[^']+)': The requested URL returned error: 403",
                  r"Write access to repository not granted", r"remote: Permission denied"),
        sample="remote: Permission to OWNER/REPO.git denied to user123."),
    Rule(
        "GIT-003", ERROR, "Git/Push", "Autentikasi Git/GitHub gagal",
        "Kredensial tidak diterima atau tidak ada. Password akun tidak lagi bisa dipakai untuk Git lewat HTTPS; harus token atau SSH key.",
        ("Gunakan personal access token sebagai password, atau login dengan `gh auth login`.",
         "Cek login aktif: `gh auth status`; bila token kedaluwarsa, buat token baru.",
         "Jangan menaruh token di dalam URL remote (tersimpan di `.git/config`); pakai credential helper atau `gh auth setup-git`."),
        patterns=(r"Authentication failed", r"could not read (?:Username|Password) for", r"Invalid username or (?:password|token)",
                  r"Support for password authentication was removed", r"HTTP Basic: Access denied", r"Bad credentials",
                  r"You are not logged into any GitHub hosts"),
        sample="remote: Support for password authentication was removed on August 13, 2021."),
    Rule(
        "GIT-004", ERROR, "Git/Push", "Repository tidak ditemukan",
        "URL repository salah, repository belum dibuat, atau repository privat dan akunmu tidak punya akses (GitHub menampilkan pesan yang sama).",
        ("Periksa ejaan URL: `git remote -v`; perbaiki dengan `git remote set-url origin https://github.com/OWNER/REPO.git`.",
         "Pastikan repository sudah dibuat dan akunmu punya akses (untuk repo privat).",
         "Pastikan token punya scope `repo` agar bisa melihat repository privat."),
        patterns=(r"remote: Repository not found", r"fatal: repository '(?P<url>[^']+)' not found", r"ERROR: Repository not found"),
        sample="remote: Repository not found."),
    Rule(
        "GIT-005", ERROR, "Git/Push", "Push ditolak: remote punya commit yang belum ada di lokal",
        "Branch remote lebih maju dari branch lokalmu (non-fast-forward).",
        ("Ambil dan gabungkan dulu: `git pull --rebase origin main` (ganti `main` sesuai branch), lalu `git push`.",
         "Jangan memakai `git push --force` kecuali yakin ingin menimpa isi remote."),
        patterns=(r"\[rejected\]\s+\S+\s+->\s+\S+\s+\((?:fetch first|non-fast-forward)\)",
                  r"Updates were rejected because (?:the remote contains work|the tip of your current branch is behind)"),
        sample=" ! [rejected]        main -> main (fetch first)"),
    Rule(
        "GIT-006", ERROR, "Git/Push", "Branch/commit belum ada (src refspec tidak cocok)",
        "Tidak ada commit pada branch `{ref|yang di-push}` atau nama branch lokal berbeda (mis. `master` vs `main`).",
        ("Buat commit dulu: `git add -A && git commit -m \"pesan\"`.",
         "Samakan nama branch: `git branch -M main`, lalu `git push -u origin main`."),
        patterns=(r"error: src refspec (?P<ref>\S+) does not match any",),
        sample="error: src refspec main does not match any"),
    Rule(
        "GIT-007", ERROR, "Git", "Folder ini bukan repository Git",
        "Perintah git dijalankan di luar folder repository (tidak ada `.git`).",
        ("Masuk ke folder repository (`cd` ke root project) atau jalankan `git init` bila memang repository baru.",),
        patterns=(r"fatal: not a git repository",),
        sample="fatal: not a git repository (or any of the parent directories): .git"),
    Rule(
        "GIT-008", ERROR, "Git", "Histori Git tidak berhubungan",
        "Repository lokal dan remote dibuat terpisah sehingga tidak punya commit awal yang sama.",
        ("Bila remote memang kosong/boleh ditimpa dari lokal, push langsung. Bila ingin menggabungkan: `git pull origin main --allow-unrelated-histories`.",),
        patterns=(r"refusing to merge unrelated histories",),
        sample="fatal: refusing to merge unrelated histories"),
    Rule(
        "GIT-009", ERROR, "Git/Push", "Autentikasi SSH gagal",
        "Kunci SSH tidak diterima server atau host key belum dikenal.",
        ("Pakai HTTPS dengan token, atau daftarkan kunci SSH di GitHub (Settings → SSH keys) dan uji dengan `ssh -T git@github.com`.",),
        patterns=(r"Permission denied \(publickey", r"Host key verification failed"),
        sample="git@github.com: Permission denied (publickey)."),
    Rule(
        "GIT-010", ERROR, "Git/Push", "Koneksi Git terputus saat push/fetch",
        "Server menutup koneksi di tengah transfer. Penyebab umum: file terlalu besar untuk satu push, jaringan tidak stabil, atau batas ukuran HTTP.",
        ("Untuk push besar: `git config http.postBuffer 524288000` lalu ulangi.",
         "Periksa ukuran file yang ikut ter-commit (APK/ZIP/hasil build tidak boleh masuk repo); lihat `.gitignore` kit.",
         "Ulangi di jaringan yang lebih stabil."),
        patterns=(r"RPC failed; HTTP (?P<code>\d+)", r"send-pack: unexpected disconnect while reading sideband packet",
                  r"fatal: the remote end hung up unexpectedly"),
        sample="error: RPC failed; HTTP 500 curl 22 The requested URL returned error: 500", confidence=MEDIUM),
    Rule(
        "GIT-011", ERROR, "Git/Push", "File melebihi batas 100 MB GitHub",
        "GitHub menolak file besar{file| }{size| }. Batas per file adalah 100 MB.",
        ("Keluarkan file dari commit: `git rm --cached NAMA_FILE`, tambahkan ke `.gitignore`, lalu `git commit --amend --no-edit` bila itu commit terakhir.",
         "Bila file sudah ada di beberapa commit, bersihkan histori dengan `git filter-repo` atau BFG.",
         "Untuk hasil build (APK/ZIP) pakai GitHub Releases atau artifact Actions, bukan commit."),
        patterns=(r"File (?P<file>\S+) is (?P<size>[\d.]+ MB); this exceeds GitHub's file size limit", r"GH001: Large files detected"),
        sample="remote: error: File dist/bootstrap-aarch64.zip is 123.45 MB; this exceeds GitHub's file size limit of 100.00 MB"),
    Rule(
        "GIT-012", ERROR, "Git/Push", "Push ditolak: terdeteksi rahasia (secret) atau aturan repository",
        "GitHub push protection menemukan token/kunci di dalam commit, atau ada aturan repository yang dilanggar.",
        ("Hapus rahasia dari file lalu buat ulang commit: `git reset --soft HEAD~1`, edit file, `git commit` lagi.",
         "CABUT (revoke) token/kunci yang terlanjur tertulis; anggap sudah bocor.",
         "Simpan rahasia di GitHub Secrets atau variabel lingkungan, bukan di kode."),
        patterns=(r"GH013: Repository rule violations found", r"Push cannot contain secrets",
                  r"push declined due to repository rule violations"),
        sample="remote: error: GH013: Repository rule violations found for refs/heads/main."),
    Rule(
        "GIT-013", ERROR, "Git/Sumber", "Branch/tag/ref tidak ada di repository sumber",
        "Ref `{ref}` tidak ditemukan di remote: ejaan salah atau ref sudah dihapus/diganti nama.",
        ("Lihat ref yang tersedia: `git ls-remote --heads URL_REPO` (dan `--tags`).",
         "Perbaiki `TERMUX_PACKAGES_REF` di `.github/workflows/build-dtp-apk.yml` dengan ref yang ada."),
        patterns=(r"Remote branch (?P<ref>\S+) not found in upstream origin", r"couldn't find remote ref (?P<ref>\S+)"),
        sample="fatal: Remote branch infra-improvs not found in upstream origin"),
    Rule(
        "GIT-014", ERROR, "Git/Actions", "Workflow tidak bisa dijalankan lewat `gh workflow run`",
        "Workflow tidak ditemukan atau belum bisa dipicu manual: file belum ada di branch default, tidak punya `workflow_dispatch`, atau nama yang diketik salah.",
        ("Lihat daftar workflow yang dikenali GitHub: `gh workflow list`.",
         "Di kit ini hanya ada satu workflow: file `build-dtp-apk.yml`, nama di GitHub “Termux Destian DTP APK Sekali Jalan”.",
         "Pastikan file ada di branch default (sudah di-push) dan memuat `workflow_dispatch:` di bawah `on:`.",
         "Contoh: `gh workflow run build-dtp-apk.yml -f architectures=aarch64`."),
        patterns=(r"Workflow does not have 'workflow_dispatch' trigger", r"could not find any workflows named (?P<name>.+)",
                  r"HTTP 404: Not Found \(https://api\.github\.com/repos/(?P<repo>[^/]+/[^/]+)/actions/workflows/(?P<wf>[^/]+)/dispatches\)",
                  r"workflow (?P<name>\S+) not found on the default branch"),
        sample="could not create workflow dispatch event: HTTP 422: Workflow does not have 'workflow_dispatch' trigger",
        refs=("README.md",)),
    Rule(
        "GIT-015", ERROR, "Git/Push", "Push gagal (ringkasan)",
        "Pesan penutup dari git bahwa push gagal. Penyebabnya ada di baris `remote:`/`!` sebelumnya.",
        ("Baca baris di atas pesan ini; lihat temuan lain di laporan.",),
        patterns=(r"error: failed to push some refs to '(?P<url>[^']+)'",),
        sample="error: failed to push some refs to 'https://github.com/OWNER/REPO.git'", role=SYMPTOM),
]


GIT_GENERIC = [
    Rule(
        "GIT-016", ERROR, "Git", "Git gagal mengakses URL",
        "Git tidak bisa mengakses `{url}`: {why|lihat pesan}.",
        ("Periksa URL dan koneksi internet; coba buka URL itu di browser.",
         "Bila pesannya soal sertifikat/SSL atau DNS, ikuti saran pada temuan jaringan terkait."),
        patterns=(r"fatal: unable to access '(?P<url>[^']+)': (?P<why>.+)",),
        sample="fatal: unable to access 'https://github.com/OWNER/REPO.git/': Proxy CONNECT aborted",
        confidence=MEDIUM),
]


TMX = [
    Rule(
        "TMX-001", ERROR, "Termux", "Pustaka/binary Termux tidak cocok (CANNOT LINK EXECUTABLE)",
        "Program `{bin}` membutuhkan pustaka yang hilang atau versinya tidak cocok: {why|lihat pesan}. Ini terjadi bila paket Termux hanya sebagian diperbarui.",
        ("Perbarui semua paket: `pkg update && pkg upgrade -y`.",
         "Bila masih gagal, pasang ulang paketnya: `pkg reinstall NAMA_PAKET`.",
         "Bila memakai mirror, jalankan `termux-change-repo` dan pilih mirror yang sinkron."),
        patterns=(r'CANNOT LINK EXECUTABLE\s+"(?P<bin>[^"]+)":\s*(?P<why>.*)',),
        sample='CANNOT LINK EXECUTABLE "git": library "libpcre2-8.so" not found: needed by /data/data/com.termux/files/usr/bin/git'),
    Rule(
        "TMX-002", ERROR, "Termux", "Akses penyimpanan Android ditolak",
        "Termux belum diberi izin penyimpanan sehingga `/sdcard` atau `~/storage` tidak bisa dibaca/ditulis.",
        ("Jalankan `termux-setup-storage` lalu izinkan akses pada dialog Android.",
         "Bila sudah pernah, cabut lalu beri izin lagi lewat Pengaturan Android → Aplikasi → Termux → Izin."),
        patterns=(r"Permission denied.{0,80}(?:/sdcard|/storage/emulated|storage/shared)",
                  r"(?:/sdcard|/storage/emulated|storage/shared)\S*: Permission denied"),
        sample="cp: cannot create regular file '/sdcard/Download/laporan.html': Permission denied",
        confidence=MEDIUM),
]
