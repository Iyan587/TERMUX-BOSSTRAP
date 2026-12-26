#!/usr/bin/env bash
# Menghapus berkas SISA versi lama dari pohon kerja sebelum build (daftar: config/removed-files.txt).
#
# Mengapa ada: kode dikirim ke repo dengan menimpa berkas dari zip, jadi berkas yang sudah dihapus dari kit tetap
# tinggal di repo, ikut dikompilasi, dan bisa merusak build. Kasus nyata: run 13 (10 Des 2026, kit 1.5.2):
# AnimasiLatarView.java (dihapus di kit 1.4.0 bersama string `animasi_memuat`) masih ada di repo, sehingga javac
# berhenti di R.string.animasi_memuat ("cannot find symbol") dan itu satu-satunya error kompilasi.
#
# Aturan keamanan (fail-closed: satu entri tidak sah atau berbahaya = TIDAK ADA yang dihapus, kode keluar 1):
#   - hanya jalur relatif di bawah dtp-app/, tanpa "." / ".." / "//", tanpa pola (* ? [ ]) dan tanpa garis miring terbalik;
#   - hanya BERKAS (atau tautan simbolik; yang dihapus tautannya, bukan targetnya). Folder tidak pernah dihapus;
#   - folder induk harus tetap berada di dalam --root setelah tautan simbolik diselesaikan.
#
# Pemakaian:
#   bash scripts/prune-removed-files.sh [--root FOLDER] [--list BERKAS] [--dry-run]
# Membersihkan repo sendiri (Cloud Shell), lalu kirim:
#   bash scripts/prune-removed-files.sh && git add -A && git commit -m "Hapus berkas sisa" && git push
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
LIST=''
DRY_RUN=false

usage() {
  cat <<'USAGE'
Pemakaian: bash scripts/prune-removed-files.sh [--root FOLDER] [--list BERKAS] [--dry-run]
  --root FOLDER   akar repo (bawaan: folder di atas scripts/)
  --list BERKAS   daftar jalur yang dihapus (bawaan: FOLDER/config/removed-files.txt)
  --dry-run       hanya melaporkan, tidak menghapus apa pun
USAGE
}

log() { printf '[%s] %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root)
      [[ $# -ge 2 ]] || { echo '[ERROR] --root membutuhkan nilai.' >&2; exit 2; }
      ROOT="$2"; shift 2 ;;
    --list)
      [[ $# -ge 2 ]] || { echo '[ERROR] --list membutuhkan nilai.' >&2; exit 2; }
      LIST="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "[ERROR] Opsi tidak dikenal: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -d "$ROOT" ]] || { echo "[ERROR] Folder root tidak ada: $ROOT" >&2; exit 2; }
ROOT="$(cd -P -- "$ROOT" && pwd -P)"
[[ -n "$LIST" ]] || LIST="$ROOT/config/removed-files.txt"
[[ -f "$LIST" ]] || { echo "[ERROR] Daftar berkas usang tidak ada: $LIST" >&2; exit 1; }

# --- 1) Baca dan periksa SEMUA entri sebelum menyentuh apa pun --------------------------------
entries=()
bad=0
lineno=0
while IFS= read -r raw || [[ -n "$raw" ]]; do
  lineno=$((lineno + 1))
  line="${raw%%#*}"                              # buang komentar
  line="${line//$'\r'/}"                         # toleransi akhir baris CRLF
  line="${line#"${line%%[![:space:]]*}"}"        # pangkas spasi awal
  line="${line%"${line##*[![:space:]]}"}"        # pangkas spasi akhir
  [[ -n "$line" ]] || continue
  problem=''
  case "$line" in
    /*) problem='jalur absolut tidak diizinkan' ;;
    *'\'*) problem='garis miring terbalik tidak diizinkan' ;;
    *'*'*|*'?'*|*'['*|*']'*) problem='karakter pola (* ? [ ]) tidak diizinkan; tulis jalur persis' ;;
    */) problem='harus berupa berkas, bukan folder (jangan diakhiri /)' ;;
    dtp-app/*) ;;
    *) problem='hanya jalur di bawah dtp-app/ yang boleh dihapus' ;;
  esac
  if [[ -z "$problem" ]]; then
    case "/$line/" in
      */../*|*/./*|*//*) problem='segmen ".", ".." atau "//" tidak diizinkan' ;;
    esac
  fi
  if [[ -n "$problem" ]]; then
    echo "[ERROR] $LIST baris $lineno: $problem: $line" >&2
    bad=$((bad + 1))
    continue
  fi
  entries+=("$line")
done < "$LIST"

if (( bad > 0 )); then
  echo "[ERROR] $bad entri tidak sah di $LIST; tidak ada berkas yang dihapus." >&2
  exit 1
fi

# --- 2) Rencana: periksa keadaan sebenarnya di disk (folder, tautan simbolik) -----------------
plan=()
absent=0
blocked=0
if (( ${#entries[@]} > 0 )); then
  for rel in "${entries[@]}"; do
    target="$ROOT/$rel"
    parent="$(dirname -- "$target")"
    if [[ ! -d "$parent" ]]; then                # folder induk tidak ada = berkasnya juga tidak ada
      absent=$((absent + 1))
      continue
    fi
    parent_real="$(cd -P -- "$parent" && pwd -P)"
    if [[ "$parent_real/" != "$ROOT/"* ]]; then
      echo "[ERROR] $rel: folder induk keluar dari $ROOT lewat tautan simbolik ($parent_real)." >&2
      blocked=$((blocked + 1))
      continue
    fi
    if [[ -d "$target" && ! -L "$target" ]]; then
      echo "[ERROR] $rel adalah folder; skrip ini hanya menghapus berkas." >&2
      blocked=$((blocked + 1))
      continue
    fi
    if [[ -e "$target" || -L "$target" ]]; then
      plan+=("$rel")
    else
      absent=$((absent + 1))
    fi
  done
fi

if (( blocked > 0 )); then
  echo "[ERROR] $blocked entri berbahaya atau tidak bisa dihapus; tidak ada berkas yang dihapus." >&2
  exit 1
fi

# --- 3) Hapus ---------------------------------------------------------------------------------
removed=0
if (( ${#plan[@]} > 0 )); then
  for rel in "${plan[@]}"; do
    if [[ "$DRY_RUN" == true ]]; then
      log "[dry-run] akan dihapus berkas sisa versi lama: $rel"
    else
      rm -f -- "$ROOT/$rel"
      log "Dihapus berkas sisa versi lama: $rel"
    fi
    removed=$((removed + 1))
  done
fi

if [[ "$DRY_RUN" == true ]]; then
  log "[dry-run] $removed berkas sisa akan dihapus, $absent sudah tidak ada."
else
  log "Selesai: $removed berkas sisa dihapus, $absent sudah tidak ada."
fi

# Berkas sisa masih ada di repo (hanya pohon kerja runner yang dibersihkan): ingatkan di ringkasan run.
if [[ "$DRY_RUN" != true && "$removed" -gt 0 && "${GITHUB_ACTIONS:-}" == 'true' ]]; then
  echo "::warning::$removed berkas sisa versi lama dihapus dari pohon kerja build ini. Berkas itu masih ada di repo; hapus juga di sana (git rm) agar bersih. Daftar: config/removed-files.txt"
fi
