"""Aturan jaringan/unduhan (NET) dan sumber daya sistem (SYS)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .model import ERROR, HIGH, INFO, LOW, MEDIUM, NOTE, ROOT, SYMPTOM, WARNING, Rule

TS = "docs/TROUBLESHOOTING.md"

CURL_CODES = {
    "1": "protokol tidak didukung", "3": "format URL salah", "5": "proxy tidak bisa di-resolve",
    "6": "host tidak bisa di-resolve (DNS)", "7": "gagal terhubung ke server", "18": "transfer terputus sebagian",
    "22": "server mengembalikan error HTTP (4xx/5xx)", "23": "gagal menulis hasil unduhan (disk penuh atau pipa tertutup)",
    "26": "gagal membaca berkas lokal", "28": "waktu habis (timeout)", "33": "server tidak mendukung rentang unduhan",
    "35": "negosiasi SSL/TLS gagal", "47": "terlalu banyak pengalihan (redirect)", "52": "server membalas kosong",
    "55": "gagal mengirim data", "56": "gagal menerima data (koneksi direset)", "60": "sertifikat server tidak dipercaya",
    "92": "aliran HTTP/2 dibatalkan server",
}


def _refine_download(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    host = urlparse(g.get("url", "")).hostname or ""
    return {"groups": {"host": host}} if host else None


def _refine_curl(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    code = g.get("code", "")
    return {"groups": {"meaning": CURL_CODES.get(code, "kegagalan curl tidak umum")}}


def _refine_http(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    return {"groups": {"code": g.get("code", "")}}


def _refine_gradle_get(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    code = g.get("code", "")
    return {"groups": {"status": " (HTTP %s)" % code if code else ""}}


EXIT_CODES = {
    "1": "kegagalan umum: perintah terakhir mengembalikan error",
    "2": "perintah shell dipakai salah (argumen/sintaks)",
    "126": "perintah ditemukan tetapi tidak dapat dieksekusi (izin atau format biner)",
    "127": "perintah tidak ditemukan",
    "128": "argumen exit tidak valid atau git gagal (kode 128 sering dari `git`)",
    "130": "dihentikan manual (Ctrl+C)",
    "134": "program abort (SIGABRT)",
    "137": "dibunuh paksa (SIGKILL): hampir selalu RAM habis (OOM killer)",
    "139": "segmentation fault (SIGSEGV)",
    "143": "dihentikan (SIGTERM): runner dimatikan karena sumber daya habis atau job dibatalkan",
}


def _refine_exit(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    code = g.get("code", "")
    meaning = EXIT_CODES.get(code, "perintah keluar dengan kode non-nol")
    out: Dict[str, Any] = {"groups": {"meaning": meaning}}
    if code == "137":
        out.update(role=ROOT, title="Proses dibunuh paksa (exit code 137, kemungkinan RAM habis)",
                   cause="Proses dihentikan paksa oleh sistem (SIGKILL). Di runner/VM ini hampir selalu berarti memori habis (OOM killer).",
                   fixes=("Matikan addon yang tidak dibutuhkan (`gui`, `x11`, `float`, `boot`, `api`, `widget`, `styling`, `tasker`) di jalur B.",
                          "Bangun satu arsitektur saja (`aarch64`) dan profile `minimal`/`standard`.",
                          "Lihat baris `[*] Sumber daya (...)` terakhir di log: `available` pada `free -m` mendekati 0 berarti RAM habis.",
                          "Jalankan ulang; bila tetap terjadi, turunkan `org.gradle.jvmargs` (batas heap) pada project Gradle terkait."))
    elif code == "143":
        out.update(role=ROOT, title="Proses dihentikan (exit code 143 / SIGTERM)",
                   cause="Proses menerima sinyal berhenti. Pada GitHub Actions ini biasanya runner dimatikan karena RAM/disk habis (bukan error kompilasi) atau job dibatalkan.",
                   fixes=("Lihat baris `[*] Sumber daya (...)` terakhir di log: `available` mendekati 0 = RAM habis; `Avail` pada `df -h` mendekati 0 = disk habis.",
                          "Matikan addon yang tidak dibutuhkan (`gui`, `x11`, `float`, `boot`, `api`, `widget`, `styling`, `tasker`) lalu jalankan ulang.",
                          "Sejak 1.1.1 Gradle dijalankan tanpa daemon; bila masih terjadi, gunakan satu arsitektur dan profile lebih kecil.",
                          "Bila kamu yang membatalkan run, abaikan temuan ini."))
    elif code in ("126", "127", "139", "134"):
        out.update(role=ROOT, title="Perintah keluar dengan kode %s" % code,
                   cause="Perintah terakhir keluar dengan kode %s: %s." % (code, meaning),
                   fixes=("Baca baris error di atas pesan ini; kode %s menunjuk langsung ke jenis masalahnya (%s)." % (code, meaning),))
    return out


NET = [
    Rule(
        "NET-001", ERROR, "Jaringan/DNS", "DNS tidak dapat me-resolve host sumber",
        "DNS tidak mengenali `{host|host sumber}`. Ini gangguan di server/domain sumber atau jaringan runner, bukan kesalahan konfigurasi project "
        "(contoh terdokumentasi: `codeberg.org` pada 18 November 2026, lihat docs/TROUBLESHOOTING.md).",
        ("Cek apakah `{host|host sumber}` sedang bermasalah: buka di browser atau lihat halaman status penyedianya.",
         "Jalankan ulang workflow setelah host pulih (Actions → run → **Re-run all jobs**).",
         "Jangan menaikkan **Build attempts** untuk kasus ini; percobaan ulang tidak membantu selama host mati.",
         "Bila terjadi di Termux/Cloud Shell: coba `ping -c1 github.com`, ganti jaringan, atau ganti DNS (mis. 1.1.1.1 atau 8.8.8.8)."),
        patterns=(r"Could not resolve host:?\s*(?P<host>[A-Za-z0-9._-]+)", r"Could not resolve hostname\s+(?P<host>[A-Za-z0-9._-]+)",
                  r"UnknownHostException:?\s*(?P<host>[A-Za-z0-9._-]+)", r"getaddrinfo (?:ENOTFOUND|EAI_AGAIN)\s+(?P<host>[A-Za-z0-9._-]+)",
                  r"Temporary failure in name resolution", r"Name or service not known"),
        sample="curl: (6) Could not resolve host: codeberg.org", refs=(TS,)),
    Rule(
        "NET-002", ERROR, "Jaringan", "Koneksi timeout atau ditolak",
        "Server{host| sumber} tidak merespons tepat waktu atau menolak koneksi. Penyebab umum: server sedang padat/mati, atau jaringan memblokir.",
        ("Jalankan ulang beberapa menit atau jam kemudian.",
         "Bila terjadi berulang pada host yang sama, cek apakah host itu sedang gangguan; kit akan menunggu host pulih sebelum mengulang (lihat `TERMUX_PREFLIGHT_WAIT_SECONDS`).",
         "Di jaringan lokal: matikan VPN/proxy yang memblokir, atau pindah jaringan.",
         "Bila host itu server source paket (ada baris `Failed to download <url>`) dan arsip yang sama ada di mirror resmi, daftarkan di `config/source-mirrors.txt`; jalur A lalu memakai mirror otomatis (sha256 arsip mirror wajib sama dengan resep)."),
        patterns=(r"Connection timed out", r"Operation timed out", r"Connect timed out", r"Read timed out", r"SocketTimeoutException",
                  r"Failed to connect to (?P<host>[\w.-]+) port (?P<port>\d+)", r"Connection refused", r"curl: \(28\)", r"curl: \(7\)",
                  r"Network is unreachable", r"No route to host", r"Max retries exceeded with url", r"Failed to establish a new connection"),
        sample="curl: (28) Connection timed out after 300001 milliseconds", refs=(TS,), lookahead=3),
    Rule(
        "NET-003", ERROR, "Jaringan", "Koneksi terputus di tengah transfer",
        "Koneksi diputus atau direset saat mengunduh. Hampir selalu sementara (jaringan atau server sumber).",
        ("Jalankan ulang workflow; pada jalur A atur **Build attempts** menjadi 2 atau 3 agar kegagalan sementara diulang otomatis.",
         "Bila terjadi saat `git clone/fetch`: ulangi, atau di lokal gunakan `git config --global http.version HTTP/1.1`.",
         "Bila selalu gagal pada URL yang sama, cek URL itu di browser."),
        patterns=(r"Connection reset by peer", r"curl: \((?:18|35|52|55|56)\)", r"RPC failed; curl (?P<code>\d+)", r"early EOF",
                  r"fetch-pack: unexpected disconnect while reading sideband packet", r"SSL_ERROR_SYSCALL", r"GnuTLS recv error",
                  r"TLS connect error", r"HTTP/2 stream \d+ was not closed cleanly", r"Empty reply from server",
                  r"Failure when receiving data from the peer", r"Connection closed by foreign host"),
        sample="error: RPC failed; curl 92 HTTP/2 stream 5 was not closed cleanly: CANCEL (err 8)", lookahead=3),
    Rule(
        "NET-004", ERROR, "Jaringan/TLS", "Sertifikat SSL/TLS tidak dipercaya",
        "Verifikasi sertifikat server gagal. Penyebab umum: daftar CA di sistem kosong/usang, jam sistem salah, atau ada proxy yang mencegat koneksi.",
        ("Perbarui CA: Ubuntu `sudo apt-get install --reinstall ca-certificates && sudo update-ca-certificates`; Termux `pkg install ca-certificates`.",
         "Periksa tanggal/jam sistem (`date`); jam yang jauh meleset membuat sertifikat dianggap belum/sudah tidak berlaku.",
         "Jangan mematikan verifikasi (`-k`, `GIT_SSL_NO_VERIFY`) kecuali sementara untuk diagnosis."),
        patterns=(r"SSL certificate problem", r"curl: \(60\)", r"certificate verify failed", r"CERTIFICATE_VERIFY_FAILED",
                  r"PKIX path building failed", r"SSLHandshakeException", r"x509: certificate", r"server certificate verification failed",
                  r"unable to get local issuer certificate"),
        sample="curl: (60) SSL certificate problem: unable to get local issuer certificate"),
    Rule(
        "NET-005", ERROR, "Jaringan/Unduhan", "URL tidak ditemukan di server (HTTP 404)",
        "File yang diminta sudah tidak ada di server, dan itu permanen (bukan gangguan sementara). Pada build Termux biasanya versi source di resep paket upstream sudah dihapus atau dipindah.",
        ("Jangan menjalankan ulang: berkas yang sudah dihapus tidak akan muncul lagi. Kit berhenti mengulang otomatis untuk HTTP 404/410.",
         "Buka URL yang gagal (lihat baris `Failed to download` di sekitar) di browser untuk memastikan.",
         "Tambahkan satu baris `<paket> <versi> <sha256> <url-baru>` ke `config/source-url-overrides.txt` (nilai dari resep upstream terbaru atau halaman rilis resmi). Override hanya dipasang bila sumber lama terbukti 404/410 dan arsip pengganti cocok persis dengan sha256 itu.",
         "Atau gunakan ref upstream yang lebih baru (`TERMUX_PACKAGES_REF`) yang resepnya sudah diperbarui."),
        patterns=(r"The requested URL returned error: 404", r"status code 404", r"\b404\s+Not Found\b", r"HTTP/\d(?:\.\d)? 404"),
        sample="curl: (22) The requested URL returned error: 404", refs=(TS,)),
    Rule(
        "NET-006", ERROR, "Jaringan/Unduhan", "Server menolak atau membatasi permintaan (HTTP {code})",
        "Server membalas HTTP {code}: akses ditolak (401/403) atau permintaan dibatasi (429, rate limit). Runner bersama sering berbagi IP sehingga kena batas.",
        ("Tunggu beberapa menit lalu jalankan ulang; untuk 429 jeda lebih lama membantu.",
         "Untuk GitHub/registry yang butuh login, gunakan token yang valid.",
         "Untuk 403 pada URL tertentu, cek URL itu di browser; mungkin memang tidak boleh diakses dari IP runner.",
         "Bila itu server source paket (ada baris `Failed to download <url>`), daftarkan mirror resmi di `config/source-mirrors.txt` (arsip mirror harus ber-sha256 sama dengan resep).",
         "Bila bootstrap dari run sebelumnya sudah jadi, isi `reuse_bootstrap_run_id` (ID run, angka di URL run) supaya unduhan source dan build bootstrap dilewati."),
        patterns=(r"The requested URL returned error: (?P<code>40[13]|429)", r"status code (?P<code>40[13]|429)",
                  r"\b(?P<code>40[13]|429)\s+Forbidden\b", r"\b(?P<code>40[13]|429)\s+Unauthorized\b",
                  r"\b(?P<code>40[13]|429)\s+Too Many Requests\b"),
        sample="curl: (22) The requested URL returned error: 429", refine=_refine_http),
    Rule(
        "NET-007", ERROR, "Jaringan/Unduhan", "Server sumber error (HTTP {code})",
        "Server sumber membalas HTTP {code} (gangguan di sisi server). Bukan kesalahan konfigurasi project.",
        ("Jalankan ulang setelah beberapa menit atau jam.",
         "Bila terus gagal, cek halaman status penyedia sumbernya."),
        patterns=(r"The requested URL returned error: (?P<code>5\d\d)", r"status code (?P<code>5\d\d)",
                  r"\b(?P<code>50[0234])\s+Bad Gateway\b", r"\b(?P<code>50[0234])\s+Service Unavailable\b",
                  r"\b(?P<code>50[0234])\s+Gateway Time-?out\b", r"\b(?P<code>50[0234])\s+Internal Server Error\b"),
        sample="curl: (22) The requested URL returned error: 503", refine=_refine_http, lookahead=3),
    Rule(
        "NET-008", ERROR, "Jaringan/Unduhan", "Download source gagal",
        "Termux gagal mengunduh `{url}` (host `{host|?}`). Lihat pesan curl tepat di atasnya untuk alasan sebenarnya (DNS, timeout, 404, dst).",
        ("Cek temuan jaringan lain di laporan ini; biasanya penyebabnya DNS/timeout/404 pada host yang sama.",
         "Buka URL tersebut di browser untuk memastikan masih ada.",
         "Bila host sedang gangguan, tunggu lalu jalankan ulang; jalur A menunggu host pulih sebelum mengulang.",
         "Bila host itu sering gangguan dan arsip yang sama ada di mirror resmi, daftarkan di `config/source-mirrors.txt`; jalur A lalu memakai mirror otomatis (sha256 arsip mirror wajib sama dengan resep)."),
        patterns=(r"Failed to download (?P<url>https?://\S+)",),
        sample="Failed to download https://git.kernel.org/pub/scm/utils/dash/dash.git/snapshot/dash-0.5.13.5.tar.gz",
        refine=_refine_download, refs=(TS,)),
    Rule(
        "NET-009", ERROR, "Jaringan", "curl gagal (kode {code}): {meaning}",
        "curl keluar dengan kode {code} ({meaning}): {msg|tanpa pesan}.",
        ("Cari arti kode di `man curl` (bagian EXIT CODES) bila belum jelas.",
         "Ulangi; bila konsisten gagal, cek URL dan koneksi."),
        patterns=(r"curl: \((?P<code>\d+)\)\s*(?P<msg>.*)",),
        sample="curl: (23) Failure writing output to destination", refine=_refine_curl, confidence=MEDIUM),
    Rule(
        "NET-010", ERROR, "Jaringan/API", "Batas laju API tercapai (rate limit)",
        "Server membatasi jumlah permintaan dari IP/akun ini.",
        ("Tunggu (biasanya hingga satu jam) lalu ulangi.",
         "Gunakan token terautentikasi (batas jauh lebih besar), mis. `GITHUB_TOKEN` pada Actions.",
         "Kurangi jumlah permintaan berulang."),
        patterns=(r"API rate limit exceeded", r"secondary rate limit", r"rate limit exceeded"),
        sample="HTTP 403: API rate limit exceeded for 1.2.3.4."),
    Rule(
        "NET-011", ERROR, "Jaringan/Gradle", "Gradle gagal mengunduh dependensi",
        "Gradle tidak bisa mengambil `{url}`{status}. Penyebab umum: repository (Maven Central, Google, Gradle Plugin Portal) sedang gangguan atau tidak terjangkau.",
        ("Lihat baris `Received status code ...` di sekitarnya untuk alasan pastinya.",
         "Jalankan ulang setelah beberapa menit; repository besar jarang mati lama.",
         "Pastikan host berikut terjangkau dari runner: `repo.maven.apache.org`, `dl.google.com`, `plugins.gradle.org`, `services.gradle.org`."),
        patterns=(r"Could not (?:GET|HEAD|POST) '(?P<url>[^']+)'(?:\. Received status code (?P<code>\d+))?",),
        sample="> Could not GET 'https://dl.google.com/dl/android/maven2/com/android/tools/build/gradle/9.4.0/gradle-9.4.0.pom'. Received status code 503 from server: Service Unavailable",
        refine=_refine_gradle_get, confidence=MEDIUM),
]


SYS = [
    Rule(
        "SYS-001", ERROR, "Sumber daya", "Disk penuh (No space left on device)",
        "Penyimpanan habis di tengah proses. Build dari source butuh puluhan GB; runner GitHub dan Cloud Shell (5 GB home) terbatas.",
        ("Kurangi cakupan: satu arsitektur (`aarch64`), profile `minimal`/`standard`, matikan addon yang tidak perlu.",
         "Cek sisa ruang di log (`df -h`, baris `[*] Sumber daya`) atau jalankan `df -h` di mesin lokal.",
         "Lokal: bersihkan `docker system prune -af`, hapus folder `.work/` dan `dist/` lama; Termux: `pkg clean`.",
         "Kit sudah membersihkan paket besar bawaan runner (`free_runner_space`); bila masih penuh, kurangi cakupan build."),
        patterns=(r"No space left on device", r"\bENOSPC\b", r"Disk quota exceeded", r"not enough space on the disk", r"write error: No space"),
        sample="tar: ./usr/lib/libfoo.so: Cannot write: No space left on device", refs=(TS,)),
    Rule(
        "SYS-002", ERROR, "Sumber daya", "Memori (RAM) habis",
        "Sistem atau program melaporkan kehabisan memori.",
        ("Matikan addon yang tidak dibutuhkan atau bangun satu arsitektur saja.",
         "Kurangi paralelisme build (lihat `-j`/`org.gradle.workers.max`), atau turunkan heap JVM (`org.gradle.jvmargs`).",
         "Bila terjadi di perangkat/VM lokal, tambah swap atau gunakan mesin dengan RAM lebih besar."),
        patterns=(r"Cannot allocate memory", r"std::bad_alloc", r"Out of memory: Killed process", r"\boom-kill\b",
                  r"JavaScript heap out of memory", r"virtual memory exhausted", r"internal compiler error: Killed"),
        sample="c++: fatal error: Killed signal terminated program cc1plus; internal compiler error: Killed (program cc1plus)",
        confidence=MEDIUM),
    Rule(
        "SYS-003", ERROR, "GitHub Actions", "Langkah keluar dengan kode error {code}",
        "Langkah workflow keluar dengan kode {code}: {meaning}. Ini umumnya AKIBAT dari error lain di log; baca error pertama sebelum baris ini.",
        ("Cari error pertama di log langkah ini (bukan yang terakhir); lihat temuan lain di laporan.",),
        patterns=(r"Process completed with exit code (?P<code>\d+)",),
        sample="##[error]Process completed with exit code 1.", role=SYMPTOM, refine=_refine_exit, refs=(TS,)),
    Rule(
        "SYS-004", ERROR, "GitHub Actions", "Runner dimatikan / kehilangan koneksi",
        "Runner menerima sinyal shutdown atau terputus dari server. Bukan error kompilasi: biasanya RAM atau disk habis, atau gangguan di sisi GitHub.",
        ("Lihat baris `[*] Sumber daya (...)` terakhir di log: RAM (`available`) atau disk (`Avail`) mendekati 0 menunjukkan kehabisan sumber daya.",
         "Matikan addon yang tidak dibutuhkan, bangun satu arsitektur, lalu jalankan ulang.",
         "Bila sumber daya terlihat cukup, cek https://www.githubstatus.com lalu jalankan ulang."),
        patterns=(r"The runner has received a shutdown signal", r"lost communication with the server"),
        sample="##[error]The runner has received a shutdown signal. Runner application has been terminated.", refs=(TS,)),
    Rule(
        "SYS-005", ERROR, "GitHub Actions", "Job melewati batas waktu {minutes} menit",
        "Job berjalan lebih lama dari batas waktu ({minutes} menit) dan dihentikan GitHub.",
        ("Bangun satu arsitektur saja (`aarch64`), pakai profile `minimal`/`standard`, dan matikan addon yang tidak perlu.",
         "Pada jalur B, matikan addon besar (`gui`, `x11`) bila tidak dibutuhkan.",
         "Pecah pekerjaan: bangun bootstrap (jalur A) dan APK (jalur B) di run terpisah."),
        patterns=(r"exceeded the maximum execution time of (?P<minutes>\d+) minutes",),
        sample="The job running on runner GitHub Actions 5 has exceeded the maximum execution time of 360 minutes.", refs=(TS,)),
    Rule(
        "SYS-006", ERROR, "Sumber daya", "Proses dibunuh (Killed)",
        "Shell melaporkan sebuah proses `Killed` (SIGKILL). Hampir selalu OOM killer karena RAM habis.",
        ("Kurangi beban memori: satu arsitektur, matikan addon, turunkan heap JVM.",
         "Cek `free -m` di baris `[*] Sumber daya` terakhir pada log."),
        patterns=(r"^(?:\S+: line \d+:\s+)?\d*\s*Killed(?:\s|$)",), flags=0,
        sample="/bin/bash: line 1:  1234 Killed                  java -Xmx8g -jar gradle-launcher.jar", confidence=MEDIUM),
]
