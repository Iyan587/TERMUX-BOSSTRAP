#!/usr/bin/env python3
"""Tambal source termux-packages agar paket, sumber apt, dan pkg memakai com.destian.termux.
Juga menahan SWIG di resep libunbound (lihat komentar SWIG_PIN) dan membungkus generate-db command-not-found."""
import re, subprocess, sys
from pathlib import Path

PKG = "com.destian.termux"

# --- libunbound + SWIG (run 20, 12 Des 2026) ----------------------------------------------------------------
# Resep libunbound memasang `swig` dari PyPI TANPA batas versi (TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"), jadi hasil
# build berubah sendiri saat SWIG baru terbit. Run 20 mendapat swig 4.5.1 dan libunbound_wrap.c berisi `$function`
# mentah: "use of undeclared identifier '$function'". libunbound adalah dependensi gnupg (gpgv <- apt), jadi
# bootstrap apa pun ikut gagal, dengan atau tanpa paket tambahan. Dua pengaman; masing-masing cukup, dan keduanya tidak
# berbahaya bila yang lain sudah berlaku:
#   1. SWIG ditahan di seri 4.3 (`swig~=4.3.0`). SWIG 4.4.0 (20 Okt 2025) menghapus `$function`, jadi batas lama
#      `<4.5` pada kit 1.6.1 masih meloloskan 4.4.x yang sama rusaknya.
#   2. `$function` di libunbound/python/*.i diganti `$action` (penulisan resmi yang dipahami semua versi SWIG).
# Tambalan ini TIDAK pernah menggagalkan build: resep yang bentuknya tak dikenali dibiarkan, dan hasil tambalan
# diperiksa `bash -n` dulu (sintaks rusak = resep asli dipertahankan).
SWIG_PIN = "swig~=4.3.0"   # 4.3.x saja; SWIG 4.4.0 sudah menghapus `$function`. Tanpa kutip/`<`, aman dipakai shell mana pun.
SWIG_RECIPES = ("libunbound", "unbound")
SWIG_HOOK_MARK = "# destian: libunbound swig $function -> $action"
SWIG_HOOK_BODY = (
    "\t" + SWIG_HOOK_MARK + "\n"
    "\t# SWIG 4.4+ tidak lagi mengisi `$function` pada blok %exception, sehingga libunbound_wrap.c berisi `$function` mentah.\n"
    "\t# `$action` adalah penulisan resmi yang dipahami semua versi SWIG.\n"
    "\tlocal _destian_i\n"
    "\twhile IFS= read -r -d '' _destian_i; do\n"
    "\t\tsed -i 's/\\$function\\b/$action/g' \"$_destian_i\"\n"
    "\tdone < <(find \"$TERMUX_PKG_SRCDIR\" -path '*libunbound/python/*' -name '*.i' -type f -print0)\n"
)
_PIP_DEPS_RE = re.compile(
    r'(?m)^(?P<head>TERMUX_PKG_PYTHON_(?:CROSS|COMMON)_BUILD_DEPS=)"(?P<val>[^"\n]*)"(?P<tail>[ \t]*(?:#.*)?)$')
# Hanya token `swig` polos. `swig~=4.3.0` (sudah dipin) atau `swig>=4.2` (batas milik resep) tidak disentuh.
_SWIG_TOKEN_RE = re.compile(r"(?<![\w'\"<>=!~.-])swig(?![\w'\"<>=!~.-])")
_POST_GET_SOURCE_RE = re.compile(r"(?m)^termux_step_post_get_source\(\)[ \t]*\n?[ \t]*\{[ \t]*\n")
PKG_SCRIPT = r'''#!@TERMUX_PREFIX@/bin/bash
# pkg versi Destian: tanpa pemilihan mirror, karena mirror resmi berisi paket com.termux.
set -e
cmd="${1:-help}"; [ $# -gt 0 ] && shift
case "$cmd" in
  install|in|i|add) apt update && apt install "$@" ;;
  reinstall) apt update && apt install --reinstall "$@" ;;
  uninstall|remove|rm|un) apt remove "$@" ;;
  update|up) apt update ;;
  upgrade) apt update && apt full-upgrade "$@" ;;
  search|se|s) apt search "$@" ;;
  show|sh) apt show "$@" ;;
  list-all|list) apt list "$@" ;;
  list-installed) apt list --installed "$@" ;;
  files) dpkg -L "$@" ;;
  clean|cl) apt clean ;;
  autoclean) apt autoclean ;;
  *) echo "Pakai: pkg install|uninstall|update|upgrade|search|show|list-all|list-installed|files|clean [paket]"; exit 1 ;;
esac
'''

