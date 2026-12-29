"""Mesin analisis log: pelacak konteks, pencocokan aturan, deduplikasi, redaksi rahasia, dan penentuan penyebab utama."""
from __future__ import annotations

import collections
import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import __version__, RULESET_DATE
from . import rules as R
from .model import ERROR, INFO, LOW, NOTE, ROOT, SEVERITY_RANK, SYMPTOM, WARNING, Rule, render

SUCCESS_MARK = "Build berhasil dan hasil lolos verifikasi"

# --------------------------------------------------------------------------------------------------
# Redaksi rahasia: laporan boleh dibagikan (mis. ditempel ke chat/issue) tanpa membocorkan token.
# --------------------------------------------------------------------------------------------------
_REDACTIONS = [
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "***TOKEN***"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "***TOKEN***"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}\b"), "***TOKEN***"),
    (re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"), "***TOKEN***"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"), "***TOKEN***"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "***KEY***"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "***KEY***"),
    (re.compile(r"(://)[^/\s:@]+:[^/\s@]+@"), r"\1***:***@"),
    (re.compile(r"(://)[^/\s:@]{20,}@"), r"\1***@"),
    (re.compile(r"(?i)\b(authorization:\s*(?:bearer|basic|token)\s+)\S+"), r"\1***"),
    (re.compile(r"(?i)\b((?:password|passwd|secret|token|api[_-]?key|access[_-]?key)\s*[=:]\s*)[^\s'\"]{8,}"), r"\1***"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "-----BEGIN ***PRIVATE KEY-----"),
]


def redact(text: str) -> str:
    for rx, repl in _REDACTIONS:
        text = rx.sub(repl, text)
    return text


# --------------------------------------------------------------------------------------------------
# Normalisasi baris + pelacak konteks
# --------------------------------------------------------------------------------------------------
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
GH_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ?")
BUILDKIT_RE = re.compile(r"^#\d+ \d+\.\d+ ")


def normalize(seg: str) -> str:
    if "\x1b" in seg:
        seg = ANSI_RE.sub("", seg)
    if len(seg) > 20 and seg[:2].isdigit() and seg[10:11] == "T":
        seg = GH_TS_RE.sub("", seg, 1)
    if seg[:1] == "#":
        seg = BUILDKIT_RE.sub("", seg, 1)
    return seg


MARKER_RE = re.compile(
    r"Build percobaan|Building '|termux - building|Applying patch|^patching file|^> Task |^##\[group\]|"
    r"^\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC\]|^#\d+ \[|^Step \d+/\d+|Failed to build package|"
    r"Finished successfully \(bootstrap-")
_RX_PHASE = re.compile(r"^\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC\] (.*)")
_RX_ATTEMPT = re.compile(r"Build percobaan (\d+) dari (\d+)")
_RX_BOOTDONE = re.compile(r"\[\*\] Finished successfully \((bootstrap-[\w.-]+\.zip)\)")
_RX_PKG1 = re.compile(r"termux - building (\S+) for arch ([\w-]+)")
_RX_PKG2 = re.compile(r"\[\*\] Building '([^']+)'")
_RX_PKG3 = re.compile(r"Failed to build package '([^']+)' for arch '([^']+)'")
_RX_PATCH = re.compile(r"\[\*\] Applying patch: (\S+)")
_RX_PFILE = re.compile(r"^patching file (.+?)\s*$")
_RX_TASK = re.compile(r"^> Task (:\S+)")
_RX_GROUP = re.compile(r"^##\[group\](.*)")
_RX_DSTEP = re.compile(r"^\[(\d+/\d+)\] (.*)")      # BuildKit setelah prefix '#N ' dibuang
_RX_DSTEP_RAW = re.compile(r"^#\d+ \[([^\]]+)\] (.*)")
_RX_DSTEP_OLD = re.compile(r"^Step (\d+/\d+) : (.*)")
_RX_TBFRAME = re.compile(r'^\s+File "(.+?)", line (\d+)(?:, in (.+))?')

STAGE_LABELS = [("attempt", "percobaan build"), ("package", "paket"), ("arch", "arsitektur"), ("patch", "patch"),
                ("patched_file", "berkas target patch"), ("gradle_task", "task Gradle"),
                ("docker_step", "langkah image Docker"), ("step", "perintah"), ("phase", "fase")]


