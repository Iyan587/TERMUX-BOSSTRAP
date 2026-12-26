#!/usr/bin/env bash
# Tes Destian Doctor (detektor error). Tanpa jaringan, Docker, atau kompilasi.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

command -v python3 >/dev/null || { echo '[FAIL] python3 tidak ditemukan' >&2; exit 1; }
python3 -m py_compile scripts/destian-doctor.py scripts/destian_doctor/*.py
python3 -m unittest discover -s tests -p 'test_doctor.py' "$@"
echo 'Tes Destian Doctor lulus. Tidak ada jaringan, Docker, atau kompilasi yang dijalankan.'