def die(msg):
    sys.exit(f"[PATCH ERROR] {msg}")

# --- Prefix literal /data/data/com.termux di resep upstream (1.6.6) ----------------------------------------
# Resep dan tambalan upstream sebagian menulis prefix resmi secara harfiah (bukan lewat @TERMUX_PREFIX@), mis.
# libandroid-wordexp/wordexp.c (execl ke .../usr/bin/sh), tambalan bazel/turbopack/apr, dan berkas bawaan libhdf5.
# Pembuat aplikasi resmi (app-generator/scripts/termux_generator_utils.sh: replace_termux_name) menggantinya secara
# massal; di sini hal yang sama dilakukan, tetapi HANYA untuk bentuk path `/data/data/com.termux`, sehingga ID plugin
# (com.termux.api, com.termux.x11, com.termux.termuxam), koordinat Maven, dan repo.json tidak ikut berubah.
#   - Hanya berkas teks UTF-8 di packages/, x11-packages/, root-packages/, dan scripts/ (tanpa properties.sh,
#     yang nilai TERMUX_REPO_APP__* di dalamnya sengaja tetap milik repo resmi).
#   - Penggantian dalam satu baris, jadi jumlah baris dan hunk pada berkas .patch tidak bergeser.
#   - `/data/data/com.termux.dpkg-tmp` (dpkg) ikut diganti; `/data/data/com.termux.api` dan sejenisnya tidak.
#   - build.sh yang sintaks bash-nya rusak setelah diubah dikembalikan ke isi aslinya.
# Tambalan ini TIDAK pernah menggagalkan build: berkas yang tak terbaca atau bukan UTF-8 dilewati.
LITERAL_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?P<head>/?data/data/)com\.termux(?=/|\.dpkg-tmp|[^A-Za-z0-9_.-]|\Z)")
LITERAL_PREFIX_DIRS = ("packages", "x11-packages", "root-packages", "scripts")
LITERAL_PREFIX_SKIP = frozenset({"scripts/properties.sh"})
LITERAL_PREFIX_MAX_BYTES = 8 * 1024 * 1024

def pin_swig(text):
    """Beri batas atas pada token `swig` polos di TERMUX_PKG_PYTHON_{CROSS,COMMON}_BUILD_DEPS. -> (teks baru, jumlah)."""
    count = 0
    def sub(m):
        nonlocal count
        val, n = _SWIG_TOKEN_RE.subn(SWIG_PIN, m.group("val"))
        count += n
        return f'{m.group("head")}"{val}"{m.group("tail")}'
    return _PIP_DEPS_RE.sub(sub, text), count

def add_action_hook(text):
    """Pasang penggantian `$function` -> `$action` di termux_step_post_get_source. -> (teks baru, status).
    status: 'dipasang', 'sudah', atau 'dilewati' (fungsi itu ada tetapi bentuknya tak dikenali; tidak ditimpa)."""
    if SWIG_HOOK_MARK in text:
        return text, "sudah"
    m = _POST_GET_SOURCE_RE.search(text)
    if m:
        return text[:m.end()] + SWIG_HOOK_BODY + text[m.end():], "dipasang"
    if "termux_step_post_get_source" in text:
        # Mendefinisikan fungsi kedua akan MENIMPA yang asli (bash memakai definisi terakhir), jadi jangan.
        return text, "dilewati"
    if not text.endswith("\n"):
        text += "\n"
    return text + "\ntermux_step_post_get_source() {\n" + SWIG_HOOK_BODY + "}\n", "dipasang"

