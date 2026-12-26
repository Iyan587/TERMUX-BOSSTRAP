"""Pembuka sumber log: berkas biasa, .gz, arsip .zip (log GitHub Actions), folder, dan stdin."""
from __future__ import annotations

import contextlib
import gzip
import io
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Optional

MAX_ZIP_MEMBERS = 500
MAX_MEMBER_BYTES = 2 * 1024 ** 3
MAX_DIR_FILES = 200
SKIP_NAMES = {"failure-summary.txt", "SHA256SUMS", "build-info.json"}
TEXT_EXT = {".log", ".txt", ""}
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass
class SourceSpec:
    name: str
    kind: str                       # file | gz | zip | stdin
    path: Optional[Path] = None
    member: Optional[str] = None
    size: Optional[int] = None
    status: str = "ok"              # ok | tidak ada | biner | kosong | tidak terbaca | terlalu besar
    note: str = ""


def _clean(name: str) -> str:
    return _CTRL.sub("?", name)[:200]


def _natural_key(name: str):
    m = re.match(r"(\d+)_", name.rsplit("/", 1)[-1])
    return (int(m.group(1)) if m else 10 ** 9, name)


def _is_binary(path: Path) -> bool:
    try:
        with open(str(path), "rb") as fh:
            return b"\x00" in fh.read(4096)
    except OSError:
        return False


def expand(args: List[str]) -> List[SourceSpec]:
    specs: List[SourceSpec] = []
    for arg in args:
        if arg == "-":
            specs.append(SourceSpec(name="stdin", kind="stdin"))
            continue
        path = Path(arg)
        if not path.exists():
            specs.append(SourceSpec(name=_clean(arg), kind="file", path=path, status="tidak ada",
                                    note="berkas tidak ditemukan"))
            continue
        if path.is_dir():
            files = []
            for p in sorted(path.rglob("*")):
                if len(files) >= MAX_DIR_FILES:
                    break
                if p.is_file() and p.name not in SKIP_NAMES and not p.name.startswith("diagnosis-report") \
                        and p.suffix.lower() in TEXT_EXT | {".gz", ".zip"}:
                    files.append(p)
            for p in files:
                specs.extend(expand([str(p)]))
            if not files:
                specs.append(SourceSpec(name=_clean(arg), kind="file", path=path, status="kosong",
                                        note="folder tidak berisi log (*.log, *.txt, *.gz, *.zip)"))
            continue
        low = path.name.lower()
        if low.endswith(".zip") and zipfile.is_zipfile(str(path)):
            try:
                with zipfile.ZipFile(str(path)) as zf:
                    members = [i for i in zf.infolist() if not i.is_dir()
                               and Path(i.filename).suffix.lower() in TEXT_EXT][:MAX_ZIP_MEMBERS]
                    members.sort(key=lambda i: _natural_key(i.filename))
                    for info in members:
                        spec = SourceSpec(name=_clean("%s › %s" % (path.name, info.filename)), kind="zip",
                                          path=path, member=info.filename, size=info.file_size)
                        if info.file_size > MAX_MEMBER_BYTES:
                            spec.status, spec.note = "terlalu besar", "lebih dari 2 GB"
                        elif info.file_size == 0:
                            spec.status = "kosong"
                        specs.append(spec)
                    if not members:
                        specs.append(SourceSpec(name=_clean(path.name), kind="zip", path=path, status="kosong",
                                                note="arsip tidak berisi berkas teks"))
            except (zipfile.BadZipFile, OSError) as exc:
                specs.append(SourceSpec(name=_clean(path.name), kind="zip", path=path, status="tidak terbaca",
                                        note=str(exc)[:200]))
            continue
        try:
            size = path.stat().st_size
        except OSError as exc:
            specs.append(SourceSpec(name=_clean(arg), kind="file", path=path, status="tidak terbaca", note=str(exc)[:200]))
            continue
        kind = "gz" if low.endswith(".gz") else "file"
        spec = SourceSpec(name=_clean(str(path)), kind=kind, path=path, size=size)
        if size == 0:
            spec.status = "kosong"
        elif kind == "file" and _is_binary(path):
            spec.status, spec.note = "biner", "berkas biner dilewati"
        specs.append(spec)
    return specs


@contextlib.contextmanager
def open_lines(spec: SourceSpec) -> Iterator[Iterable[str]]:
    """Buka sumber sebagai iterator baris teks. Hanya '\\n' yang memisahkan baris (nomor baris sama dengan editor/GitHub)."""
    if spec.kind == "stdin":
        yield io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace", newline="\n")
    elif spec.kind == "gz":
        with gzip.open(str(spec.path), "rt", encoding="utf-8", errors="replace", newline="\n") as fh:
            yield fh
    elif spec.kind == "zip":
        with zipfile.ZipFile(str(spec.path)) as zf:
            with zf.open(spec.member) as raw:
                yield io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="\n")
    else:
        with open(str(spec.path), "r", encoding="utf-8", errors="replace", newline="\n") as fh:
            yield fh
