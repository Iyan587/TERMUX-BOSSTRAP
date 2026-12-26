"""Turunkan 'jangkar' (substring literal wajib) dari regex supaya baris yang pasti tidak cocok bisa dilewati cepat.

Konservatif: bila ragu, tidak ada jangkar (None) dan aturan selalu dicoba. Jangkar selalu huruf kecil."""
from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

try:                                         # Python 3.11+
    from re import _constants as sre_constants   # type: ignore[attr-defined]
    from re import _parser as sre_parse          # type: ignore[attr-defined]
except ImportError:                          # Python 3.8-3.10
    import sre_constants                     # type: ignore[no-redef]
    import sre_parse                         # type: ignore[no-redef]

MIN_LEN = 3
_RARE = ".#'_/(-\\"


def _score(run: str) -> int:
    if not any(c.isalnum() for c in run):
        return len(run)                       # hanya tanda baca (mis. "://") sangat umum -> tanpa bonus
    return len(run) + 2 * sum(1 for c in run if c in _RARE) + sum(1 for c in run if c.isdigit())


def _runs(seq: Sequence) -> List[str]:
    runs: List[str] = []
    cur: List[str] = []

    def flush() -> None:
        if cur:
            runs.append("".join(cur))
            cur.clear()

    for op, av in seq:
        if op == sre_constants.LITERAL:
            cur.append(chr(av))
        elif op == sre_constants.SUBPATTERN:
            flush()
            runs.extend(_runs(av[-1]))       # grup wajib: literal di dalamnya juga wajib
        else:
            flush()
    flush()
    return runs


def _best(seq: Sequence) -> Optional[str]:
    if len(seq) == 1 and seq[0][0] == sre_constants.BRANCH:
        parts: List[str] = []
        for alt in seq[0][1][1]:
            b = _best(alt)
            if b is None:
                return None                  # satu cabang tanpa literal -> tidak ada jaminan
            parts.append(b)
        return "\x00".join(parts)            # pemisah internal; dipecah oleh pemanggil
    cands = [r for r in _runs(seq) if len(r) >= MIN_LEN]
    if not cands:
        return None
    return max(cands, key=_score)


def anchors_per_pattern(patterns: Sequence[str], flags: int) -> List[Optional[Tuple[str, ...]]]:
    """Untuk tiap pola: tuple jangkar (salah satu wajib ada) atau None bila tidak ada literal yang dijamin."""
    out: List[Optional[Tuple[str, ...]]] = []
    for p in patterns:
        try:
            best = _best(sre_parse.parse(p, flags))
        except Exception:                     # parser internal berubah/pola aneh -> jangan optimasi
            best = None
        out.append(tuple(dict.fromkeys(x.lower() for x in best.split("\x00"))) if best else None)
    return out


def trie_regex(words: Sequence[str]) -> str:
    """Regex alternasi berbentuk trie (awalan bersama digabung) -> pencarian jauh lebih cepat daripada alternasi datar."""
    trie: dict = {}
    for w in sorted(set(words)):
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node[""] = {}

    def emit(node: dict) -> str:
        alts = [re.escape(ch) + emit(node[ch]) for ch in sorted(k for k in node if k != "")]
        if not alts:
            return ""
        body = alts[0] if len(alts) == 1 else "(?:%s)" % "|".join(alts)
        return "(?:%s)?" % body if "" in node else body

    return emit(trie)