# Paket yang SEDANG dibangun pada log termux-packages (tumpukan: dependensi di atas induknya).
_RX_OPEN_PKG = re.compile(r"^\[\*\] Building package '([^']+)'")
_RX_DONE_PKG = re.compile(r"^termux - build of '([^']+)' done")
_RX_SKIP_PKG = re.compile(r"^([^\s@']+)@\S+ built - skipping ")
_RX_RESET_PKG = re.compile(r"Build percobaan \d+ dari \d+|^\[\*\] Starting to build package |^\[\*\] Building '[^']+' exited with exit code 0")


def track_packages(text: str, stack: List[str]) -> str:
    """Perbarui tumpukan paket yang sedang dibangun. Mengembalikan nama paket yang baru saja `done` (atau "")."""
    if _RX_RESET_PKG.search(text):
        stack.clear()
        return ""
    for rx, opening, finished in ((_RX_OPEN_PKG, True, False), (_RX_DONE_PKG, False, True), (_RX_SKIP_PKG, False, False)):
        m = rx.match(text)
        if not m:
            continue
        name = m.group(1)
        if opening:
            stack.append(name)
        else:
            for i in range(len(stack) - 1, -1, -1):
                if stack[i] == name:
                    del stack[i]
                    break
        return name if finished else ""
    return ""


def update_ctx(text: str, ctx: Dict[str, str]) -> None:
    m = _RX_ATTEMPT.search(text)
    if m:
        ctx["attempt"], ctx["attempts_max"] = m.group(1), m.group(2)
        ctx["segment"] = str(int(ctx.get("segment", "0")) + 1)   # juga naik saat build diulang setelah pemulihan NDK
        for k in ("package", "arch", "patch", "patched_file", "gradle_task", "bootstrap_done"):
            ctx.pop(k, None)
        return
    m = _RX_BOOTDONE.search(text)
    if m:
        # Upstream sudah membuat arsip bootstrap pada percobaan ini. Dipakai DTP-020 untuk membedakan
        # "build benar-benar gagal" dari "build sukses tetapi kode keluar upstream 1" (bug EXIT trap upstream).
        ctx["bootstrap_done"] = m.group(1)
        return
    for rx in (_RX_PKG1, _RX_PKG3):
        m = rx.search(text)
        if m:
            ctx["package"], ctx["arch"] = m.group(1), m.group(2)
            return
    m = _RX_PKG2.search(text)
    if m:
        ctx["package"] = m.group(1)
        return
    m = _RX_PATCH.search(text)
    if m:
        ctx["patch"] = m.group(1)
        ctx.pop("patched_file", None)
        return
    m = _RX_PFILE.match(text)
    if m:
        ctx["patched_file"] = m.group(1)[:200]
        return
    m = _RX_TASK.match(text)
    if m:
        ctx["gradle_task"] = m.group(1)
        return
    m = _RX_GROUP.match(text)
    if m:
        ctx["step"] = m.group(1)[:80]
        return
    for rx in (_RX_DSTEP_RAW, _RX_DSTEP_OLD):
        m = rx.match(text)
        if m:
            ctx["docker_step"] = ("[%s] %s" % (m.group(1), m.group(2)))[:90]
            return


# --------------------------------------------------------------------------------------------------
# Jalur file & cuplikan kode
# --------------------------------------------------------------------------------------------------
_RUNNER_PREFIXES = [re.compile(r"^/home/runner/work/[^/]+/[^/]+/"), re.compile(r"^/__w/[^/]+/[^/]+/"),
                    re.compile(r"^/github/workspace/")]
_BINARY_EXT = {".zip", ".apk", ".deb", ".gz", ".xz", ".png", ".jpg", ".jar", ".so", ".class", ".7z", ".bin"}


def normalize_path(root: Path, file: str) -> str:
    f = file.strip().strip("'\"")
    if f.startswith("file://"):
        f = f[7:]
    for rx in _RUNNER_PREFIXES:
        f = rx.sub("", f, 1)
    try:
        p = Path(f)
        if p.is_absolute():
            try:
                f = str(p.relative_to(root))
            except ValueError:
                pass
    except (ValueError, OSError):
        pass
    return f[2:] if f.startswith("./") else f


