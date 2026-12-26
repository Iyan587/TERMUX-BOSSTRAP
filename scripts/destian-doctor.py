#!/usr/bin/env python3
"""Destian Doctor: detektor error/warning Termux Destian Induk (lihat docs/ERROR-DETECTOR.md).

Contoh:
  python3 scripts/destian-doctor.py scan                       # periksa proyek sebelum push/build
  python3 scripts/destian-doctor.py analyze dist/build.log     # analisis log build
  python3 scripts/destian-doctor.py analyze arsip-log.zip      # arsip log unduhan GitHub Actions
  git push 2>&1 | python3 scripts/destian-doctor.py analyze -  # analisis keluaran terminal
"""
import os
import sys

if sys.version_info < (3, 8):
    sys.exit("Destian Doctor membutuhkan Python 3.8 atau lebih baru (terdeteksi %s)." % sys.version.split()[0])

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from destian_doctor.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