def bash_syntax_ok(path):
    try:
        return subprocess.run(["bash", "-n", str(path)], capture_output=True).returncode == 0
    except OSError:
        return False

def patch_libunbound_swig(root):
    """Tahan SWIG di seri 4.3 dan ganti `$function` -> `$action` pada resep libunbound. Tidak pernah menggagalkan build."""
    found = False
    for name in SWIG_RECIPES:
        recipe = root / "packages" / name / "build.sh"
        if not recipe.is_file():
            continue
        found = True
        original = recipe.read_text()
        text, pinned = pin_swig(original)
        text, hook = add_action_hook(text)
        if text != original:
            recipe.write_text(text)
            if not bash_syntax_ok(recipe):
                recipe.write_text(original)
                print(f"[PATCH AVISO] {name}: tambalan SWIG dibatalkan karena sintaks bash resep tidak valid setelah diubah")
                continue
        print(f"[PATCH] {name}: swig ditahan di 4.3.x -> "
              + (f"{pinned} token dipin" if pinned else "tidak ada token swig polos (sudah dipin atau tidak dipasang lewat pip)"))
        print(f"[PATCH] {name}: $function -> $action pada libunbound/python/*.i -> {hook}")
    if not found:
        print("[PATCH] libunbound tidak ada di source ini; tambalan SWIG dilewati")

def patch_literal_prefix(root):
    """Ganti `/data/data/com.termux` menjadi `/data/data/<PKG>` pada resep upstream. -> (berkas, baris/kemunculan).
    Tidak pernah menggagalkan build (lihat komentar LITERAL_PREFIX_RE)."""
    root = Path(root)
    changed = hits = skipped = 0
    per_dir = {}
    for top in LITERAL_PREFIX_DIRS:
        base = root / top
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            try:
                if ".git" in path.parts or path.is_symlink() or not path.is_file():
                    continue
                rel = path.relative_to(root).as_posix()
                if rel in LITERAL_PREFIX_SKIP or path.stat().st_size > LITERAL_PREFIX_MAX_BYTES:
                    continue
                data = path.read_bytes()
                if b"data/data/com.termux" not in data or b"\0" in data[:8192]:
                    continue
                try:
                    original = data.decode("utf-8")
                except UnicodeDecodeError:
                    skipped += 1
                    continue
                text, n = LITERAL_PREFIX_RE.subn(lambda m: m.group("head") + PKG, original)
                if n == 0:
                    continue
                path.write_bytes(text.encode("utf-8"))
                if path.name == "build.sh" and not bash_syntax_ok(path):
                    path.write_bytes(data)
                    skipped += 1
                    print(f"[PATCH AVISO] {rel}: prefix literal tidak diganti karena sintaks bash tidak valid setelah diubah")
                    continue
            except OSError as exc:
                skipped += 1
                print(f"[PATCH AVISO] {path}: dilewati ({exc.__class__.__name__})")
                continue
            changed += 1
            hits += n
            key = "/".join(rel.split("/")[:2])
            per_dir[key] = per_dir.get(key, 0) + n
    print(f"[PATCH] prefix literal /data/data/com.termux -> /data/data/{PKG}: {hits} kemunculan di {changed} berkas"
          + (f" ({skipped} berkas dilewati)" if skipped else ""))
    if per_dir:
        names = sorted(per_dir)
        shown = ", ".join(f"{name}={per_dir[name]}" for name in names[:25])
        print(f"[PATCH]   per paket: {shown}" + (f", ... (+{len(names) - 25} lagi)" if len(names) > 25 else ""))
    return changed, hits

