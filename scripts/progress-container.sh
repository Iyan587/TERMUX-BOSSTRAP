#!/usr/bin/env bash
# Dijalankan DI DALAM container builder (lewat scripts/run-docker.sh), dipanggil oleh scripts/build-bootstrap.sh.
# Memulihkan paket yang SUDAH SELESAI dari run sebelumnya supaya tidak dibangun ulang (kit 1.6.19).
#
# Cara kerja upstream: tiap paket yang selesai meninggalkan (1) berkas .deb di output/ dan (2) penanda versi di
# /data/data/.built-packages/<nama>. Paket berikutnya melewati dependensi yang penandanya cocok, dan file dependensi
# itu (header, pustaka) HARUS ada di prefix /data. Container baru kosong, jadi di sini:
#   1. penanda dipasang kembali,
#   2. isi tiap .deb yang penandanya COCOK (nama + versi persis) diekstrak ke prefix,
#   3. .deb yang tidak cocok / rusak dibuang bersama penandanya, sehingga paket itu dibangun ulang dengan benar.
# Penanda hanya ditulis upstream SETELAH semua .deb sebuah paket (termasuk subpaketnya) jadi, sehingga paket yang
# terputus di tengah jalan tidak pernah terhitung selesai.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
state=.destian-progress/built-packages
# DTP_DATA_ROOT hanya dipakai tes supaya tidak menyentuh /data milik host; di container nilainya kosong (akar = /).
data_root="${DTP_DATA_ROOT:-}"
markers="$data_root/data/data/.built-packages"
[[ -d "$state" ]] || { echo '[progres] tidak ada penanda tersimpan; tidak ada yang dipulihkan'; exit 0; }
mkdir -p "$markers"
cp -a "$state"/. "$markers"/

shopt -s nullglob
restored=0
dropped=0
for deb in output/*.deb; do
  name="$(dpkg-deb -f "$deb" Package 2>/dev/null || true)"
  ver="$(dpkg-deb -f "$deb" Version 2>/dev/null || true)"
  # Subpaket -static dibuat otomatis oleh upstream dan tidak punya penanda sendiri; ikut penanda induknya.
  owner="$name"
  [[ -f "$markers/$owner" ]] || owner="${name%-static}"
  if [[ -n "$name" && -n "$ver" && -f "$markers/$owner" && "$(cat "$markers/$owner")" == "$ver" ]] \
      && dpkg-deb --fsys-tarfile "$deb" | tar -x --no-overwrite-dir -C "${data_root:-/}"; then
    restored=$((restored + 1))
  else
    echo "[progres] dibuang (versi tidak cocok atau berkas rusak): $deb"
    rm -f "$deb"
    if [[ -n "$name" ]]; then rm -f "$markers/$name" "$markers/$owner"; fi
    dropped=$((dropped + 1))
  fi
done
echo "[progres] dipulihkan: $restored paket (.deb); dibuang: $dropped; penanda: $(find "$markers" -maxdepth 1 -type f | wc -l)"
