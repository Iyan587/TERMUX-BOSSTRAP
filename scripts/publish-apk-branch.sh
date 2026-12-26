#!/usr/bin/env bash
# Menerbitkan APK terbaru ke cabang khusus (bawaan: "apk") dan MENGHAPUS TOTAL yang sebelumnya.
#
# Cara kerja: cabang dibuat ulang dari commit yatim (tanpa riwayat) yang hanya berisi APK baru + checksum + INFO.txt,
# lalu di-push paksa. APK lama hilang dari cabang DAN dari riwayatnya. Cabang utama tidak disentuh.
# Skrip ini umum: bisa dipakai di repo lain (mis. AXION-ENGINE) selama ada berkas .apk dan token yang boleh push.
#
# Pemakaian:
#   bash scripts/publish-apk-branch.sh [--dir apk-out] [--branch apk] [--remote URL] [--dry-run]
# Env: GH_TOKEN (atau GITHUB_TOKEN), GITHUB_REPOSITORY (mis. Destian27/TERMUX-BOSSSTRAP) bila --remote tidak diberi.
set -Eeuo pipefail

DIR='apk-out'; BRANCH='apk'; REMOTE=''; DRY=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --branch) BRANCH="$2"; shift 2 ;;
    --remote) REMOTE="$2"; shift 2 ;;
    --dry-run) DRY=true; shift ;;
    -h|--help) sed -n 2,11p "$0"; exit 0 ;;
    *) echo "[ERROR] Opsi tidak dikenal: $1" >&2; exit 2 ;;
  esac
done

case "$BRANCH" in
  ''|main|master|utama|HEAD|*..*|*' '*|-*|/*|*/) echo "[ERROR] Nama cabang tidak aman: '$BRANCH' (jangan memakai cabang utama)." >&2; exit 2 ;;
esac
[[ -d "$DIR" ]] || { echo "[ERROR] Folder tidak ada: $DIR" >&2; exit 1; }
shopt -s nullglob
apks=("$DIR"/*.apk)
(( ${#apks[@]} > 0 )) || { echo "[ERROR] Tidak ada .apk di $DIR; cabang lama TIDAK dihapus." >&2; exit 1; }

# 1.6.19: GitHub menolak berkas > 100 MB lewat git push. APK paket lengkap (ratusan MB) dan APK universal tidak muat di
# cabang; push-nya gagal setelah build berjam-jam. Dilewati dengan jelas (APK tetap ada di GitHub Release); cabang lama
# TIDAK diubah.
for f in "${apks[@]}"; do
  if (( $(stat -c %s "$f") > 99 * 1024 * 1024 )); then
    echo "[LEWATI] $(basename "$f") berukuran $(du -h "$f" | cut -f1), melebihi batas 100 MB per berkas di git. Cabang '$BRANCH' tidak diubah; ambil APK dari GitHub Release."
    exit 0
  fi
done

if [[ -z "$REMOTE" ]]; then
  token="${GH_TOKEN:-${GITHUB_TOKEN:-}}"
  [[ -n "$token" && -n "${GITHUB_REPOSITORY:-}" ]] || { echo '[ERROR] Butuh --remote, atau GH_TOKEN dan GITHUB_REPOSITORY.' >&2; exit 1; }
  REMOTE="https://x-access-token:${token}@github.com/${GITHUB_REPOSITORY}.git"
fi

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cp -f -- "${apks[@]}" "$tmp"/
(cd "$tmp" && sha256sum ./*.apk | sed 's#\./##' > APK-SHA256SUMS)
ver="$(sed -n 's/^ *versionName "\([^"]*\)".*/\1/p' dtp-app/app/build.gradle 2>/dev/null | head -n 1 || true)"
{
  echo "Build   : ${GITHUB_RUN_NUMBER:-manual}"
  [[ -z "$ver" ]] || echo "Versi   : $ver"
  echo "Commit  : ${GITHUB_SHA:-tidak diketahui}"
  echo "Waktu   : $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  [[ -z "${TERMUX_APP_PACKAGE:-}" ]] || echo "App ID  : $TERMUX_APP_PACKAGE"
  [[ -z "${DESTIAN_CERT_SHA256:-}" ]] || echo "Sertifikat SHA-256: $DESTIAN_CERT_SHA256"
  echo
  echo "Cabang ini hanya berisi APK terbaru. APK sebelumnya sudah dihapus total (riwayat cabang dibuat ulang tiap build)."
} > "$tmp/INFO.txt"

cd "$tmp"
git init -q -b "$BRANCH"
git add -A
git -c user.name="${GIT_NAME:-github-actions[bot]}" -c user.email="${GIT_EMAIL:-41898282+github-actions[bot]@users.noreply.github.com}" \
  commit -q -m "APK terbaru (build ${GITHUB_RUN_NUMBER:-manual})"
git ls-files
if $DRY; then echo "[dry-run] tidak push."; exit 0; fi
git push --force "$REMOTE" "HEAD:refs/heads/$BRANCH" 2>&1 | sed -E 's#(x-access-token:)[^@]+@#\1***@#g'
echo "[OK] APK terbaru ada di cabang '$BRANCH' (riwayat lama dihapus)."