# --- Cadangan unduhan GNU / kernel.org (kit 1.6.18, run 20 Des 2026) -------------------------------------------
# BUG: mirrors.kernel.org berkali-kali timeout / memutus koneksi dari runner GitHub Actions. Puluhan resep memakai host
# itu (gmp, readline, nettle, gdbm, gzip, sed, make, git, ...), jadi build gagal di paket yang berbeda-beda. libnettle
# gagal -> aria2 dan gnupg dibuang; gdbm (dipakai paket WAJIB INTI) gagal -> build berhenti setelah 2 jam.
# Mendaftarkan mirror satu paket demi satu (config/source-mirrors.txt) tidak cukup, jadi perbaikannya dipasang di
# satu pintu unduhan upstream: termux_download() di scripts/build/termux_download.sh.
#   - Hanya URL mirrors.kernel.org/gnu/ dan /pub/ yang terkena; URL lain tidak berubah.
#   - Urutan: server cadangan resmi (satu putaran curl), lalu alamat resep asli dengan percobaan ulang penuh.
#   - sha256 tetap diperiksa oleh fungsi asli, jadi server cadangan tidak bisa menyelipkan isi lain.
#   - Gagalnya cadangan ditulis dengan label lain (bukan "Failed to download"), supaya diagnosis kit tidak salah
#     menganggap build gagal karena jaringan padahal server berikutnya berhasil.
# Tambalan ini tidak pernah menggagalkan build: bila bentuk skrip upstream berubah, hanya muncul peringatan.
MIRROR_MARK = "# destian-mirror"
MIRROR_BLOCK = r'''	# destian-mirror: mirrors.kernel.org sering timeout; coba server resmi lain dulu (sha256 tetap diperiksa).
	if [[ "${1-}" =~ ^https?://mirrors\.kernel\.org/(gnu|pub)/(.+)$ ]]; then
		local _destian_url
		local -a _destian_cadangan
		if [[ "${BASH_REMATCH[1]}" == gnu ]]; then
			_destian_cadangan=("https://ftp.gnu.org/gnu/${BASH_REMATCH[2]}" "https://ftpmirror.gnu.org/${BASH_REMATCH[2]}")
		else
			_destian_cadangan=("https://cdn.kernel.org/pub/${BASH_REMATCH[2]}")
		fi
		for _destian_url in "${_destian_cadangan[@]}"; do
			# Cadangan cukup satu putaran (tanpa jeda 60 detik) supaya cepat pindah ke server berikutnya.
			if _DESTIAN_RETRY=0 _DESTIAN_GAGAL='[destian-mirror] cadangan gagal:' \
				termux_download "$_destian_url" "${@:2}" && [[ -e "$2" ]]; then
				return 0
			fi
		done
		echo "[destian-mirror] semua cadangan gagal, mencoba alamat resep: $1"
	fi
'''

FALLBACKS_FILE = Path(__file__).resolve().parent.parent / "config/source-fallbacks.txt"

def fallback_block():
    """Blok bash untuk config/source-fallbacks.txt: cadangan per URL persis. Kosong bila tidak ada entri."""
    table = {}
    if FALLBACKS_FILE.is_file():
        for line in FALLBACKS_FILE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2 or not all(re.fullmatch(r"https?://[A-Za-z0-9._~+/-]+", u) for u in parts):
                die(f"baris tidak valid di config/source-fallbacks.txt: {line!r}")
            table.setdefault(parts[0], []).append(parts[1])
    if not table:
        return ""
    cases = "".join("\t\t'%s') _destian_alt=(%s) ;;\n" % (url, " ".join("'%s'" % a for a in alts))
                    for url, alts in table.items())
    return ("\t# destian-fallback: config/source-fallbacks.txt (sha256 tetap diperiksa).\n"
            "\tlocal _destian_a\n\tlocal -a _destian_alt=()\n"
            "\tcase \"${1-}\" in\n" + cases + "\tesac\n"
            "\tfor _destian_a in ${_destian_alt[@]+\"${_destian_alt[@]}\"}; do\n"
            "\t\tif _DESTIAN_RETRY=0 _DESTIAN_GAGAL='[destian-fallback] cadangan gagal:' \\\n"
            "\t\t\ttermux_download \"$_destian_a\" \"${@:2}\" && [[ -e \"$2\" ]]; then\n"
            "\t\t\treturn 0\n\t\tfi\n\tdone\n")

