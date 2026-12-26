"""Aturan patch (PAT), Docker (DKR), Gradle/Java/Android (GRD), apt (APT), Python (PY), shell (SHL), dan umum (GEN)."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

from .model import (ERROR, HIGH, INFO, LOW, MEDIUM, NOTE, ROOT, SYMPTOM, WARNING, Rule,
                    install_hint)

TS = "docs/TROUBLESHOOTING.md"


def _ctx(occ: Any, key: str) -> str:
    return str(getattr(occ, "ctx", {}).get(key, "") or "")


def _refine_hunk(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    return {"groups": {"file": _ctx(occ, "patched_file"), "patch": _ctx(occ, "patch")}}


def _refine_java_class(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    try:
        major = int(g.get("major", "0"))
    except ValueError:
        return None
    return {"groups": {"java": str(major - 44)}} if major >= 45 else None


# Kelas bersarang di R (R.string, R.id, ...). javac menulisnya huruf kecil: `location: class string`. Pencocokan SENGAJA
# peka huruf besar-kecil supaya `location: class String` (java.lang.String) tidak dikira resource.
_RES_TYPES = ("string", "id", "layout", "drawable", "color", "style", "xml", "raw", "menu", "mipmap", "dimen", "attr",
              "bool", "integer", "array", "plurals", "anim", "animator", "font", "navigation", "styleable",
              "transition", "interpolator")
_RES_SYMBOL = re.compile(r"symbol:\s+variable\s+(?P<name>\w+)")
_RES_LOCATION = re.compile(r"location:\s+class\s+(?P<kind>%s)\b" % "|".join(_RES_TYPES))


def _missing_android_resource(occ: Any) -> Optional[Tuple[str, str]]:
    """(jenis, nama) bila `cannot find symbol` ini menyebut `R.<jenis>.<nama>` yang tidak ada (butuh 4 baris sesudah error:
    baris kode, tanda ^, `symbol:`, `location:`)."""
    symbol = location = None
    for _, line in getattr(occ, "after", ()):
        symbol = symbol or _RES_SYMBOL.search(line)
        location = location or _RES_LOCATION.search(line)
    if symbol and location:
        return location.group("kind"), symbol.group("name")
    return None


def _refine_compile(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    msg = g.get("msg", "")
    # Resource Android yang dipakai kode tetapi tidak ada di res/: paling sering berkas Java SISA versi lama
    # (run 13, 10 Des 2026: AnimasiLatarView.java -> R.string.animasi_memuat yang sudah dihapus di kit 1.4.0).
    res = _missing_android_resource(occ) if re.search(r"cannot find symbol", msg, re.I) else None
    if res:
        return {
            "groups": {"res": "R.%s.%s" % res},
            "cause": "javac menolak kode di `{file}` baris {line}: resource Android `{res}` tidak ditemukan ({msg}).",
            "fixes_prepend": (
                "Resource `{res}` tidak didefinisikan di folder `res/` mana pun. Cek dulu apakah `{file}` masih ada di kit/zip "
                "yang kamu kirim: bila TIDAK ada di kit tetapi ada di repo, itu berkas SISA versi lama (kode dikirim dengan "
                "menimpa berkas, jadi berkas yang sudah dihapus dari kit tetap tinggal di repo).",
                "Berkas sisa: hapus dari repo (`git rm {file}`, commit, push) dan catat jalurnya di `config/removed-files.txt` "
                "supaya langkah `Remove stale files` di `build-dtp-apk.yml` (kit 1.5.3 ke atas) menghapusnya otomatis pada "
                "build berikutnya.",
                "Bila berkas itu memang bagian dari kit, tambahkan resource `{res}` di `dtp-app/app/src/main/res/` "
                "(string: `values/strings.xml`) atau hapus pemakaiannya dari kode.",
            ),
            "fixes": ("Buka berkas pada baris tersebut dan perbaiki kodenya.",),
        }
    extra = []
    if re.search(r"package [\w.]+ does not exist|cannot find symbol|Unresolved reference|cannot access|No such file or directory", msg, re.I):
        extra.append("Bila ini build jalur B dengan Application ID kustom: periksa apakah penggantian nama "
                     "(`replace_termux_name`) dan pemindahan folder (`migrate_termux_folder_tree`) konsisten; "
                     "cari sisa `com.termux` atau folder `com/termux` yang tidak ikut berpindah.")
        extra.append("Bila yang hilang berasal dari library lain, cari error dependensi (`Could not find ...`) yang lebih awal di log.")
    return {"fixes_prepend": tuple(extra)} if extra else None


def _refine_dependency(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    dep = g.get("dep", "")
    if re.search(r"termux-shared|terminal-view|terminal-emulator|termux-app", dep):
        return {"fixes_prepend": (
            "Library `termux-shared`/`terminal-view` dipublikasikan ke Maven lokal oleh build `termux-app` "
            "(`publishReleasePublicationToMavenLocal`). Bila input **terminal** dimatikan di jalur B (f-droid), "
            "library itu tidak pernah dipublikasikan dan addon tidak menemukannya: aktifkan **terminal**.",)}
    return None


def _refine_missing_cmd(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    cmd = g.get("cmd", "")
    return {"groups": {"install": install_hint(cmd)}} if cmd else None


def _refine_header(g: Dict[str, str], text: str, occ: Any) -> Optional[Dict[str, Any]]:
    if re.search(r"No such file or directory", g.get("msg", ""), re.I):
        return {"fixes_prepend": ("Header/berkas yang di-include tidak ada: pasang paket `-dev` yang menyediakannya atau cek `-I` "
                                  "(include path) dan apakah dependensi paket sudah dibangun lebih dulu.",)}
    return None


PAT = [
    Rule(
        "PAT-001", ERROR, "Patch", "Patch gagal diterapkan (Hunk #{hunk} FAILED)",
        "Patch `{patch|(lihat baris “Applying patch” terakhir)}` tidak cocok dengan source upstream: hunk #{hunk} gagal di baris {line} berkas `{file|?}`. "
        "Source upstream berubah sejak snapshot `app-generator/` dibuat (30 Oktober 2026).",
        ("Cari baris `[*] Applying patch:` terakhir di atas untuk tahu patch mana yang gagal.",
         "Perbarui snapshot `app-generator/` dari termux-generator upstream (lihat `docs/APP-GENERATOR.md`) atau perbarui patch tersebut.",
         "Jangan menghapus patch begitu saja: hasil build bisa tidak konsisten.",
         "Berkas `.rej` menyimpan hunk yang gagal; namanya ada di baris “saving rejects to file”."),
        patterns=(r"Hunk #(?P<hunk>\d+) FAILED at (?P<line>\d+)",),
        sample="Hunk #2 FAILED at 41.", refine=_refine_hunk, key_ctx=("patch", "patched_file"), refs=(TS, "docs/APP-GENERATOR.md")),
    Rule(
        "PAT-002", ERROR, "Patch", "Ringkasan patch gagal",
        "{n} dari {m} hunk gagal diterapkan; hunk yang gagal disimpan di `{rej}`.",
        ("Lihat temuan PAT-001 untuk penyebab dan lokasinya.",),
        patterns=(r"(?P<n>\d+) out of (?P<m>\d+) hunks? FAILED -- saving rejects to file (?P<rej>\S+)",),
        sample="1 out of 1 hunk FAILED -- saving rejects to file termux-app/app/build.gradle.rej", role=SYMPTOM),
    Rule(
        "PAT-003", ERROR, "Patch", "Berkas target patch tidak ditemukan",
        "`patch` tidak menemukan berkas yang harus diubah (baris input {line}). Berkas dipindah/diganti nama di upstream, atau tingkat `-p` tidak cocok.",
        ("Lihat baris `[*] Applying patch:` terakhir untuk mengetahui patch yang bermasalah.",
         "Periksa path di header patch (`--- a/...`) terhadap struktur source upstream terbaru lalu perbarui patch.",
         "Bila baru berganti tipe (f-droid/play-store), pastikan patch ada di folder yang sesuai."),
        patterns=(r"can't find file to patch at input line (?P<line>\d+)",),
        sample="can't find file to patch at input line 5", refine=_refine_hunk, key_ctx=("patch", "patched_file"), refs=(TS,)),
    Rule(
        "PAT-004", ERROR, "Patch", "Patch sudah pernah diterapkan",
        "`patch` mendeteksi patch ini sudah ada di source (working directory tidak bersih), jadi akan dibalik.",
        ("Jalankan build tanpa `--dirty` agar source di-clone ulang bersih (jalur B memanggil `build-termux.sh` tanpa `--dirty`).",
         "Hapus folder hasil clone lama (`termux-packages-main`, `termux-apps-main`) lalu ulangi."),
        patterns=(r"Reversed \(or previously applied\) patch detected",),
        sample="Reversed (or previously applied) patch detected!  Assume -R? [n]", confidence=HIGH),
    Rule(
        "PAT-005", ERROR, "Patch", "Berkas patch rusak/terpotong",
        "`patch` tidak bisa membaca berkas patch: format rusak, terpotong, atau berubah saat disalin/diedit.",
        ("Jalankan `python3 scripts/destian-doctor.py scan` untuk menemukan berkas patch yang rusak beserta baris hunk-nya.",
         "Salin ulang berkas dari sumber asli; pastikan akhir baris LF (bukan CRLF) dan tidak ada spasi/baris yang hilang di editor.",
         "Jangan menyunting patch di aplikasi yang menghapus spasi di akhir baris konteks."),
        patterns=(r"malformed patch at line (?P<line>\d+)", r"patch: \*{4} (?P<msg>.+)", r"Only garbage was found in the patch input",
                  r"unexpected end of file in patch"),
        sample="patch: **** malformed patch at line 12: @@ -1,3 +1,4 @@", refine=_refine_hunk, key_ctx=("patch",)),
    Rule(
        "PAT-006", WARNING, "Patch", "Patch diterapkan dengan fuzz (source mulai bergeser)",
        "Hunk diterapkan dengan fuzz {fuzz}: konteks tidak persis sama dengan yang diharapkan. Hasil biasanya benar, tetapi menandakan upstream mulai berubah.",
        ("Pantau: bila build berikutnya gagal dengan `Hunk FAILED`, perbarui patch yang bersangkutan.",
         "Perbarui snapshot patch dari upstream agar konteksnya cocok lagi."),
        patterns=(r"succeeded at (?P<at>\d+) with fuzz (?P<fuzz>\d+)",),
        sample="Hunk #1 succeeded at 120 with fuzz 2 (offset 3 lines).", role=NOTE),
]


DKR = [
    Rule(
        "DKR-001", ERROR, "Docker", "Tidak bisa terhubung ke daemon Docker",
        "Docker tidak berjalan atau socket `{sock|/var/run/docker.sock}` tidak bisa dijangkau.",
        ("Pastikan daemon berjalan: `docker info`; di Linux `sudo systemctl start docker`.",
         "Di GitHub Actions gunakan runner `ubuntu-24.04` (Docker tersedia).",
         "Termux tidak mendukung Docker: jalankan build lewat GitHub Actions."),
        patterns=(r"Cannot connect to the Docker daemon at (?P<sock>\S+)", r"Is the docker daemon running"),
        sample="Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?", refs=(TS,)),
    Rule(
        "DKR-002", ERROR, "Docker", "Izin ke socket Docker ditolak",
        "Akun pengguna tidak boleh memakai Docker (bukan anggota grup `docker`).",
        ("Tambahkan akun ke grup: `sudo usermod -aG docker $USER`, lalu logout/login atau `newgrp docker`.",
         "Atau jalankan dengan `sudo` (tidak disarankan untuk script build)."),
        patterns=(r"permission denied while trying to connect to the Docker daemon socket",),
        sample="permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock"),
    Rule(
        "DKR-003", ERROR, "Docker", "Batas unduh image Docker tercapai (rate limit)",
        "Registry membatasi unduhan anonim dari IP ini (umum pada runner bersama).",
        ("Jalankan ulang beberapa saat kemudian.",
         "Login ke registry: `docker login` (akun gratis menaikkan batas).",
         "Image builder kit ada di ghcr.io; bila yang terkena adalah base image Docker Hub, ulangi atau gunakan mirror."),
        patterns=(r"toomanyrequests", r"reached your pull rate limit"),
        sample="toomanyrequests: You have reached your pull rate limit. You may increase the limit by authenticating and upgrading"),
    Rule(
        "DKR-004", ERROR, "Docker", "Akses ke image ditolak atau image tidak ada",
        "Registry menolak akses ke image: nama salah, image privat, atau butuh login.",
        ("Periksa nama image dan tag; untuk image privat jalankan `docker login ghcr.io`.",
         "Image builder bawaan kit publik (`ghcr.io/termux/package-builder`); bila diubah, kembalikan ke nilai asli."),
        patterns=(r"pull access denied", r"denied: requested access to the resource is denied", r"unauthorized: authentication required"),
        sample="Error response from daemon: pull access denied for ghcr.io/x/package-builder, repository does not exist or may require 'docker login'"),
    Rule(
        "DKR-005", ERROR, "Docker", "Tag/manifest image tidak ada",
        "Tag image yang diminta tidak ada di registry.",
        ("Periksa tag image (mis. `latest`) dan ejaan nama image; lihat daftar tag di halaman registry.",),
        patterns=(r"manifest unknown", r"manifest for \S+ not found"),
        sample="Error response from daemon: manifest unknown: manifest unknown"),
    Rule(
        "DKR-006", ERROR, "Docker", "Perintah docker tidak ada",
        "Docker belum terpasang di mesin ini.",
        ("Pasang Docker di Linux/Cloud Shell (`sudo apt-get install -y docker.io`).",
         "Termux tidak mendukung Docker: jalankan build lewat GitHub Actions."),
        patterns=(r"docker: command not found", r"command not found: docker", r"docker: not found"),
        sample="bash: docker: command not found", refs=(TS,)),
    Rule(
        "DKR-007", ERROR, "Docker", "Nama container sudah dipakai",
        "Container `{name}` sudah ada (sisa build sebelumnya).",
        ("Hapus container lama: `docker rm -f {name}`, lalu ulangi.",),
        patterns=(r'Conflict\. The container name "?(?P<name>/?[\w.-]+)"? is already in use',),
        sample='docker: Error response from daemon: Conflict. The container name "/com.destian.termux-f-droid-package-builder" is already in use by container "abc".'),
    Rule(
        "DKR-008", ERROR, "Docker/Image", "Langkah build image Docker gagal",
        "Sebuah langkah `RUN` di Dockerfile gagal (kode {code|?}){docker_step| pada langkah ini}. Penyebab sebenarnya ada pada baris error tepat di atasnya.",
        ("Buka `image-build.log` dan baca error pertama sebelum baris ini (biasanya `apt-get`, unduhan, atau disk penuh).",
         "Coba mode **Builder image = pull** bila image upstream cocok dengan source, atau ulangi bila penyebabnya jaringan."),
        patterns=(r'process "[^"]*" did not complete successfully: exit code: (?P<code>\d+)', r"executor failed running \[",
                  r"failed to solve:"),
        sample='ERROR: failed to solve: process "/bin/sh -c apt-get update" did not complete successfully: exit code: 100',
        role=SYMPTOM, confidence=MEDIUM, key_ctx=("docker_step",), key_groups=()),
    Rule(
        "DKR-009", ERROR, "Docker", "Arsitektur image tidak cocok dengan mesin (exec format error)",
        "Image/binary dibuat untuk arsitektur CPU lain dari yang dipakai mesin ini.",
        ("Gunakan mesin x86_64 (runner Actions/Cloud Shell) untuk build ini.",
         "Di mesin ARM, pilih image `--platform linux/amd64` dengan emulasi QEMU (lambat)."),
        patterns=(r"exec format error",),
        sample="standard_init_linux.go:228: exec user process caused: exec format error"),
    Rule(
        "DKR-010", ERROR, "Docker", "Container tidak berjalan / runtime gagal",
        "Docker gagal menjalankan perintah di dalam container (container berhenti atau runtime error).",
        ("Lihat `docker ps -a` untuk status container; hapus yang rusak dengan `docker rm -f NAMA`.",
         "Bila container dihentikan oleh kehabisan memori, kurangi cakupan build."),
        patterns=(r"OCI runtime (?:exec|create) failed", r"container [0-9a-f]{6,} is not running"),
        sample="OCI runtime exec failed: exec failed: unable to start container process: exec: \"bash\": executable file not found in $PATH: unknown",
        confidence=MEDIUM),
    Rule(
        "DKR-011", WARNING, "Docker", "Pesan error dari daemon Docker",
        "Daemon Docker mengembalikan pesan: {msg}.",
        ("Baca pesan lengkapnya; bila hanya muncul saat membersihkan container/image lama, biasanya aman diabaikan.",),
        patterns=(r"Error response from daemon: (?P<msg>.+)",),
        sample="Error response from daemon: conflict: unable to remove repository reference \"ghcr.io/termux/package-builder\" (must force)",
        role=NOTE, confidence=LOW),
]


GRD = [
    Rule(
        "GRD-001", ERROR, "Gradle/Java", "Java kehabisan memori (OutOfMemoryError)",
        "JVM kehabisan memori ({kind|heap}). Gradle/Kotlin daemon menumpuk memori, apalagi tiap aplikasi Termux memakai versi Gradle berbeda.",
        ("Matikan addon yang tidak dibutuhkan (`gui`, `x11`, `float`, `boot`, `api`, `widget`, `styling`, `tasker`).",
         "Kit sudah menurunkan heap `termux-app` ke 4096M dan menjalankan Gradle tanpa daemon; jangan menaikkannya melebihi RAM runner.",
         "Bila terjadi di lokal: tambah RAM/swap atau atur `org.gradle.jvmargs=-Xmx3g` di `gradle.properties` project terkait."),
        patterns=(r"OutOfMemoryError(?::\s*(?P<kind>.*))?",),
        sample="java.lang.OutOfMemoryError: Java heap space", refs=(TS,)),
    Rule(
        "GRD-002", ERROR, "Gradle/Java", "Daemon Gradle mati mendadak",
        "Daemon Gradle berhenti tiba-tiba, hampir selalu karena memori habis.",
        ("Lihat baris `[*] Sumber daya (...)` terakhir di log (RAM/disk).",
         "Matikan addon yang tidak dibutuhkan lalu jalankan ulang."),
        patterns=(r"Gradle build daemon disappeared unexpectedly", r"Daemon will be stopped at the end of the build after running out of JVM memory",
                  r"The daemon has terminated unexpectedly"),
        sample="Gradle build daemon disappeared unexpectedly (it may have been killed or may have crashed)", refs=(TS,)),
    Rule(
        "GRD-003", ERROR, "Android SDK", "Android SDK / build-tools / platform tidak ditemukan",
        "Gradle tidak menemukan Android SDK atau komponen yang dibutuhkan (SDK location, build-tools, atau platform).",
        ("Pastikan `ANDROID_HOME` / `ANDROID_SDK_ROOT` menunjuk ke SDK yang berisi `platforms` dan `build-tools` yang diminta.",
         "Pasang komponen yang diminta: `sdkmanager \"platforms;android-NN\" \"build-tools;X.Y.Z\"`.",
         "Di build kit ini, SDK bawaan runner (`/usr/local/lib/android`) ikut dihapus oleh `free_runner_space` di `scripts/build-bootstrap.sh` saat disk sempit; "
         "sejak 1.3.9 `scripts/prepare-android-sdk.sh` memasangnya ulang. Bila error ini tetap muncul, buka `sdk.log` di artifact diagnosis (folder `logs/`): lihat apakah langkah \"Prepare Android SDK and NDK\" benar-benar jalan dan apa nilai `ANDROID_HOME` sesudahnya (lihat DTP-029)."),
        patterns=(r"SDK location not found", r"ANDROID_HOME (?:is )?not set", r"ANDROID_SDK_ROOT .{0,30}not set",
                  r"The SDK directory .{0,200} does not exist", r"Failed to find Build Tools revision (?P<ver>[\d.]+)",
                  r"Failed to find target with hash string 'android-(?P<api>[\w.]+)'",
                  r"Failed to find Platform SDK with path: platforms;android-(?P<api>[\w.]+)"),
        sample="Failed to find Build Tools revision 35.0.0", confidence=MEDIUM),
    Rule(
        "GRD-004", ERROR, "Android SDK", "Lisensi Android SDK belum diterima",
        "Komponen SDK yang akan dipasang otomatis memerlukan persetujuan lisensi.",
        ("Terima lisensi: `yes | \"$ANDROID_HOME\"/cmdline-tools/latest/bin/sdkmanager --licenses`.",
         "Pada CI, jalankan perintah itu sebelum build, atau gunakan image yang sudah menerima lisensi."),
        patterns=(r"Failed to install the following Android SDK packages as some licences have not been accepted",
                  r"License for package (?P<pkg>.+?) not accepted", r"You have not accepted the license agreements of the following SDK components"),
        sample="Failed to install the following Android SDK packages as some licences have not been accepted."),
    Rule(
        "GRD-005", ERROR, "Gradle/Java", "Versi class Java terlalu baru untuk Gradle/Kotlin ini",
        "Ada class yang dikompilasi dengan Java {java|?} (major {major}), tetapi alat yang membacanya (Gradle, Kotlin, ASM) belum mendukung versi itu.",
        ("Pakai JDK yang didukung Gradle versi project (lihat tabel kompatibilitas di dokumentasi Gradle), atau naikkan versi Gradle/plugin.",
         "Set `JAVA_HOME` ke JDK yang sesuai sebelum build.",
         "Kit memakai JDK bawaan image Docker/runner; jangan mengganti JDK tanpa memeriksa versi Gradle tiap aplikasi."),
        patterns=(r"Unsupported class file major version (?P<major>\d+)",),
        sample="Unsupported class file major version 69", refine=_refine_java_class),
    Rule(
        "GRD-006", ERROR, "Gradle/Java", "Versi Java tidak cocok dengan yang dibutuhkan",
        "Versi JDK yang dipakai tidak sesuai kebutuhan Gradle/Android Gradle Plugin{need| (butuh Java {need})}{have|}.",
        ("Pasang/pilih JDK yang diminta lalu set `JAVA_HOME` ke sana (di CI: langkah `actions/setup-java`).",
         "Kode kit sudah memilih JDK 21 Temurin untuk tipe `play-store` di CI; untuk `f-droid`, JDK mengikuti image/runner.",
         "Alternatif: gunakan versi Gradle/AGP yang mendukung JDK yang terpasang."),
        patterns=(r"requires Java (?P<need>\d+) to run\. You are currently using Java (?P<have>[\d.]+)",
                  r"Unsupported Java\. Your build is currently configured to use Java (?P<have>[\d.]+) and Gradle (?P<gradle>[\d.]+)",
                  r"Could not determine java version from '(?P<have>[^']+)'", r"Cannot find a Java installation on your machine",
                  r"No matching toolchains found for requested specification", r"Dependency requires at least JVM runtime version (?P<need>\d+)"),
        sample="Android Gradle plugin requires Java 17 to run. You are currently using Java 11."),
    Rule(
        "GRD-007", ERROR, "Gradle/Dependensi", "Dependensi tidak ditemukan di repository mana pun",
        "Gradle tidak menemukan `{dep}` di repository yang dikonfigurasi (termasuk Maven lokal).",
        ("Periksa ejaan grup:nama:versi dan apakah repository yang menyimpannya ada di `repositories {}` project.",
         "Bila dependensi seharusnya dipublikasikan oleh langkah build sebelumnya (Maven lokal), pastikan langkah itu berjalan dan berhasil.",
         "Bila baru berganti Application ID, periksa apakah penggantian nama dilakukan konsisten pada penerbit dan pemakai dependensi."),
        patterns=(r"Could not find (?P<dep>[\w.-]+:[\w.-]+:[\w.+-]+)", r"Could not download (?P<dep>\S+)"),
        sample="> Could not find com.destian.termux:termux-shared:0.118.0.", refine=_refine_dependency, confidence=MEDIUM),
    Rule(
        "GRD-008", ERROR, "Kompilasi Java", "Error kompilasi Java",
        "javac menolak kode di `{file}` baris {line}: {msg}.",
        ("Buka berkas pada baris tersebut dan perbaiki kodenya.",
         "Bila berkas berasal dari upstream (bukan kode kamu), kemungkinan patch/penggantian nama merusaknya: periksa patch yang dipakai dan hasil `replace_termux_name`."),
        patterns=(r"(?P<file>[^\s:()]+\.java):(?P<line>\d+): error: (?P<msg>.*)",),
        sample="app/src/main/java/com/destian/termux/app/TermuxActivity.java:123: error: cannot find symbol",
        refine=_refine_compile, lookahead=4),
    Rule(
        "GRD-009", ERROR, "Kompilasi Kotlin", "Error kompilasi Kotlin",
        "Kompiler Kotlin menolak kode di `{file}` baris {line}: {msg}.",
        ("Buka berkas pada baris tersebut dan perbaiki kodenya.",
         "Bila berkas berasal dari upstream, periksa patch dan penggantian nama yang dipakai."),
        patterns=(r"^e: (?:file://)?(?P<file>\S+\.kts?):(?P<line>\d+):(?P<col>\d+)\s+(?P<msg>.*)",
                  r"^e: (?:file://)?(?P<file>\S+\.kts?): \((?P<line>\d+), (?P<col>\d+)\): (?P<msg>.*)"),
        sample="e: file:///home/runner/work/x/app/src/main/kotlin/Foo.kt:12:5 Unresolved reference 'bar'.",
        refine=_refine_compile, flags=re.IGNORECASE),
    Rule(
        "GRD-010", ERROR, "Android", "Gagal menautkan resource Android (AAPT)",
        "AAPT2 gagal memproses resource: {msg|resource tidak ditemukan atau tidak valid}.",
        ("Lihat baris `error:` AAPT yang menyebut berkas XML dan nama resource-nya, lalu perbaiki.",
         "Setelah mengganti Application ID, periksa nama resource/string yang ikut tergantikan oleh penggantian nama massal."),
        patterns=(r"AAPT: error: (?P<msg>.*)", r"error: resource (?P<res>\S+) \(aka [^)]*\) not found", r"Android resource linking failed"),
        sample="AAPT: error: resource android:attr/foo not found.", confidence=MEDIUM),
    Rule(
        "GRD-011", ERROR, "Gradle/Dependensi", "Kelas ganda di beberapa modul",
        "Kelas `{cls}` ada di lebih dari satu dependensi sehingga bentrok.",
        ("Gunakan `./gradlew :app:dependencies` untuk menemukan dua dependensi yang membawanya, lalu `exclude` salah satunya.",),
        patterns=(r"Duplicate class (?P<cls>\S+) found in modules",),
        sample="Duplicate class org.jetbrains.annotations.NotNull found in modules annotations-13.0 and annotations-23.0"),
    Rule(
        "GRD-012", ERROR, "Android", "Manifest merger gagal",
        "AndroidManifest dari modul/library bentrok atau salah.",
        ("Baca baris di bawah pesan ini: ia menyebut atribut/elemen yang bentrok dan berkas asalnya.",
         "Setelah mengganti Application ID, pastikan `sharedUserId`/nama komponen di tiap addon ikut tergantikan secara konsisten."),
        patterns=(r"Manifest merger failed",),
        sample="Manifest merger failed : Attribute application@label value=(Termux) from AndroidManifest.xml:12:9-31", lookahead=2),
    Rule(
        "GRD-013", ERROR, "Gradle", "Task Gradle tidak ada",
        "Task `{task}` tidak dikenal di project ini (nama task berubah di upstream).",
        ("Periksa nama task dengan `./gradlew tasks --all` di project tersebut dan sesuaikan pemanggilan di `app-generator/scripts/termux_generator_steps.sh`.",),
        patterns=(r"Task '(?P<task>[^']+)' not found in (?:root )?project",),
        sample="Task 'publishReleasePublicationToMavenLocal' not found in root project 'termux-app'."),
    Rule(
        "GRD-014", ERROR, "Gradle", "Plugin Gradle tidak ditemukan",
        "Plugin `{plugin}` tidak ditemukan di sumber mana pun (nama/versi salah, atau repository plugin tidak terjangkau).",
        ("Periksa ejaan dan versi plugin di `build.gradle`.",
         "Bila plugin berasal dari Maven lokal, pastikan langkah publikasi berjalan lebih dulu; bila dari Plugin Portal, cek `plugins.gradle.org`."),
        patterns=(r"Plugin \[id: '(?P<plugin>[^']+)'[^\]]*\] was not found in any of the following sources",),
        sample="Plugin [id: 'com.android.application', version: '9.4.0'] was not found in any of the following sources:", confidence=MEDIUM),
    Rule(
        "GRD-015", ERROR, "Gradle/Jaringan", "Gagal mengunduh distribusi Gradle",
        "Wrapper tidak bisa mengunduh distribusi Gradle dari `{url|services.gradle.org}`.",
        ("Biasanya masalah jaringan ke `services.gradle.org`; jalankan ulang beberapa saat kemudian.",
         "Pastikan versi di `gradle/wrapper/gradle-wrapper.properties` ada."),
        patterns=(r"Could not install Gradle distribution from '(?P<url>[^']+)'", r"Could not (?:download|unzip) .{0,80}gradle-[\d.]+-(?:bin|all)\.zip"),
        sample="Could not install Gradle distribution from 'https://services.gradle.org/distributions/gradle-9.2.1-bin.zip'."),
    Rule(
        "GRD-016", ERROR, "Gradle", "Error di file build Gradle (lokasi pasti)",
        "Gradle menunjuk kesalahan di `{file}` baris {line}.",
        ("Buka berkas build tersebut di baris itu; baca baris `* What went wrong:` sesudahnya untuk pesannya.",
         "Bila berkas berasal dari upstream, periksa patch yang mengubahnya (`app-generator/*-patches`)."),
        patterns=(r"(?:Build file|Script|Settings file) '(?P<file>[^']+)' line: (?P<line>\d+)",),
        sample="Build file '/home/runner/work/x/termux-apps-main/termux-app/app/build.gradle' line: 42"),
    Rule(
        "GRD-017", ERROR, "Gradle/Java", "Program eksternal tidak bisa dijalankan oleh Gradle",
        "Java tidak dapat menjalankan program `{prog}`: tidak ada, tidak bisa dieksekusi, atau arsitekturnya tidak cocok.",
        ("Pasang program itu atau betulkan PATH; pada image builder biasanya berarti image tidak cocok dengan source.",
         "Pada mesin ARM dengan image x86 (atau sebaliknya), binary alat build (aapt2, cmake) tidak bisa jalan."),
        patterns=(r'Cannot run program "(?P<prog>[^"]+)"',),
        sample='java.io.IOException: Cannot run program "/opt/android-sdk/build-tools/35.0.0/aapt2": error=2, No such file or directory'),
    Rule(
        "GRD-018", ERROR, "Android NDK", "Android NDK tidak ditemukan",
        "Gradle butuh NDK{ver| } tetapi tidak menemukannya.",
        ("Pasang NDK yang diminta (`sdkmanager \"ndk;VERSI\"`) atau set `ANDROID_NDK_HOME`.",
         "Pada build kit, NDK dari image builder harus cocok dengan source (lihat DTP-002)."),
        patterns=(r"NDK is not installed", r"No version of NDK matched the requested version (?P<ver>\S+)", r"NDK location not found",
                  r"Failed to find NDK"),
        sample="No version of NDK matched the requested version 28.2.13676358", confidence=MEDIUM),
    Rule(
        "GRD-019", ERROR, "Gradle", "Task Gradle gagal: {task}",
        "Gradle melaporkan task `{task}` gagal. Itu lokasi kegagalannya; penyebabnya ada pada error di atas baris ini.",
        ("Baca error tepat di atas (kompilasi, dependensi, atau memori).",
         "Jalankan ulang hanya task itu di lokal untuk melihat error penuh: `./gradlew {task} --stacktrace`."),
        patterns=(r"Execution failed for task '(?P<task>[^']+)'", r"> Task (?P<task>\S+) FAILED"),
        sample="Execution failed for task ':app:compileDebugJavaWithJavac'.", role=SYMPTOM),
    Rule(
        "GRD-020", ERROR, "Gradle", "Penjelasan kegagalan dari Gradle (What went wrong)",
        "Gradle merangkum penyebab kegagalan: {next|lihat baris berikutnya}.",
        ("Baca beberapa baris sesudah penanda ini; Gradle menuliskan task dan alasannya di sana.",
         "Tambahkan `--stacktrace` (dan `--info`) pada pemanggilan Gradle untuk detail bila ringkasan tidak cukup."),
        patterns=(r"^\* What went wrong:",), lookahead=3, role=SYMPTOM, confidence=MEDIUM,
        sample="* What went wrong:\nExecution failed for task ':app:compileDebugJavaWithJavac'."),
    Rule(
        "GRD-021", ERROR, "Gradle", "Build Gradle gagal (ringkasan)",
        "Pesan penutup Gradle bahwa build gagal. Penyebabnya ada pada error yang lebih awal.",
        ("Cari error pertama di log aplikasi yang sedang dibangun (lihat temuan lain).",),
        patterns=(r"FAILURE: Build failed with an exception", r"BUILD FAILED in [\w ]+"),
        sample="BUILD FAILED in 2m 14s", role=SYMPTOM, key_groups=()),
    Rule(
        "GRD-022", INFO, "Gradle", "Fitur Gradle usang dipakai (peringatan Gradle)",
        "Build memakai fitur yang akan dihapus di Gradle {ver|berikutnya}. Tidak menggagalkan build sekarang.",
        ("Abaikan untuk saat ini; ini sumber upstream (bukan kode kit).",),
        patterns=(r"Deprecated Gradle features were used in this build, making it incompatible with Gradle (?P<ver>\S+)",),
        sample="Deprecated Gradle features were used in this build, making it incompatible with Gradle 10.0.", role=NOTE),
    Rule(
        "GRD-023", ERROR, "Gradle/Dependensi", "Gagal me-resolve dependensi",
        "Gradle gagal me-resolve dependensi `{dep|konfigurasi}`. Penyebab sebenarnya ada pada baris di bawahnya (`Could not find`, `Could not GET`, ...).",
        ("Baca beberapa baris di bawah pesan ini untuk alasan akhirnya; lihat juga temuan GRD-007 dan NET-011.",),
        patterns=(r"Could not resolve all (?:files|artifacts|dependencies) for configuration '(?P<conf>[^']+)'",
                  r"Could not resolve (?P<dep>[\w.-]+:[\w.-]+:[\w.+-]+)"),
        sample="> Could not resolve all files for configuration ':app:debugCompileClasspath'.", role=SYMPTOM, lookahead=3),
    Rule(
        "GRD-024", ERROR, "Gradle", "Skrip build mengubah nilai kosong (null) menjadi angka",
        "Skrip build Groovy memanggil `.toInteger()` pada teks `\"null\"` (NumberFormatException). Pola yang paling sering menyebabkannya: "
        "`targetSdkVersion (A ?: B).toString().toInteger()`. Groovy membaca spasi + kurung sebagai pemanggilan metode `targetSdkVersion(...)`, "
        "lalu `.toString().toInteger()` dijalankan pada HASIL pemanggilan itu (kosong, jadi `\"null\"`), bukan pada nilai di dalam kurung. "
        "Penyebab lain: properti di `gradle.properties` tidak ada, sehingga `project.properties.<nama>` bernilai null.",
        ("Hitung nilainya dulu ke variabel, lalu pakai tanpa rantai metode: `def targetSdkDipakai = (System.getenv(\"X\") ?: project.properties.targetSdkVersion).toString().toInteger()` "
         "lalu `targetSdkVersion targetSdkDipakai`. Lokasi barisnya ada di temuan GRD-016 (file dan nomor baris).",
         "Pastikan properti yang dibaca (`minSdkVersion`, `targetSdkVersion`, `compileSdkVersion`) ada di `gradle.properties` modul terkait.",
         "Jangan menaruh `.metode()` setelah `)` pada pemanggilan DSL Android yang memakai spasi sebelum kurung; pakai variabel perantara atau kurung pemanggilan tanpa spasi."),
        patterns=(r'NumberFormatException: For input string: "null"', r'^> For input string: "null"'),
        sample='Caused by: java.lang.NumberFormatException: For input string: "null"'),
]


APT = [
    Rule(
        "APT-001", ERROR, "apt/dpkg", "Paket apt tidak ditemukan",
        "apt tidak menemukan paket `{pkg}`: nama salah, indeks paket belum diperbarui, atau paket tidak ada di rilis Ubuntu ini.",
        ("Perbarui indeks: `sudo apt-get update`, lalu ulangi.",
         "Periksa ejaan nama paket dan ketersediaannya: `apt-cache policy NAMA`."),
        patterns=(r"E: Unable to locate package (?P<pkg>\S+)",),
        sample="E: Unable to locate package libfoo-dev"),
    Rule(
        "APT-002", ERROR, "apt/dpkg", "apt/dpkg terkunci oleh proses lain",
        "Ada proses apt/dpkg lain yang sedang berjalan (kunci `{lock|dpkg}`).",
        ("Tunggu sampai proses lain selesai (`ps aux | grep -E 'apt|dpkg'`), lalu ulangi.",
         "Hindari menghapus berkas lock secara manual kecuali yakin tidak ada proses apt yang berjalan."),
        patterns=(r"E: Could not get lock (?P<lock>\S+)", r"Waiting for cache lock", r"Unable to acquire the dpkg frontend lock"),
        sample="E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process 1234 (apt-get)"),
    Rule(
        "APT-003", ERROR, "apt/dpkg", "apt gagal mengambil indeks/paket dari mirror",
        "apt tidak bisa mengambil data dari mirror ({url|?}): mirror sedang sinkron ulang, indeks usang, atau tanda tangan paket bermasalah.",
        ("Jalankan `sudo apt-get update` lalu ulangi; bila mirror sedang tidak sinkron, tunggu atau ganti mirror.",
         "Di Termux: `termux-change-repo` untuk memilih mirror yang sehat, lalu `pkg update`.",
         "Untuk `NO_PUBKEY`/GPG error, perbarui kunci repository terkait."),
        patterns=(r"E: Failed to fetch (?P<url>\S+)", r"Hash Sum mismatch", r"GPG error:", r"NO_PUBKEY", r"The following signatures couldn't be verified",
                  r"Release file for \S+ is not valid yet", r"Err:\d+ (?P<url>https?://\S+)"),
        sample="E: Failed to fetch http://archive.ubuntu.com/ubuntu/pool/main/g/gcc/libgcc.deb  404  Not Found [IP: 91.189.91.82 80]",
        key_groups=()),
    Rule(
        "APT-004", ERROR, "apt/dpkg", "Dependensi paket rusak / dpkg gagal",
        "apt/dpkg tidak bisa menyelesaikan dependensi atau pemasangan paket (`{pkg|?}`).",
        ("Perbaiki: `sudo apt-get -f install` lalu `sudo dpkg --configure -a`.",
         "Bila berulang pada paket tertentu, hapus lalu pasang ulang paket itu."),
        patterns=(r"E: Package '(?P<pkg>[^']+)' has no installation candidate", r"E: Unable to correct problems, you have held broken packages",
                  r"unmet dependencies", r"dpkg: error processing package (?P<pkg>\S+)", r"E: Sub-process /usr/bin/dpkg returned an error code"),
        sample="E: Unable to correct problems, you have held broken packages.", confidence=MEDIUM),
]


PY = [
    Rule(
        "PY-001", ERROR, "Python", "Exception Python (traceback)",
        "Skrip Python berhenti dengan {exc|exception}: {msg|lihat traceback}.",
        ("Buka berkas dan baris terakhir pada traceback (lokasi pasti ada di bagian “Lokasi”).",
         "Baca baris exception paling bawah: itu pesan intinya; baris traceback di atasnya adalah jejak pemanggilan."),
        sample="", static=True, confidence=MEDIUM),
    Rule(
        "PY-002", ERROR, "Python", "Modul Python tidak ditemukan",
        "Python tidak menemukan modul `{mod|yang diimpor}`.",
        ("Pasang modulnya di lingkungan virtual: `python3 -m venv .venv && . .venv/bin/activate && pip install NAMA_MODUL`.",
         "Di Termux: `pkg install python-NAMA` bila tersedia, atau `pip install NAMA_MODUL`.",
         "Pastikan menjalankan dengan Python yang sama dengan tempat modul dipasang (`python3 -m pip ...`)."),
        patterns=(r"ModuleNotFoundError: No module named '(?P<mod>[^']+)'", r"ImportError: (?P<msg>.*)"),
        sample="ModuleNotFoundError: No module named 'yaml'"),
    Rule(
        "PY-003", ERROR, "Python", "pip menolak karena lingkungan dikelola sistem",
        "Python sistem ditandai `externally-managed-environment` (PEP 668): pip tidak boleh memasang langsung ke lingkungan sistem.",
        ("Pakai lingkungan virtual: `python3 -m venv .venv && . .venv/bin/activate`, lalu `pip install ...`.",
         "Atau pakai `pipx` untuk aplikasi; hindari `--break-system-packages` kecuali paham risikonya."),
        patterns=(r"externally-managed-environment",),
        sample="error: externally-managed-environment"),
    Rule(
        "PY-004", ERROR, "Python", "Kesalahan sintaks Python",
        "Berkas Python punya kesalahan sintaks/indentasi: {msg}.",
        ("Buka berkas pada baris yang ditunjuk traceback dan periksa tanda kurung/kutip/indentasi (jangan campur tab dan spasi).",),
        patterns=(r"(?:Syntax|Indentation|Tab)Error: (?P<msg>.*)",),
        sample="SyntaxError: invalid syntax"),
    Rule(
        "PY-005", ERROR, "Python", "Berkas atau folder tidak ditemukan (Python)",
        "Python tidak menemukan `{path}`.",
        ("Periksa path dan direktori kerja saat menjalankan skrip (jalankan dari root project).",
         "Pastikan berkas dibuat oleh langkah sebelumnya."),
        patterns=(r"FileNotFoundError: \[Errno 2\] No such file or directory: '(?P<path>[^']+)'",),
        sample="FileNotFoundError: [Errno 2] No such file or directory: 'config/package-profiles/standard.txt'"),
    Rule(
        "PY-006", ERROR, "Python", "Berkas bukan teks UTF-8 yang valid",
        "Python gagal membaca berkas sebagai teks (`{codec}`): berkas biner atau berenkode lain.",
        ("Pastikan berkas disimpan sebagai UTF-8 (tanpa BOM bila skrip/YAML).",
         "Jangan membuka berkas biner (APK/ZIP) sebagai teks."),
        patterns=(r"UnicodeDecodeError: '(?P<codec>[^']+)' codec can't decode",),
        sample="UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"),
    Rule(
        "PY-007", ERROR, "Python", "Izin akses ditolak (Python)",
        "Python tidak diizinkan mengakses `{path}`.",
        ("Periksa izin berkas/folder (`ls -l`) dan pemilik; jalankan sebagai pengguna yang tepat.",
         "Di Termux, folder `/sdcard` butuh `termux-setup-storage`."),
        patterns=(r"PermissionError: \[Errno 13\] Permission denied: '(?P<path>[^']+)'",),
        sample="PermissionError: [Errno 13] Permission denied: '/sdcard/Download/x.html'"),
]


SHL_SPECIFIC = [
    Rule(
        "SHL-001", ERROR, "Shell", "Akhir baris Windows (CRLF) pada skrip",
        "Skrip memakai akhir baris Windows (`\\r\\n`) sehingga Bash membaca `\\r` sebagai bagian perintah{file| pada `{file}`}{line| (baris {line})}.",
        ("Konversi ke LF: `sed -i 's/\\r$//' NAMA_BERKAS` atau `dos2unix NAMA_BERKAS`.",
         "Pindai seluruh project: `python3 scripts/destian-doctor.py scan` menyebut semua berkas CRLF.",
         "Cegah ulang: `git config core.autocrlf input` (kit menyertakan `.gitattributes` untuk memaksa LF); di editor Android set akhir baris ke LF/Unix."),
        patterns=(r"(?:(?P<file>[^\s:]+): line (?P<line>\d+): )?\$'[^']*\\r'", r"/bin/(?:ba)?sh\^M", r"/usr/bin/env \S+\^M",
                  r"bad interpreter: No such file or directory"),
        sample="scripts/build-bootstrap.sh: line 2: $'\\r': command not found", flags=re.IGNORECASE, refs=(TS,),
        anchors_manual=("\\r'", "sh^m", "/usr/bin/env ", "bad interpreter")),
    Rule(
        "SHL-002", ERROR, "Shell", "Kesalahan sintaks Bash",
        "Bash menolak sintaks di `{file|skrip}` baris {line|?}: {token|akhir berkas tidak terduga}.",
        ("Buka berkas pada baris itu (dan beberapa baris di atasnya): cari `if`/`for`/`case` tanpa `fi`/`done`/`esac`, kurung/kutip tidak berpasangan.",
         "Periksa sintaks tanpa menjalankan: `bash -n NAMA_BERKAS`.",
         "Bila memakai fitur Bash 4+ (`mapfile`, `${var,,}`), pastikan dijalankan dengan `bash`, bukan `sh`."),
        patterns=(r"(?:(?P<file>[^\s:]+): line (?P<line>\d+): )?syntax error near unexpected token\s*[`'\"]?(?P<token>[^`'\"\n]*)",
                  r"(?P<file>[^\s:]+): line (?P<line>\d+): syntax error: unexpected end of file",
                  r"unexpected EOF while looking for matching"),
        sample="scripts/build-bootstrap.sh: line 120: syntax error near unexpected token `fi'", refs=(TS,)),
    Rule(
        "SHL-003", ERROR, "Shell", "Variabel belum didefinisikan (unbound variable)",
        "Skrip memakai variabel `{var}` yang belum diisi (`set -u` aktif) di `{file|skrip}` baris {line|?}.",
        ("Definisikan variabel itu sebelum dipakai, atau beri nilai bawaan: `\"${NAMA:-nilai}\"`.",
         "Bila variabel berasal dari input workflow, pastikan inputnya diteruskan lewat `env:`."),
        patterns=(r"(?P<file>[^\s:]+): line (?P<line>\d+): (?P<var>\w+): unbound variable", r"(?P<var>\w+): unbound variable"),
        sample="scripts/build-bootstrap.sh: line 88: IN_NAME: unbound variable"),
    Rule(
        "SHL-004", ERROR, "Shell", "Perintah tidak ditemukan",
        "Perintah `{cmd}` tidak ada di PATH{file| (di `{file}`}{line| baris {line})}. {install}",
        ("Pasang perintah tersebut (lihat saran pada penyebab) atau perbaiki ejaan perintah/PATH.",
         "Bila namanya terlihat aneh (mengandung `\\r` atau karakter tak terlihat), berkasnya CRLF: lihat SHL-001."),
        patterns=(r"(?:(?P<file>[^\s:]+): line (?P<line>\d+): )?(?P<cmd>[^\s:]+): command not found", r"command not found: (?P<cmd>\S+)"),
        sample="bash: line 7: unzip: command not found", refine=_refine_missing_cmd),
    Rule(
        "SHL-005", ERROR, "Shell", "Skrip Bash dijalankan dengan `sh` (bukan bash)",
        "Skrip memakai fitur khusus Bash tetapi dijalankan dengan `sh`/`dash`, yang tidak mendukungnya.",
        ("Jalankan dengan `bash NAMA_SKRIP` (bukan `sh NAMA_SKRIP`).",
         "Pastikan baris pertama skrip `#!/usr/bin/env bash`."),
        patterns=(r"(?:^|: )Bad substitution", r": Syntax error: .{1,40} unexpected"),
        sample="scripts/build-bootstrap.sh: 138: Bad substitution", flags=0),
    Rule(
        "SHL-013", INFO, "Docker", "Pesan D-Bus saat membangun image Docker (tidak berbahaya)",
        "Skrip instalasi paket di dalam image Docker mencoba menghubungi D-Bus sistem (`{path|/run/dbus/system_bus_socket}`), "
        "yang memang tidak berjalan di container. Pesan ini muncul pada build image Ubuntu biasa dan tidak menggagalkan build.",
        ("Abaikan. Cari penyebab di temuan lain; bila build image benar-benar gagal, lihat 60 baris terakhir `image-build.log`.",),
        patterns=(r"Failed to connect to (?:bus|socket)[: ]+(?P<path>/\S*system_bus_socket)",),
        sample="Failed to connect to socket /run/dbus/system_bus_socket: No such file or directory", role=NOTE, confidence=HIGH),
    Rule(
        "SHL-014", INFO, "Build paket", "Pesan pembersihan pustaka lama saat build paket (tidak berbahaya)",
        "Resep atau Makefile paket mencoba memindahkan/menghapus pustaka lama (`{path}`) sebelum menulis yang baru. Pada build bersih berkas itu memang belum ada, "
        "dan langkahnya mengabaikan kegagalan itu, jadi build berlanjut. Contoh nyata: `readline`/`history` (`libreadline.a`, `libhistory.a`) dan `libtalloc`.",
        ("Abaikan. Pesan ini bukan penyebab kegagalan; cari error sebenarnya di temuan lain, biasanya yang muncul paling dekat sebelum `Failed to build package`.",),
        patterns=(r"mv: cannot stat '(?P<path>[^']*/usr/lib/lib(?:readline|history)\.a)': No such file or directory",
                  r"rm: cannot remove '(?P<path>[^']*/usr/lib/libtalloc\*)': No such file or directory"),
        sample="mv: cannot stat '/data/data/com.termux/files/usr/lib/libreadline.a': No such file or directory", role=NOTE, confidence=HIGH),
    Rule(
        "SHL-015", INFO, "Docker", "Pesan start-stop-daemon saat membangun image Docker (tidak berbahaya)",
        "Skrip instalasi paket (postinst) di dalam image Docker mencoba menjalankan layanan `{path|layanan}` lewat `start-stop-daemon`, "
        "tetapi binary layanan itu tidak ada di container. Pesan ini muncul pada `apt-get install` di image Ubuntu (contoh nyata: `polkitd` pada langkah "
        "`apt-get install sudo lsb-release ...` image builder Termux) dan tidak menggagalkan build image. Pada run 6 (6 Des 2026) image tetap selesai dibangun.",
        ("Abaikan. Cari penyebab di temuan lain; bila build image benar-benar gagal, lihat 60 baris terakhir `image-build.log`.",),
        patterns=(r"start-stop-daemon: unable to stat (?P<path>\S+) \(No such file or directory\)",),
        sample="start-stop-daemon: unable to stat /usr/libexec/polkitd (No such file or directory)", role=NOTE, confidence=HIGH),
]


SHL_GENERIC = [
    Rule(
        "SHL-010", ERROR, "Shell", "Berkas tidak bisa dieksekusi (Permission denied)",
        "Berkas `{cmd}` tidak punya izin eksekusi atau bukan program yang valid.",
        ("Beri izin: `chmod +x {cmd}`, atau jalankan lewat interpreter: `bash {cmd}`.",
         "Workflow kit memanggil skrip dengan `bash ...` sehingga bit eksekusi tidak wajib."),
        patterns=(r"(?P<file>[^\s:]+): (?:line \d+: )?(?P<cmd>\S+): Permission denied",),
        sample="bash: ./scripts/wait-for-sources.sh: Permission denied", confidence=MEDIUM),
    Rule(
        "SHL-011", ERROR, "Shell", "Akses ditolak (Permission denied)",
        "Sebuah operasi ditolak karena izin: {msg|lihat baris}.",
        ("Periksa pemilik dan izin berkas/folder (`ls -l`); jangan menjalankan build sebagai pengguna yang tidak berhak.",
         "Di Termux, akses `/sdcard` butuh `termux-setup-storage`; di Docker, periksa pemilik volume yang di-mount."),
        patterns=(r"(?P<msg>[^\n]{0,120}Permission denied)",),
        sample="mkdir: cannot create directory '/opt/x': Permission denied", confidence=LOW),
    Rule(
        "SHL-012", ERROR, "Shell", "Berkas atau folder tidak ditemukan",
        "Sebuah perintah tidak menemukan `{path|berkas/folder yang diminta}`.",
        ("Periksa ejaan path dan direktori kerja saat perintah dijalankan.",
         "Bila berkas seharusnya dihasilkan langkah sebelumnya, cari error di langkah itu: biasanya penyebab sebenarnya ada di sana."),
        patterns=(r"(?:cannot \w+ |cd: |open |)'?(?P<path>[^':\n]+)'?: No such file or directory", r"No such file or directory"),
        sample="cd: termux-apps-main/termux-app: No such file or directory", confidence=LOW),
]


GEN = [
    Rule(
        "GEN-001", ERROR, "Kompilasi C/C++", "Error kompilasi C/C++",
        "Kompiler menolak kode di `{file}` baris {line}: {msg}.",
        ("Buka berkas pada baris tersebut dan perbaiki kodenya.",
         "Pada build paket Termux, error kompilasi biasanya berarti resep/patch tidak cocok dengan versi source yang diunduh."),
        patterns=(r"(?P<file>[^\s:]+):(?P<line>\d+):(?:(?P<col>\d+):)? (?:fatal )?error: (?P<msg>.*)",),
        sample="src/main.c:42:10: fatal error: foo.h: No such file or directory", refine=_refine_header, confidence=MEDIUM),
    Rule(
        "GEN-002", ERROR, "Umum", "Pesan error (tidak ada aturan khusus)",
        "Baris ini memuat penanda error, tetapi polanya belum dikenali aturan yang lebih spesifik: {msg}.",
        ("Baca pesan lengkap beserta baris di sekitarnya (lihat cuplikan); cari error pertama di log, bukan yang terakhir.",
         "Kirim file laporan ini untuk ditinjau; aturan baru bisa ditambahkan (lihat `docs/ERROR-DETECTOR.md`, bagian menambah aturan)."),
        patterns=(r"^##\[error\](?P<msg>.*)", r"^\s*\[ERROR\]\s*(?P<msg>.+)", r"^\s*ERROR:\s*(?P<msg>.+)", r"^\s*Error:\s*(?P<msg>.+)",
                  r"^\s*FATAL(?: ERROR)?:\s*(?P<msg>.+)", r"^\s*fatal:\s*(?P<msg>.+)", r"^[Ee]: (?P<msg>.+)"),
        sample="ERROR: something unexpected happened in step 4", confidence=LOW, starts=("e: ",)),
    Rule(
        "GEN-003", WARNING, "Umum", "Peringatan",
        "Alat build melaporkan peringatan: {msg}.",
        ("Peringatan tidak menghentikan build. Perhatikan hanya bila build gagal atau perilaku aplikasi aneh.",),
        patterns=(r"(?P<file>[^\s:]+):(?P<line>\d+)(?::(?P<col>\d+))?: warning: (?P<msg>.*)",
                  r"^\s*\[WARN(?:ING)?\]\s*(?P<msg>.+)", r"^\s*warning:\s*(?P<msg>.+)", r"^##\[warning\](?P<msg>.+)",
                  r"^[Ww]: (?P<msg>.+)"),
        sample="src/util.c:10:5: warning: unused variable 'x' [-Wunused-variable]", role=NOTE, confidence=MEDIUM, starts=("w: ",)),
]


GEN_COMPILE = [r for r in GEN if r.id == "GEN-001"]
GEN_OTHER = [r for r in GEN if r.id != "GEN-001"]
