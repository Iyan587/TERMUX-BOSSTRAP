#!/usr/bin/env bash
# Tahap repo apt: bangun paket khusus repo (nodejs-lts, git, dst.) lalu susun apt-repo-out/.
# Dijalankan SESUDAH scripts/build-bootstrap.sh pada mesin yang sama (memakai .work/termux-packages dan container Docker-nya).
#
# v1.6.3: dipisah dari build-bootstrap.sh. Bug yang ditutup: paket repo (nodejs-lts termasuk yang paling berat) dikompilasi
# SEBELUM Gradle, padahal APK sama sekali tidak memuatnya, sehingga APK tertahan sampai semuanya selesai.
# Sekarang workflow APK mengunggah APK dulu, baru menjalankan skrip ini.
set -Eeuo pipefail
IFS=$'\n\t'

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM_DIR="$ROOT_DIR/.work/termux-packages"
DIST_DIR="$ROOT_DIR/dist"
# 1.6.8: nodejs-lts (paling berat) kini TERAKHIR. Dengan batas waktu job (DTP_JOB_DEADLINE, di bawah), paket ringan sempat
# selesai dan masuk repo lebih dulu; dulu nodejs-lts di depan bisa menghabiskan waktu sebelum git/openssh/python dibangun.
REPO_PACKAGES="${TERMUX_REPO_PACKAGES-git openssh python proot-distro nodejs-lts}"
# Batas waktu job (epoch detik) yang diisi workflow. Tanpa ini (pemakaian lokal) tidak ada pembatasan.
JOB_DEADLINE="${DTP_JOB_DEADLINE:-}"
MIN_REMAINING_SECONDS=600
ARCH_INPUT="${TERMUX_ARCHITECTURES:-aarch64}"
if [[ "$ARCH_INPUT" == 'all' ]]; then ARCH_INPUT='aarch64,arm,i686,x86_64'; fi

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
log() { printf '\n[%s] %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }

[[ -f "$UPSTREAM_DIR/scripts/run-docker.sh" ]] || fail "Source upstream tidak ada di $UPSTREAM_DIR; jalankan scripts/build-bootstrap.sh dulu."
IFS=',' read -r -a ARCH_ARRAY <<< "$ARCH_INPUT"
for arch in "${ARCH_ARRAY[@]}"; do
  case "$arch" in aarch64|arm|i686|x86_64) ;; *) fail "Arsitektur tidak didukung: '$arch'." ;; esac
done
mkdir -p "$DIST_DIR"

# Paket khusus repo. Kegagalan di sini tidak membatalkan bootstrap/APK yang sudah jadi.
lengkap=true
IFS=' ' read -r -a REPO_ARRAY <<< "$REPO_PACKAGES"
for pkg_name in ${REPO_ARRAY[@]+"${REPO_ARRAY[@]}"}; do
  [[ "$pkg_name" =~ ^[a-z0-9][a-z0-9+.-]*$ ]] || fail "Nama paket repo tidak valid: $pkg_name"
  for arch in "${ARCH_ARRAY[@]}"; do
    limit=()
    if [[ "$JOB_DEADLINE" =~ ^[0-9]+$ ]]; then
      remaining=$(( JOB_DEADLINE - $(date +%s) ))
      if (( remaining < MIN_REMAINING_SECONDS )); then
        lengkap=false
        log "Paket repo $pkg_name ($arch) DILEWATI: sisa waktu job kurang dari $((MIN_REMAINING_SECONDS / 60)) menit."
        printf '::warning::Paket repo %s (%s) dilewati karena waktu job hampir habis. Repo disusun dari paket yang sudah selesai.\n' "$pkg_name" "$arch"
        continue
      fi
      # Dipotong tepat sebelum batas, supaya repo untuk paket yang sudah selesai tetap sempat disusun dan diunggah.
      limit=(timeout --kill-after=30 "${remaining}s")
    fi
    log "Build paket repo: $pkg_name ($arch)"
    (cd "$UPSTREAM_DIR" && ${limit[@]+"${limit[@]}"} ./scripts/run-docker.sh ./build-package.sh -a "$arch" "$pkg_name") >> "$DIST_DIR/repo-build.log" 2>&1 \
      || { lengkap=false; printf '::warning::Paket repo %s (%s) gagal dibangun atau terpotong batas waktu; lihat repo-build.log\n' "$pkg_name" "$arch"; }
  done
done
rm -rf "$ROOT_DIR/apt-repo-out"
python3 "$ROOT_DIR/scripts/make-apt-repo.py" "$UPSTREAM_DIR/output" "$ROOT_DIR/apt-repo-out" "$(IFS=,; echo "${ARCH_ARRAY[*]}")" \
  || { lengkap=false; printf '::warning::Repo apt gagal disusun; pkg install belum bisa dipakai\n'; }

# Hanya repo yang LENGKAP boleh disimpan ke cache, supaya kegagalan tidak ikut dipakai ulang pada run berikutnya.
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then printf 'complete=%s\n' "$lengkap" >> "$GITHUB_OUTPUT"; fi
log "Tahap repo apt selesai (lengkap: $lengkap)."