def _safe_project_file(root: Path, rel: str) -> Optional[Path]:
    """Kembalikan path berkas bila benar-benar ada DI DALAM root (mencegah ../ membaca berkas lain)."""
    try:
        full = (root / rel).resolve()
        full.relative_to(root.resolve())
        return full if full.is_file() else None
    except (ValueError, OSError):
        return None


def read_code_snippet(root: Path, rel: str, line: int, radius: int = 2) -> Optional[List[Dict[str, Any]]]:
    full = _safe_project_file(root, rel)
    if full is None or full.suffix.lower() in _BINARY_EXT or line < 1:
        return None
    try:
        if full.stat().st_size > 2_000_000:
            return None
        with open(str(full), "rb") as fh:
            data = fh.read()
        if b"\x00" in data[:2048]:
            return None
        rows = data.decode("utf-8", errors="replace").split("\n")
    except OSError:
        return None
    if line > len(rows):
        return None
    lo, hi = max(1, line - radius), min(len(rows), line + radius)
    return [{"line": n, "text": redact(rows[n - 1].rstrip("\r")[:300]), "match": n == line} for n in range(lo, hi + 1)]


# --------------------------------------------------------------------------------------------------
# Struktur data temuan
# --------------------------------------------------------------------------------------------------
@dataclass
class Occurrence:
    source: str
    line: Optional[int]
    text: str
    before: List[Tuple[int, str]] = field(default_factory=list)
    after: List[Tuple[int, str]] = field(default_factory=list)
    ctx: Dict[str, str] = field(default_factory=dict)
    groups: Dict[str, str] = field(default_factory=dict)


@dataclass
class Finding:
    rule: Rule
    key: Tuple[Any, ...]
    src_index: int = -1
    first_line: int = 0
    segment: int = 0
    seg_last: int = 0
    count: int = 0
    lines: List[int] = field(default_factory=list)
    occ: List[Occurrence] = field(default_factory=list)
    from_log: bool = True
    recovered: bool = False
    recovered_note: str = ""
    severity_override: Optional[str] = None
    role_override: Optional[str] = None
    src_names: List[str] = field(default_factory=list)
    loose: bool = False                                  # pernah muncul di luar build sebuah paket
    open_pkgs: set = field(default_factory=set)          # muncul saat paket ini dibangun, dan belum `done`


@dataclass
class SourceStats:
    name: str
    size: Optional[int] = None
    lines: int = 0
    status: str = "ok"
    note: str = ""
    seg_max: int = 0


def make_static(rule_id: str, groups: Optional[Dict[str, Any]] = None, source: str = "proyek", line: Optional[int] = None,
                text: str = "", severity: Optional[str] = None, role: Optional[str] = None,
                from_log: bool = False) -> Finding:
    rule = R.RULES_BY_ID[rule_id]
    g = {k: ("" if v is None else str(v)) for k, v in (groups or {}).items()}
    occ = Occurrence(source=source, line=line, text=text or g.get("detail", ""), groups=g)
    f = Finding(rule=rule, key=(rule_id, tuple(sorted(g.items()))), count=1, lines=[line] if line else [], occ=[occ],
                from_log=from_log, severity_override=severity, role_override=role, src_names=[source])
    return f


