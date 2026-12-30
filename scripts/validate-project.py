#!/usr/bin/env python3
"""Static checks for the Termux Destian Induk repository (bootstrap kit + app-generator)."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "app-generator"

REQUIRED = [
    ".github/workflows/build-dtp-apk.yml",
    "config/package-profiles/minimal.txt",
    "config/package-profiles/standard.txt",
    "config/package-profiles/developer.txt",
    "config/paket-wajib-inti.txt",
    "config/paket-wajib.txt",
    "config/source-checksum-overrides.txt",
    "config/source-fallbacks.txt",
    "config/source-url-overrides.txt",
    "config/source-mirrors.txt",
    "config/recipe-patches.txt",
    "config/removed-files.txt",
    "config/peta-scripts.txt",
    "scripts/build-bootstrap.sh",
    "scripts/prune-removed-files.sh",
    "scripts/satu-workflow.sh",
    "scripts/publish-apk-branch.sh",
    "scripts/source_url_overrides.py",
    "scripts/source_mirrors.py",
    "scripts/recipe_patches.py",
    "scripts/patch-download-fallback.py",
    "scripts/skip_package.py",
    "scripts/verify-bootstrap.sh",
    "scripts/verify-apk-bootstrap.py",
    "scripts/wait-for-sources.sh",
    "scripts/prepare-android-sdk.sh",
    "tests/test-kit.sh",
    "tests/test-android-sdk.sh",
    "tests/test-app-generator.sh",
    "tests/test-doctor.sh",
    "tests/test-alat-web.sh",
    "tests/test_doctor.py",
    "scripts/destian-doctor.py",
    "scripts/destian_doctor/__init__.py",
    "scripts/destian_doctor/cli.py",
    "scripts/destian_doctor/engine.py",
    "scripts/destian_doctor/report.py",
    "scripts/destian_doctor/rules.py",
    "scripts/destian_doctor/scan.py",
    "docs/ERROR-DETECTOR.md",
    "docs/ERROR-CATALOG.md",
    "README.md",
    "LICENSE",
    "NOTICE.md",
    "VERSION",
    "docs/APP-GENERATOR.md",
    "docs/DTP-APK.md",
    "docs/ALAT-WEB.md",
    "dtp-app/app/src/main/res/raw/dtp_alat.sh",
    "dtp-app/app/src/main/res/raw/dtp_alias.sh",
    "dtp-app/app/src/main/res/raw/dtp_profile.sh",
    "dtp-app/gradlew",
    "dtp-app/app/build.gradle",
    "dtp-app/gradle.properties",
    "dtp-app/app/src/main/cpp/Android.mk",
    "docs/CHANGELOG.md",
    "docs/UPLOAD-FROM-ANDROID.md",
    "app-generator/build-termux.sh",
    "app-generator/scripts/termux_generator_utils.sh",
    "app-generator/scripts/termux_generator_steps.sh",
    "app-generator/scripts/termux_generator_all.sh",
    "app-generator/scripts/build-bootstraps.yml.in",
    "app-generator/f-droid-patches/app-patches",
    "app-generator/f-droid-patches/bootstrap-patches",
    "app-generator/play-store-patches/app-patches",
    "app-generator/play-store-patches/bootstrap-patches",
]
errors = []


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


for rel in REQUIRED:
    target = ROOT / rel
    if not (target.is_file() or target.is_dir()):
        errors.append(f"Required path missing: {rel}")

if errors:
    print("PROJECT VALIDATION FAILED:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)

# --- Skrip bootstrap (dipakai workflow Termux Destian DTP APK Sekali Jalan) ------------------
builder = read("scripts/build-bootstrap.sh")
for marker in (
    "--packages-post-additional",
    "--no-build-unneeded-subpackages",
    "TERMUX_APP__PACKAGE_NAME",
    "--android10",
    "wait_for_sources",
    "NETWORK_FAILURE_PATTERN",
    "TERMUX_BUILD_ATTEMPTS",
    "ensure_builder_image",
    "build_local_builder_image",
    "NDK not pointing at a directory",
    "diagnose_failure",
    "register_failed_hosts",
    "apply_source_mirrors",
    "apply_mirrors_after_failure",
    "apply_recipe_patches",
    "try_skip_failed_package",
    "TERMUX_CONTINUE_ON_ERROR",
    "https://codeberg.org",
):
    if marker not in builder:
        errors.append(f"Build script marker missing: {marker}")

# --- Peta scripts/ bersarang (dipakai workflow untuk merakit ulang hasil sinkron Drive) ----------
_nested = sorted(
    p.relative_to(ROOT).as_posix()
    for top in ("app-generator", "dtp-app")
    for p in (ROOT / top).rglob("*")
    if p.is_file() and "scripts" in p.relative_to(ROOT).parts[1:-1] and "__pycache__" not in p.parts
)
_peta = read("config/peta-scripts.txt").splitlines()
for _p in sorted(set(_nested) - set(_peta)):
    errors.append(f"config/peta-scripts.txt belum memuat {_p}")
for _p in sorted(set(_peta) - set(_nested)):
    errors.append(f"config/peta-scripts.txt memuat berkas yang tidak ada: {_p}")
# Sinkron Drive menggabungkan semua scripts/ ke root: dua berkas dengan sisa jalur sama akan saling menimpa.
_tails = {p.relative_to(ROOT / "scripts").as_posix() for p in (ROOT / "scripts").rglob("*") if p.is_file() and "__pycache__" not in p.parts}
for _p in _peta:
    if "/scripts/" not in _p:
        continue
    _tail = _p.split("/scripts/", 1)[1]
    if _tail in _tails:
        errors.append(f"Nama skrip bentrok setelah digabung sinkron: scripts/{_tail} ({_p})")
    _tails.add(_tail)

# --- ATURAN 1 MUTLAK: hanya satu workflow, tidak ada folder .github lain -------------------------
_wf_dir = ROOT / ".github" / "workflows"
for _f in sorted(_wf_dir.iterdir()) if _wf_dir.is_dir() else []:
    if _f.name != "build-dtp-apk.yml":
        errors.append(f"Aturan 1 mutlak dilanggar: workflow lain ada di {_f.relative_to(ROOT)}")
for _extra in (".github/dependabot.yml", ".github/dependabot.yaml", ".github/actions"):
    if (ROOT / _extra).exists():
        errors.append(f"Aturan 1 mutlak dilanggar: {_extra} harus dihapus")
for _gh in ROOT.rglob(".github"):
    if _gh != ROOT / ".github" and _gh.is_dir():
        errors.append(f"Aturan 1 mutlak dilanggar: folder .github bersarang di {_gh.relative_to(ROOT)}")
if not (ROOT / "ATURAN-1-MUTLAK.txt").is_file():
    errors.append("ATURAN-1-MUTLAK.txt tidak ada")

# --- Workflow gabungan: bootstrap + APK TERMUX DTP sekali jalan --------------------------------
dtp_workflow = read(".github/workflows/build-dtp-apk.yml")
for marker in (
    "TERMUX_APP_PACKAGE: com.destian.termux",
    "actions/checkout@v7",
    "actions/upload-artifact@v7",
    "workflow_dispatch:",
    "persist-credentials: false",
    "scripts/build-bootstrap.sh",
    "scripts/verify-bootstrap.sh",
    "scripts/prepare-android-sdk.sh",
    "scripts/prune-removed-files.sh",
    "scripts/publish-apk-branch.sh",
    "working-directory: dtp-app",
    "assembleRelease",
    "apk/release",
    "TERMUX_MINIFY",
    "dtp-app/app/src/main/cpp/bootstrap-",
    "reuse_bootstrap_run_id",
    "name: dtp-bootstrap",
    "scripts/destian-doctor.py",
    "termux-destian-diagnosis-",
    "continue-on-error: true",
    "scripts/verify-apk-bootstrap.py",
    "scripts/kumpulkan-log.sh",
    "log-mentah-",
    "--id com.destian.termux",
    "EXPECTED_APP_PACKAGE",
):
    if marker not in dtp_workflow:
        errors.append(f"Workflow marker missing (build-dtp-apk.yml): {marker}")

# Penghapus berkas sisa versi lama (1.5.3) harus berjalan sebelum bootstrap dan Gradle membaca pohon kerja.
prune_at = dtp_workflow.find("scripts/prune-removed-files.sh")
for later in ("name: Build bootstrap archives", "name: Build APK with Gradle"):
    later_at = dtp_workflow.find(later)
    if prune_at < 0 or later_at < 0 or prune_at > later_at:
        errors.append(f"build-dtp-apk.yml: scripts/prune-removed-files.sh harus dipanggil sebelum '{later}'")

# v1.6.3: APK harus diunggah SEBELUM paket repo dibangun, dan bootstrap disimpan ke cache SEBELUM Gradle.
for first, later in (
    ("name: Upload APK", "name: Build apt repo packages"),
    ("name: Save bootstrap to cache", "name: Build APK with Gradle"),
):
    first_at, later_at = dtp_workflow.find(first), dtp_workflow.find(later)
    if first_at < 0 or later_at < 0 or first_at > later_at:
        errors.append(f"build-dtp-apk.yml: '{first}' harus ada sebelum '{later}'")
if "TERMUX_REPO_PHASE: later" not in dtp_workflow:
    errors.append("build-dtp-apk.yml: TERMUX_REPO_PHASE: later wajib ada agar paket repo tidak menahan APK")

# config/removed-files.txt: jalur persis di bawah dtp-app/ (aturan yang sama dengan scripts/prune-removed-files.sh).
for number, raw in enumerate(read("config/removed-files.txt").splitlines(), 1):
    entry = raw.split("#", 1)[0].strip()
    if not entry:
        continue
    if (not entry.startswith("dtp-app/") or entry.endswith("/") or "\\" in entry
            or any(ch in entry for ch in "*?[]") or any(part in ("", ".", "..") for part in entry.split("/"))):
        errors.append(f"config/removed-files.txt baris {number}: jalur tidak sah: {entry!r}")
    elif (ROOT / entry).exists():
        errors.append(f"config/removed-files.txt baris {number}: {entry} masih dikirim oleh kit; berkas itu akan terhapus dari repo saat build")

# ID aplikasi di source app harus sama dengan ID bootstrap.
dtp_gradle = read("dtp-app/app/build.gradle")
if 'ext.idAplikasi = "com.destian.termux"' not in dtp_gradle:
    errors.append("dtp-app/app/build.gradle: ext.idAplikasi harus com.destian.termux (sama dengan bootstrap)")

# --- Pembanding ID resmi di Gradle (1.6.1) -----------------------------------------------------
# Pada kit 1.6.0 penggantian massal com.termux -> com.destian.termux ikut mengubah PEMBANDING ID resmi di downloadBootstrap
# dan clean. Akibatnya Gradle menghapus bootstrap buatan sendiri lalu menimpanya dengan bootstrap resmi (prefix com.termux),
# dan app gagal jalan: exec(".../usr/bin/login"): No such file or directory.
if 'ext.idResmiTermux = "com.termux"' not in dtp_gradle:
    errors.append('dtp-app/app/build.gradle: ext.idResmiTermux harus "com.termux" (ID RESMI Termux sebagai pembanding, bukan ID aplikasi ini)')
gradle_code = "\n".join(re.sub(r"//.*", "", line) for line in dtp_gradle.splitlines())
id_comparisons = re.findall(r"idAplikasi\s*(?:==|!=)\s*([^\s)]+)", gradle_code)
if len(id_comparisons) != 2:
    errors.append(f"dtp-app/app/build.gradle: diharapkan 2 pembanding idAplikasi (downloadBootstrap dan clean), ditemukan {len(id_comparisons)}")
for rhs in id_comparisons:
    if rhs != "project.ext.idResmiTermux":
        errors.append(
            f"dtp-app/app/build.gradle: idAplikasi dibandingkan dengan {rhs}; harus project.ext.idResmiTermux. "
            "Membandingkan dengan com.destian.termux membuat Gradle menimpa bootstrap buatan sendiri dengan bootstrap resmi."
        )

# --- Nama package lama (com.termux) di source app harus 0 (1.6.1) -------------------------------
# Satu-satunya sisa yang sah: kelas milik pustaka pihak ketiga termux-am-library (paket Java-nya com.termux.am, bukan milik app ini)
# dan koordinat Maven-nya. ID RESMI sebagai pembanding hanya di ext.idResmiTermux.
# (?<![\w.-]) mengecualikan host seperti github.com/termux/...; URL lengkap dibuang dari baris sebelum diperiksa
# (komentar sering menaut ke jalur upstream, mis. .../src/main/java/com/termux/am/Am.java).
OLD_PKG = re.compile(r"(?<![\w.-])com[._/]termux|Java_com_termux")
SOURCE_SUFFIXES = {".java", ".kt", ".xml", ".c", ".cpp", ".h", ".mk", ".s", ".pro", ".sh", ".properties", ".txt", ".json", ".cmake"}
ALLOWED_SOURCE_LINES = {"import com.termux.am.Am;"}
for base in ("dtp-app/app/src", "dtp-app/terminal-emulator/src", "dtp-app/terminal-view/src", "dtp-app/termux-shared/src"):
    for path in sorted((ROOT / base).rglob("*")):
        rel = path.relative_to(ROOT).as_posix()
        if path.is_dir():
            if path.name == "termux" and path.parent.name == "com":
                errors.append(f"{rel}: folder paket lama com/termux masih ada; paket Java harus com/destian/termux")
            continue
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if OLD_PKG.search(re.sub(r"https?://\S+", "", line)) and line.strip() not in ALLOWED_SOURCE_LINES:
                errors.append(f"{rel}:{number}: masih memuat nama package lama com.termux (harus com.destian.termux): {line.strip()[:100]}")
for gradle_file in sorted((ROOT / "dtp-app").glob("*.gradle")) + sorted((ROOT / "dtp-app").glob("*/build.gradle")) + [ROOT / "dtp-app/gradle.properties"]:
    for number, line in enumerate(gradle_file.read_text(encoding="utf-8").splitlines(), 1):
        code = re.sub(r"//.*", "", line)
        if OLD_PKG.search(code) and "com.termux:termux-am-library" not in code and 'ext.idResmiTermux = "com.termux"' not in code:
            errors.append(f"{gradle_file.relative_to(ROOT).as_posix()}:{number}: masih memuat nama package lama com.termux: {code.strip()[:100]}")

# --- Konsistensi paket Java (1.6.1) --------------------------------------------------------------
# Penggantian nama paket di kit 1.6.0 (221 berkas) belum pernah dikompilasi Gradle sebelum 1.6.1. Pemeriksaan statis ini menangkap
# kesalahan rename yang paling umum tanpa Gradle: deklarasi package tidak sama dengan foldernya, dan import ke kelas yang tidak ada.
JAVA_MODULES = ("app", "terminal-emulator", "terminal-view", "termux-shared")
java_classes, java_packages, java_namespaces = set(), set(), set()
java_sources = []
for module in JAVA_MODULES:
    ns_match = re.search(r"namespace\s*=?\s*[\"']([\w.]+)[\"']", read(f"dtp-app/{module}/build.gradle"))
    if ns_match:
        java_namespaces.add(ns_match.group(1))
    java_sources += sorted((ROOT / "dtp-app" / module / "src").rglob("*.java"))
for path in java_sources:
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    pkg_match = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.M)
    if not pkg_match:
        errors.append(f"{rel}: deklarasi package tidak ada")
        continue
    folders = path.parent.parts
    expected_pkg = ".".join(folders[folders.index("java") + 1:]) if "java" in folders else None
    if pkg_match.group(1) != expected_pkg:
        errors.append(f"{rel}: package {pkg_match.group(1)} tidak sama dengan folder ({expected_pkg})")
    java_packages.add(pkg_match.group(1))
    java_classes.add(f"{pkg_match.group(1)}.{path.stem}")
for ns in java_namespaces:
    java_classes.update((f"{ns}.R", f"{ns}.BuildConfig"))

def java_import_resolves(imported):
    parts = imported.split(".")
    return any(".".join(parts[:k]) in java_classes for k in range(len(parts), 0, -1))

for path in java_sources:
    rel = path.relative_to(ROOT).as_posix()
    for match in re.finditer(r"^\s*import\s+(?:static\s+)?([\w.]+?)(\.\*)?\s*;", path.read_text(encoding="utf-8", errors="replace"), re.M):
        imported = match.group(1)
        if not imported.startswith("com.destian.termux"):
            continue
        if not (java_import_resolves(imported) or (match.group(2) and imported in java_packages)):
            errors.append(f"{rel}: import {imported} tidak menunjuk kelas yang ada di proyek")

# --- Tambalan upstream dan gerbang bootstrap terpasang (1.6.1) ----------------------------------
patch_py = read("scripts/patch-destian-upstream.py")
for marker in ("patch_libunbound_swig(root)", 'SWIG_PIN = "swig~=4.3.0"', "SWIG_HOOK_MARK", "patch_literal_prefix(root)", "LITERAL_PREFIX_RE"):
    if marker not in patch_py:
        errors.append(f"scripts/patch-destian-upstream.py: tambalan libunbound/SWIG tidak lengkap, penanda hilang: {marker}")
verify_sh = read("scripts/verify-bootstrap.sh")
for marker in ("EXPECTED_APP_PACKAGE", "bin/login", "[VERIFY ERROR] berkas inti masih menyebut /data/data/com.termux/"):
    if marker not in verify_sh:
        errors.append(f"scripts/verify-bootstrap.sh: gerbang prefix bootstrap tidak lengkap, penanda hilang: {marker}")

# Backtick tanpa escape di dalam echo "..." akan dieksekusi shell sebagai perintah.
for name, text in (("build-dtp-apk.yml", dtp_workflow),):
    for number, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if stripped.startswith('echo "') and re.search(r"(?<!\\)`", stripped):
            errors.append(
                f"Backtick tanpa escape di dalam echo \"...\" pada {name} baris {number}; "
                "shell akan mengeksekusinya sebagai perintah"
            )

# --- Profil paket -----------------------------------------------------------------------------
if "7zip" not in read("config/package-profiles/standard.txt"):
    errors.append("The standard package profile must include 7zip")

# Check profile package tokens for accidental whitespace/comma formatting issues.
for profile in (ROOT / "config/package-profiles").glob("*.txt"):
    for number, raw in enumerate(profile.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        for token in re.split(r"[\s,]+", line):
            if not re.fullmatch(r"[A-Za-z0-9+_.-]+", token):
                errors.append(f"Invalid package token {token!r} at {profile.name}:{number}")

# --- Paket wajib (1.6.8) ----------------------------------------------------------------------
def read_package_tokens(name):
    tokens = []
    for number, raw in enumerate(read(name).splitlines(), 1):
        line = raw.split("#", 1)[0].replace(",", " ").strip()
        for token in line.split():
            if not re.fullmatch(r"[A-Za-z0-9+_.-]+", token):
                errors.append(f"Invalid package token {token!r} at {name}:{number}")
            tokens.append(token)
    return tokens


mandatory_core = read_package_tokens("config/paket-wajib-inti.txt")
mandatory_rest = read_package_tokens("config/paket-wajib.txt")
if not mandatory_core:
    errors.append("config/paket-wajib-inti.txt tidak boleh kosong")
for needed in ("python", "openssh"):
    if needed not in mandatory_core:
        errors.append(f"config/paket-wajib-inti.txt harus memuat {needed}")
for name, tokens in (("paket-wajib-inti.txt", mandatory_core), ("paket-wajib.txt", mandatory_rest)):
    duplicates = sorted({x for x in tokens if tokens.count(x) > 1})
    if duplicates:
        errors.append(f"config/{name} memuat paket ganda: {', '.join(duplicates)}")
# 1.6.17: build-bootstrap.sh menyimpan salinan bawaan dua daftar ini untuk memulihkan berkas yang hilang dari repo.
# Salinan yang melenceng dari config/ = bootstrap diam-diam berbeda saat pemulihan terjadi, jadi dijaga di sini.
_bootstrap_text = read("scripts/build-bootstrap.sh")
for _arr, _expected in (("DEFAULT_MANDATORY_CORE", mandatory_core), ("DEFAULT_MANDATORY_REST", mandatory_rest)):
    _m = re.search(rf"^{_arr}=\(\n(.*?)\n\)$", _bootstrap_text, re.S | re.M)
    if not _m:
        errors.append(f"scripts/build-bootstrap.sh: array {_arr} tidak ditemukan")
        continue
    _got = [t for ln in _m.group(1).splitlines() for t in ln.split("#", 1)[0].split()]
    if _got != _expected:
        errors.append(
            f"scripts/build-bootstrap.sh: {_arr} tidak sama dengan config/ (salinan bawaan melenceng). "
            f"Hanya di salinan: {sorted(set(_got) - set(_expected))}; hanya di config: {sorted(set(_expected) - set(_got))}"
        )
overlap = sorted(set(mandatory_core) & set(mandatory_rest))
if overlap:
    errors.append(f"Paket ada di daftar inti DAN daftar wajib (pilih salah satu): {', '.join(overlap)}")
# Batas 100 paket per build berlaku untuk gabungan semua daftar (profil developer + wajib + 7zip), dengan sisa untuk input.
combined = set(mandatory_core) | set(mandatory_rest) | {"7zip"}
for profile in (ROOT / "config/package-profiles").glob("*.txt"):
    for raw in profile.read_text(encoding="utf-8").splitlines():
        combined |= {x for x in raw.split("#", 1)[0].replace(",", " ").split() if x}
if len(combined) > 90:
    errors.append(f"Paket wajib + profil = {len(combined)} (maksimum 90, sisanya untuk input additional_packages; batas build 100)")
for heavy in ("clang", "rust", "nodejs", "nodejs-lts", "golang", "openjdk-17", "openjdk-21", "ffmpeg", "imagemagick", "libllvm"):
    if heavy in mandatory_core or heavy in mandatory_rest:
        errors.append(f"{heavy} terlalu berat untuk daftar wajib (bisa melewati batas 360 menit dan menghilangkan seluruh build); pasang lewat additional_packages")
if "config/paket-wajib-inti.txt" not in dtp_workflow or "config/paket-wajib.txt" not in dtp_workflow:
    errors.append("build-dtp-apk.yml: hashFiles kunci cache bootstrap harus memuat config/paket-wajib-inti.txt dan config/paket-wajib.txt (bila tidak, daftar wajib berubah tetapi cache lama dipakai)")

# --- Integritas file patch (jumlah baris tiap hunk cocok dengan headernya) --------------------
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def check_patch(path):
    lines = path.read_text(encoding="utf-8", errors="surrogateescape").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    problems = []
    hunks = 0
    i = 0
    while i < len(lines):
        match = HUNK.match(lines[i])
        if not match:
            i += 1
            continue
        hunks += 1
        old_expected = int(match.group(2)) if match.group(2) is not None else 1
        new_expected = int(match.group(4)) if match.group(4) is not None else 1
        start = i + 1
        i += 1
        old_seen = new_seen = 0
        while i < len(lines) and (old_seen < old_expected or new_seen < new_expected):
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
        if old_seen != old_expected or new_seen != new_expected:
            problems.append(
                f"hunk pada baris {start}: header -{old_expected} +{new_expected}, isi -{old_seen} +{new_seen}"
            )
    if hunks == 0:
        problems.append("tidak ada hunk")
    return problems


patches = sorted(GEN.rglob("*.patch"))
if not patches:
    errors.append("Tidak ada file .patch di app-generator")
for patch in patches:
    for problem in check_patch(patch):
        errors.append(f"Patch rusak {patch.relative_to(ROOT)}: {problem}")

# --- Versi ------------------------------------------------------------------------------------
version = read("VERSION").strip()
if not re.fullmatch(r"\d+\.\d+\.\d+", version):
    errors.append(f"VERSION tidak valid: {version!r}")
heading = re.search(r"^## (\d+\.\d+\.\d+)(?:\s.*)?$", read("docs/CHANGELOG.md"), re.MULTILINE)
if not heading:
    errors.append("docs/CHANGELOG.md tidak memiliki heading versi")
elif heading.group(1) != version:
    errors.append(f"VERSION ({version}) tidak sama dengan entri teratas CHANGELOG ({heading.group(1)})")

if errors:
    print("PROJECT VALIDATION FAILED:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)

print("Project structure and static configuration checks passed.")
