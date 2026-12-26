#!/usr/bin/env python3
"""Terapkan config/recipe-patches.txt ke resep upstream (hanya penggantian teks, fail-open).

Pemakaian: recipe_patches.py apply <berkas-tambalan> <dir-upstream> <berkas-catatan>
Catatan hasil (TAB): <paket> <teks-lama> <teks-baru> <resep>
"""
from __future__ import annotations

import sys
from pathlib import Path

RECIPE_DIRS = ("packages", "x11-packages", "root-packages")


def parse(path: Path) -> list[tuple[str, str, str]]:
    entries = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 3:
            print(f"[recipe-patches] baris {number} dilewati (harus 3 kolom): {raw}", file=sys.stderr)
            continue
        entries.append((parts[0], parts[1], parts[2]))
    return entries


def recipe_files(upstream: Path, package: str) -> list[Path]:
    found = []
    for directory in RECIPE_DIRS:
        base = upstream / directory / package
        if base.is_dir():
            found.extend(sorted(base.glob("*.sh")))
    return found


def apply(patch_file: Path, upstream: Path, note_file: Path) -> int:
    notes = []
    for package, old, new in parse(patch_file):
        for recipe in recipe_files(upstream, package):
            text = recipe.read_text(encoding="utf-8")
            if old not in text or old == new:
                continue
            recipe.write_text(text.replace(old, new), encoding="utf-8")
            notes.append(f"{package}\t{old}\t{new}\t{recipe.relative_to(upstream)}")
            print(f"[recipe-patches] {recipe.relative_to(upstream)}: {old} -> {new}")
    note_file.write_text("".join(n + "\n" for n in notes), encoding="utf-8")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 5 or argv[1] != "apply":
        print(__doc__, file=sys.stderr)
        return 2
    patch_file, upstream = Path(argv[2]), Path(argv[3])
    if not patch_file.is_file() or not upstream.is_dir():
        print("[recipe-patches] berkas atau direktori tidak ditemukan; dilewati.", file=sys.stderr)
        Path(argv[4]).write_text("", encoding="utf-8")
        return 0
    return apply(patch_file, upstream, Path(argv[4]))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
