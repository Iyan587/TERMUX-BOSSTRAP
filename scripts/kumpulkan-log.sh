#!/usr/bin/env bash
# Kumpulkan semua log mentah ke satu folder dan buat ringkasan error yang ringan dibuka di HP.
# Pakai: bash scripts/kumpulkan-log.sh [folder-keluaran]
#
# v1.6.4: ditambahkan karena log langkah bootstrap bisa puluhan ribu baris (sulit digulir di peramban HP), dan pada
# v1.6.3 berkas dist/*.log tidak terunggah bila bootstrap gagal. Skrip ini dipakai justru saat build sudah gagal,
# jadi sengaja TANPA "set -e": berkas yang tidak ada dilewati, bukan menggagalkan pengumpulan.
set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${1:-$ROOT_DIR/log-out}"
DIAG_DIR="${RUNNER_TEMP:-/tmp}/diag"
RUN="${GITHUB_RUN_NUMBER:-lokal}"
SUMMARY="$OUT_DIR/RINGKASAN-ERROR-$RUN${DTP_SUFFIX:-}.txt"
# Pola baris yang biasanya menunjukkan penyebab. "gpg-error:" dan sejenisnya sengaja tidak ikut cocok.
PATTERN='(^|[^A-Za-z_-])(error|Error|ERROR|fatal):|\*\*\* |\[ERROR\]|Failed to build package|Failed to download|Could not resolve host|exited with exit code [1-9]|No space left on device|No deb file found|undeclared identifier|What went wrong|BUILD FAILED|FAILED:|Killed'

mkdir -p "$OUT_DIR"
for f in "$DIAG_DIR"/*.log "$ROOT_DIR"/dist/*.log "$ROOT_DIR"/dist/failure-summary.txt \
         "$ROOT_DIR"/dist/build-info.json "$ROOT_DIR"/.work/build-attempt-*.log; do
  if [[ -f "$f" ]]; then cp -f "$f" "$OUT_DIR/"; fi
done

# Buang kode warna terminal (tidak mengubah jumlah baris) dan potong baris perintah kompiler yang sangat panjang.
bersih() { sed 's/\x1b\[[0-9;]*[A-Za-z]//g' | cut -c1-400; }

{
  echo "RINGKASAN ERROR - Termux Destian kit $(cat "$ROOT_DIR/VERSION" 2>/dev/null || echo '?'), run $RUN"
  echo "Status job: ${JOB_STATUS:-tidak diketahui}"
  echo
  echo '== Penyebab menurut skrip build =='
  if [[ -s "$OUT_DIR/failure-summary.txt" ]]; then cat "$OUT_DIR/failure-summary.txt"; else echo '(tidak ada)'; fi
  # script-output.log sudah memuat isi build.log, jadi build.log tidak diulang di sini.
  for name in script-output.log gradle.log repo-build.log image-build.log sdk.log; do
    f="$OUT_DIR/$name"
    [[ -s "$f" ]] || continue
    total="$(grep -a -c -E "$PATTERN" "$f" || true)"
    echo
    echo "== $name: $total baris cocok pola error (nomor:isi) =="
    if (( total > 80 )); then
      grep -a -n -E "$PATTERN" "$f" | head -n 40 | bersih
      echo '... (bagian tengah dilewati) ...'
      grep -a -n -E "$PATTERN" "$f" | tail -n 40 | bersih
    else
      grep -a -n -E "$PATTERN" "$f" | bersih
    fi
    echo
    echo "== $name: 150 baris terakhir =="
    tail -n 150 "$f" | bersih
  done
} > "$SUMMARY" 2>/dev/null

echo "Log terkumpul di $OUT_DIR:"
ls -l "$OUT_DIR"
