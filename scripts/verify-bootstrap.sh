#!/usr/bin/env bash
# Validate Termux bootstrap archives after generation or after download.
set -Eeuo pipefail

DIST_DIR="${1:-dist}"
EXPECTED_ARCHES="${EXPECTED_ARCHES:-aarch64}"
EXPECT_7ZIP="${EXPECT_7ZIP:-true}"
APP_PACKAGE="${EXPECTED_APP_PACKAGE:-com.destian.termux}"

fail() { printf '[VERIFY ERROR] %s\n' "$*" >&2; exit 1; }
command -v unzip >/dev/null 2>&1 || fail 'unzip tidak tersedia.'

# Daftar isi ZIP ditulis ke file sementara lalu dibaca dengan grep langsung.
# Jangan ganti dengan "printf ... | grep -q": pada ZIP besar grep berhenti saat kecocokan pertama
# ditemukan, printf menerima SIGPIPE, dan "set -o pipefail" menganggap seluruh pipeline gagal
# sehingga pemeriksaan gagal palsu (kadang lolos, kadang tidak).
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
ENTRIES_FILE="$TMP_DIR/entries.txt"
SYMLINKS_FILE="$TMP_DIR/symlinks.txt"

if [[ "$EXPECTED_ARCHES" == 'all' ]]; then EXPECTED_ARCHES='aarch64,arm,i686,x86_64'; fi
IFS=',' read -r -a ARCHES <<< "$EXPECTED_ARCHES"
for arch in "${ARCHES[@]}"; do
  case "$arch" in aarch64|arm|i686|x86_64) ;; *) fail "Arsitektur tidak dikenal: $arch" ;; esac
  archive="$DIST_DIR/bootstrap-$arch.zip"
  [[ -s "$archive" ]] || fail "File tidak ada/kosong: $archive"
  unzip -t "$archive" >/dev/null || fail "ZIP rusak: $archive"
  unzip -Z1 "$archive" > "$ENTRIES_FILE" || fail "Daftar isi ZIP tidak dapat dibaca: $archive"
  grep -Eq '(^|\./|.*/)bin/bash$' "$ENTRIES_FILE" || fail "bin/bash tidak ditemukan di $archive"
  sym_entry="$(grep -E -m1 '(^|\./|.*/)SYMLINKS\.txt$' "$ENTRIES_FILE" || true)"
  [[ -n "$sym_entry" ]] || fail "SYMLINKS.txt tidak ditemukan di $archive"
  if [[ "${EXPECT_7ZIP,,}" == 'true' ]]; then
    # Binary 7zip dapat berupa berkas asli (bin/7zz) atau symlink (dicatat di SYMLINKS.txt, bukan di ZIP).
    : > "$SYMLINKS_FILE"
    unzip -p "$archive" "$sym_entry" > "$SYMLINKS_FILE" 2>/dev/null || true
    if ! grep -Eq '(^|\./|.*/)bin/(7zz|7z|7za|7zr)$' "$ENTRIES_FILE" \
       && ! grep -Eq '(\./|/)?bin/(7zz|7z|7za|7zr)[[:space:]]*$' "$SYMLINKS_FILE"; then
      fail "Binary 7zip (bin/7zz, 7z, 7za, atau 7zr) tidak ditemukan di $archive meskipun profile meminta paket 7zip"
    fi
  fi
  for tool in apt dpkg pkg; do
    grep -Eq "^(\./)?bin/$tool\$" "$ENTRIES_FILE" || fail "bin/$tool tidak ada di $archive (bootstrap tanpa package manager; jangan pakai format Android 10+)"
  done
  sources="$(unzip -p "$archive" etc/apt/sources.list 2>/dev/null || true)"
  [[ -n "$sources" ]] || fail "etc/apt/sources.list tidak ada di $archive"
  if grep -Eq '^deb .*termux\.(dev|org)' <<< "$sources"; then fail "sources.list masih ke repo resmi com.termux di $archive"; fi
  rm -rf "$TMP_DIR/x"; unzip -q "$archive" -d "$TMP_DIR/x"
  # 1.6.1: prefix lama = bootstrap untuk ID lain. Isi bootstrap yang benar untuk $APP_PACKAGE pasti memuat prefix barunya
  # (dpkg dan apt menanamkannya), dan tidak boleh memuat prefix resmi di berkas yang menentukan app bisa jalan. Bila prefix lama
  # ada di berkas inti, app gagal dengan exec(".../usr/bin/login"): No such file or directory -> GAGAL. Di berkas lain
  # (dokumentasi, man page, data) hanya PERINGATAN, supaya sebutan yang tidak berbahaya tidak menggagalkan build berjam-jam.
  new_prefix="/data/data/$APP_PACKAGE/"
  if ! grep -rqF "$new_prefix" "$TMP_DIR/x"; then
    fail "Tidak ada satu pun berkas di $archive yang memuat prefix $new_prefix: bootstrap ini bukan untuk $APP_PACKAGE."
  fi
  stale="$(grep -rlF '/data/data/com.termux/' "$TMP_DIR/x" || true)"
  if [[ -n "$stale" ]]; then
    stale_core=''
    stale_other=''
    while IFS= read -r stale_file; do
      stale_file="${stale_file#"$TMP_DIR"/x/}"
      case "$stale_file" in
        SYMLINKS.txt|bin/bash|bin/login|bin/apt|bin/dpkg|bin/pkg|etc/profile|etc/bash.bashrc|etc/apt/*|lib/libtermux-exec*|lib/libapt-pkg*)
          stale_core+="  - $stale_file"$'\n' ;;
        *) stale_other+="  - $stale_file"$'\n' ;;
      esac
    done <<< "$stale"
    if [[ -n "$stale_other" ]]; then printf '[PERINGATAN] berkas non-inti masih menyebut /data/data/com.termux/ (tidak menggagalkan build):\n%s' "$stale_other"; fi
    if [[ -n "$stale_core" ]]; then
      printf '[VERIFY ERROR] berkas inti masih menyebut /data/data/com.termux/:\n%s' "$stale_core" >&2
      fail "Bootstrap $archive berprefix com.termux, bukan $APP_PACKAGE. App akan gagal jalan (exec login: No such file or directory). Bangun ulang bootstrap; jangan memakai bootstrap resmi Termux."
    fi
  fi
  if grep -Eq '(^|/|\.)\.\./' "$ENTRIES_FILE"; then fail "Ditemukan path traversal di $archive"; fi
  printf '[OK] %s (%s)\n' "$archive" "$(du -h "$archive" | cut -f1)"
done
