#!/usr/bin/env python3
"""Susun repo apt statis (untuk GitHub Pages) dari berkas .deb hasil build."""
import gzip, hashlib, shutil, subprocess, sys
from email.utils import formatdate
from pathlib import Path

LIMIT = 1_000_000_000  # batas ukuran situs GitHub Pages

def sha256(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main(src, out, arches):
    pool = out / "pool/main"
    pool.mkdir(parents=True, exist_ok=True)
    entries, total = [], 0
    for deb in sorted(src.glob("*.deb")):
        if "-static_" in deb.name:
            continue
        control = subprocess.run(["dpkg-deb", "-f", str(deb)], check=True, capture_output=True, text=True).stdout.strip()
        arch = next(l.split(":", 1)[1].strip() for l in control.splitlines() if l.startswith("Architecture:"))
        name = deb.name.replace(":", ".")  # ':' ditolak upload artifact GitHub
        shutil.copyfile(deb, pool / name)
        size = deb.stat().st_size
        total += size
        entries.append((arch, f"{control}\nFilename: pool/main/{name}\nSize: {size}\nSHA256: {sha256(deb)}\n"))
    if not entries:
        sys.exit("[REPO ERROR] tidak ada .deb")
    if total > LIMIT:
        sys.exit(f"[REPO ERROR] repo {total/1e6:.0f} MB melebihi batas GitHub Pages; kurangi paket")
    dist = out / "dists/stable"
    indexes = []
    for a in arches:
        d = dist / "main" / f"binary-{a}"
        d.mkdir(parents=True, exist_ok=True)
        data = "\n".join(t for arch, t in entries if arch in (a, "all")).encode()
        (d / "Packages").write_bytes(data)
        (d / "Packages.gz").write_bytes(gzip.compress(data, mtime=0))
        indexes += [d / "Packages", d / "Packages.gz"]
    release = ["Origin: Destian", "Suite: stable", "Codename: stable", f"Date: {formatdate(usegmt=True)}",
               "Architectures: " + " ".join(arches), "Components: main", "SHA256:"]
    release += [f" {sha256(p)} {p.stat().st_size} {p.relative_to(dist).as_posix()}" for p in indexes]
    (dist / "Release").write_text("\n".join(release) + "\n")
    print(f"[REPO] {len(entries)} paket, {total/1e6:.0f} MB -> {out}")

if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(","))