# --------------------------------------------------------------------------------------------------
# Analyzer
# --------------------------------------------------------------------------------------------------
class Analyzer:
    def __init__(self, root: Path, before: int = 3, after: int = 2, max_occ: int = 3, max_errors_per_rule: int = 15,
                 max_warnings_per_rule: int = 8, max_total: int = 400) -> None:
        self.root = Path(root)
        self.before_n, self.after_n, self.max_occ = before, after, max_occ
        self.max_err, self.max_warn, self.max_total = max_errors_per_rule, max_warnings_per_rule, max_total
        self.findings: List[Finding] = []
        self.sources: List[SourceStats] = []
        self.overflow: "collections.Counter[str]" = collections.Counter()
        self.rule_hits: "collections.Counter[str]" = collections.Counter()
        self.success_marker = False
        self._by_key: Dict[Tuple[Any, ...], Finding] = {}
        self._distinct: "collections.Counter[str]" = collections.Counter()
        self._py_rules = [r for r in R.MATCH_RULES if r.id.startswith("PY-")]

    # -- API -------------------------------------------------------------------------------------
    def add_skipped(self, name: str, status: str, note: str = "", size: Optional[int] = None) -> SourceStats:
        st = SourceStats(name=name, size=size, status=status, note=note)
        self.sources.append(st)
        return st

    def feed(self, name: str, lines: Iterable[str], size: Optional[int] = None) -> SourceStats:
        st = SourceStats(name=name, size=size)
        self.sources.append(st)
        src_index = len(self.sources) - 1
        ctx: Dict[str, str] = {}
        before: "collections.deque[Tuple[int, str]]" = collections.deque(maxlen=self.before_n)
        pending: List[List[Any]] = []
        tb: Optional[Dict[str, Any]] = None
        first_match, marker = R.first_match, MARKER_RE.search
        pkgs: List[str] = []
        lineno = 0
        for lineno, raw in enumerate(lines, 1):
            if lineno == 1 and raw[:1] == "\ufeff":
                raw = raw[1:]
            raw = raw.rstrip("\n")
            for seg in (raw.split("\r") if "\r" in raw else (raw,)):
                if not seg.strip():
                    continue
                text = normalize(seg)
                if not text.strip():
                    continue
                stext = text[:400]
                if pending:
                    still = []
                    for item in pending:
                        item[0].after.append((lineno, stext))
                        item[1] -= 1
                        if item[1] > 0:
                            still.append(item)
                    pending = still
                if marker(text):
                    update_ctx(text, ctx)
                if "uil" in text:                           # Building / build of / built - skipping
                    finished = track_packages(text, pkgs)
                    ctx["_open"] = pkgs[-1] if pkgs else ""
                    if finished:
                        for f in self.findings:
                            f.open_pkgs.discard(finished)
                if not self.success_marker and SUCCESS_MARK in text:
                    self.success_marker = True
                # --- traceback Python -------------------------------------------------------------
                if tb is not None:
                    if text[:1] in (" ", "\t"):
                        fm = _RX_TBFRAME.match(text)
                        if fm:
                            tb["frames"].append((fm.group(1), fm.group(2), fm.group(3) or ""))
                        before.append((lineno, stext))
                        continue
                    if text.startswith("Traceback (most recent call last):"):
                        tb = {"frames": [], "line": lineno}
                        before.append((lineno, stext))
                        continue
                    if text.startswith(("During handling of the above exception", "The above exception was the direct cause")):
                        before.append((lineno, stext))
                        continue
                    self._finish_traceback(tb, text, name, src_index, lineno, stext, ctx, before, pending)
                    tb = None
                    before.append((lineno, stext))
                    continue
                if text.startswith("Traceback (most recent call last):"):
                    tb = {"frames": [], "line": lineno}
                    before.append((lineno, stext))
                    continue
                # --- aturan baris -------------------------------------------------------------------
                mtext = text[:2000]
                low = mtext.lower()
                hit = first_match(mtext, low)
                matched = hit is not None
                if hit is not None:
                    rule, m = hit
                    groups = {k: (v or "") for k, v in m.groupdict().items()}
                    self._record(rule, groups, name, src_index, lineno, stext, ctx, before, pending)
                if not matched and text[:1] == "[":
                    pm = _RX_PHASE.match(text)
                    if pm:
                        ctx["phase"] = pm.group(1)[:70]
                before.append((lineno, stext))
        if tb is not None:
            self._finish_traceback(tb, "(traceback terpotong di akhir log)", name, src_index, lineno, "(traceback terpotong di akhir log)",
                                   ctx, before, pending)
        st.lines = lineno
        st.seg_max = int(ctx.get("segment") or 0)
        return st

    # -- internal --------------------------------------------------------------------------------
    def _finish_traceback(self, tb, text, name, src_index, lineno, stext, ctx, before, pending) -> None:
        frames = tb["frames"]
        chosen = None
        for fr in reversed(frames):               # frame terakhir yang berada di dalam project lebih berguna
            if _safe_project_file(self.root, normalize_path(self.root, fr[0])):
                chosen = fr
                break
        if chosen is None and frames:
            chosen = frames[-1]
        rule: Optional[Rule] = None
        groups: Dict[str, str] = {}
        for r in self._py_rules:
            m = r.match(text[:2000])
            if m:
                rule, groups = r, {k: (v or "") for k, v in m.groupdict().items()}
                break
        if rule is None:
            rule = R.RULES_BY_ID["PY-001"]
            m = re.match(r"^(?P<exc>[\w.]+)(?::\s*(?P<msg>.*))?$", text)
            groups = {"exc": (m.group("exc") if m else ""), "msg": ((m.group("msg") or "") if m else text[:200])}
        if chosen:
            groups.setdefault("file", chosen[0])
            groups.setdefault("line", chosen[1])
            groups["func"] = chosen[2]
        self._record(rule, groups, name, src_index, lineno, stext, ctx, before, pending)

    def _record(self, rule: Rule, groups: Dict[str, str], name: str, src_index: int, lineno: int, stext: str,
                ctx: Dict[str, str], before, pending) -> None:
        self.rule_hits[rule.id] += 1
        try:
            seg = int(ctx.get("segment") or 0)
        except ValueError:
            seg = 0
        ident = groups.items() if rule.key_groups is None else [(k, groups.get(k, "")) for k in rule.key_groups]
        sig = tuple(sorted((k, v[:80]) for k, v in ident)) + tuple((k, ctx.get(k, "")) for k in rule.key_ctx)
        key = (rule.id, sig)
        f = self._by_key.get(key)
        if f is None:
            limit = self.max_err if rule.severity == ERROR else self.max_warn
            if self._distinct[rule.id] >= limit or len(self.findings) >= self.max_total:
                self.overflow[rule.id] += 1
                return
            f = Finding(rule=rule, key=key, src_index=src_index, first_line=lineno, segment=seg)
            self._by_key[key] = f
            self.findings.append(f)
            self._distinct[rule.id] += 1
        f.count += 1
        f.seg_last = seg
        if ctx.get("_open"):
            f.open_pkgs.add(ctx["_open"])
        else:
            f.loose = True
        if len(f.lines) < 50:
            f.lines.append(lineno)
        if name not in f.src_names and len(f.src_names) < 5:
            f.src_names.append(name)
        if len(f.occ) < self.max_occ:
            occ = Occurrence(source=name, line=lineno, text=stext, before=list(before), ctx=dict(ctx), groups=groups)
            f.occ.append(occ)
            need = max(self.after_n, rule.lookahead)
            if need > 0:
                pending.append([occ, need])


