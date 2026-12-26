"""Model data aturan deteksi dan fungsi bantu pembuatan teks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Tuple

from .anchors import anchors_per_pattern

ERROR, WARNING, INFO = "error", "warning", "info"
SEVERITY_RANK = {ERROR: 0, WARNING: 1, INFO: 2}
SEVERITY_LABEL = {ERROR: "ERROR", WARNING: "PERINGATAN", INFO: "INFO"}

# root     = penyebab nyata; symptom = akibat dari masalah lain (mis. "build gagal", exit code);
# note     = catatan/penjelasan yang tidak pernah menjadi penyebab utama.
ROOT, SYMPTOM, NOTE = "root", "symptom", "note"

# Tingkat keyakinan aturan: tinggi = pesan khas dan tidak ambigu; sedang = pesan umum atau
# penyebab bergantung konteks; rendah = tebakan dari pola luas.
HIGH, MEDIUM, LOW = "tinggi", "sedang", "rendah"

# refine(groups, teks_baris, kejadian) -> dict override opsional:
#   severity, role, title, cause, fixes, groups (tambahan nilai untuk placeholder)
Refine = Callable[[Dict[str, str], str, Any], Optional[Dict[str, Any]]]


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    category: str
    title: str
    cause: str
    fixes: Tuple[str, ...]
    patterns: Tuple[str, ...] = ()
    sample: str = ""
    role: str = ROOT
    confidence: str = HIGH
    example: str = ""
    refs: Tuple[str, ...] = ()
    lookahead: int = 0
    flags: int = re.IGNORECASE
    refine: Optional[Refine] = None
    static: bool = False
    key_ctx: Tuple[str, ...] = ()
    key_groups: Optional[Tuple[str, ...]] = None   # grup regex yang membedakan temuan (None = semua)
    starts: Tuple[str, ...] = ()           # awalan baris wajib (huruf kecil) untuk pola tanpa literal panjang
    extra_anchors: Tuple[str, ...] = ()    # jangkar manual untuk pola yang tidak punya literal alami
    anchors_manual: Tuple[str, ...] = ()   # menggantikan jangkar otomatis (untuk aturan yang jangkar alaminya terlalu umum)
    compiled: Tuple[Any, ...] = field(default=(), init=False, repr=False, compare=False)
    anchors: Optional[Tuple[str, ...]] = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "compiled", tuple(re.compile(p, self.flags) for p in self.patterns))
        if self.patterns:
            per = anchors_per_pattern(self.patterns, self.flags)
            natural = tuple(dict.fromkeys(a for x in per if x for a in x))
            if all(x is not None for x in per):
                anchors: Optional[Tuple[str, ...]] = natural
            elif self.starts or self.extra_anchors:
                anchors = natural + tuple(self.extra_anchors)     # pola tanpa literal dicakup starts/extra_anchors
            else:
                anchors = None                                    # tak ada jaminan -> selalu dicoba
            if self.anchors_manual:
                anchors = tuple(a.lower() for a in self.anchors_manual)
            object.__setattr__(self, "anchors", anchors)

    def match(self, text: str):
        for rx in self.compiled:
            m = rx.search(text)
            if m:
                return m
        return None


_PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)(?:\|([^{}]*))?\}")


def render(template: str, values: Dict[str, Any]) -> str:
    """Isi placeholder `{nama}` atau `{nama|cadangan}`. Hanya nama huruf kecil yang dikenali,
    jadi variabel shell seperti ${HOME} tidak tersentuh."""

    def sub(m: "re.Match[str]") -> str:
        value = values.get(m.group(1))
        if value not in (None, ""):
            return str(value)
        return m.group(2) if m.group(2) is not None else ""

    return _PLACEHOLDER.sub(sub, template)


# nama perintah -> (paket apt, paket Termux). None = tidak tersedia di platform itu.
INSTALL_HINTS: Dict[str, Tuple[Any, Any]] = {
    "python3": ("python3", "python"),
    "python": ("python3", "python"),
    "pip": ("python3-pip", "python-pip"),
    "pip3": ("python3-pip", "python-pip"),
    "sha256sum": ("coreutils", "coreutils"),
    "awk": ("gawk", "gawk"),
    "xz": ("xz-utils", "xz-utils"),
    "7z": ("p7zip-full", "7zip"),
    "7zz": ("7zip", "7zip"),
    "docker": ("docker.io", None),
    "shellcheck": ("shellcheck", "shellcheck"),
    "ruby": ("ruby", "ruby"),
    "jq": ("jq", "jq"),
    "gh": ("gh", "gh"),
    "java": ("openjdk-21-jdk", "openjdk-21"),
}


def install_hint(cmd: str) -> str:
    """Saran memasang perintah yang tidak ditemukan, untuk Ubuntu/Cloud Shell dan Termux."""
    apt, pkg = INSTALL_HINTS.get(cmd, (cmd, cmd))
    parts = []
    if apt:
        parts.append("Ubuntu/Cloud Shell: `sudo apt-get install -y %s`" % apt)
    if pkg:
        parts.append("Termux: `pkg install %s`" % pkg)
    else:
        parts.append("Termux tidak mendukung ini; jalankan build lewat GitHub Actions")
    return " · ".join(parts)
