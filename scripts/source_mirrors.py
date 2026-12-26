#!/usr/bin/env python3
"""Mirror cadangan untuk source paket termux-packages yang server utamanya tidak bisa diunduh.

Dipakai scripts/build-bootstrap.sh (jalur A dan C) dalam dua keadaan:

  1. SEBELUM build  : sumber di resep dicek. Bila tidak bisa diunduh (timeout, DNS, 5xx, atau 404/410),
                      URL di resep dialihkan ke mirror.
  2. SESUDAH gagal  : bila sebuah percobaan build gagal karena unduhan dari host tertentu (host itu ada di
                      log), resep paket dari host tersebut langsung dialihkan ke mirror lalu build diulang
                      tanpa menunggu host pulih.

KASUS NYATA (5 Desember 2026, run 5, ID run 47522432904): profil `minimal`, aarch64, ref `infra-improvs`.
Bootstrap membangun 28 paket (bash ... lsof) dengan benar selama ±34 menit, lalu paket `nano` berhenti:

    curl: (28) Failed to connect to nano-editor.org port 443 after 30002 ms: Timeout was reached
    curl: (28) SSL connection timeout
    Failed to download https://nano-editor.org/dist/latest/nano-8.5.tar.xz

Kit lama menunggu `nano-editor.org` pulih selama 10 menit, host tidak pulih, percobaan ulang dibatalkan, dan
seluruh run (±55 menit) terbuang. Tiga hal membuat kit lama tidak berdaya:

  a. `config/source-url-overrides.txt` SENGAJA hanya aktif bila sumber lama terbukti HTTP 404/410. Timeout
     dianggap "mungkin sementara", jadi override tidak dipasang (aturan itu benar dan tidak diubah).
  b. `nano-editor.org` tidak ada di daftar cek koneksi awal (github.com, codeberg.org, git.kernel.org,
     mirrors.kernel.org), jadi masalahnya baru ketahuan setelah ±35 menit build berjalan.
  c. Tidak ada sumber alternatif untuk dicoba; satu-satunya pilihan hanya menunggu.

Dugaan tambahan (BELUM terbukti, host tidak bisa dijangkau saat run): URL resep memakai `dist/latest/`, alias
yang selalu menunjuk rilis terbaru. Snapshot termux-packages di repo ini sudah memakai nano 9.3, jadi
`dist/latest/nano-8.5.tar.xz` kemungkinan besar 404 begitu host pulih. Mirror GNU menyimpan semua rilis, jadi
mirror menyelesaikan kedua kemungkinan itu sekaligus.

Format berkas (config/source-mirrors.txt), satu baris per mirror; urutan baris = urutan prioritas:

    <paket> <url-mirror>

`${VERSION}` di <url-mirror> diganti TERMUX_PKG_VERSION dari resep.

ATURAN KEAMANAN. Bila salah satu tidak terpenuhi, resep dibiarkan apa adanya (fail-closed), jadi paling buruk
hasilnya sama dengan tanpa berkas ini:
  1. Resep `packages/<paket>/build.sh` (atau x11-packages/root-packages) harus ada dan memakai bentuk
     sederhana: satu TERMUX_PKG_VERSION, satu TERMUX_PKG_SRCURL, satu TERMUX_PKG_SHA256.
  2. Mirror harus di host BERBEDA dan nama berkasnya sama dengan nama berkas di resep.
  3. Arsip dari mirror diunduh dan sha256-nya harus SAMA PERSIS dengan TERMUX_PKG_SHA256 di resep itu sendiri.
     Tidak ada hash baru yang dipercaya dari berkas ini: mirror yang menyajikan isi lain otomatis ditolak.
  4. Hanya baris TERMUX_PKG_SRCURL di resep hasil clone yang diganti. Versi, sha256, dan berkas patch tidak
     berubah. Source repo ini dan repo upstream tidak diubah, resep hanya dibaca/ditulis sebagai teks.
  5. Mode "sebelum build": sumber utama yang MASIH bisa diunduh dan cocok dengan resep tidak disentuh.

Pemakaian:
    source_mirrors.py check <berkas>
    source_mirrors.py apply <berkas> <dir-upstream> <berkas-catatan-hasil> [--failed-hosts host1,host2]

Berkas catatan hasil: satu baris per resep yang diubah, kolom dipisah TAB:
    <paket> <host-lama> <url-lama> <url-mirror> <resep>
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import urlsplit

# Pakai ulang helper yang sudah teruji di source_url_overrides.py (parse resep, probe unduhan, ganti baris),
# supaya aturan "bentuk resep sederhana" dan cara mengukur sha256 di kedua modul tidak pernah berbeda.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_url_overrides as suo  # noqa: E402

VERSION_TOKEN = "${VERSION}"
HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$")


@dataclass(frozen=True)
class Mirror:
    package: str
    template: str
    line: int


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def _basename(url: str) -> str:
    return urlsplit(url).path.rsplit("/", 1)[-1]


def parse_file(path: Path) -> Dict[str, List[Mirror]]:
    """Baca dan validasi berkas. Melempar ValueError dengan nomor baris bila format salah.

    Hasil: {paket: [Mirror, ...]} dengan urutan baris dipertahankan (urutan = prioritas).
    """
    result: Dict[str, List[Mirror]] = {}
    seen = set()
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip("\r").strip()
        if not line:
            continue
        cols = line.split()
        if len(cols) != 2:
            raise ValueError("%s baris %d: format harus <paket> <url-mirror> (2 kolom, dapat %d)." % (path, n, len(cols)))
        pkg, template = cols
        if not suo.PKG_RE.match(pkg):
            raise ValueError("%s baris %d: nama paket tidak valid: %s" % (path, n, pkg))
        # Satu-satunya variabel yang diizinkan adalah ${VERSION}; selain itu (termasuk $ lain) ditolak,
        # supaya URL yang dipasang ke resep selalu literal dan bisa dibaca apa adanya.
        probe_form = template.replace(VERSION_TOKEN, "0")
        if "$" in probe_form or not suo.URL_RE.match(probe_form):
            raise ValueError("%s baris %d: URL mirror harus https yang valid (hanya variabel ${VERSION} yang boleh dipakai)." % (path, n))
        if (pkg, template) in seen:
            raise ValueError("%s baris %d: mirror %s untuk paket %s sudah tercatat." % (path, n, template, pkg))
        seen.add((pkg, template))
        result.setdefault(pkg, []).append(Mirror(pkg, template, n))
    return result


def apply_package(pkg: str, mirrors: List[Mirror], upstream: Path, failed_hosts: Optional[Set[str]]) -> Optional[str]:
    """Terapkan mirror untuk satu paket. Mengembalikan baris catatan bila dipasang, None bila tidak.

    failed_hosts None  -> mode "sebelum build": sumber utama dicek dulu.
    failed_hosts {..}  -> mode "sesudah gagal": hanya paket yang sumbernya ada di host itu; sumber utama
                          tidak dicek lagi karena build baru saja gagal mengunduhnya (hemat ±1 menit timeout).
    """
    recipe = suo.find_recipe(upstream, pkg)
    if recipe is None:
        suo.log("Mirror tidak dipakai: resep paket %s tidak ada di upstream." % pkg)
        return None
    rel = recipe.relative_to(upstream).as_posix()
    text = recipe.read_text(encoding="utf-8")
    parsed = suo.parse_recipe(text)
    if parsed is None:
        suo.log("Mirror TIDAK dipasang untuk %s: resep %s tidak memakai bentuk sederhana (satu VERSION/SRCURL/SHA256)." % (pkg, rel))
        return None
    version, raw_url, recipe_sha = parsed
    cur_url = suo.resolve_url(raw_url, version)
    if cur_url is None:
        suo.log("Mirror TIDAK dipasang untuk %s: SRCURL resep memakai variabel selain TERMUX_PKG_VERSION." % pkg)
        return None
    cur_host = _host(cur_url)

    if failed_hosts is not None:
        if cur_host not in failed_hosts:
            return None  # sumber paket ini tidak terkait kegagalan barusan
        why = "build baru saja gagal mengunduhnya"
    else:
        info = suo.probe_info(cur_url, recipe_sha)
        if info.status == suo.STATUS_OK:
            if info.sha256 == recipe_sha:
                suo.log("Mirror tidak dipakai untuk %s: sumber utama masih bisa diunduh dan cocok dengan resep (%s)." % (pkg, cur_url))
            else:
                suo.log("Mirror tidak dipakai untuk %s: sumber utama bisa diunduh tetapi checksumnya berbeda dari resep (itu urusan config/source-checksum-overrides.txt): %s" % (pkg, cur_url))
            return None
        if info.status == suo.STATUS_DEAD:
            why = "sumber di resep mati (HTTP 404/410)"
        elif info.status == suo.STATUS_NOT_ARCHIVE:
            # Alamat lama dialihkan ke halaman web yang menjawab HTTP 200 (run 12, 9 Des 2026): sama saja dengan mati.
            why = "sumber di resep menjawab HTTP 200 tetapi isinya bukan arsip (halaman web hasil pengalihan, %d byte)" % info.size
        else:
            why = "sumber di resep tidak dapat diunduh (timeout/DNS/gangguan server)"

    cur_base = _basename(cur_url)
    for m in mirrors:
        mirror_url = m.template.replace(VERSION_TOKEN, version)
        if _host(mirror_url) == cur_host:
            suo.log("Mirror dilewati untuk %s: %s berada di host yang sama dengan sumber utama." % (pkg, mirror_url))
            continue
        if _basename(mirror_url) != cur_base:
            suo.log("Mirror dilewati untuk %s: nama berkas %s berbeda dari resep (%s)." % (pkg, _basename(mirror_url), cur_base))
            continue
        got = suo.probe_info(mirror_url, recipe_sha)
        if got.status == suo.STATUS_NOT_ARCHIVE:
            suo.log("Mirror dilewati untuk %s: server mirror menyajikan halaman web, bukan arsip (%d byte): %s" % (pkg, got.size, mirror_url))
            continue
        if got.status != suo.STATUS_OK:
            suo.log("Mirror dilewati untuk %s: tidak dapat diunduh (%s): %s" % (pkg, got.status, mirror_url))
            continue
        if got.sha256 != recipe_sha:
            suo.log("Mirror DITOLAK untuk %s: sha256 arsip %s tidak sama dengan resep %s (%s)." % (pkg, got.sha256, recipe_sha, mirror_url))
            continue
        text = suo._replace_line(text, "TERMUX_PKG_SRCURL", 'TERMUX_PKG_SRCURL="%s"' % mirror_url)
        recipe.write_text(text, encoding="utf-8")
        suo.log("Mirror dipasang di %s: %s -> %s (%s; sha256 arsip mirror sama dengan resep)." % (rel, cur_url, mirror_url, why))
        return "\t".join((pkg, cur_host, cur_url, mirror_url, rel))
    suo.log("Tidak ada mirror yang lolos untuk %s (%s). Resep dibiarkan apa adanya." % (pkg, why))
    return None


def cmd_check(path: Path) -> int:
    try:
        parsed = parse_file(path)
    except (ValueError, OSError) as exc:
        print("[ERROR] %s" % exc, file=sys.stderr)
        return 1
    print("%d mirror untuk %d paket valid." % (sum(len(v) for v in parsed.values()), len(parsed)))
    return 0


def cmd_apply(path: Path, upstream: Path, out: Path, failed_hosts: Optional[Set[str]]) -> int:
    out.write_text("", encoding="utf-8")
    try:
        parsed = parse_file(path)
    except (ValueError, OSError) as exc:
        print("[ERROR] %s" % exc, file=sys.stderr)
        return 1
    applied: List[str] = []
    for pkg, mirrors in parsed.items():
        try:
            line = apply_package(pkg, mirrors, upstream, failed_hosts)
        except Exception as exc:  # noqa: BLE001  fail-closed: kegagalan apa pun berarti resep dibiarkan
            suo.log("Mirror TIDAK dipasang untuk %s: %s: %s" % (pkg, type(exc).__name__, exc))
            continue
        if line:
            applied.append(line)
    out.write_text("".join(l + "\n" for l in applied), encoding="utf-8")
    suo.log("Mirror sumber terpasang: %d." % len(applied))
    return 0


def _parse_failed_hosts(value: str) -> Optional[Set[str]]:
    hosts = {h.strip().lower() for h in value.split(",") if h.strip()}
    if not hosts or not all(HOST_RE.match(h) and len(h) <= 253 for h in hosts):
        return None
    return hosts


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[1] == "check":
        return cmd_check(Path(argv[2]))
    if len(argv) == 5 and argv[1] == "apply":
        return cmd_apply(Path(argv[2]), Path(argv[3]), Path(argv[4]), None)
    if len(argv) == 7 and argv[1] == "apply" and argv[5] == "--failed-hosts":
        hosts = _parse_failed_hosts(argv[6])
        if hosts is None:
            print("[ERROR] --failed-hosts harus berisi nama host valid dipisah koma.", file=sys.stderr)
            return 1
        return cmd_apply(Path(argv[2]), Path(argv[3]), Path(argv[4]), hosts)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
