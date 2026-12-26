#!/usr/bin/env python3
"""Override sumber paket termux-packages yang URL-nya sudah mati (HTTP 404/410, atau dialihkan ke halaman web).

Dipakai scripts/build-bootstrap.sh (jalur A dan C) setelah clone upstream dan sebelum build.

Kasus nyata 1 (5 Desember 2026): profil `minimal` memuat `7zip`, yang butuh `dos2unix` saat build. Resep
`dos2unix` di ref upstream `infra-improvs` masih menunjuk `waterlan.home.xs4all.nl/dos2unix/dos2unix-7.5.2.tar.gz`
yang sudah 404. Mengulang build tidak membantu karena berkasnya memang sudah dihapus dari server.

Kasus nyata 2 (9 Desember 2026, run 12): server yang sama berhenti menjawab 404. Alamat lama kini dialihkan
(redirect) ke halaman web biasa yang menjawab HTTP 200 dengan isi 12.477 byte. curl mengikuti pengalihan dan menganggap
unduhan sukses, tetapi yang tersimpan bukan tar.gz. Pemeriksaan lama ("mati = HTTP 404/410") menyimpulkan sumber masih
hidup, override tidak dipasang, lalu build berhenti di `Wrong checksum for .../dos2unix-7.5.2.tar.gz` setelah ±40 menit.
Sejak 1.5.2 jawaban HTTP 200 yang isinya jelas bukan arsip diperlakukan sama dengan 404 (lihat aturan 2).

Format berkas override (config/source-url-overrides.txt), satu baris per paket:

    <paket> <versi> <sha256> <url-arsip>

Aturan keamanan. Bila salah satu tidak terpenuhi, resep dibiarkan apa adanya, jadi paling buruk hasilnya sama
dengan tanpa berkas ini:
  1. Resep `packages/<paket>/build.sh` (atau x11-packages/root-packages) harus ada di hasil clone dan memakai
     bentuk sederhana: satu TERMUX_PKG_VERSION, satu TERMUX_PKG_SRCURL, satu TERMUX_PKG_SHA256.
  2. Sumber di resep SEKARANG harus terbukti mati, yaitu salah satu dari:
       a. server menjawab HTTP 404 atau 410; atau
       b. server menjawab HTTP 200 tetapi isinya BUKAN arsip: nama berkas di URL berakhiran .tar.gz/.tar.xz/.zip/dst.,
          namun awal isinya tidak memuat tanda tangan format arsip mana pun (gzip, xz, bzip2, zstd, zip, 7z, lzip,
          tar) dan sha256-nya berbeda dari resep. Itu halaman web hasil pengalihan, bukan arsip yang berubah isi.
     Bila sumber masih bisa diunduh sebagai arsip (cocok dengan resep, atau arsip valid ber-sha256 lain: itu urusan
     config/source-checksum-overrides.txt), atau gagal karena sebab sementara (timeout, 5xx), resep tidak disentuh.
  3. Arsip pengganti harus bisa diunduh dan sha256-nya sama persis dengan kolom <sha256>.
  4. Hanya tiga baris (versi, URL, sha256) di resep hasil clone yang diganti. Resep tidak pernah dieksekusi di
     sini, hanya dibaca sebagai teks.

Pemakaian:
    source_url_overrides.py check <berkas>
    source_url_overrides.py apply <berkas> <dir-upstream> <berkas-catatan-hasil>
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

RECIPE_DIRS = ("packages", "x11-packages", "root-packages")

PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+._-]*$")
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+_~-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
URL_RE = re.compile(r"^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?/[A-Za-z0-9._~%/+@:-]+$")

CURL_BASE = ["curl", "-sSL", "--connect-timeout", "20", "--max-time", "180", "--retry", "2", "--retry-delay", "3"]

# Ekstensi nama berkas yang berarti "ini arsip source". Hanya URL yang berakhiran salah satunya yang diperiksa isinya;
# URL lain (skrip, berkas tunggal, halaman unduhan) tidak pernah dinilai "bukan arsip".
ARCHIVE_EXTENSIONS = (".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz2", ".tbz", ".tar.zst", ".tar.lz", ".tar", ".zip")

# Tanda tangan (offset, byte) format arsip yang dipakai resep termux-packages. Halaman web (HTML, JSON, teks)
# tidak pernah diawali satu pun tanda tangan ini.
ARCHIVE_SIGNATURES = (
    (0, b"\x1f\x8b"),            # gzip
    (0, b"\xfd7zXZ\x00"),        # xz
    (0, b"BZh"),                 # bzip2
    (0, b"\x28\xb5\x2f\xfd"),    # zstd
    (0, b"PK\x03\x04"),          # zip
    (0, b"PK\x05\x06"),          # zip kosong
    (0, b"7z\xbc\xaf\x27\x1c"),  # 7-Zip
    (0, b"LZIP"),                # lzip
    (257, b"ustar"),             # tar tanpa kompresi (POSIX/GNU)
)

# Status hasil probe: 'ok' = bisa diunduh dan tampak seperti arsip; 'notarchive' = HTTP 200 tetapi isinya bukan arsip
# (halaman web hasil pengalihan); 'dead' = HTTP 404/410; 'unknown' = sebab lain (timeout, 5xx, DNS, ...).
STATUS_OK, STATUS_NOT_ARCHIVE, STATUS_DEAD, STATUS_UNKNOWN = "ok", "notarchive", "dead", "unknown"


@dataclass(frozen=True)
class Probe:
    status: str
    sha256: str = ""
    size: int = 0
    final_url: str = ""


@dataclass(frozen=True)
class Entry:
    package: str
    version: str
    sha256: str
    url: str
    line: int


def log(msg: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print("\n[%s] %s" % (stamp, msg), flush=True)


def parse_file(path: Path) -> List[Entry]:
    """Baca dan validasi berkas override. Melempar ValueError dengan nomor baris bila format salah."""
    entries: List[Entry] = []
    seen = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip("\r").strip()
        if not line:
            continue
        cols = line.split()
        if len(cols) != 4:
            raise ValueError("%s baris %d: format harus <paket> <versi> <sha256> <url-arsip> (4 kolom, dapat %d)." % (path, n, len(cols)))
        pkg, version, sha, url = cols
        if not PKG_RE.match(pkg):
            raise ValueError("%s baris %d: nama paket tidak valid: %s" % (path, n, pkg))
        if not VERSION_RE.match(version):
            raise ValueError("%s baris %d: versi tidak valid: %s" % (path, n, version))
        if not SHA_RE.match(sha):
            raise ValueError("%s baris %d: sha256 harus 64 karakter heksadesimal huruf kecil." % (path, n))
        if not URL_RE.match(url):
            raise ValueError("%s baris %d: URL arsip harus https yang valid." % (path, n))
        if pkg in seen:
            raise ValueError("%s baris %d: paket %s sudah ada di baris %d." % (path, n, pkg, seen[pkg]))
        seen[pkg] = n
        entries.append(Entry(pkg, version, sha, url, n))
    return entries


def find_recipe(upstream: Path, package: str) -> Optional[Path]:
    for d in RECIPE_DIRS:
        p = upstream / d / package / "build.sh"
        if p.is_file():
            return p
    return None


def _value(text: str, var: str) -> Optional[str]:
    """Nilai variabel sederhana satu baris `VAR=nilai` / `VAR="nilai"` / `VAR='nilai'`; None bila bentuknya lain."""
    found = re.findall(r"(?m)^%s=(.*)$" % re.escape(var), text)
    if len(found) != 1:
        return None
    val = found[0].split(" #", 1)[0].strip()
    if val[:1] in ("'", '"'):
        q = val[0]
        if len(val) < 2 or val[-1] != q:
            return None
        val = val[1:-1]
    if not val or val.startswith("(") or re.search(r"[\s`]|\$\(", val):
        return None
    return val


def parse_recipe(text: str) -> Optional[Tuple[str, str, str]]:
    """(versi, srcurl_mentah, sha256) bila resep memakai bentuk sederhana; None bila tidak."""
    version = _value(text, "TERMUX_PKG_VERSION")
    url = _value(text, "TERMUX_PKG_SRCURL")
    sha = _value(text, "TERMUX_PKG_SHA256")
    if not version or not url or not sha or "$" in version or not SHA_RE.match(sha):
        return None
    return version, url, sha


def resolve_url(raw_url: str, version: str) -> Optional[str]:
    url = raw_url.replace("${TERMUX_PKG_VERSION}", version).replace("$TERMUX_PKG_VERSION", version)
    if "$" in url or not url.startswith("https://"):
        return None
    return url


def expects_archive(url: str) -> bool:
    """True bila nama berkas di URL berakhiran ekstensi arsip (.tar.gz, .tar.xz, .zip, ...)."""
    path = url.split("?", 1)[0].split("#", 1)[0].lower()
    return path.endswith(ARCHIVE_EXTENSIONS)


def has_archive_signature(head: bytes) -> bool:
    """True bila awal berkas (512 byte pertama sudah cukup) memuat tanda tangan format arsip yang dikenal."""
    return any(head[offset:offset + len(sig)] == sig for offset, sig in ARCHIVE_SIGNATURES)


def _clean_url(text: str) -> str:
    """URL dari keluaran curl untuk dicetak di log: hanya ASCII yang dapat dicetak, panjang dibatasi."""
    return "".join(ch for ch in text.strip() if 32 < ord(ch) < 127)[:300]


def probe_info(url: str, expect_sha: str = "") -> Probe:
    """Unduh url (curl mengikuti pengalihan) dan nilai hasilnya.

    ok          HTTP 200 dan isinya tampak seperti arsip, atau sha256-nya sama dengan `expect_sha`
    notarchive  HTTP 200 tetapi nama berkas di URL berakhiran ekstensi arsip dan isinya tidak diawali tanda tangan
                format arsip mana pun (halaman web hasil pengalihan, mis. `waterlan.home.xs4all.nl` pada run 12)
    dead        HTTP 404 atau 410
    unknown     sebab lain (timeout, DNS, 5xx, curl tidak berjalan)
    """
    fd, tmp = tempfile.mkstemp(prefix="src-override-")
    os.close(fd)
    try:
        try:
            proc = subprocess.run(CURL_BASE + ["-o", tmp, "-w", "%{http_code}\t%{url_effective}", url],
                                  capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.SubprocessError):
            return Probe(STATUS_UNKNOWN)
        fields = (proc.stdout or "").strip().split("\t")
        code = fields[0].strip()[-3:]
        final_url = _clean_url(fields[1]) if len(fields) > 1 else ""
        if code in ("404", "410"):
            return Probe(STATUS_DEAD, final_url=final_url)
        if code == "200" and proc.returncode == 0:
            h = hashlib.sha256()
            size = 0
            head = b""
            with open(tmp, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    if not size:
                        head = chunk[:512]
                    size += len(chunk)
                    h.update(chunk)
            sha = h.hexdigest()
            if sha != expect_sha and expects_archive(url) and not has_archive_signature(head):
                return Probe(STATUS_NOT_ARCHIVE, sha, size, final_url)
            return Probe(STATUS_OK, sha, size, final_url)
        return Probe(STATUS_UNKNOWN)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def probe(url: str) -> Tuple[str, str]:
    """Bentuk lama (status, sha256) dari probe_info(url), untuk pemanggil yang tidak butuh rincian."""
    info = probe_info(url)
    return info.status, info.sha256


def _replace_line(text: str, var: str, new_line: str) -> str:
    new_text, n = re.subn(r"(?m)^%s=.*$" % re.escape(var), lambda _m: new_line, text, count=1)
    if n != 1:
        raise RuntimeError("baris %s tidak ditemukan saat mengganti resep" % var)
    return new_text


def apply_entry(entry: Entry, upstream: Path) -> Optional[str]:
    """Terapkan satu override. Mengembalikan baris catatan bila dipasang, None bila tidak. Tidak pernah melempar karena jaringan."""
    recipe = find_recipe(upstream, entry.package)
    if recipe is None:
        log("Override URL tidak dipakai: resep paket %s tidak ada di upstream." % entry.package)
        return None
    rel = recipe.relative_to(upstream).as_posix()
    text = recipe.read_text(encoding="utf-8")
    parsed = parse_recipe(text)
    if parsed is None:
        log("Override URL TIDAK dipasang untuk %s: resep %s tidak memakai bentuk sederhana (satu VERSION/SRCURL/SHA256)." % (entry.package, rel))
        return None
    cur_version, cur_raw_url, cur_sha = parsed
    cur_url = resolve_url(cur_raw_url, cur_version)
    if cur_url is None:
        log("Override URL TIDAK dipasang untuk %s: SRCURL resep memakai variabel selain TERMUX_PKG_VERSION." % entry.package)
        return None
    if (cur_version, cur_sha) == (entry.version, entry.sha256) and cur_url == entry.url:
        log("Override URL tidak perlu untuk %s: resep upstream sudah sama dengan baris override." % entry.package)
        return None

    old = probe_info(cur_url, cur_sha)
    if old.status == STATUS_OK:
        why = "arsipnya cocok dengan checksum resep" if old.sha256 == cur_sha else "checksum arsip berbeda dari resep (itu urusan config/source-checksum-overrides.txt)"
        log("Override URL tidak dipasang untuk %s: sumber di resep masih bisa diunduh (%s; %s)." % (entry.package, cur_url, why))
        return None
    if old.status == STATUS_NOT_ARCHIVE:
        # Kasus run 12 (9 Des 2026): alamat lama dialihkan ke halaman web yang menjawab HTTP 200. Diperlakukan sama dengan 404.
        moved = " setelah dialihkan ke %s" % old.final_url if old.final_url and old.final_url != cur_url else ""
        log("Sumber di resep untuk %s menjawab HTTP 200%s, tetapi isinya BUKAN arsip (%d byte, tanpa tanda tangan format arsip): %s. "
            "Server asal tampaknya memindahkan atau menghapus berkasnya dan mengalihkan alamat lama ke halaman web biasa, jadi sumber ini dianggap mati."
            % (entry.package, moved, old.size, cur_url))
        dead_reason = "menjawab halaman web, bukan arsip"
    elif old.status == STATUS_DEAD:
        dead_reason = "sudah 404/410"
    else:
        log("Override URL tidak dipasang untuk %s: sumber di resep belum bisa dipastikan mati (bukan HTTP 404/410 dan bukan halaman pengganti, mungkin gangguan sementara): %s" % (entry.package, cur_url))
        return None

    new = probe_info(entry.url, entry.sha256)
    if new.status == STATUS_NOT_ARCHIVE:
        log("Override URL TIDAK dipasang untuk %s: arsip pengganti juga bukan arsip (server menyajikan halaman web, %d byte): %s" % (entry.package, new.size, entry.url))
        return None
    if new.status != STATUS_OK:
        log("Override URL TIDAK dipasang untuk %s: arsip pengganti tidak dapat diunduh (%s): %s" % (entry.package, new.status, entry.url))
        return None
    if new.sha256 != entry.sha256:
        log("Override URL TIDAK dipasang untuk %s: arsip pengganti ber-sha256 %s, bukan %s yang tercatat (%s)." % (entry.package, new.sha256, entry.sha256, entry.url))
        return None

    text = _replace_line(text, "TERMUX_PKG_VERSION", 'TERMUX_PKG_VERSION="%s"' % entry.version)
    text = _replace_line(text, "TERMUX_PKG_SRCURL", 'TERMUX_PKG_SRCURL="%s"' % entry.url)
    text = _replace_line(text, "TERMUX_PKG_SHA256", "TERMUX_PKG_SHA256=%s" % entry.sha256)
    recipe.write_text(text, encoding="utf-8")
    log("Override sumber dipasang di %s: %s -> %s (URL lama %s: %s; baru: %s)" % (rel, cur_version, entry.version, dead_reason, cur_url, entry.url))
    return "%s %s %s %s %s" % (entry.package, cur_version, entry.version, entry.url, rel)


def cmd_check(path: Path) -> int:
    try:
        entries = parse_file(path)
    except (ValueError, OSError) as exc:
        print("[ERROR] %s" % exc, file=sys.stderr)
        return 1
    print("%d override URL sumber valid." % len(entries))
    return 0


def cmd_apply(path: Path, upstream: Path, out: Path) -> int:
    out.write_text("", encoding="utf-8")
    try:
        entries = parse_file(path)
    except (ValueError, OSError) as exc:
        print("[ERROR] %s" % exc, file=sys.stderr)
        return 1
    applied: List[str] = []
    for entry in entries:
        try:
            line = apply_entry(entry, upstream)
        except Exception as exc:  # noqa: BLE001  fail-closed: kegagalan apa pun berarti resep dibiarkan
            log("Override URL TIDAK dipasang untuk %s: %s: %s" % (entry.package, type(exc).__name__, exc))
            continue
        if line:
            applied.append(line)
    out.write_text("".join(l + "\n" for l in applied), encoding="utf-8")
    log("Override URL sumber terpasang: %d." % len(applied))
    return 0


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[1] == "check":
        return cmd_check(Path(argv[2]))
    if len(argv) == 5 and argv[1] == "apply":
        return cmd_apply(Path(argv[2]), Path(argv[3]), Path(argv[4]))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
