"""Gabungan seluruh aturan dan pra-filter cepat untuk membaca log besar."""
from __future__ import annotations

import re
from typing import Dict, List

from . import rules_build, rules_ci, rules_net, rules_static
from .anchors import trie_regex
from .model import Rule

# Urutan = prioritas: aturan paling spesifik lebih dulu, yang umum terakhir.
# NET-011 (Gradle "Could not GET") harus mendahului NET-005..007 yang hanya membaca kode status.
_NET_ORDER = ["NET-001", "NET-002", "NET-003", "NET-004", "NET-011", "NET-005", "NET-006", "NET-007", "NET-008", "NET-009", "NET-010"]
_NET_BY_ID = {r.id: r for r in rules_net.NET}
NET_ORDERED: List[Rule] = [_NET_BY_ID[i] for i in _NET_ORDER]
assert len(NET_ORDERED) == len(rules_net.NET), "daftar NET tidak lengkap di _NET_ORDER"

LOG_RULES: List[Rule] = (
    rules_ci.DTP + rules_build.PAT + rules_ci.GIT + rules_ci.GHA + rules_build.DKR + rules_build.GRD
    + rules_build.APT + rules_build.PY + rules_ci.TMX + rules_build.SHL_SPECIFIC + NET_ORDERED
    + rules_ci.GIT_GENERIC + rules_net.SYS + rules_build.GEN_COMPILE + rules_build.SHL_GENERIC + rules_build.GEN_OTHER
)
STATIC_RULES: List[Rule] = rules_static.PRJ
ALL_RULES: List[Rule] = LOG_RULES + STATIC_RULES

# Aturan yang benar-benar dicocokkan baris demi baris (PY-001 dibuat oleh pemroses traceback).
MATCH_RULES: List[Rule] = [r for r in LOG_RULES if r.compiled]

RULES_BY_ID: Dict[str, Rule] = {}
for _rule in ALL_RULES:
    if _rule.id in RULES_BY_ID:
        raise ValueError("ID aturan ganda: %s" % _rule.id)
    RULES_BY_ID[_rule.id] = _rule

# --- Pra-filter cepat ---------------------------------------------------------------------------------
# Tiap aturan punya "jangkar": substring literal wajib yang diturunkan otomatis dari regex-nya. Baris yang tidak
# memuat satu pun jangkar pasti tidak cocok dengan aturan mana pun, jadi dilewati tanpa menjalankan puluhan regex.
UNANCHORED: List[Rule] = [r for r in MATCH_RULES if r.anchors is None]
ALL_ANCHORS: List[str] = sorted({a for r in MATCH_RULES if r.anchors for a in r.anchors})
ALL_STARTS = tuple(sorted({a for r in MATCH_RULES for a in r.starts}))
_ANCHOR_RE = re.compile(trie_regex(ALL_ANCHORS))
# Cadangan untuk aturan tanpa jangkar (seharusnya kosong; dijaga oleh tes).
_BROAD_RE = re.compile(r"error|fail|fatal|warn|denied|not found|cannot|unable|exception|invalid|gagal|tidak", re.IGNORECASE)


def prefilter(low: str) -> bool:
    """True bila baris (sudah huruf kecil) mungkin cocok dengan sebuah aturan."""
    return (bool(_ANCHOR_RE.search(low)) or (bool(ALL_STARTS) and low.startswith(ALL_STARTS))
            or (bool(UNANCHORED) and bool(_BROAD_RE.search(low))))


def first_match(mtext: str, low: str):
    """Aturan pertama (urutan prioritas) yang cocok dengan baris, atau None. `low` = mtext.lower()."""
    if not prefilter(low):
        return None
    for rule in MATCH_RULES:
        anchors = rule.anchors
        if anchors is not None:
            for a in anchors:
                if a in low:
                    break
            else:
                if not (rule.starts and low.startswith(rule.starts)):
                    continue
        m = rule.match(mtext)
        if m:
            return rule, m
    return None


def slow_first_match(mtext: str):
    """Referensi lambat tanpa pra-filter/jangkar; dipakai tes untuk membuktikan jalur cepat setara."""
    for rule in MATCH_RULES:
        m = rule.match(mtext)
        if m:
            return rule, m
    return None