def patch_download_mirror(root):
    path = root / "scripts/build/termux_download.sh"
    if not path.is_file():
        print("[PATCH AVISO] destian-mirror: termux_download.sh tidak ada; cadangan unduhan tidak dipasang")
        return
    original = path.read_text()
    if MIRROR_MARK in original:
        print("[PATCH] destian-mirror: cadangan unduhan sudah terpasang")
        return
    text, n = re.subn(r"(?m)^termux_download\(\)[ \t]*\{[ \t]*\n", lambda m: m.group(0) + fallback_block() + MIRROR_BLOCK, original)
    if n != 1:
        print(f"[PATCH AVISO] destian-mirror: fungsi termux_download tidak dikenali ({n}); cadangan tidak dipasang")
        return
    # Dua baris di bawah hanya penyempurnaan; bila upstream mengubahnya, cadangan tetap bekerja.
    text = text.replace("local retry=2\n", 'local retry="${_DESTIAN_RETRY:-2}"\n', 1)
    text = text.replace('echo "Failed to download $URL" 1>&2', 'echo "${_DESTIAN_GAGAL:-Failed to download} $URL" 1>&2', 1)
    path.write_text(text)
    if not bash_syntax_ok(path):
        path.write_text(original)
        print("[PATCH AVISO] destian-mirror: dibatalkan karena sintaks bash tidak valid setelah diubah")
        return
    print("[PATCH] destian-mirror: unduhan mirrors.kernel.org punya cadangan ftp.gnu.org / ftpmirror.gnu.org / cdn.kernel.org")

# --- Hemat disk (kit 1.6.19) ------------------------------------------------------------------------------------
# Paket wajib LENGKAP membangun ratusan resep (ruby, perl, python, cmake, ...) di satu runner dengan disk terbatas;
# folder build paket yang sudah selesai ikut menumpuk. build-package.sh punya opsi -C (hapus folder build paket lain
# hanya bila sisa disk < 5 GiB), tetapi build-bootstraps.sh upstream tidak pernah memakainya. Diaktifkan di sini.
# Tidak berpengaruh bila disk lega; hanya mencegah "No space left on device" di tengah build berjam-jam.
def patch_hemat_disk(root):
    path = root / "scripts/build-bootstraps.sh"
    if not path.is_file():
        print("[PATCH AVISO] hemat-disk: build-bootstraps.sh tidak ada; opsi -C tidak dipasang")
        return
    text = path.read_text()
    old = "declare -a BUILD_PACKAGE_OPTIONS=()"
    if "declare -a BUILD_PACKAGE_OPTIONS=(-C)" in text:
        print("[PATCH] hemat-disk: opsi -C sudah terpasang")
        return
    if text.count(old) != 1:
        print("[PATCH AVISO] hemat-disk: deklarasi BUILD_PACKAGE_OPTIONS tidak dikenali; opsi -C tidak dipasang")
        return
    path.write_text(text.replace(old, "declare -a BUILD_PACKAGE_OPTIONS=(-C)  # destian-hemat-disk"))
    print("[PATCH] hemat-disk: build-package.sh dijalankan dengan -C (bersihkan folder build lama saat disk < 5 GiB)")

