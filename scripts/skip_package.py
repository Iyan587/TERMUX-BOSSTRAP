#!/usr/bin/env python3
"""Lepas satu paket dari daftar BUILD_DEPENDS resep lain supaya build bisa lanjut tanpa paket itu.

Dipakai mode lanjut-saat-error (TERMUX_CONTINUE_ON_ERROR) di scripts/build-bootstrap.sh ketika sebuah paket
yang HANYA dibutuhkan saat build (mis. docbook-xml untuk dokumentasi apt) gagal dibangun.

Pemakaian: skip_package.py strip <dir-upstream> <paket>
Keluaran: satu baris per resep yang diubah. Kode keluar 0 bila ada yang diubah, 1 bila tidak ada
(artinya paket itu dibutuhkan saat runtime atau tidak ditemukan, jadi tidak aman dilewati).
Hanya TERMUX_PKG_BUILD_DEPENDS yang disentuh, TERMUX_PKG_DEPENDS (runtime) tidak pernah diubah.

1.6.8: dua perintah baca-saja ditambahkan (tidak mengubah resep apa pun):

  skip_package.py dependents <dir-upstream> <paket-gagal> <kandidat...>
      Cetak (satu per baris) kandidat yang BERGANTUNG, langsung atau lewat rantai dependensi (DEPENDS dan
      BUILD_DEPENDS, termasuk subpackage), pada <paket-gagal>. Dipakai mode lanjut-saat-error ketika yang gagal
      dibangun adalah dependensi, bukan paket yang diminta: paket tambahan yang memerlukannya dibuang dari daftar
      (build berjalan terus), bukan seluruh build berhenti. Kode keluar 0 bila ada, 1 bila tidak ada.

  skip_package.py closure <dir-upstream> <paket...>
      Cetak seluruh rantai dependensi (termasuk paket itu sendiri), satu per baris, terurut.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RECIPE_DIRS = ("packages", "x11-packages", "root-packages")
PATTERN = re.compile(r"(TERMUX_PKG_BUILD_DEPENDS\+?=)([\"'])(.*?)\2", re.DOTALL)


def strip_from_value(value: str, package: str) -> tuple[str, bool]:
    kept, removed = [], False
    for token in value.replace("\n", " ").split(","):
        token = token.strip()
        if not token:
            continue
        name = re.split(r"[\s(|]", token, maxsplit=1)[0]
        if name == package:
            removed = True
            continue
        kept.append(token)
    return ", ".join(kept), removed


def strip(upstream: Path, package: str) -> list[str]:
    changed = []
    for directory in RECIPE_DIRS:
        base = upstream / directory
        if not base.is_dir():
            continue
        for recipe in sorted(base.glob("*/*.sh")):
            text = recipe.read_text(encoding="utf-8", errors="replace")
            if package not in text or "BUILD_DEPENDS" not in text:
                continue
            hit = False

            def repl(match: re.Match) -> str:
                nonlocal hit
                value, removed = strip_from_value(match.group(3), package)
                if not removed:
                    return match.group(0)
                hit = True
                return f"{match.group(1)}{match.group(2)}{value}{match.group(2)}"

            new_text = PATTERN.sub(repl, text)
            if hit:
                recipe.write_text(new_text, encoding="utf-8")
                changed.append(str(recipe.relative_to(upstream)))
    return changed


NAME = re.compile(r"[A-Za-z0-9+_.-]+")
DEPENDS_PATTERN = re.compile(r"TERMUX_PKG_(?:BUILD_)?DEPENDS\+?=([\"'])(.*?)\1", re.DOTALL)
SUBPKG_DEPENDS_PATTERN = re.compile(r"TERMUX_SUBPKG_DEPENDS\+?=([\"'])(.*?)\1", re.DOTALL)


def dependency_names(value: str) -> set[str]:
    """Nama paket dari nilai DEPENDS. Untuk `a | b` hanya `a` (yang dipakai build); versi `(>= 1)` dibuang."""
    names = set()
    for token in value.replace("\n", " ").split(","):
        first = token.split("|", 1)[0].strip()
        if not first:
            continue
        name = re.split(r"[\s(]", first, maxsplit=1)[0]
        if NAME.fullmatch(name):  # lewati nama yang memuat variabel shell ($...)
            names.add(name)
    return names


def load_index(upstream: Path) -> dict[str, set[str]]:
    """nama paket (induk maupun subpackage) -> himpunan dependensi langsungnya. Subpackage bergantung pada induknya."""
    index: dict[str, set[str]] = {}
    for directory in RECIPE_DIRS:
        base = upstream / directory
        if not base.is_dir():
            continue
        for pkgdir in sorted(item for item in base.iterdir() if item.is_dir()):
            build = pkgdir / "build.sh"
            if build.is_file():
                deps: set[str] = set()
                text = build.read_text(encoding="utf-8", errors="replace")
                for match in DEPENDS_PATTERN.finditer(text):
                    deps |= dependency_names(match.group(2))
                index.setdefault(pkgdir.name, deps)
            for sub in sorted(pkgdir.glob("*.subpackage.sh")):
                name = sub.name[: -len(".subpackage.sh")]
                deps = {pkgdir.name}
                text = sub.read_text(encoding="utf-8", errors="replace")
                for match in SUBPKG_DEPENDS_PATTERN.finditer(text):
                    deps |= dependency_names(match.group(2))
                index.setdefault(name, deps)
    return index


def closure(index: dict[str, set[str]], roots: list[str]) -> set[str]:
    seen: set[str] = set()
    todo = list(roots)
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo.extend(index.get(name, ()))
    return seen


def dependents(upstream: Path, failed: str, candidates: list[str]) -> list[str]:
    index = load_index(upstream)
    return [c for c in candidates if c != failed and failed in closure(index, [c])]


def main(argv: list[str]) -> int:
    if len(argv) >= 4 and argv[1] == "strip" and len(argv) == 4:
        upstream, package = Path(argv[2]), argv[3]
        if not upstream.is_dir() or not NAME.fullmatch(package):
            return 1
        changed = strip(upstream, package)
        for item in changed:
            print(item)
        return 0 if changed else 1
    if len(argv) >= 5 and argv[1] == "dependents":
        upstream, failed, candidates = Path(argv[2]), argv[3], argv[4:]
        if not upstream.is_dir() or not all(NAME.fullmatch(x) for x in [failed, *candidates]):
            return 1
        found = dependents(upstream, failed, candidates)
        for item in found:
            print(item)
        return 0 if found else 1
    if len(argv) >= 4 and argv[1] == "closure":
        upstream, roots = Path(argv[2]), argv[3:]
        if not upstream.is_dir() or not all(NAME.fullmatch(x) for x in roots):
            return 1
        for item in sorted(closure(load_index(upstream), roots)):
            print(item)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
