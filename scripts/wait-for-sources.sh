#!/usr/bin/env bash
# Tunggu sampai server sumber source code dapat dihubungi sebelum build panjang dimulai.
# Dipakai oleh workflow jalur B (build-termux-app.yml). Jalur A memiliki pemeriksaan sendiri di
# scripts/build-bootstrap.sh.
set -Eeuo pipefail
IFS=$'\n\t'

WAIT="${TERMUX_PREFLIGHT_WAIT_SECONDS:-600}"
POLL="${TERMUX_PREFLIGHT_POLL_SECONDS:-30}"
# 1.6.18: mirrors.kernel.org dikeluarkan dari cek awal. Unduhannya kini punya cadangan (lihat
# patch_download_mirror di patch-destian-upstream.py), jadi satu host itu tidak boleh menahan/menghentikan build.
HOSTS="${TERMUX_PREFLIGHT_HOSTS:-https://github.com https://codeberg.org https://git.kernel.org}"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
log() { printf '[%s] %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }

check_range() {
  local name="$1" value="$2" min="$3" max="$4"
  if [[ ! "$value" =~ ^[0-9]{1,4}$ ]] || (( 10#$value < min || 10#$value > max )); then
    fail "$name harus berupa angka $min sampai $max (nilai: '$value')."
  fi
}
check_range TERMUX_PREFLIGHT_WAIT_SECONDS "$WAIT" 0 3600
check_range TERMUX_PREFLIGHT_POLL_SECONDS "$POLL" 1 300

HOST_PATTERN='^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$'
IFS=' ' read -r -a HOST_ARRAY <<< "$HOSTS"
((${#HOST_ARRAY[@]} > 0)) || fail 'TERMUX_PREFLIGHT_HOSTS kosong.'
for host in "${HOST_ARRAY[@]}"; do
  [[ "$host" =~ $HOST_PATTERN ]] || fail "TERMUX_PREFLIGHT_HOSTS hanya boleh berisi URL https yang valid, ditemukan: $host"
done
command -v curl >/dev/null 2>&1 || fail 'Perintah wajib tidak ditemukan: curl'

# Cetak host yang tidak dapat dihubungi (satu per baris). Respons HTTP apa pun dianggap terjangkau;
# yang dianggap gagal hanya DNS, koneksi, atau TLS (contoh: domain ditangguhkan registrar).
unreachable_hosts() {
  local host
  for host in "${HOST_ARRAY[@]}"; do
    if ! curl -sS -o /dev/null --connect-timeout 20 --max-time 60 "$host" 2>/dev/null; then
      printf '%s\n' "$host"
    fi
  done
}

if (( 10#$WAIT == 0 )); then
  log 'Cek koneksi sumber dinonaktifkan (TERMUX_PREFLIGHT_WAIT_SECONDS=0).'
  exit 0
fi

log "Cek koneksi sumber: ${#HOST_ARRAY[@]} host, tunggu maksimum ${WAIT}s."
deadline=$(( SECONDS + 10#$WAIT ))
while :; do
  pending="$(unreachable_hosts)"
  if [[ -z "$pending" ]]; then
    log 'Semua host sumber dapat dijangkau.'
    exit 0
  fi
  if (( SECONDS >= deadline )); then
    log 'Host berikut masih tidak dapat dijangkau:'
    while IFS= read -r host; do printf '  - %s\n' "$host"; done <<< "$pending"
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
      {
        echo '### Server sumber tidak dapat dijangkau'
        echo
        while IFS= read -r host; do printf -- '- %s\n' "$host"; done <<< "$pending"
        echo
        echo 'Build dihentikan sejak awal supaya tidak membuang waktu. Jalankan ulang setelah host tersebut kembali normal.'
      } >> "$GITHUB_STEP_SUMMARY"
    fi
    fail 'Server sumber tidak dapat dijangkau dari runner. Jalankan ulang beberapa menit atau jam lagi.'
  fi
  log "Menunggu host sumber: ${pending//$'\n'/, }"
  sleep "$((10#$POLL))"
done