# --- command-not-found: generate-db dengan package name sendiri (kit 1.6.23, run 4, 26 Des 2026) -------------------
# BUG: build bootstrap keempat arsitektur berhenti di command-not-found:
#     [1/3] cd .../command-not-found/src && ./generate-db.js
#     Package name not found for path: bin/xfce4-session        (atau bin/zile)
# Kedua path itu tercantum di berkas .alternatives paket xfce4-session dan zile. Dugaan penyebab (generate-db.js baru
# diunduh saat build, isinya tidak ikut kit): path dicocokkan dengan daftar isi (Contents) repo RESMI yang berprefix
# com.termux, sedangkan resep mengekspor TERMUX_PREFIX com.destian.termux. Karena itu pembungkusnya berlapis:
#   1. TERMUX_PREFIX resmi, 2. tanpa berkas .alternatives, 3. tanpa .alternatives dengan prefix build ini.
# Bila tetap gagal, mode lanjut di build-bootstrap.sh mengeluarkan command-not-found (hanya paket pelengkap).
CNF_MARK = "# destian: command-not-found generate-db"
CNF_WRAPPER_NAME = "destian-generate-db.sh"
CNF_WRAPPER = r'''#!/usr/bin/env bash
# destian: pembungkus generate-db.js milik command-not-found, dipanggil target CMake `generate-db` di folder source.
# Prefix di dalam binary command-not-found tidak terpengaruh (sudah ditentukan saat configure).
resmi='com.termux'
asli="${TERMUX_PREFIX:-}"
gen="$(dirname -- "${BASH_SOURCE[0]}")/generate-db.js"   # folder kerja tidak diubah

export TERMUX_PREFIX="/data/data/${resmi}/files/usr"
"$gen" && exit 0

echo '[destian] generate-db gagal; diulang TANPA berkas .alternatives (alias seperti "editor" tidak disarankan).' >&2
[[ -f "${TERMUX_SCRIPTDIR:-}/repo.json" ]] || exit 1
stub="$(mktemp -d)" || exit 1
trap 'rm -rf -- "$stub"' EXIT
mkdir -p "$stub/packages" "$stub/root-packages" "$stub/x11-packages"
cp "$TERMUX_SCRIPTDIR/repo.json" "$stub/repo.json" || exit 1
export TERMUX_SCRIPTDIR="$stub"
"$gen" && exit 0

echo '[destian] masih gagal; sekali lagi dengan prefix build ini.' >&2
TERMUX_PREFIX="$asli" "$gen"
'''
CNF_HOOK_BODY = "".join("\t" + line + "\n" for line in (
    CNF_MARK,
    "export TERMUX_PREFIX TERMUX_SCRIPTDIR",
    'if [[ -f "$TERMUX_PKG_SRCDIR/CMakeLists.txt" ]]; then',
    '\tcp "$TERMUX_PKG_BUILDER_DIR/destian-generate-db.sh" "$TERMUX_PKG_SRCDIR/destian-generate-db.sh"',
    "\tsed -i -E 's#COMMAND[[:space:]]+(node[[:space:]]+)?(\\./|\\$\\{[A-Z_]+\\}/)?generate-db\\.js#COMMAND bash ${CMAKE_CURRENT_SOURCE_DIR}/destian-generate-db.sh#' \"$TERMUX_PKG_SRCDIR/CMakeLists.txt\"",
    "\tgrep -q 'destian-generate-db' \"$TERMUX_PKG_SRCDIR/CMakeLists.txt\" \\",
    "\t\t|| echo '[destian] PERINGATAN: target generate-db tidak dikenali di CMakeLists.txt; pembungkus tidak dipakai.'",
    "fi",
))

