#!/usr/bin/env python3
"""Cadangan unduhan UMUM untuk termux_download() upstream.

Kasus nyata (run 7, 30 Des 2026): archive.hadrons.org timeout, `libmd` tidak bisa diunduh, dan keempat build gagal
setelah +-45 menit. Sebelumnya hal serupa terjadi pada nano-editor.org, mirrors.kernel.org, savannah, fossies, zsh.org.
Mendaftarkan cadangan satu per satu selalu terlambat satu run.

Cara kerja (hanya untuk panggilan ber-sha256):
  1. Alamat resep dicoba satu putaran (config/source-fallbacks.txt tetap dicoba lebih dulu).
  2. Bila gagal, dicoba arsip publik. Isi WAJIB sama persis dengan sha256 resep, jadi isi lain selalu ditolak.
     Tidak semua source ada di arsip publik (mis. tarball otomatis GitHub), jadi ini jaring pengaman, bukan jaminan.
  3. Bila tetap gagal, alamat resep diulang penuh seperti biasa (pesan dan diagnosis tidak berubah).
Isi paket tidak berubah, sehingga skrip ini sengaja tidak masuk kunci progres build. Tidak pernah menggagalkan
build: bila bentuk skrip upstream berubah, hanya muncul peringatan.

Pemakaian: patch-download-fallback.py <dir-upstream>
"""
import re
import subprocess
import sys
from pathlib import Path

MARK = "# destian-cadangan-umum"

BLOCK = r'''# destian-cadangan-umum: bila alamat resep gagal, coba arsip publik (sha256 wajib sama dengan resep).
_destian_mirror_umum() { # <url> <tujuan> <sha256>
	local url="$1" dest="$2" sha="$3" file='' dir='' name='' ver='' ext='' pre='' alamat='' sementara=''
	file="${url%%[?#]*}"
	file="${file##*/}"
	local -a daftar=("https://tarballs.nixos.org/sha256/${sha}")
	if [[ -n "$file" ]]; then
		dir="$(printf '%s' "$file" | b2sum 2>/dev/null | cut -c1-2)" || dir=''
		if [[ -n "$dir" ]]; then daftar+=("https://distfiles.gentoo.org/distfiles/${dir}/${file}"); fi
	fi
	if [[ "$file" =~ ^(.+)-([0-9][0-9A-Za-z.+~_]*)\.(tar\.gz|tar\.xz|tar\.bz2|tar\.lzma|tar\.zst|tgz|zip)$ ]]; then
		name="${BASH_REMATCH[1]}" ver="${BASH_REMATCH[2]}" ext="${BASH_REMATCH[3]}"
		daftar+=("https://sources.buildroot.net/${name}/${file}" "https://distfiles.macports.org/${name}/${file}")
		if [[ "$ext" == tar.* ]]; then
			if [[ "$name" == lib* ]]; then pre="${name:0:4}"; else pre="${name:0:1}"; fi
			daftar+=(
				"http://archive.ubuntu.com/ubuntu/pool/main/${pre}/${name}/${name}_${ver}.orig.${ext}"
				"http://archive.ubuntu.com/ubuntu/pool/universe/${pre}/${name}/${name}_${ver}.orig.${ext}"
				"https://deb.debian.org/debian/pool/main/${pre}/${name}/${name}_${ver}.orig.${ext}")
		fi
	fi
	for alamat in "${daftar[@]}"; do
		sementara="$(mktemp "${dest}.cadangan.XXXXXX")" || return 1
		echo "[destian-cadangan] mencoba ${alamat}"
		# Pesan curl mirror dibuang supaya tidak terbaca sebagai penyebab kegagalan build.
		if curl --fail --location --silent --connect-timeout 15 --speed-limit 1000 --speed-time 60 --max-time 900 \
				--output "$sementara" "$alamat" 2>/dev/null \
			&& [[ "$(sha256sum "$sementara" | cut -d' ' -f1)" == "$sha" ]]; then
			mv -f "$sementara" "$dest" || { rm -f "$sementara"; return 1; }
			echo "[destian-cadangan] BERHASIL dari ${alamat} (sha256 sama dengan resep)"
			return 0
		fi
		rm -f "$sementara"
	done
	return 1
}

termux_download() {
	# Hanya panggilan paling luar, URL web, dan ber-sha256. Panggilan cadangan (_DESTIAN_RETRY) diteruskan apa adanya.
	if [[ $# != 3 || -n "${_DESTIAN_RETRY:-}" || ! "${3-}" =~ ^[0-9a-f]{64}$ || ! "${1-}" =~ ^(https?|ftp):// ]]; then
		_destian_unduh_asli "$@"
		return
	fi
	_DESTIAN_RETRY=0 _DESTIAN_GAGAL='[destian-cadangan] percobaan pertama gagal:' _destian_unduh_asli "$@" \
		&& [[ -e "$2" ]] && return 0
	_destian_mirror_umum "$1" "$2" "$3" && return 0
	_destian_unduh_asli "$@"
}

'''


def bash_ok(path: Path) -> bool:
    return subprocess.run(["bash", "-n", str(path)], capture_output=True).returncode == 0


def main(root: Path) -> int:
    path = root / "scripts/build/termux_download.sh"
    if not path.is_file():
        print("[PATCH AVISO] cadangan-umum: termux_download.sh tidak ada; dilewati")
        return 0
    original = path.read_text(encoding="utf-8")
    if MARK in original:
        print("[PATCH] cadangan-umum: sudah terpasang")
        return 0
    text, n = re.subn(r"(?m)^termux_download\(\)[ \t]*\{[ \t]*$", "_destian_unduh_asli() {", original)
    if n != 1:
        print(f"[PATCH AVISO] cadangan-umum: fungsi termux_download tidak dikenali ({n}); dilewati")
        return 0
    # Sisipkan sebelum blok "dijalankan langsung" supaya `bash termux_download.sh URL ...` juga memakai pembungkus.
    tail = re.search(r'(?m)^(# Make script standalone[^\n]*\n)?if \[\[ "\$\{BASH_SOURCE\[0\]\}" == "\$\{0\}" \]\]', text)
    at = tail.start() if tail else len(text)
    path.write_text(text[:at] + BLOCK + text[at:], encoding="utf-8")
    if not bash_ok(path):
        path.write_text(original, encoding="utf-8")
        print("[PATCH AVISO] cadangan-umum: dibatalkan karena sintaks bash tidak valid")
        return 0
    print("[PATCH] cadangan-umum: bila alamat resep gagal, arsip publik dicoba (sha256 wajib sama)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1])))
