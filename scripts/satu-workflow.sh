#!/usr/bin/env bash
# ATURAN 1 MUTLAK: di repo ini HANYA boleh ada satu workflow: "Termux Destian DTP APK Sekali Jalan"
# (.github/workflows/build-dtp-apk.yml). Skrip ini memaksa aturan itu.
#
# Yang dilakukan:
#   1) menghapus semua berkas lain di .github/workflows/ (dan .github/dependabot.yml, .github/actions) di folder repo;
#   2) (opsional, butuh gh) menghapus riwayat run semua workflow lain di GitHub, supaya hilang dari sidebar Actions.
#      Workflow yang berkasnya sudah dihapus tetap tampil di sidebar selama masih punya riwayat run.
#
# Pemakaian:
#   bash scripts/satu-workflow.sh [--root FOLDER] [--repo PEMILIK/REPO] [--dry-run]
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
REPO=''
DRY=false
KEEP='build-dtp-apk.yml'

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root) ROOT="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    --dry-run) DRY=true; shift ;;
    -h|--help) sed -n 2,13p "$0"; exit 0 ;;
    *) echo "[ERROR] Opsi tidak dikenal: $1" >&2; exit 2 ;;
  esac
done
[[ -d "$ROOT" ]] || { echo "[ERROR] Folder tidak ada: $ROOT" >&2; exit 2; }
ROOT="$(cd -P -- "$ROOT" && pwd -P)"
log() { printf '[satu-workflow] %s\n' "$*"; }

# --- 1) Berkas di folder repo -------------------------------------------------------------------
n=0
if [[ -d "$ROOT/.github/workflows" ]]; then
  while IFS= read -r -d '' f; do
    [[ "$(basename -- "$f")" == "$KEEP" ]] && continue
    if $DRY; then log "[dry-run] akan dihapus: ${f#"$ROOT"/}"; else rm -f -- "$f"; log "Dihapus: ${f#"$ROOT"/}"; fi
    n=$((n + 1))
  done < <(find "$ROOT/.github/workflows" -maxdepth 1 \( -type f -o -type l \) -print0)
fi
for extra in "$ROOT/.github/dependabot.yml" "$ROOT/.github/dependabot.yaml"; do
  if [[ -e "$extra" ]]; then
    if $DRY; then log "[dry-run] akan dihapus: ${extra#"$ROOT"/}"; else rm -f -- "$extra"; log "Dihapus: ${extra#"$ROOT"/}"; fi
    n=$((n + 1))
  fi
done
if [[ -d "$ROOT/.github/actions" ]]; then
  if $DRY; then log "[dry-run] akan dihapus: .github/actions"; else rm -rf -- "$ROOT/.github/actions"; log "Dihapus: .github/actions"; fi
  n=$((n + 1))
fi
log "Berkas workflow lain di folder: $n dihapus."

# --- 2) Riwayat run workflow lain di GitHub -----------------------------------------------------
[[ -n "$REPO" ]] || exit 0
command -v gh >/dev/null || { log "gh tidak ada; lewati pembersihan riwayat di GitHub."; exit 0; }
while IFS=$'\t' read -r wid wpath; do
  [[ -n "$wid" ]] || continue
  [[ "$wpath" == ".github/workflows/$KEEP" ]] && continue
  log "Workflow lain: $wpath (id $wid)"
  while IFS= read -r rid; do
    [[ -n "$rid" ]] || continue
    if $DRY; then log "[dry-run] akan hapus run $rid"; else gh api -X DELETE "repos/$REPO/actions/runs/$rid" >/dev/null 2>&1 || log "Gagal hapus run $rid"; fi
  done < <(gh api --paginate "repos/$REPO/actions/workflows/$wid/runs?per_page=100" --jq '.workflow_runs[].id' 2>/dev/null || true)
  # Workflow yang berkasnya masih ada di repo dimatikan juga, supaya tidak berjalan sendiri.
  $DRY || gh api -X PUT "repos/$REPO/actions/workflows/$wid/disable" >/dev/null 2>&1 || true
done < <(gh api --paginate "repos/$REPO/actions/workflows" --jq '.workflows[] | [.id, .path] | @tsv' 2>/dev/null || true)
log "Selesai. Muat ulang tab Actions; sidebar hanya akan menampilkan satu workflow."
