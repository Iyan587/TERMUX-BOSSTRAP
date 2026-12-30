"""Pemeriksaan proyek (statis), lingkungan, input workflow, dan jaringan."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .engine import Finding, make_static, redact
from .model import ERROR, INFO, WARNING, install_hint

REQUIRED = [
    ".github/workflows/build-dtp-apk.yml",
    "config/package-profiles/minimal.txt", "config/package-profiles/standard.txt", "config/package-profiles/developer.txt",
    "config/source-checksum-overrides.txt", "config/source-fallbacks.txt", "config/source-url-overrides.txt", "config/source-mirrors.txt",
    "scripts/build-bootstrap.sh", "scripts/source_url_overrides.py", "scripts/source_mirrors.py", "scripts/verify-bootstrap.sh", "scripts/wait-for-sources.sh", "scripts/validate-project.py",
    "scripts/destian-doctor.py", "scripts/destian_doctor",
    "tests/test-kit.sh", "tests/test-app-generator.sh", "tests/test-doctor.sh", "tests/test_doctor.py",
    "README.md", "LICENSE", "NOTICE.md", "VERSION",
    "docs/APP-GENERATOR.md", "docs/CHANGELOG.md", "docs/UPLOAD-FROM-ANDROID.md", "docs/ERROR-DETECTOR.md", "docs/ERROR-CATALOG.md",
    "app-generator/build-termux.sh", "app-generator/scripts/termux_generator_utils.sh",
    "app-generator/scripts/termux_generator_steps.sh", "app-generator/scripts/termux_generator_all.sh",
    "app-generator/scripts/build-bootstraps.yml.in",
    "app-generator/f-droid-patches/app-patches", "app-generator/f-droid-patches/bootstrap-patches",
    "app-generator/play-store-patches/app-patches", "app-generator/play-store-patches/bootstrap-patches",
]
BUILD_WORKFLOWS = {"build-dtp-apk.yml"}
SKIP_DIRS = {".git", ".work", "dist", "diagnosis", "__pycache__", "node_modules", ".venv", "venv", ".idea", ".vscode"}
# Source pihak ketiga yang disalin apa adanya (patch upstream sengaja memakai CRLF). Tidak dipindai.
# scripts/build|updates|utils|bootstrap di root repo BUKAN milik kit (kit hanya punya scripts/*.sh, *.py dan destian_doctor/);
# itu sisa upload lama berisi skrip termux-packages yang sengaja tanpa shebang (di-source), jadi shellcheck SC2148 palsu.
VENDORED_DIRS = {"dtp-app/termux-packages", "scripts/build", "scripts/updates", "scripts/utils", "scripts/bootstrap"}
TEXT_SUFFIXES = {".sh", ".py", ".yml", ".yaml", ".patch", ".in", ".txt", ".md", ".json", ".toml", ".cfg"}
TEXT_NAMES = {"VERSION", "LICENSE", ".gitignore", ".gitattributes"}
STRICT_LF = {".sh", ".py", ".yml", ".yaml", ".patch", ".in", ".txt", ".json", ".toml", ".cfg"}
MAX_TEXT_BYTES = 5 * 1024 * 1024
MAX_FILES = 20000
BIG_FILE_BYTES = 50 * 1024 * 1024


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_vendored(rel: str) -> bool:
    """Folder pihak ketiga dilewati, juga bila kit ter-upload ke folder pembungkus (mis. "X (2)/kit/dtp-app/termux-packages")."""
    return any(rel == v or rel.endswith("/" + v) for v in VENDORED_DIRS)


def walk_files(root: Path) -> List[Path]:
    out: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(str(root)):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not _is_vendored(d if rel_dir == "." else rel_dir + "/" + d)
        )
        for name in sorted(filenames):
            out.append(Path(dirpath) / name)
            if len(out) >= MAX_FILES:
                return out
    return out


def _is_text_candidate(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES or path.name in TEXT_NAMES


# --------------------------------------------------------------------------------------------------
# Validator ID aplikasi / input (cermin dari build-bootstrap.sh dan langkah "Validate inputs")
# --------------------------------------------------------------------------------------------------
ARCHES = ("aarch64", "arm", "i686", "x86_64")
PKG_TOKEN = re.compile(r"[A-Za-z0-9+_.-]+")
PKG_LIST = re.compile(r"[A-Za-z0-9+_.-]+(,[A-Za-z0-9+_.-]+)*")
HOST_URL = re.compile(r"https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?")
APP_ID_A = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+")
APP_ID_B = re.compile(r"[A-Za-z][A-Za-z0-9]*(\.[A-Za-z][A-Za-z0-9]*)+")
B_FLAGS = ["IN_BOOTSTRAP_SECOND_STAGE", "IN_SSH_SERVER", "IN_BOOTSTRAP", "IN_TERMINAL", "IN_TASKER", "IN_FLOAT",
           "IN_WIDGET", "IN_API", "IN_BOOT", "IN_STYLING", "IN_GUI", "IN_X11"]


def app_id_problem_a(value: str) -> Optional[str]:
    if not APP_ID_A.fullmatch(value):
        return "format tidak valid: huruf, angka, dan `_` dipisahkan titik, tiap bagian diawali huruf, minimal dua bagian"
    if len(value) > 33:
        return "terlalu panjang (%d karakter, maksimum 33)" % len(value)
    return None


def app_id_problem_b(value: str) -> Optional[str]:
    if not APP_ID_B.fullmatch(value):
        return "format tidak valid: huruf dan angka dipisahkan titik, tanpa garis bawah atau strip, tiap bagian diawali huruf"
    if "com.termux" in value and value != "com.termux":
        return "tidak boleh mengandung `com.termux` selain `com.termux` itu sendiri"
    return None


def _in_range(value: str, lo: int, hi: int) -> bool:
    return bool(re.fullmatch(r"[0-9]{1,4}", value)) and lo <= int(value) <= hi


def validate_inputs(env: Dict[str, str], mode: str, root: Path) -> List[Tuple[str, str, str, str]]:
    """Kembalikan daftar (rule_id, nama_input, nilai, alasan). mode: 'a' (bootstrap) atau 'b' (APK)."""
    problems: List[Tuple[str, str, str, str]] = []
    if mode == "a":
        env = {k: v for k, v in env.items() if not (k.startswith("TERMUX_") and v == "")}   # kosong = default, seperti ${VAR:-...}
        v = env.get("TERMUX_APP_PACKAGE")
        if v is not None:
            why = app_id_problem_a(v)
            if why:
                problems.append(("PRJ-IN-001", "TERMUX_APP_PACKAGE", v, why))
        v = env.get("TERMUX_ARCHITECTURES")
        if v is not None:
            value = "aarch64,arm,i686,x86_64" if v == "all" else v
            if value.endswith(","):
                value = value[:-1]
            parts = value.split(",") if value else []
            if not parts:
                problems.append(("PRJ-IN-002", "TERMUX_ARCHITECTURES", v, "daftar arsitektur kosong"))
            else:
                for a in parts:
                    if a not in ARCHES:
                        problems.append(("PRJ-IN-002", "TERMUX_ARCHITECTURES", v,
                                         "arsitektur tidak didukung: `%s` (pilih aarch64, arm, i686, x86_64, atau all)" % a))
                        break
        for name in ("TERMUX_ANDROID10", "TERMUX_SKIP_UNNEEDED_SUBPACKAGES"):
            v = env.get(name)
            if v is not None and v.lower() not in ("true", "false"):
                problems.append(("PRJ-IN-004", name, v, "harus true atau false"))
            elif name == "TERMUX_ANDROID10" and v is not None and v.lower() == "true":
                problems.append(("PRJ-IN-004", name, v, "harus false: format Android 10+ tanpa apt/dpkg"))
        v = env.get("TERMUX_BUILDER_IMAGE_MODE")
        if v is not None and v not in ("auto", "pull", "local"):
            problems.append(("PRJ-IN-004", "TERMUX_BUILDER_IMAGE_MODE", v, "harus auto, pull, atau local"))
        for name, lo, hi in (("TERMUX_BUILD_ATTEMPTS", 1, 5), ("TERMUX_BUILD_RETRY_DELAY", 0, 3600),
                             ("TERMUX_PREFLIGHT_WAIT_SECONDS", 0, 3600), ("TERMUX_PREFLIGHT_POLL_SECONDS", 1, 300)):
            v = env.get(name)
            if v is not None and not _in_range(v, lo, hi):
                problems.append(("PRJ-IN-004", name, v, "harus berupa angka %d sampai %d" % (lo, hi)))
        v = env.get("TERMUX_PREFLIGHT_HOSTS")
        if v is not None:
            for host in v.split():
                if not HOST_URL.fullmatch(host):
                    problems.append(("PRJ-IN-004", "TERMUX_PREFLIGHT_HOSTS", v, "hanya boleh berisi URL https yang valid; ditemukan `%s`" % host))
                    break
        v = env.get("TERMUX_PACKAGE_PROFILE")
        if v is not None:
            if v in ("minimal", "standard", "developer"):
                if not (root / "config" / "package-profiles" / (v + ".txt")).is_file():
                    problems.append(("PRJ-IN-004", "TERMUX_PACKAGE_PROFILE", v, "file profile tidak ditemukan di config/package-profiles/"))
            elif v != "custom":
                problems.append(("PRJ-IN-004", "TERMUX_PACKAGE_PROFILE", v, "profile tidak dikenal (minimal, standard, developer, custom)"))
        v = env.get("TERMUX_EXTRA_PACKAGES")
        if v:
            if not PKG_LIST.fullmatch(v):
                problems.append(("PRJ-IN-003", "TERMUX_EXTRA_PACKAGES", v, "gunakan nama paket dipisahkan koma TANPA spasi"))
            elif len(v.split(",")) > 100:
                problems.append(("PRJ-IN-003", "TERMUX_EXTRA_PACKAGES", v, "maksimum 100 paket"))
    else:
        v = env.get("IN_NAME", "")
        why = app_id_problem_b(v)
        if why:
            problems.append(("PRJ-IN-001", "name", v, why))
        v = env.get("IN_TYPE", "")
        if v not in ("f-droid", "play-store"):
            problems.append(("PRJ-IN-004", "type", v, "tipe tidak dikenal (f-droid atau play-store)"))
        v = env.get("IN_ARCHITECTURES", "")
        arch_re = "(aarch64|arm|x86_64|i686)"
        if not re.fullmatch("%s(,%s)*" % (arch_re, arch_re), v):
            problems.append(("PRJ-IN-002", "architectures", v,
                             "gunakan aarch64, arm, x86_64, i686 dipisahkan koma tanpa spasi"))
        v = env.get("IN_ADD", "")
        if v and not PKG_LIST.fullmatch(v):
            problems.append(("PRJ-IN-003", "add", v, "gunakan nama paket dipisahkan koma TANPA spasi"))
        v = env.get("IN_USER_PATH", "")
        if v and not re.fullmatch(r"/[A-Za-z0-9_./-]+", v):
            problems.append(("PRJ-IN-004", "user_path", v, "lokasi instalasi harus path absolut (diawali /) tanpa spasi"))
        v = env.get("IN_PLUGIN", "")
        if v:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", v):
                problems.append(("PRJ-IN-004", "plugin", v, "nama plugin hanya huruf, angka, `_`, `-`"))
            elif not (root / "app-generator" / "plugins" / v).is_dir():
                problems.append(("PRJ-IN-004", "plugin", v, "plugin tidak ditemukan di app-generator/plugins/"))
        for flag in B_FLAGS:
            if flag in env and env[flag] not in ("true", "false"):
                problems.append(("PRJ-IN-004", flag[3:].lower(), env[flag], "harus true atau false"))
    return problems


def detect_inputs_mode(env: Dict[str, str]) -> Optional[str]:
    if "IN_NAME" in env or "IN_TYPE" in env:
        return "b"
    if any(k in env for k in ("TERMUX_APP_PACKAGE", "TERMUX_ARCHITECTURES", "TERMUX_PACKAGE_PROFILE")):
        return "a"
    return None


def check_inputs(env: Dict[str, str], mode: Optional[str], root: Path) -> List[Finding]:
    if mode in (None, "auto"):
        mode = detect_inputs_mode(env)
    if mode not in ("a", "b"):
        return []
    out = []
    for rule_id, field, value, why in validate_inputs(env, mode, root):
        out.append(make_static(rule_id, {"field": field, "value": redact(value)[:120], "detail": why}, source="input workflow"))
    return out


# --------------------------------------------------------------------------------------------------
# Pemeriksaan berkas
# --------------------------------------------------------------------------------------------------
def _line_of(data: bytes, index: int) -> int:
    return data.count(b"\n", 0, index) + 1


def check_encoding(root: Path, path: Path, out: List[Finding]) -> Optional[str]:
    """Periksa BOM, UTF-8, CRLF, dan tab pada YAML. Kembalikan teks bila berkas valid."""
    rel = _rel(root, path)
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8000]:
        return None
    suffix = path.suffix.lower()
    if data.startswith(b"\xef\xbb\xbf"):
        out.append(make_static("PRJ-ENC-002", {"file": rel, "line": 1},
                               severity=ERROR if suffix in (".sh", ".yml", ".yaml") else None))
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        out.append(make_static("PRJ-ENC-003", {"file": rel, "line": _line_of(data, exc.start)}))
        return None
    crlf = data.count(b"\r\n")
    if crlf:
        first = _line_of(data, data.index(b"\r\n"))
        out.append(make_static("PRJ-ENC-001", {"file": rel, "line": first, "count": crlf},
                               severity=None if suffix in STRICT_LF else WARNING))
    if suffix in (".yml", ".yaml"):
        hits = [n for n, ln in enumerate(text.split("\n"), 1) if re.match(r"^ *\t", ln)]
        for n in hits[:3]:
            out.append(make_static("PRJ-ENC-004", {"file": rel, "line": n}))
    return text


def check_shell_syntax(root: Path, files: List[Path], out: List[Finding]) -> bool:
    bash = shutil.which("bash")
    if not bash:
        return False
    for path in files:
        rel = _rel(root, path)
        try:
            r = subprocess.run([bash, "-n", rel], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode != 0:
            line: Optional[int] = None
            detail = "sintaks tidak valid"
            for err in (r.stderr or "").splitlines():
                m = re.match(r"^.+?: line (\d+): (.*)$", err)
                if m:
                    line, detail = int(m.group(1)), m.group(2).strip()
                    break
            out.append(make_static("PRJ-SH-001", {"file": rel, "line": line, "detail": detail}))
    return True


def run_shellcheck(root: Path, files: List[Path], out: List[Finding]) -> None:
    sc = shutil.which("shellcheck")
    if not sc:
        out.append(make_static("PRJ-SH-003", {}))
        return
    rels = [_rel(root, p) for p in files if not _rel(root, p).startswith("app-generator/")]
    if not rels:
        return
    try:
        r = subprocess.run([sc, "-f", "json", "-x"] + rels, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=180)
        items = json.loads(r.stdout or "[]")
    except (OSError, subprocess.SubprocessError, ValueError):
        return
    for item in items[:80]:
        level = item.get("level", "info")
        sev = ERROR if level == "error" else WARNING if level == "warning" else INFO
        out.append(make_static("PRJ-SH-002", {"file": item.get("file", ""), "line": item.get("line", ""), "col": item.get("column", ""),
                                              "code": item.get("code", ""), "detail": item.get("message", "")}, severity=sev))


def check_python_syntax(root: Path, files: List[Path], out: List[Finding]) -> None:
    for path in files:
        try:
            src = path.read_text(encoding="utf-8")
            compile(src, str(path), "exec")
        except SyntaxError as exc:
            out.append(make_static("PRJ-PY-001", {"file": _rel(root, path), "line": exc.lineno or "", "detail": exc.msg}))
        except (OSError, UnicodeDecodeError, ValueError):
            continue


def _load_yaml(text: str):
    """Kembalikan (data, kunci_ganda, galat) memakai PyYAML bila ada; None bila PyYAML tidak terpasang."""
    try:
        import yaml  # type: ignore
    except ImportError:
        return None
    dups: List[Tuple[str, int]] = []

    class Loader(yaml.SafeLoader):  # type: ignore
        pass

    def construct_mapping(loader, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if isinstance(key_node, yaml.ScalarNode):
                if key_node.value in seen:
                    dups.append((key_node.value, key_node.start_mark.line + 1))
                seen.add(key_node.value)
        return yaml.SafeLoader.construct_mapping(loader, node, deep)

    Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
    try:
        return yaml.load(text, Loader=Loader), dups, None
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        detail = getattr(exc, "problem", None) or str(exc)
        ctx = getattr(exc, "context", None)
        if ctx:
            detail = "%s (%s)" % (detail, ctx)
        return None, dups, (mark.line + 1 if mark else "", mark.column + 1 if mark else "", detail)


_RUN_RE = re.compile(r"^(\s*)(-\s+)?run:\s*(.*)$")
_EXPR_RE = re.compile(r"\$\{\{\s*(?:(?:github\.event\.)?inputs\.(?P<name>[A-Za-z0-9_-]+)|github\.event\.[^}\s]*|github\.head_ref)[^}]*\}\}")


def _unsafe_expr(text: str, safe: "frozenset") -> bool:
    """True bila ada ekspresi input/event yang BUKAN input bertipe choice/boolean (nilainya dibatasi GitHub)."""
    for m in _EXPR_RE.finditer(text):
        if m.group("name") and m.group("name") in safe:
            continue
        return True
    return False


def _safe_input_names(data: Any) -> "frozenset":
    try:
        on = data.get("on", data.get(True))
        inputs = on["workflow_dispatch"]["inputs"]
        return frozenset(k for k, v in inputs.items() if isinstance(v, dict) and v.get("type") in ("choice", "boolean"))
    except (AttributeError, KeyError, TypeError):
        return frozenset()
_USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")


def check_workflow_text(root: Path, rel: str, text: str, out: List[Finding], safe: "frozenset" = frozenset()) -> None:
    lines = text.split("\n")
    # `uses:` tanpa versi
    for n, ln in enumerate(lines, 1):
        m = _USES_RE.match(ln)
        if m:
            ref = m.group(1).strip("'\"")
            if not ref.startswith(("./", "docker://")) and "@" not in ref:
                out.append(make_static("PRJ-WF-005", {"file": rel, "line": n, "detail": ref}))
    # ekspresi input/event di dalam run:
    hits = 0
    n = 0
    while n < len(lines):
        m = _RUN_RE.match(lines[n])
        if not m:
            n += 1
            continue
        key_indent = len(m.group(1)) + (len(m.group(2)) if m.group(2) else 0)
        rest = m.group(3).strip()
        if rest and rest not in ("|", ">", "|-", ">-", "|+", ">+"):
            if _unsafe_expr(rest, safe) and hits < 10:
                out.append(make_static("PRJ-WF-001", {"file": rel, "line": n + 1}))
                hits += 1
            n += 1
            continue
        n += 1
        while n < len(lines):
            body = lines[n]
            if body.strip() and (len(body) - len(body.lstrip(" "))) <= key_indent:
                break
            if _unsafe_expr(body, safe) and hits < 10:
                out.append(make_static("PRJ-WF-001", {"file": rel, "line": n + 1}))
                hits += 1
            n += 1
    # backtick tanpa escape di dalam echo "..."
    for n, ln in enumerate(lines, 1):
        stripped = ln.strip()
        if stripped.startswith('echo "') and re.search(r"(?<!\\)`", stripped):
            out.append(make_static("PRJ-WF-006", {"file": rel, "line": n}))


def check_workflow_semantics(rel: str, name: str, text: str, data: Any, out: List[Finding]) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), dict) or not data["jobs"]:
        out.append(make_static("PRJ-YAML-001", {"file": rel, "line": 1, "col": 1, "detail": "workflow tidak punya blok `jobs` yang valid"}))
        return
    on = data.get("on", data.get(True))
    if name in BUILD_WORKFLOWS:
        has = (isinstance(on, dict) and "workflow_dispatch" in on) or on == "workflow_dispatch" \
              or (isinstance(on, list) and "workflow_dispatch" in on)
        if not has:
            out.append(make_static("PRJ-WF-004", {"file": rel}))
    jobs = data["jobs"]
    if "permissions" not in data and not all(isinstance(j, dict) and "permissions" in j for j in jobs.values()):
        out.append(make_static("PRJ-WF-002", {"file": rel}))
    for job_id, job in jobs.items():
        if isinstance(job, dict) and "timeout-minutes" not in job:
            out.append(make_static("PRJ-WF-003", {"file": rel, "detail": str(job_id)}))


def check_yaml_files(root: Path, files: List[Path], texts: Dict[Path, str], out: List[Finding]) -> bool:
    have_yaml = True
    for path in files:
        rel = _rel(root, path)
        text = texts.get(path)
        if text is None:
            continue
        in_workflows = rel.startswith(".github/workflows/")
        loaded = _load_yaml(text)
        data = None
        if loaded is None:
            have_yaml = False
        else:
            data, dups, err = loaded
            for key, line in dups:
                out.append(make_static("PRJ-YAML-003", {"file": rel, "line": line, "detail": key}))
            if err:
                out.append(make_static("PRJ-YAML-001", {"file": rel, "line": err[0], "col": err[1], "detail": err[2]}))
                data = None
        if in_workflows:
            check_workflow_text(root, rel, text, out, _safe_input_names(data) if data is not None else frozenset())
            if data is not None:
                check_workflow_semantics(rel, path.name, text, data, out)
            elif loaded is None and path.name in BUILD_WORKFLOWS and "workflow_dispatch" not in text:
                out.append(make_static("PRJ-WF-004", {"file": rel}))
    if not have_yaml:
        out.append(make_static("PRJ-YAML-002", {}))
    return have_yaml


# --------------------------------------------------------------------------------------------------
# Patch, profil, versi, flag, ID bawaan, git
# --------------------------------------------------------------------------------------------------
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def check_patch_text(text: str) -> List[Tuple[int, str]]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    problems: List[Tuple[int, str]] = []
    hunks = 0
    i = 0
    while i < len(lines):
        match = HUNK.match(lines[i])
        if not match:
            i += 1
            continue
        hunks += 1
        old_exp = int(match.group(2)) if match.group(2) is not None else 1
        new_exp = int(match.group(4)) if match.group(4) is not None else 1
        start = i + 1
        i += 1
        old_seen = new_seen = 0
        while i < len(lines) and (old_seen < old_exp or new_seen < new_exp):
            line = lines[i]
            if line.startswith("\\"):
                i += 1
                continue
            marker = line[:1]
            if marker == " " or line == "":
                old_seen += 1
                new_seen += 1
            elif marker == "-":
                old_seen += 1
            elif marker == "+":
                new_seen += 1
            else:
                break
            i += 1
        while i < len(lines) and lines[i].startswith("\\"):
            i += 1
        if old_seen != old_exp or new_seen != new_exp:
            problems.append((start, "header hunk -%d +%d, isi -%d +%d" % (old_exp, new_exp, old_seen, new_seen)))
    if hunks == 0:
        problems.append((1, "tidak ada hunk (@@ ... @@)"))
    return problems


def check_patches(root: Path, files: List[Path], texts: Dict[Path, str], out: List[Finding]) -> int:
    n = 0
    for path in files:
        text = texts.get(path)
        if text is None:
            try:
                text = path.read_text(encoding="utf-8", errors="surrogateescape")
            except OSError:
                continue
        n += 1
        for line, detail in check_patch_text(text):
            out.append(make_static("PRJ-PATCH-001", {"file": _rel(root, path), "line": line, "detail": detail}))
    return n


def check_profiles(root: Path, out: List[Finding]) -> None:
    pdir = root / "config" / "package-profiles"
    if not pdir.is_dir():
        return
    for profile in sorted(pdir.glob("*.txt")):
        try:
            text = profile.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        reported = 0
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.split("#", 1)[0].strip()
            for token in re.split(r"[\s,]+", line) if line else []:
                if not PKG_TOKEN.fullmatch(token) and reported < 10:
                    out.append(make_static("PRJ-PROF-001", {"file": _rel(root, profile), "line": n, "detail": token}))
                    reported += 1
        if profile.name == "standard.txt" and "7zip" not in text:
            out.append(make_static("PRJ-PROF-002", {"file": _rel(root, profile)}))


def check_version(root: Path, out: List[Finding]) -> None:
    vfile, cfile = root / "VERSION", root / "docs" / "CHANGELOG.md"
    if not vfile.is_file():
        return
    version = vfile.read_text(encoding="utf-8", errors="replace").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        out.append(make_static("PRJ-VER-001", {"file": "VERSION", "detail": version[:40]}))
        return
    if cfile.is_file():
        m = re.search(r"^## (\d+\.\d+\.\d+)(?:\s.*)?$", cfile.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
        if m and m.group(1) != version:
            out.append(make_static("PRJ-VER-002", {"file": "VERSION", "detail": "%s vs CHANGELOG %s" % (version, m.group(1))}))


def check_cli_flags(root: Path, out: List[Finding]) -> None:
    script, wf = root / "app-generator" / "build-termux.sh", root / ".github" / "workflows" / "build-termux-app.yml"
    if not (script.is_file() and wf.is_file()):
        return
    flags = set(re.findall(r"^\s+(?:-[A-Za-z]\|)?(--[a-z0-9-]+)\)\s*$", script.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))
    text = wf.read_text(encoding="utf-8", errors="replace")
    for flag in sorted(flags - {"--dirty", "--help"}):
        if flag not in text:
            out.append(make_static("PRJ-FLAG-001", {"file": ".github/workflows/build-termux-app.yml", "detail": flag}))


def check_default_ids(root: Path, texts: Dict[Path, str], out: List[Finding]) -> None:
    wf_a = root / ".github" / "workflows" / "build-dtp-apk.yml"
    text = texts.get(wf_a)
    if text:
        m = re.search(r"^\s*TERMUX_APP_PACKAGE:\s*(\S+)\s*$", text, re.MULTILINE)
        if m and "${{" not in m.group(1) and app_id_problem_a(m.group(1)):
            line = text[:m.start()].count("\n") + 1
            out.append(make_static("PRJ-ID-001", {"file": ".github/workflows/build-dtp-apk.yml", "line": line, "detail": m.group(1)}))


def check_gradle_official_id(root: Path, out: List[Finding]) -> None:
    """1.6.1: pembanding ID resmi di dtp-app/app/build.gradle harus project.ext.idResmiTermux (com.termux), bukan ID aplikasi sendiri."""
    rel = "dtp-app/app/build.gradle"
    path = root / rel
    if not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    for number, raw in enumerate(text.splitlines(), 1):
        m = re.search(r"idAplikasi\s*(?:==|!=)\s*([^\s)]+)", re.sub(r"//.*", "", raw))
        if m and m.group(1) != "project.ext.idResmiTermux":
            out.append(make_static("PRJ-GRADLE-001", {"file": rel, "line": number, "detail": m.group(1)}, line=number))


def check_git(root: Path, files: List[Path], out: List[Finding]) -> None:
    cfg = root / ".git" / "config"
    if cfg.is_file():
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        for m in re.finditer(r"^\s*url\s*=\s*(\S+)", text, re.MULTILINE):
            url = m.group(1)
            if re.search(r"://[^/\s@:]+:[^/\s@]+@", url) or re.search(r"://[A-Za-z0-9_-]{20,}@", url):
                out.append(make_static("PRJ-GIT-001", {"detail": redact(url)[:120]}))
    for path in files:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size >= BIG_FILE_BYTES:
            out.append(make_static("PRJ-GIT-002", {"file": _rel(root, path), "detail": "%.1f MB" % (size / 1048576.0)}))


# --------------------------------------------------------------------------------------------------
# Titik masuk pemindaian proyek
# --------------------------------------------------------------------------------------------------
def find_effective_root(root: Path, out: List[Finding]) -> Tuple[Path, bool]:
    """Deteksi folder pembungkus. Kembalikan (root_efektif, apakah_proyek_dikenali)."""
    if (root / ".github" / "workflows").is_dir():
        return root, True
    try:
        children = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    except OSError:
        children = []
    for child in children:
        if (child / ".github" / "workflows").is_dir():
            out.append(make_static("PRJ-ROOT-001", {"wrapper": child.name}))
            return child, True
    out.append(make_static("PRJ-ROOT-002", {"root": root.name or str(root)}))
    return root, (root / "scripts").is_dir()


def scan_project(root: Path, run_shellcheck_flag: bool = True) -> Tuple[List[Finding], Dict[str, Any], Path]:
    out: List[Finding] = []
    root, recognised = find_effective_root(Path(root).resolve(), out)
    stats: Dict[str, Any] = {"folder": root.name}
    if not recognised:
        return out, stats, root
    missing = 0
    for rel in REQUIRED:
        if not (root / rel).exists():
            missing += 1
            if missing <= 15:
                out.append(make_static("PRJ-FILE-001", {"file": rel}))
    if missing > 15:
        stats["file_wajib_hilang_tambahan"] = missing - 15
    files = walk_files(root)
    texts: Dict[Path, str] = {}
    for path in files:
        if _is_text_candidate(path):
            text = check_encoding(root, path, out)
            if text is not None:
                texts[path] = text
    sh_files = [p for p in files if p.suffix == ".sh"]
    yaml_files = [p for p in files if p.suffix.lower() in (".yml", ".yaml")]
    patch_files = [p for p in files if p.suffix == ".patch"]
    py_files = [p for p in files if p.suffix == ".py" and "destian_doctor" not in p.parts or p.name == "destian-doctor.py"]
    has_bash = check_shell_syntax(root, sh_files, out)
    if run_shellcheck_flag:
        run_shellcheck(root, [p for p in sh_files if _rel(root, p).startswith(("scripts/", "tests/"))], out)
    check_python_syntax(root, [p for p in files if p.suffix == ".py"], out)
    have_yaml = check_yaml_files(root, yaml_files, texts, out)
    n_patch = check_patches(root, patch_files, texts, out)
    check_profiles(root, out)
    check_version(root, out)
    check_cli_flags(root, out)
    check_default_ids(root, texts, out)
    check_gradle_official_id(root, out)
    check_git(root, files, out)
    stats.update({"berkas_teks": len(texts), "skrip_shell": len(sh_files), "workflow_yaml": len(yaml_files),
                  "patch": n_patch, "bash_tersedia": has_bash, "pyyaml_tersedia": have_yaml})
    return out, stats, root


# --------------------------------------------------------------------------------------------------
# Lingkungan
# --------------------------------------------------------------------------------------------------
def detect_platform(env: Optional[Dict[str, str]] = None) -> str:
    env = os.environ if env is None else env
    if env.get("GITHUB_ACTIONS") == "true":
        return "GitHub Actions"
    if "TERMUX_VERSION" in env or "/com.termux/" in env.get("PREFIX", ""):
        return "Termux"
    if env.get("CLOUD_SHELL") == "true" or "DEVSHELL_PROJECT_ID" in env:
        return "Google Cloud Shell"
    return "Linux/lokal"


def _first_line(cmd: List[str]) -> Optional[str]:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        r = subprocess.run([exe] + cmd[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=8)
        return (r.stdout or "").strip().splitlines()[0][:100] if (r.stdout or "").strip() else ""
    except (OSError, subprocess.SubprocessError):
        return None


def _meminfo() -> Dict[str, int]:
    out: Dict[str, int] = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r"^(MemTotal|MemAvailable):\s+(\d+) kB", line)
                if m:
                    out[m.group(1)] = int(m.group(2)) * 1024
    except OSError:
        pass
    return out


def _gib(n: float) -> str:
    return "%.1f GiB" % (n / 1073741824.0)


def collect_environment(root: Path, include: str = "all") -> Tuple[Dict[str, Any], List[Finding]]:
    """include: all (semua temuan), resources (hanya disk/RAM), none (hanya fakta)."""
    findings: List[Finding] = []
    env = os.environ
    facts: Dict[str, Any] = {"Platform": detect_platform(), "Sistem operasi": platform.platform()[:120],
                             "Python": "%s (%s)" % (sys.version.split()[0], platform.python_implementation()),
                             "Folder project": Path(root).name}
    if sys.version_info < (3, 8):
        findings.append(make_static("PRJ-ENV-002", {"detail": sys.version.split()[0]}, source="lingkungan"))
    bash_v = _first_line(["bash", "--version"])
    facts["Bash"] = bash_v or "tidak ada"
    if bash_v:
        m = re.search(r"version (\d+)\.", bash_v)
        if m and int(m.group(1)) < 4:
            findings.append(make_static("PRJ-ENV-001", {"detail": bash_v}, source="lingkungan"))
    for label, cmd in (("Git", ["git", "--version"]), ("Docker", ["docker", "--version"]), ("curl", ["curl", "--version"])):
        v = _first_line(cmd)
        facts[label] = v if v else "tidak ada"
    for cmd in ("git", "curl", "unzip", "zip", "sha256sum", "awk", "tar", "python3"):
        if not shutil.which(cmd):
            findings.append(make_static("PRJ-ENV-003", {"cmd": cmd, "install": install_hint(cmd)}, source="lingkungan"))
    if not shutil.which("docker"):
        findings.append(make_static("PRJ-ENV-003", {"cmd": "docker", "install": install_hint("docker")}, source="lingkungan",
                                    severity=INFO))
    facts["CPU"] = os.cpu_count() or "?"
    mem = _meminfo()
    if mem.get("MemTotal"):
        facts["RAM total"] = _gib(mem["MemTotal"])
    if mem.get("MemAvailable"):
        facts["RAM tersedia"] = _gib(mem["MemAvailable"])
        if mem["MemAvailable"] < 700 * 1048576:
            findings.append(make_static("PRJ-ENV-005", {"detail": _gib(mem["MemAvailable"])}, source="lingkungan"))
    try:
        du = shutil.disk_usage(str(root))
        facts["Disk bebas"] = "%s dari %s" % (_gib(du.free), _gib(du.total))
        if du.free < 2 * 1073741824:
            findings.append(make_static("PRJ-ENV-004", {"detail": _gib(du.free)}, source="lingkungan"))
    except OSError:
        pass
    for key, label in (("RUNNER_OS", "Runner OS"), ("RUNNER_ARCH", "Runner arsitektur"), ("ImageVersion", "Versi image runner"),
                       ("GITHUB_WORKFLOW", "Workflow"), ("GITHUB_RUN_NUMBER", "Nomor run"), ("GITHUB_REF_NAME", "Branch/tag"),
                       ("GITHUB_RUN_ATTEMPT", "Percobaan run")):
        if env.get(key):
            facts[label] = env[key][:80]
    if env.get("GITHUB_SHA"):
        facts["Commit"] = env["GITHUB_SHA"][:7]
    if include == "resources":
        findings = [f for f in findings if f.rule.id in ("PRJ-ENV-004", "PRJ-ENV-005")]
    elif include != "all":
        findings = []
    return facts, findings


# --------------------------------------------------------------------------------------------------
# Jaringan
# --------------------------------------------------------------------------------------------------
DEFAULT_PROBE_HOSTS = ["github.com", "codeberg.org", "git.kernel.org", "mirrors.kernel.org", "ghcr.io",
                       "repo.maven.apache.org", "dl.google.com", "services.gradle.org", "plugins.gradle.org"]
_HOSTNAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")


def _probe_one(host: str, timeout: float) -> Dict[str, Any]:
    t0 = time.monotonic()
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        return {"host": host, "dns": False, "tcp": False, "ms": None, "detail": "DNS gagal (%s)" % str(exc)[:60]}
    try:
        with socket.create_connection((host, 443), timeout=timeout):
            pass
    except OSError as exc:
        return {"host": host, "dns": True, "tcp": False, "ms": None, "detail": "TCP 443 gagal (%s)" % str(exc)[:60]}
    return {"host": host, "dns": True, "tcp": True, "ms": int((time.monotonic() - t0) * 1000), "detail": "terjangkau"}


def probe_hosts(hosts: Iterable[str], timeout: float = 6.0, log_hosts: Optional[Iterable[str]] = None) -> Tuple[List[Dict[str, Any]], List[Finding]]:
    """Cek DNS + TCP 443. Host yang gagal hanya menjadi ERROR bila juga disebut di log (log_hosts); bila SEMUA gagal,
    satu temuan 'tidak ada koneksi' menggantikan temuan per host."""
    uniq: List[str] = []
    for h in hosts:
        h = (h or "").strip().lower()
        if h and _HOSTNAME.match(h) and h not in uniq:
            uniq.append(h)
    uniq = uniq[:25]
    if not uniq:
        return [], []
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda h: _probe_one(h, timeout), uniq))
    failed = [r for r in rows if not r["tcp"]]
    if len(rows) >= 3 and len(failed) == len(rows):
        return rows, [make_static("PRJ-NET-002", {"count": len(rows)}, source="jaringan")]
    mentioned = {h.lower() for h in (log_hosts or [])}
    findings = [make_static("PRJ-NET-001", {"host": r["host"], "detail": r["detail"]}, source="jaringan",
                            severity=ERROR if r["host"] in mentioned else WARNING) for r in failed]
    return rows, findings