# --------------------------------------------------------------------------------------------------
# Render temuan -> dict
# --------------------------------------------------------------------------------------------------
def _stage(ctx: Dict[str, str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for key, label in STAGE_LABELS:
        v = ctx.get(key)
        if not v:
            continue
        if key == "phase" and v.startswith("Build percobaan"):
            continue
        if key == "attempt":
            v = "%s dari %s" % (v, ctx.get("attempts_max") or "?")
        out[label] = v
    return out


def _first_nonempty(after: List[Tuple[int, str]]) -> str:
    for _, t in after:
        if t.strip():
            return t.strip()[:200]
    return ""


def render_finding(f: Finding, root: Path) -> Dict[str, Any]:
    rule = f.rule
    occ0 = f.occ[0] if f.occ else Occurrence(source="-", line=None, text="")
    groups = dict(occ0.groups)
    ov: Dict[str, Any] = {}
    if rule.refine:
        try:
            ov = rule.refine(groups, occ0.text, occ0) or {}
        except Exception:                     # aturan yang rusak tidak boleh menjatuhkan laporan
            ov = {}
    values: Dict[str, Any] = {k: v for k, v in occ0.ctx.items()}
    values.update({k: v for k, v in groups.items() if v not in (None, "")})
    for k, v in (ov.get("groups") or {}).items():
        if v not in (None, ""):
            values[k] = v
    values["next"] = _first_nonempty(occ0.after)
    values.setdefault("count", f.count)

    code: Optional[Dict[str, Any]] = None
    cfile = str(values.get("file") or "")
    if cfile:
        rel = normalize_path(root, cfile)
        values["file"] = rel
        cline = int(values["line"]) if str(values.get("line", "")).isdigit() else None
        ccol = int(values["col"]) if str(values.get("col", "")).isdigit() else None
        in_project = _safe_project_file(root, rel) is not None
        code = {"file": rel, "line": cline, "column": ccol, "in_project": in_project,
                "snippet": (read_code_snippet(root, rel, cline) if (in_project and cline) else None)}

    fixes = list(ov.get("fixes_prepend", ())) + list(ov.get("fixes") or rule.fixes) + list(ov.get("fixes_append", ()))
    snippet: List[Dict[str, Any]] = []
    if occ0.line is not None:
        for n, t in occ0.before:
            snippet.append({"line": n, "text": redact(t), "match": False})
        snippet.append({"line": occ0.line, "text": redact(occ0.text), "match": True})
        for n, t in occ0.after:
            snippet.append({"line": n, "text": redact(t), "match": False})
    severity = f.severity_override or ov.get("severity") or rule.severity
    role = f.role_override or ov.get("role") or rule.role
    stage = _stage(occ0.ctx)
    return {
        "rule": rule.id, "severity": severity, "category": rule.category, "role": role, "confidence": rule.confidence,
        "title": redact(render(ov.get("title") or rule.title, values)),
        "cause": redact(render(ov.get("cause") or rule.cause, values)),
        "fixes": [redact(render(x, values)) for x in fixes],
        "example": rule.example, "refs": list(rule.refs),
        "count": f.count, "recovered": f.recovered, "recovered_note": f.recovered_note, "from_log": f.from_log,
        "where": {
            "source": occ0.source, "sources": list(f.src_names), "line": occ0.line, "lines": list(f.lines),
            "stage": stage, "stage_text": " · ".join("%s %s" % (k, v) for k, v in stage.items()),
            "code": code,
        },
        "message": redact(occ0.text[:300]),
        "snippet": snippet,
        "occurrences": [{"source": o.source, "line": o.line,
                         "stage_text": " · ".join("%s %s" % (k, v) for k, v in _stage(o.ctx).items())} for o in f.occ],
        "_src": f.src_index, "_line": f.first_line,
    }


# --------------------------------------------------------------------------------------------------
# Hasil akhir
# --------------------------------------------------------------------------------------------------
LIMITATIONS = [
    "Detektor bekerja dengan pola teks pada log: temuan berkeyakinan “sedang/rendah” adalah dugaan yang perlu dicek, bukan kepastian.",
    "Aturan dibuat dari dokumentasi dan pesan error yang umum; error yang belum punya aturan ditampilkan sebagai “Pesan error (tidak ada aturan khusus)”.",
    "Pemeriksaan jaringan menggambarkan kondisi saat diagnosis berjalan, bukan saat build berjalan.",
    "Rahasia umum (token GitHub/HF/AWS, kredensial di URL, password=...) disamarkan di laporan, tetapi tetap periksa sebelum membagikan.",
]


# Aturan jaringan yang pesannya bisa diikuti percobaan ulang otomatis oleh curl ("Warning: Problem : timeout.
# Will retry in 5 seconds."). Bila SETIAP kejadian yang terlacak diikuti pesan itu, unduhan diulang dan lanjut,
# jadi bukan penyebab kegagalan build.
_CURL_AUTO_RETRY_RULES = ("NET-002", "NET-003", "NET-007")


_RX_AUTO_RETRY = re.compile(r"will retry in|retrying #\d+ download", re.IGNORECASE)


def _curl_will_retry(occ: "Occurrence") -> bool:
    """Kejadian diikuti percobaan ulang otomatis: curl (`Will retry in N seconds`) atau pembungkus unduhan Termux
    (`Retrying #1 download <url> in 60`). Bila percobaan terakhir pun gagal, unduhan itu dilaporkan aturan lain
    (NET-008 `Failed to download`, NET-005 untuk 404), jadi menurunkan kejadian ini tidak menyembunyikan kegagalan."""
    return any(_RX_AUTO_RETRY.search(t or "") for _n, t in occ.after)


# Aturan yang hanya menunjuk LOKASI (file + baris), bukan alasannya. Tetap root (jadi penyebab utama bila tidak ada
# yang lain), tetapi kalah dari root error lain yang menjelaskan alasannya, mis. GRD-024 untuk `For input string: "null"`.
_LOCATION_ONLY_RULES = frozenset({"GRD-016"})


def _sort_key(d: Dict[str, Any]):
    role_rank = {ROOT: 0, SYMPTOM: 1, NOTE: 2}.get(d["role"], 1)
    if d["role"] == ROOT and d.get("rule") in _LOCATION_ONLY_RULES:
        role_rank = 0.5
    return (SEVERITY_RANK[d["severity"]], role_rank, 0 if d["from_log"] else 1, d["_src"], d["_line"])


def kit_version(root: Path) -> str:
    try:
        return (Path(root) / "VERSION").read_text(encoding="utf-8").strip()[:30] or "?"
    except OSError:
        return "?"


def build_result(*, root: Path, mode: str, analyzer: Optional[Analyzer], static: Optional[List[Finding]] = None,
                 job_status: Optional[str] = None, steps: Optional[List[Tuple[str, str]]] = None,
                 context: Optional[Dict[str, str]] = None, environment: Optional[Dict[str, Any]] = None,
                 probe: Optional[List[Dict[str, Any]]] = None, notes: Optional[List[Dict[str, str]]] = None,
                 min_severity: str = INFO, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    root = Path(root)
    steps = steps or []
    status = (job_status or "").strip().lower()
    steps_failed = [n for n, o in steps if o == "failure"]
    failed = status in ("failure", "failed", "cancelled") or bool(steps_failed)
    success = status == "success" or (not status and not steps_failed and bool(analyzer and analyzer.success_marker))

    log_findings = list(analyzer.findings) if analyzer else []
    seg_max = {i: st.seg_max for i, st in enumerate(analyzer.sources)} if analyzer else {}
    for f in log_findings:
        eff = f.severity_override or f.rule.severity
        if eff != ERROR or f.rule.role == NOTE:
            continue
        if success:
            f.severity_override, f.recovered, f.recovered_note = WARNING, True, "build akhirnya berhasil"
        elif f.rule.id in _CURL_AUTO_RETRY_RULES and f.occ and all(_curl_will_retry(o) for o in f.occ):
            f.severity_override, f.recovered = WARNING, True
            f.recovered_note = "unduhan diulang otomatis (curl atau Termux) lalu berlanjut"
        elif seg_max.get(f.src_index, 0) >= 2 and f.seg_last < seg_max[f.src_index]:
            f.severity_override, f.recovered = WARNING, True
            f.recovered_note = "terjadi pada percobaan build sebelumnya, lalu diulang"
        elif f.count and not f.loose and not f.open_pkgs:
            f.severity_override, f.recovered = WARNING, True
            f.recovered_note = "paket yang sedang dibangun tetap selesai, jadi tidak menghentikan build"
    all_findings: List[Finding] = log_findings + list(static or [])

    # Rendering awal untuk mengetahui severity/role akhir (setelah refine)
    rendered = [render_finding(f, root) for f in all_findings]

    def has_root_error() -> bool:
        return any(d["severity"] == ERROR and d["role"] == ROOT and not d["recovered"] for d in rendered)

    if failed and not has_root_error():
        if steps_failed:
            detail = "Langkah workflow yang gagal: %s." % ", ".join("“%s”" % n for n in steps_failed)
        else:
            detail = "Job berstatus “%s”." % (status or "gagal")
        if any(d["severity"] == ERROR for d in rendered):
            detail += " Hanya akibat (mis. exit code) yang terlihat, penyebab awalnya tidak."
        extra = make_static("PRJ-UNK-001", {"detail": detail}, source="ringkasan job")
        all_findings.append(extra)
        rendered.append(render_finding(extra, root))

    order = sorted(range(len(rendered)), key=lambda i: _sort_key(rendered[i]))
    rendered = [rendered[i] for i in order]

    # Penyebab utama: error ROOT paling awal yang belum "dilampaui" percobaan ulang; bila tidak ada, error non-note paling awal.
    primary_idx: Optional[int] = None
    roots = [i for i, d in enumerate(rendered) if d["severity"] == ERROR and d["role"] == ROOT and not d["recovered"]]
    if roots:
        # Aturan berkeyakinan rendah (tebakan dari pola luas, mis. "No such file or directory") baru dipilih
        # bila tidak ada root error lain; kalau tidak, pesan sepele di awal log menutupi penyebab sebenarnya.
        confident = [i for i in roots if rendered[i]["confidence"] != LOW]
        primary_idx = min(confident or roots, key=lambda i: _sort_key(rendered[i]))
    else:
        others = [i for i, d in enumerate(rendered) if d["severity"] == ERROR and d["role"] != NOTE and not d["recovered"]]
        if others:
            primary_idx = min(others, key=lambda i: _sort_key(rendered[i]))
    if primary_idx is not None and primary_idx != 0 and rendered[primary_idx]["severity"] == ERROR:
        # pindahkan ke depan di antara error (error selalu di depan karena sort severity)
        item = rendered.pop(primary_idx)
        rendered.insert(0, item)
        primary_idx = 0

    min_rank = SEVERITY_RANK[min_severity]
    rendered = [d for d in rendered if SEVERITY_RANK[d["severity"]] <= min_rank]
    if primary_idx is not None and (not rendered or rendered[0]["rule"] is None):
        primary_idx = None
    primary_id: Optional[str] = None
    for n, d in enumerate(rendered, 1):
        d["id"] = "F%03d" % n
        d.pop("_src", None), d.pop("_line", None)
    if primary_idx is not None and rendered:
        primary_id = rendered[0]["id"]

    # Rencana perbaikan: primary, lalu error root, error symptom, lalu peringatan proyek.
    plan: List[Dict[str, Any]] = []
    seen = set()

    def add_plan(d: Dict[str, Any]) -> None:
        for text in d["fixes"]:
            if text in seen or len(plan) >= 12:
                continue
            seen.add(text)
            plan.append({"text": text, "from": [d["id"]], "rule": d["rule"]})
    errors = [d for d in rendered if d["severity"] == ERROR and not d["recovered"]]
    for d in sorted(errors, key=lambda d: (d["id"] != primary_id, 0 if d["role"] == ROOT else 1)):
        add_plan(d)
    for d in rendered:
        if d["severity"] == WARNING and d["role"] == ROOT and not d["from_log"]:
            add_plan(d)

    counts = {ERROR: 0, WARNING: 0, INFO: 0}
    for d in rendered:
        counts[d["severity"]] += 1
    recovered = sum(1 for d in rendered if d["recovered"])

    if counts[ERROR]:
        status_key = "gagal"
        label = ("Build/langkah GAGAL — penyebab ditemukan" if (mode == "analyze" and primary_id) else
                 "Ditemukan error pada proyek" if mode == "scan" else "GAGAL — periksa temuan di bawah")
    elif counts[WARNING]:
        status_key = "peringatan"
        label = ("Berhasil, tetapi ada peringatan%s" % (" dan %d error yang pulih" % recovered if recovered else "")
                 if (mode == "analyze" and success) else "Tidak ada error, ada peringatan")
    else:
        status_key, label = "bersih", "Tidak ada error atau peringatan terdeteksi"

    # statistik sumber
    src_counts: "collections.Counter[str]" = collections.Counter()
    for d in rendered:
        for s in d["where"]["sources"]:
            src_counts[s] += 1
    sources = []
    for st in (analyzer.sources if analyzer else []):
        sources.append({"name": st.name, "size": st.size, "lines": st.lines, "status": st.status, "note": st.note,
                        "findings": src_counts.get(st.name, 0)})

    return {
        "tool": {"name": "Destian Doctor", "version": __version__, "ruleset": RULESET_DATE, "kit_version": kit_version(root)},
        "generated_at": (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "mode": mode,
        "context": dict(context or {}),
        "verdict": {"status": status_key, "label": label, "job_status": status or None, "success": success, "failed": failed,
                    "counts": counts, "recovered": recovered},
        "primary": primary_id,
        "fix_plan": plan,
        "findings": rendered,
        "overflow": dict(analyzer.overflow) if analyzer else {},
        "steps": [{"name": n, "outcome": o} for n, o in steps],
        "sources": sources,
        "environment": environment or {},
        "probe": probe or [],
        "notes": notes or [],
        "limitations": list(LIMITATIONS),
    }