def add_function_hook(text, func, mark, body):
    """Sisipkan `body` di awal fungsi `func` resep; bila fungsinya belum ada, buat. -> (teks baru, status)."""
    if mark in text:
        return text, "sudah"
    m = re.search(rf"(?m)^{func}[ \t]*\([ \t]*\)[ \t]*\n?[ \t]*\{{[ \t]*\n", text)
    if m:
        return text[:m.end()] + body + text[m.end():], "dipasang"
    if func in text:
        return text, "dilewati"   # bentuk tak dikenali; definisi kedua akan menimpa yang asli
    if not text.endswith("\n"):
        text += "\n"
    return text + f"\n{func}() {{\n" + body + "}\n", "dipasang"

def patch_command_not_found(root):
    """Bungkus generate-db.js milik command-not-found. Tidak pernah menggagalkan build."""
    recipe = root / "packages/command-not-found/build.sh"
    if not recipe.is_file():
        print("[PATCH] command-not-found tidak ada di source ini; pembungkus generate-db dilewati")
        return
    original = recipe.read_text()
    text, status = add_function_hook(original, "termux_step_pre_configure", CNF_MARK, CNF_HOOK_BODY)
    if status == "dilewati":
        print("[PATCH AVISO] command-not-found: bentuk termux_step_pre_configure tidak dikenali; pembungkus tidak dipasang")
        return
    wrapper = recipe.parent / CNF_WRAPPER_NAME
    wrapper.write_text(CNF_WRAPPER)
    if text != original:
        recipe.write_text(text)
    if not (bash_syntax_ok(recipe) and bash_syntax_ok(wrapper)):
        recipe.write_text(original)
        wrapper.unlink()
        print("[PATCH AVISO] command-not-found: dibatalkan karena sintaks bash tidak valid setelah diubah")
        return
    print(f"[PATCH] command-not-found: pembungkus generate-db -> {status}")

def main(root, url):
    if not re.fullmatch(r"https://[A-Za-z0-9._~/-]+", url):
        die(f"URL repo tidak valid: {url!r}")
    url = url.rstrip("/") + "/"

    props = root / "scripts/properties.sh"
    text = props.read_text()
    text, n = re.subn(r'(?m)^TERMUX_APP__NAMESPACE="com\.termux"', f'TERMUX_APP__NAMESPACE="{PKG}"', text)
    props.write_text(text)
    print(f"[PATCH] TERMUX_APP__NAMESPACE: {n} baris diubah")

    patch_literal_prefix(root)
    patch_download_mirror(root)
    patch_hemat_disk(root)

    apt = root / "packages/apt/build.sh"
    text = apt.read_text()
    line = f'echo "deb [trusted=yes] {url} stable main"'
    if line not in text:
        text, n = re.subn(r'echo "deb (\[[^\]]*\] )?https?://[^"]*"', line, text)
        if n != 1:
            die(f"baris sources.list di packages/apt/build.sh: harusnya 1, ditemukan {n}")
        apt.write_text(text)
    print(f"[PATCH] sumber apt -> {url}")

    tools = root / "packages/termux-tools"
    (tools / "destian-pkg.in").write_text(PKG_SCRIPT)
    recipe = tools / "build.sh"
    text = recipe.read_text()
    if "destian-pkg.in" not in text:
        if "termux_step_post_get_source" in text:
            die("termux-tools sudah punya termux_step_post_get_source; tambalan pkg perlu disesuaikan")
        text += '''
termux_step_post_get_source() {
	local f
	f="$(find "$TERMUX_PKG_SRCDIR" -name pkg.in -type f | head -n 1)"
	[ -n "$f" ] || termux_error_exit "pkg.in tidak ditemukan di source termux-tools"
	cp "$TERMUX_PKG_BUILDER_DIR/destian-pkg.in" "$f"
}
'''
        recipe.write_text(text)
    print("[PATCH] pkg diganti versi tanpa mirror resmi")

    patch_libunbound_swig(root)
    patch_command_not_found(root)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        die("pakai: patch-destian-upstream.py <dir termux-packages> <url repo apt>")
    main(Path(sys.argv[1]), sys.argv[2])
