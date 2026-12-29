#!/usr/bin/env python3
"""Tes Destian Doctor. Tanpa jaringan, tanpa Docker, tanpa kompilasi.

Jalankan:  bash tests/test-doctor.sh   atau   python3 -m unittest discover -s tests -p 'test_doctor.py'
"""
import contextlib
import gzip
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
FIX = ROOT / "tests" / "fixtures" / "doctor"
CLI = ROOT / "scripts" / "destian-doctor.py"

from destian_doctor import cli, engine, report, rules as R, scan, sources  # noqa: E402

try:
    import yaml  # type: ignore  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False

FAST = os.environ.get("DESTIAN_FAST_TESTS") == "1"


# ------------------------------------------------------------------------------------------------
# Pembantu
# ------------------------------------------------------------------------------------------------
def analyze_text(text, name="build.log", **kw):
    a = engine.Analyzer(ROOT)
    a.feed(name, io.StringIO(text))
    return engine.build_result(root=ROOT, mode="analyze", analyzer=a, **kw), a


def analyze_fixture(name, **kw):
    return analyze_text((FIX / name).read_text(encoding="utf-8"), name=name, **kw)[0]


def by_rule(result, rule_id):
    return [d for d in result["findings"] if d["rule"] == rule_id]


def primary(result):
    return next((d for d in result["findings"] if d["id"] == result["primary"]), None)


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "IN_", "TERMUX_", "RUNNER_", "CLOUD_SHELL", "DEVSHELL_", "DESTIAN_"))}
    env.update(extra)
    return env


def run_cli(*args, env=None, stdin=None):
    return subprocess.run([sys.executable, str(CLI)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          input=stdin, universal_newlines=True, env=env or clean_env(), cwd=str(ROOT), timeout=300)


def copy_project(dest):
    shutil.copytree(str(ROOT), str(dest), ignore=shutil.ignore_patterns(".git", ".work", "dist", "diagnosis", "__pycache__"))
    return Path(dest)


def scan_result(root, **kw):
    findings, stats, eff = scan.scan_project(root, run_shellcheck_flag=False)
    return engine.build_result(root=eff, mode="scan", analyzer=None, static=findings, **kw)


# ------------------------------------------------------------------------------------------------
class RuleCatalogTests(unittest.TestCase):
    def test_ids_unique_and_well_formed(self):
        ids = [r.id for r in R.ALL_RULES]
        self.assertEqual(len(ids), len(set(ids)))
        for rid in ids:
            self.assertRegex(rid, r"^[A-Z]{2,4}-[A-Z]*-?\d{3}$")
        self.assertGreaterEqual(len(R.MATCH_RULES), 120)

    def test_every_rule_has_cause_and_fixes(self):
        for r in R.ALL_RULES:
            with self.subTest(rule=r.id):
                self.assertTrue(r.title and r.cause and r.fixes)
                self.assertIn(r.severity, ("error", "warning", "info"))
                self.assertIn(r.confidence, ("tinggi", "sedang", "rendah"))

    def test_every_sample_is_detected_by_the_engine_as_its_own_rule(self):
        for rule in R.MATCH_RULES:
            with self.subTest(rule=rule.id):
                self.assertTrue(rule.sample, "aturan %s belum punya sample" % rule.id)
                _, analyzer = analyze_text(rule.sample)
                self.assertTrue(analyzer.findings, "sample %s tidak menghasilkan temuan" % rule.id)
                self.assertEqual(analyzer.findings[0].rule.id, rule.id)

    def test_no_unanchored_rules(self):
        self.assertEqual([r.id for r in R.UNANCHORED], [])

    def test_fast_path_equals_slow_path(self):
        corpus = [line for r in R.MATCH_RULES for line in r.sample.splitlines()]
        for path in sorted(FIX.glob("*.log")):
            corpus += [engine.normalize(x) for x in path.read_text(encoding="utf-8").splitlines()]
        corpus += ["", "x", "Killed", "e: foo", "w: bar", "E: Unable to locate package x", "fatal: x", "ERROR: x",
                   "a.java:1: error: x", "Error: x", "    error: indented", "HTTP/1.1 404 Not Found", "status code 503"]
        for line in corpus:
            fast = R.first_match(line[:2000], line[:2000].lower())
            slow = R.slow_first_match(line[:2000])
            self.assertEqual(fast[0].id if fast else None, slow[0].id if slow else None, "beda hasil untuk: %r" % line)

    def test_placeholders_are_resolvable(self):
        ph = re.compile(r"\{([a-z_][a-z0-9_]*)(?:\|[^{}]*)?\}")
        ctx_keys = {"attempt", "attempts_max", "package", "arch", "patch", "patched_file", "gradle_task", "docker_step",
                    "step", "phase", "segment", "next", "count"}
        for rule in R.MATCH_RULES:
            names = set()
            for p in rule.patterns:
                names |= set(re.compile(p).groupindex)
            line = rule.sample.splitlines()[0]
            hit = rule.match(line)
            groups = {k: (v or "") for k, v in hit.groupdict().items()}
            if rule.refine:
                occ = SimpleNamespace(after=[(2, "  - https://codeberg.org")], ctx={"patch": "p", "patched_file": "f"}, text=line)
                names |= set(((rule.refine(groups, line, occ) or {}).get("groups") or {}).keys())
            for text in [rule.title, rule.cause] + list(rule.fixes):
                for m in ph.finditer(text):
                    self.assertIn(m.group(1), names | ctx_keys, "%s memakai {%s} yang tidak pernah terisi" % (rule.id, m.group(1)))
        static_keys = {"file", "line", "col", "detail", "code", "count", "wrapper", "root", "cmd", "install", "host", "field",
                       "value", "source"}
        for rule in R.STATIC_RULES:
            for text in [rule.title, rule.cause] + list(rule.fixes):
                for m in ph.finditer(text):
                    self.assertIn(m.group(1), static_keys, "%s memakai {%s}" % (rule.id, m.group(1)))

    def test_catalog_document_is_in_sync(self):
        doc = (ROOT / "docs" / "ERROR-CATALOG.md").read_text(encoding="utf-8")
        self.assertEqual(doc, cli.catalog_markdown(), "Perbarui: python3 scripts/destian-doctor.py rules --markdown > docs/ERROR-CATALOG.md")

    def test_anchor_extraction_is_conservative(self):
        from destian_doctor.anchors import anchors_per_pattern
        self.assertEqual(anchors_per_pattern([r"(?P<x>\d+)"], 0), [None])
        self.assertEqual(anchors_per_pattern([r"a|b"], 0), [None])
        got = anchors_per_pattern([r"foo(?:bar)?baz qux"], re.I)[0]
        self.assertIn("baz qux", got)
        self.assertEqual(anchors_per_pattern([r"(?:abc|abd)xyz!"], 0)[0], ("xyz!",))


# ------------------------------------------------------------------------------------------------
class EngineTests(unittest.TestCase):
    def test_dns_is_primary_with_stage_and_symptoms(self):
        log = "\n".join([
            "[2026-11-18 07:49:00 UTC] Build percobaan 1 dari 2...",
            "termux - building bash for arch aarch64...",
            "curl: (6) Could not resolve host: codeberg.org",
            "Failed to download https://codeberg.org/x/y.tar.gz",
            "Failed to build package 'bash' for arch 'aarch64'",
            "[ERROR] Build gagal setelah 2 percobaan. Cari 'Failed to build package'",
            "##[error]Process completed with exit code 1.",
        ])
        r, _ = analyze_text(log, job_status="failure")
        p = primary(r)
        self.assertEqual(p["rule"], "NET-001")
        self.assertEqual(p["where"]["line"], 3)
        self.assertEqual(p["where"]["stage"]["paket"], "bash")
        self.assertEqual(p["where"]["stage"]["arsitektur"], "aarch64")
        self.assertEqual(p["where"]["stage"]["percobaan build"], "1 dari 2")
        self.assertIn("codeberg.org", p["cause"])
        roles = {d["rule"]: d["role"] for d in r["findings"]}
        for symptom in ("DTP-021", "DTP-020", "SYS-003"):
            self.assertEqual(roles[symptom], "symptom")
        self.assertEqual(r["verdict"]["status"], "gagal")
        self.assertEqual(r["fix_plan"][0]["from"], [p["id"]])

    def test_duplicates_are_collapsed_with_count(self):
        r, _ = analyze_text("curl: (6) Could not resolve host: codeberg.org\n" * 500)
        f = by_rule(r, "NET-001")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["count"], 500)
        self.assertEqual(len(f[0]["where"]["lines"]), 50)
        self.assertEqual(len(f[0]["occurrences"]), 3)

    def test_distinct_findings_are_capped_and_counted_as_overflow(self):
        log = "\n".join("curl: (6) Could not resolve host: h%d.example" % i for i in range(100))
        r, _ = analyze_text(log)
        self.assertEqual(len(by_rule(r, "NET-001")), 15)
        self.assertEqual(r["overflow"]["NET-001"], 85)

    def test_timestamps_ansi_and_buildkit_prefixes_are_normalized(self):
        log = ("2026-11-18T07:49:12.1234567Z \x1b[31;1mcurl: (6) Could not resolve host: codeberg.org\x1b[0m\n"
               "#5 12.3 E: Unable to locate package libfoo-dev\n")
        r, _ = analyze_text(log)
        self.assertEqual(by_rule(r, "NET-001")[0]["message"], "curl: (6) Could not resolve host: codeberg.org")
        self.assertEqual(by_rule(r, "APT-001")[0]["message"], "E: Unable to locate package libfoo-dev")

    def test_patch_context_and_code_location(self):
        r = analyze_fixture("patch-fail.log")
        p = primary(r)
        self.assertEqual(p["rule"], "PAT-001")
        self.assertEqual(p["where"]["stage"]["patch"], "f-droid-patches/app-patches/local-maven.patch")
        self.assertEqual(p["where"]["code"]["file"], "termux-app/app/build.gradle")
        self.assertEqual(p["where"]["code"]["line"], 41)
        self.assertIn("local-maven.patch", p["cause"])
        self.assertEqual(by_rule(r, "PAT-006")[0]["severity"], "warning")

    def test_gradle_failure_pinpoints_java_file_and_task(self):
        r = analyze_fixture("gha-gradle-fail.log")
        p = primary(r)
        self.assertEqual(p["rule"], "GRD-008")
        self.assertEqual(p["where"]["code"]["file"], "app/src/main/java/com/destian/termux/app/TermuxActivity.java")
        self.assertEqual(p["where"]["code"]["line"], 123)
        self.assertEqual(p["where"]["stage"]["task Gradle"], ":app:compileDebugJavaWithJavac")
        self.assertTrue(any("replace_termux_name" in f for f in p["fixes"]))
        wrong = by_rule(r, "GRD-020")[0]
        self.assertIn("Execution failed for task", wrong["cause"])
        self.assertEqual(len(by_rule(r, "GRD-021")), 1)

    def test_gradle_null_to_integer_names_reason_and_location(self):
        # Kutipan NYATA gradle.log run 7 (7 Des 2026): `targetSdkVersion (...).toString().toInteger()` di app/build.gradle baris 92.
        r = analyze_fixture("gha-gradle-null-sdk.log")
        p = primary(r)
        self.assertEqual(p["rule"], "GRD-024")
        self.assertTrue(any("targetSdkVersion targetSdkDipakai" in f for f in p["fixes"]))
        loc = by_rule(r, "GRD-016")[0]
        self.assertEqual(loc["where"]["code"]["file"], "dtp-app/app/build.gradle")
        self.assertEqual(loc["where"]["code"]["line"], 92)

    def test_sdk_removed_by_runner_cleanup_is_explained_by_the_kit_not_the_image(self):
        # Kutipan NYATA run 9 (6 Des 2026): free_runner_space menghapus SDK runner, Gradle gagal "SDK location not found".
        r = analyze_fixture("gha-sdk-removed-run9.log")
        p = primary(r)
        self.assertEqual(p["rule"], "GRD-003")
        fixes = " ".join(p["fixes"])
        self.assertIn("free_runner_space", fixes)
        self.assertIn("prepare-android-sdk.sh", fixes)
        self.assertNotIn("image builder tidak cocok", fixes)

    def test_sdk_preparation_failure_has_its_own_rule(self):
        line = ("[2026-12-06 07:57:41 UTC] [ERROR] Android SDK tidak bisa disiapkan: cmdline-tools tidak bisa diunduh "
                "dari dl.google.com (sudah mencoba 3 sumber).")
        r, _ = analyze_text(line)
        d = by_rule(r, "DTP-029")
        self.assertEqual(len(d), 1)
        self.assertIn("cmdline-tools tidak bisa diunduh", d[0]["cause"])
        self.assertTrue(any("reuse_bootstrap_run_id" in f for f in d[0]["fixes"]))

    def test_location_only_rule_is_still_primary_when_nothing_explains_it(self):
        text = ("FAILURE: Build failed with an exception.\n\n* Where:\n"
                "Build file '/w/dtp-app/app/build.gradle' line: 7\n\n* What went wrong:\nSomething odd.\n")
        r, _ = analyze_text(text)
        self.assertEqual(primary(r)["rule"], "GRD-016")

    def test_docker_build_failure_has_image_step(self):
        r = analyze_fixture("docker-build.log")
        self.assertEqual(primary(r)["rule"], "APT-003")
        self.assertIn("apt-get update", primary(r)["where"]["stage"]["langkah image Docker"])

    def test_git_push_workflow_scope(self):
        r = analyze_fixture("git-push.log")
        self.assertEqual(primary(r)["rule"], "GIT-001")
        self.assertIn(".github/workflows/termux-generator.yml", primary(r)["cause"])
        self.assertTrue(any("workflow" in f and "scope" not in f.lower() or "Workflows" in f for f in primary(r)["fixes"]))

    def test_benign_log_has_no_findings(self):
        r = analyze_fixture("benign.log")
        self.assertEqual(r["verdict"]["counts"], {"error": 0, "warning": 0, "info": 0}, [d["rule"] for d in r["findings"]])
        self.assertEqual(r["verdict"]["status"], "bersih")

    def test_last_segment_wins_when_build_is_repeated(self):
        log = "\n".join(["[2026-11-18 07:00:00 UTC] Build percobaan 1 dari 1...", "ERROR: NDK not pointing at a directory!",
                         "[2026-11-18 07:10:00 UTC] Build percobaan 1 dari 1...", "curl: (6) Could not resolve host: codeberg.org"])
        r, _ = analyze_text(log, job_status="failure")
        self.assertEqual(primary(r)["rule"], "NET-001")
        ndk = by_rule(r, "DTP-002")[0]
        self.assertEqual((ndk["severity"], ndk["recovered"]), ("warning", True))
        self.assertIn("sebelumnya", ndk["recovered_note"])

    def test_same_error_in_every_segment_is_not_demoted(self):
        log = "\n".join(["[2026-11-18 07:00:00 UTC] Build percobaan 1 dari 2...", "ERROR: NDK not pointing at a directory!",
                         "[2026-11-18 07:10:00 UTC] Build percobaan 2 dari 2...", "ERROR: NDK not pointing at a directory!"])
        r, _ = analyze_text(log, job_status="failure")
        self.assertEqual(primary(r)["rule"], "DTP-002")
        self.assertEqual(primary(r)["count"], 2)

    def test_errors_become_recovered_warnings_when_job_succeeded(self):
        log = "curl: (6) Could not resolve host: codeberg.org\nBuild berhasil dan hasil lolos verifikasi.\n"
        for kw in ({}, {"job_status": "success"}):
            r, _ = analyze_text(log, **kw)
            f = by_rule(r, "NET-001")[0]
            self.assertEqual((f["severity"], f["recovered"]), ("warning", True))
            self.assertEqual(r["verdict"]["status"], "peringatan")
            self.assertIsNone(r["primary"])

    def test_failed_job_without_known_pattern_reports_unknown_cause(self):
        r, _ = analyze_text("hello\nworld\n", job_status="failure", steps=[("Build bootstrap archives", "failure")])
        p = primary(r)
        self.assertEqual(p["rule"], "PRJ-UNK-001")
        self.assertIn("Build bootstrap archives", p["cause"])

    def test_exit_code_only_failure_is_flagged_as_symptom_only(self):
        r, _ = analyze_text("##[error]Process completed with exit code 1.\n", job_status="failure")
        self.assertEqual(by_rule(r, "SYS-003")[0]["role"], "symptom")
        self.assertEqual(primary(r)["rule"], "PRJ-UNK-001")
        self.assertIn("akibat", primary(r)["cause"])

    def test_exit_code_137_and_143_are_root_causes(self):
        for code, word in (("137", "memori"), ("143", "runner")):
            r, _ = analyze_text("##[error]Process completed with exit code %s.\n" % code, job_status="failure")
            d = by_rule(r, "SYS-003")[0]
            self.assertEqual(d["role"], "root")
            self.assertIn(code, d["title"])
            self.assertIn(word, d["cause"])

    def test_python_traceback_gets_project_location_and_snippet(self):
        log = ("Traceback (most recent call last):\n"
               '  File "%s/scripts/validate-project.py", line 5, in <module>\n'
               "    import yaml\n"
               "ModuleNotFoundError: No module named 'yaml'\n") % ROOT
        r, _ = analyze_text(log)
        d = by_rule(r, "PY-002")[0]
        self.assertEqual(d["where"]["code"]["file"], "scripts/validate-project.py")
        self.assertEqual(d["where"]["code"]["line"], 5)
        self.assertTrue(d["where"]["code"]["in_project"])
        self.assertTrue(d["where"]["code"]["snippet"])
        self.assertIn("yaml", d["cause"])

    def test_generic_and_truncated_python_traceback(self):
        log = 'Traceback (most recent call last):\n  File "/x/a.py", line 3, in f\n    1/0\nZeroDivisionError: division by zero\n'
        r, _ = analyze_text(log)
        d = by_rule(r, "PY-001")[0]
        self.assertIn("ZeroDivisionError", d["cause"])
        self.assertEqual(d["where"]["code"]["line"], 3)
        r, _ = analyze_text('Traceback (most recent call last):\n  File "/x/a.py", line 9, in g\n    boom()\n')
        self.assertEqual(by_rule(r, "PY-001")[0]["where"]["code"]["line"], 9)

    def test_dtp001_lists_hosts_from_following_lines(self):
        r = analyze_fixture("kit-dns-dead.log")
        d = by_rule(r, "DTP-001")[0]
        self.assertIn("https://unreachable.example", d["cause"])

    def test_sources_zip_gz_and_ordering(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with zipfile.ZipFile(str(tmp / "logs.zip"), "w") as zf:
                zf.writestr("10_Post.txt", "fine\n")
                zf.writestr("2_Build.txt", "curl: (6) Could not resolve host: codeberg.org\n")
                zf.writestr("1_Set up job.txt", "ok\n")
                zf.writestr("img.png", "\x89PNG")
            with gzip.open(str(tmp / "b.log.gz"), "wt", encoding="utf-8") as fh:
                fh.write("ERROR: NDK not pointing at a directory!\n")
            specs = sources.expand([str(tmp / "logs.zip"), str(tmp / "b.log.gz"), str(tmp / "tidak-ada.log")])
            self.assertEqual([s.name.split("›")[-1].strip() for s in specs[:3]], ["1_Set up job.txt", "2_Build.txt", "10_Post.txt"])
            self.assertEqual(specs[-1].status, "tidak ada")
            a = engine.Analyzer(ROOT)
            for spec in specs:
                if spec.status == "ok":
                    with sources.open_lines(spec) as lines:
                        a.feed(spec.name, lines)
            self.assertEqual({f.rule.id for f in a.findings}, {"NET-001", "DTP-002"})

    def test_directory_source_skips_failure_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "build.log").write_text("x\n")
            Path(tmp, "failure-summary.txt").write_text("Penyebab: x\n")
            Path(tmp, "SHA256SUMS").write_text("abc\n")
            self.assertEqual([Path(s.name).name for s in sources.expand([tmp])], ["build.log"])

    def test_secrets_are_redacted_everywhere(self):
        token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        log = ("git push https://user:%s@github.com/x/y.git\n"
               "Authorization: Bearer abcdef0123456789abcdef\n"
               "password=SuperSecret123\n"
               "AKIAABCDEFGHIJKLMNOP\n"
               "-----BEGIN RSA PRIVATE KEY-----\n"
               "remote: Permission to x/y.git denied to user.\n") % token
        r, _ = analyze_text(log)
        for blob in (report.to_json(r), report.to_markdown(r), report.to_html(r), report.to_step_summary(r)):
            for secret in (token, "abcdef0123456789abcdef", "SuperSecret123", "AKIAABCDEFGHIJKLMNOP", "BEGIN RSA PRIVATE"):
                self.assertNotIn(secret, blob)
        self.assertIn("***", report.to_json(r))

    def test_html_escapes_log_content(self):
        log = "<script>alert(1)</script><img src=x onerror=alert(2)>\ncurl: (6) Could not resolve host: codeberg.org\n"
        r, _ = analyze_text(log)
        doc = report.to_html(r)
        self.assertNotIn("<script", doc.lower().replace("<style>", ""))
        self.assertNotIn("<img", doc)
        self.assertIn("&lt;script&gt;", doc)

    def test_markdown_fence_is_longer_than_backticks_in_log(self):
        log = "```` weird ``` fence\ncurl: (6) Could not resolve host: codeberg.org\n"
        r, _ = analyze_text(log)
        md = report.to_markdown(r)
        fences = re.findall(r"^(`{3,})$", md, re.M)
        self.assertTrue(fences)
        self.assertTrue(all(len(f) >= 5 for f in fences[:2]))

    def test_path_traversal_never_reads_files_outside_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp, "secret.java")
            secret.write_text("TOP-SECRET-LINE\n", encoding="utf-8")
            rel = os.path.relpath(str(secret), str(ROOT))
            for ref in (rel, str(secret)):
                r, _ = analyze_text("%s:1: error: cannot find symbol\n" % ref)
                d = by_rule(r, "GRD-008")[0]
                self.assertFalse(d["where"]["code"]["in_project"], ref)
                self.assertIsNone(d["where"]["code"]["snippet"])
                self.assertNotIn("TOP-SECRET-LINE", report.to_json(r))

    def test_min_severity_filter(self):
        log = "src/a.c:1:1: warning: unused variable 'x'\ncurl: (6) Could not resolve host: codeberg.org\n"
        r, _ = analyze_text(log, min_severity="error")
        self.assertEqual({d["severity"] for d in r["findings"]}, {"error"})

    def test_pathological_lines_do_not_hang(self):
        t0 = time.time()
        log = ("a" * 300000 + " error: " + "b" * 1000 + "\n" + "Could not resolve host: " + "a" * 200000 + "\n"
               + "curl: (" + "6" * 100000 + "\n" + ("x:" * 50000) + "\n")
        analyze_text(log)
        self.assertLess(time.time() - t0, 15)

    @unittest.skipIf(FAST, "DESTIAN_FAST_TESTS=1")
    def test_large_log_is_processed_in_reasonable_time(self):
        rnd = random.Random(1)
        normal = ["CC src/foo.o", "checking for gcc... gcc", "gcc -Werror=format -c error.c", "Reading package lists... Done",
                  "> Task :app:compileDebugJavaWithJavac UP-TO-DATE", "make[2]: Entering directory '/x'"]
        bad = ["curl: (6) Could not resolve host: codeberg.org", "src/a.c:3:4: warning: unused 'x'", "##[error]Process completed with exit code 1."]
        lines = [rnd.choice(bad) if rnd.random() < 0.003 else rnd.choice(normal) for _ in range(200000)]
        t0 = time.time()
        a = engine.Analyzer(ROOT)
        a.feed("big.log", iter(l + "\n" for l in lines))
        self.assertLess(time.time() - t0, 30)
        self.assertEqual(a.sources[0].lines, 200000)
        self.assertTrue({f.rule.id for f in a.findings} >= {"NET-001", "SYS-003"})


# ------------------------------------------------------------------------------------------------
class Dos2unix404Tests(unittest.TestCase):
    """Kutipan log NYATA run 5 Desember 2026: `dos2unix` 404 permanen di antara noise yang tidak berbahaya."""

    def setUp(self):
        self.r = analyze_fixture("gha-dos2unix-404.log", job_status="failure")

    def test_dead_url_is_the_primary_cause(self):
        d = primary(self.r)
        self.assertEqual(d["rule"], "NET-005")
        self.assertIn("dos2unix", str(d["snippet"]), "cuplikan bukti harus menyebut paket/URL yang 404")
        self.assertTrue(any("source-url-overrides" in f for f in d["fixes"]))
        self.assertTrue(any("Jangan menjalankan ulang" in f for f in d["fixes"]))

    def test_readline_mv_message_is_harmless_info(self):
        found = by_rule(self.r, "SHL-014")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "info")
        self.assertEqual(found[0]["role"], "note")
        self.assertFalse(by_rule(self.r, "SHL-012"))

    def test_auto_retried_timeout_is_recovered_warning(self):
        found = by_rule(self.r, "NET-002")
        self.assertTrue(found)
        for d in found:
            self.assertEqual(d["severity"], "warning")
            self.assertTrue(d["recovered"])

    def test_timeout_without_retry_stays_an_error(self):
        text = "curl: (28) Connection timed out after 300001 milliseconds\nFailed to download https://x.example/a.tar.gz\n"
        r, _ = analyze_text(text, job_status="failure")
        found = by_rule(r, "NET-002")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "error")
        self.assertFalse(found[0]["recovered"])

    def test_low_confidence_guess_does_not_hide_a_confident_root_error(self):
        text = ("mv: cannot stat '/tmp/foo': No such file or directory\n"
                "curl: (22) The requested URL returned error: 404\n"
                "Failed to download https://x.example/a.tar.gz\n")
        r, _ = analyze_text(text, job_status="failure")
        self.assertEqual(primary(r)["rule"], "NET-005")


class Dos2unixHtmlRedirectTests(unittest.TestCase):
    """Kutipan log NYATA run 12 (9-10 Desember 2026, kit 1.5.1): alamat lama dos2unix kini dialihkan ke halaman web.

    Server yang dulu menjawab 404 sekarang menjawab HTTP 200 dengan halaman 12477 byte, jadi curl menganggap unduhan sukses
    dan build berhenti di `Wrong checksum`. Dulu Doctor menyarankan "jalankan ulang sekali", padahal hasilnya akan sama.
    """

    def setUp(self):
        self.r = analyze_fixture("gha-dos2unix-html-redirect-run12.log", job_status="failure")

    def test_primary_cause_is_a_web_page_not_a_changed_archive(self):
        d = primary(self.r)
        self.assertIsNotNone(d)
        self.assertEqual(d["rule"], "DTP-027")
        self.assertIn("12477 byte", d["title"])
        self.assertIn("bukan arsip", d["title"])
        self.assertIn("12477 byte", d["cause"])
        self.assertNotIn("{", d["title"] + d["cause"], "placeholder yang belum terisi")

    def test_advice_is_not_to_rerun_and_to_use_the_url_override(self):
        d = primary(self.r)
        self.assertTrue(any("Jangan jalankan ulang" in f for f in d["fixes"]))
        self.assertTrue(any("source-url-overrides" in f for f in d["fixes"]))
        self.assertFalse(any(f.startswith("Jalankan ulang sekali") for f in d["fixes"]),
                         "saran 'jalankan ulang sekali' menyesatkan untuk kasus ini")

    def test_earlier_ndk_mismatch_is_still_not_the_cause(self):
        self.assertNotEqual(primary(self.r)["rule"], "DTP-002")

    def test_reasonable_download_size_keeps_the_generic_advice(self):
        # Arsip 1458k (akhiran k) = unduhan wajar: kemungkinan arsip yang dibuat ulang server, jadi aturan dasar yang berlaku.
        text = ("Downloading https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz\n"
                "100 1458k  100 1458k    0     0   901k      0  0:00:01  0:00:01 --:--:--  901k\n"
                "Wrong checksum for https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz\n"
                "Expected: aaaa\nActual:   bbbb\n")
        r, _ = analyze_text(text, job_status="failure")
        found = by_rule(r, "DTP-027")
        self.assertEqual(len(found), 1)
        self.assertNotIn("bukan arsip", found[0]["title"])
        self.assertTrue(any("jalankan ulang sekali" in f for f in found[0]["fixes"]))

    def test_unfinished_progress_line_does_not_trigger_the_html_diagnosis(self):
        # Baris progress terakhir belum 100%: ukuran tidak bisa dipastikan, jadi jangan menuduh halaman web.
        text = ("100   138  100   138    0     0    146      0 --:--:-- --:--:-- --:--:--   146\n"
                "  0 12477    0     0    0     0      0      0 --:--:--  0:00:01 --:--:--     0\n"
                "Wrong checksum for https://x.example/a.tar.gz\n")
        r, _ = analyze_text(text, job_status="failure")
        found = by_rule(r, "DTP-027")
        self.assertEqual(len(found), 1)
        self.assertNotIn("bukan arsip", found[0]["title"])

    def test_carriage_return_progress_meter_is_understood(self):
        # curl yang keluarannya dialihkan ke berkas menulis pembaruan progress dipisah \r, bukan \n.
        text = ("Downloading https://x.example/a.tar.gz\n"
                "  0     0    0     0    0     0      0      0 --:--:-- --:--:-- --:--:--     0\r"
                "100  2048  100  2048    0     0   9000      0 --:--:-- --:--:-- --:--:--  9000\n"
                "Wrong checksum for https://x.example/a.tar.gz\n")
        r, _ = analyze_text(text, job_status="failure")
        found = by_rule(r, "DTP-027")
        self.assertEqual(len(found), 1)
        self.assertIn("2048 byte", found[0]["title"])


class KitLogTests(unittest.TestCase):
    """Log NYATA yang dihasilkan scripts/build-bootstrap.sh pada tests/test-kit.sh."""

    def test_ndk_then_dns_blames_dns_not_ndk(self):
        r = analyze_fixture("kit-ndk-then-dns.log", job_status="failure")
        self.assertEqual(primary(r)["rule"], "NET-001")
        self.assertIn("codeberg.org", primary(r)["cause"])
        self.assertEqual(by_rule(r, "DTP-002")[0]["severity"], "warning")

    def test_dns_dead_points_to_unreachable_host(self):
        r = analyze_fixture("kit-dns-dead.log", job_status="failure")
        self.assertEqual(primary(r)["rule"], "NET-001")
        self.assertIn("unreachable.example", primary(r)["cause"])
        self.assertEqual(by_rule(r, "DTP-020")[0]["role"], "symptom")
        self.assertEqual(by_rule(r, "DTP-026")[0]["severity"], "info")
        self.assertEqual(by_rule(r, "DTP-022")[0]["where"]["stage"]["paket"], "bash")

    def test_recovered_network_failure_is_only_a_warning(self):
        r = analyze_fixture("kit-net-once.log")
        self.assertEqual(r["verdict"]["status"], "peringatan")
        self.assertEqual(r["verdict"]["counts"]["error"], 0)
        self.assertFalse(by_rule(r, "DTP-002"), "kalimat penjelasan kit tidak boleh dikira error NDK")
        self.assertTrue(all(d["recovered"] for d in r["findings"]))

    def test_compile_failure_is_not_blamed_on_network(self):
        r = analyze_fixture("kit-compile.log", job_status="failure")
        self.assertEqual(primary(r)["rule"], "GEN-002")
        self.assertFalse([d for d in r["findings"] if d["rule"].startswith("NET")])

    def test_permanent_ndk_error(self):
        r = analyze_fixture("kit-ndk-always.log", job_status="failure")
        self.assertEqual(primary(r)["rule"], "DTP-002")
        self.assertEqual(primary(r)["count"], 2)
        self.assertEqual(primary(r)["where"]["line"], 42)


# ------------------------------------------------------------------------------------------------
class ExitCodeZeroTests(unittest.TestCase):
    """DTP-022 hanya untuk exit code bukan nol.

    Log run 5 (5 Des 2026) memuat tujuh baris "Building '<paket>' exited with exit code 0" untuk paket yang
    SUKSES (bash, bzip2, proot, coreutils, curl, dash, diffutils). Dulu semuanya dilaporkan sebagai ERROR dan
    menggelembungkan hitungan menjadi "19 error" padahal penyebab sebenarnya hanya satu (unduhan nano gagal).
    """

    def test_exit_code_zero_is_not_a_finding(self):
        r, _ = analyze_text("[*] Building 'bash' exited with exit code 0\n[*] Building 'bzip2' exited with exit code 0\n")
        self.assertEqual(by_rule(r, "DTP-022"), [])

    def test_nonzero_exit_code_is_still_reported(self):
        r, _ = analyze_text("[*] Building 'nano' exited with exit code 1\n", job_status="failure")
        found = by_rule(r, "DTP-022")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["where"]["stage"]["paket"], "nano")

    def test_nano_timeout_suggests_mirror_on_timeout_and_download_findings(self):
        log = (
            "curl: (28) Failed to connect to nano-editor.org port 443 after 30002 ms: Timeout was reached\n"
            "Failed to download https://nano-editor.org/dist/latest/nano-8.5.tar.xz\n"
            "[*] Building 'nano' exited with exit code 1\n"
            "Failed to build package 'nano' for arch 'aarch64'\n"
        )
        r, _ = analyze_text(log, job_status="failure")
        # Timeout curl (28) adalah penyebab utama; "Failed to download" (NET-008) ikut terdeteksi. Keduanya harus
        # menunjuk config/source-mirrors.txt, karena itulah yang bisa dilakukan pengguna untuk host langganan gangguan.
        self.assertEqual(primary(r)["rule"], "NET-002")
        self.assertIn("nano-editor.org", primary(r)["cause"])
        for rule_id in ("NET-002", "NET-008"):
            found = by_rule(r, rule_id)
            self.assertTrue(found, rule_id)
            self.assertTrue(any("config/source-mirrors.txt" in step for step in found[0]["fixes"]), rule_id)


class ScanTests(unittest.TestCase):
    def test_real_project_has_no_errors(self):
        r = scan_result(ROOT)
        errors = [(d["rule"], d["where"]["code"], d["title"]) for d in r["findings"] if d["severity"] == "error"]
        self.assertEqual(errors, [])

    def mutated(self, mutate):
        with tempfile.TemporaryDirectory() as tmp:
            proj = copy_project(Path(tmp) / "p")
            mutate(proj)
            return scan_result(proj)

    def one(self, result, rule_id):
        found = by_rule(result, rule_id)
        self.assertTrue(found, "%s tidak terdeteksi; ada: %s" % (rule_id, [d["rule"] for d in result["findings"]]))
        return found[0]

    def test_crlf_is_located(self):
        def m(p):
            f = p / "scripts" / "verify-bootstrap.sh"
            f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        d = self.one(self.mutated(m), "PRJ-ENC-001")
        self.assertEqual(d["where"]["code"], {**d["where"]["code"], "file": "scripts/verify-bootstrap.sh", "line": 1})
        self.assertTrue(any("sed -i 's/\\r$//' scripts/verify-bootstrap.sh" in f for f in d["fixes"]))

    def test_bom_in_shell_script_is_error(self):
        def m(p):
            f = p / "scripts" / "wait-for-sources.sh"
            f.write_bytes(b"\xef\xbb\xbf" + f.read_bytes())
        self.assertEqual(self.one(self.mutated(m), "PRJ-ENC-002")["severity"], "error")

    def test_yaml_tab_and_syntax_and_duplicate_key(self):
        wf = ".github/workflows/build-dtp-apk.yml"

        def tab(p):
            f = p / wf
            text = f.read_text(encoding="utf-8").split("\n")
            text.insert(3, "\tbad: tab")
            f.write_text("\n".join(text), encoding="utf-8")
        d = self.one(self.mutated(tab), "PRJ-ENC-004")
        self.assertEqual((d["where"]["code"]["file"], d["where"]["code"]["line"]), (wf, 4))

        if HAVE_YAML:
            def syntax(p):
                f = p / wf
                f.write_text(f.read_text(encoding="utf-8") + "\n  bad: [unclosed\n", encoding="utf-8")
            d = self.one(self.mutated(syntax), "PRJ-YAML-001")
            self.assertEqual(d["where"]["code"]["file"], wf)
            self.assertIsInstance(d["where"]["code"]["line"], int)

            def dup(p):
                f = p / wf
                f.write_text(f.read_text(encoding="utf-8").rstrip("\n") + "\nname: dobel\n", encoding="utf-8")
            d = self.one(self.mutated(dup), "PRJ-YAML-003")
            self.assertEqual(d["where"]["code"]["file"], wf)

    def test_bash_syntax_error_has_line(self):
        def m(p):
            f = p / "scripts" / "wait-for-sources.sh"
            f.write_text(f.read_text(encoding="utf-8") + "\nif true; then\n", encoding="utf-8")
        d = self.one(self.mutated(m), "PRJ-SH-001")
        self.assertEqual(d["where"]["code"]["file"], "scripts/wait-for-sources.sh")
        self.assertIsInstance(d["where"]["code"]["line"], int)

    def test_python_syntax_error(self):
        def m(p):
            (p / "scripts" / "validate-project.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
        d = self.one(self.mutated(m), "PRJ-PY-001")
        self.assertEqual((d["where"]["code"]["file"], d["where"]["code"]["line"]), ("scripts/validate-project.py", 1))

    def test_broken_patch_hunk_is_located(self):
        target = {}

        def m(p):
            patch = sorted((p / "app-generator").rglob("*.patch"))[0]
            lines = patch.read_text(encoding="utf-8").split("\n")
            idx = next(i for i, ln in enumerate(lines) if ln.startswith("@@ "))
            lines[idx] = re.sub(r"^@@ -(\d+),(\d+)", lambda x: "@@ -%s,%d" % (x.group(1), int(x.group(2)) + 7), lines[idx])
            patch.write_text("\n".join(lines), encoding="utf-8")
            target.update(file=patch.relative_to(p).as_posix(), line=idx + 1)
        d = self.one(self.mutated(m), "PRJ-PATCH-001")
        self.assertEqual((d["where"]["code"]["file"], d["where"]["code"]["line"]), (target["file"], target["line"]))

    def test_profile_token_version_and_missing_file(self):
        def m(p):
            f = p / "config" / "package-profiles" / "minimal.txt"
            f.write_text(f.read_text(encoding="utf-8").rstrip("\n") + "\nbad$token\n", encoding="utf-8")
            (p / "VERSION").write_text("9.9.9\n", encoding="utf-8")
            (p / "scripts" / "wait-for-sources.sh").unlink()
        r = self.mutated(m)
        self.assertEqual(self.one(r, "PRJ-PROF-001")["where"]["code"]["file"], "config/package-profiles/minimal.txt")
        self.assertIn("9.9.9", self.one(r, "PRJ-VER-002")["cause"])
        self.assertEqual(self.one(r, "PRJ-FILE-001")["where"]["code"]["file"], "scripts/wait-for-sources.sh")

    def test_wrapper_folder_is_detected_and_scan_continues_inside(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_project(Path(tmp) / "outer" / "termux-destian-induk")
            findings, _, eff = scan.scan_project(Path(tmp) / "outer", False)
            r = engine.build_result(root=eff, mode="scan", analyzer=None, static=findings)
            d = self.one(r, "PRJ-ROOT-001")
            self.assertIn("termux-destian-induk", d["cause"])
            self.assertFalse(by_rule(r, "PRJ-FILE-001"))
            self.assertTrue(any("shopt -s dotglob" in f for f in d["fixes"]))

    def test_unrecognised_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            findings, _, _ = scan.scan_project(Path(tmp), False)
            self.assertEqual([f.rule.id for f in findings], ["PRJ-ROOT-002"])

    def test_workflow_rules(self):
        def m(p):
            wf = p / ".github" / "workflows"
            f = wf / "build-dtp-apk.yml"
            f.write_text(f.read_text(encoding="utf-8").replace("workflow_dispatch", "workflow_callx"), encoding="utf-8")
            (wf / "extra.yml").write_text("\n".join([
                "name: x", "'on':", "  workflow_dispatch:", "    inputs:", "      txt: {type: string}",
                "      pick: {type: choice, options: [a, b]}", "jobs:", "  j:", "    runs-on: ubuntu-24.04", "    steps:",
                "      - uses: actions/checkout", '      - run: echo "${{ inputs.txt }}"',
                '      - run: echo "${{ inputs.pick }}"', "      - run: |", '          echo "${{ github.event.issue.title }}"',
                '          echo "pakai `gh workflow run`"', ""]), encoding="utf-8")
        r = self.mutated(m)
        self.assertEqual(self.one(r, "PRJ-WF-004")["where"]["code"]["file"], ".github/workflows/build-dtp-apk.yml")
        self.assertEqual(self.one(r, "PRJ-WF-005")["where"]["code"]["line"], 11)
        extra = [d for d in by_rule(r, "PRJ-WF-001") if d["where"]["code"]["file"] == ".github/workflows/extra.yml"]
        self.assertEqual(sorted(d["where"]["code"]["line"] for d in extra), [12, 15])
        self.assertEqual(self.one(r, "PRJ-WF-006")["where"]["code"]["line"], 16)
        self.assertTrue(by_rule(r, "PRJ-WF-002"))

    def test_credentials_in_git_remote_are_flagged_and_masked(self):
        token = "ghp_" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp9Oo8"

        def m(p):
            (p / ".git").mkdir()
            (p / ".git" / "config").write_text('[remote "origin"]\n\turl = https://user:%s@github.com/a/b.git\n' % token, encoding="utf-8")
        r = self.mutated(m)
        self.one(r, "PRJ-GIT-001")
        self.assertNotIn(token, report.to_json(r) + report.to_html(r) + report.to_markdown(r))

    def test_large_file_warning(self):
        def m(p):
            with open(str(p / "hasil.bin"), "wb") as fh:
                fh.truncate(51 * 1024 * 1024)
        d = self.one(self.mutated(m), "PRJ-GIT-002")
        self.assertEqual(d["where"]["code"]["file"], "hasil.bin")

    def test_default_app_id_in_workflows(self):
        def m(p):
            f = p / ".github" / "workflows" / "build-dtp-apk.yml"
            f.write_text(re.sub(r"(TERMUX_APP_PACKAGE:\s*)\S+", r"\1com.my-app.x", f.read_text(encoding="utf-8"), count=1), encoding="utf-8")
        d = self.one(self.mutated(m), "PRJ-ID-001")
        self.assertEqual(d["where"]["code"]["file"], ".github/workflows/build-dtp-apk.yml")
        self.assertIsInstance(d["where"]["code"]["line"], int)


# ------------------------------------------------------------------------------------------------
A_CASES = [
    {}, {"TERMUX_APP_PACKAGE": "com.destian.termux"}, {"TERMUX_APP_PACKAGE": "com.my_app.x"}, {"TERMUX_APP_PACKAGE": "com.my-app"},
    {"TERMUX_APP_PACKAGE": "single"}, {"TERMUX_APP_PACKAGE": "com..x"}, {"TERMUX_APP_PACKAGE": "1com.x"},
    {"TERMUX_APP_PACKAGE": "com." + "a" * 40}, {"TERMUX_APP_PACKAGE": ""},
    {"TERMUX_ARCHITECTURES": "aarch64"}, {"TERMUX_ARCHITECTURES": "all"}, {"TERMUX_ARCHITECTURES": "aarch64,arm"},
    {"TERMUX_ARCHITECTURES": "mips"}, {"TERMUX_ARCHITECTURES": "aarch64, arm"}, {"TERMUX_ARCHITECTURES": ""},
    {"TERMUX_ARCHITECTURES": "aarch64,"}, {"TERMUX_ARCHITECTURES": ",aarch64"},
    {"TERMUX_ANDROID10": "true"}, {"TERMUX_ANDROID10": "TRUE"}, {"TERMUX_ANDROID10": "yes"},
    {"TERMUX_BUILD_ATTEMPTS": "1"}, {"TERMUX_BUILD_ATTEMPTS": "5"}, {"TERMUX_BUILD_ATTEMPTS": "0"}, {"TERMUX_BUILD_ATTEMPTS": "6"},
    {"TERMUX_BUILD_ATTEMPTS": "abc"}, {"TERMUX_BUILD_RETRY_DELAY": "3600"}, {"TERMUX_BUILD_RETRY_DELAY": "3601"},
    {"TERMUX_PREFLIGHT_POLL_SECONDS": "0"}, {"TERMUX_PREFLIGHT_POLL_SECONDS": "300"},
    {"TERMUX_PACKAGE_PROFILE": "standard"}, {"TERMUX_PACKAGE_PROFILE": "bebas"},
    {"TERMUX_EXTRA_PACKAGES": "git,python"}, {"TERMUX_EXTRA_PACKAGES": "git, python"}, {"TERMUX_EXTRA_PACKAGES": "git;rm"},
    {"TERMUX_BUILDER_IMAGE_MODE": "auto"}, {"TERMUX_BUILDER_IMAGE_MODE": "bebas"},
    {"TERMUX_PREFLIGHT_HOSTS": "https://github.com"}, {"TERMUX_PREFLIGHT_HOSTS": "http://x.example"},
]

B_BASE = {"IN_NAME": "com.destian.termux", "IN_TYPE": "f-droid", "IN_ARCHITECTURES": "aarch64", "IN_ADD": "", "IN_USER_PATH": "",
          "IN_PLUGIN": "", **{f: "false" for f in scan.B_FLAGS}}
B_CASES = [
    {}, {"IN_NAME": "com.termux"}, {"IN_NAME": "com.termux.foo"}, {"IN_NAME": "x.com.termux"}, {"IN_NAME": "com.my_app.x"},
    {"IN_NAME": "com.my-app"}, {"IN_NAME": "single"}, {"IN_NAME": ""}, {"IN_NAME": "com.App.x9"},
    {"IN_TYPE": "play-store"}, {"IN_TYPE": "huawei"}, {"IN_ARCHITECTURES": "aarch64,arm"}, {"IN_ARCHITECTURES": "aarch64, arm"},
    {"IN_ARCHITECTURES": "all"}, {"IN_ARCHITECTURES": ""}, {"IN_ADD": "git,python"}, {"IN_ADD": "git, python"},
    {"IN_USER_PATH": "/data/data/x"}, {"IN_USER_PATH": "relatif/x"}, {"IN_USER_PATH": "/a b"},
    {"IN_PLUGIN": "tidak-ada"}, {"IN_PLUGIN": "ba d"}, {"IN_TERMINAL": "true"}, {"IN_TERMINAL": "maybe"}, {"IN_GUI": "1"},
]


class InputParityTests(unittest.TestCase):
    """validate_inputs() harus menerima/menolak persis sama dengan validasi asli di skrip dan workflow."""

    def test_jalur_a_matches_build_bootstrap_validate_only(self):
        for case in A_CASES:
            with self.subTest(case=case):
                env = clean_env(**case)
                proc = subprocess.run(["bash", str(ROOT / "scripts" / "build-bootstrap.sh"), "--validate-only"], env=env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, cwd=str(ROOT), timeout=60)
                mine = scan.validate_inputs({k: v for k, v in case.items()}, "a", ROOT)
                self.assertEqual(proc.returncode == 0, not mine, "skrip rc=%s, detektor=%s\n%s" % (proc.returncode, mine, proc.stdout + proc.stderr))

    def test_findings_explain_value_and_example(self):
        found = scan.check_inputs({"IN_NAME": "com.my_app.x", "IN_TYPE": "f-droid", "IN_ARCHITECTURES": "aarch64"}, "b", ROOT)
        r = engine.build_result(root=ROOT, mode="scan", analyzer=None, static=found)
        d = by_rule(r, "PRJ-IN-001")[0]
        self.assertIn("com.my_app.x", d["title"])
        self.assertEqual(d["example"], "com.destian.termux")
        self.assertIn("name", d["cause"])

    def test_auto_mode_detection(self):
        self.assertEqual(scan.detect_inputs_mode({"IN_NAME": "x"}), "b")
        self.assertEqual(scan.detect_inputs_mode({"TERMUX_ARCHITECTURES": "aarch64"}), "a")
        self.assertIsNone(scan.detect_inputs_mode({"PATH": "/bin"}))


# ------------------------------------------------------------------------------------------------
class EnvironmentAndProbeTests(unittest.TestCase):
    def test_environment_facts(self):
        facts, findings = scan.collect_environment(ROOT, include="none")
        self.assertIn("Python", facts)
        self.assertEqual(findings, [])

    def test_low_disk_and_memory_are_reported(self):
        with mock.patch.object(scan.shutil, "disk_usage", return_value=SimpleNamespace(free=10 * 1024 ** 2, total=10 * 1024 ** 3, used=0)), \
                mock.patch.object(scan, "_meminfo", return_value={"MemTotal": 4 * 1024 ** 3, "MemAvailable": 100 * 1024 ** 2}):
            facts, findings = scan.collect_environment(ROOT, include="resources")
        self.assertEqual({f.rule.id for f in findings}, {"PRJ-ENV-004", "PRJ-ENV-005"})

    def test_probe_reports_dns_and_tcp_failures(self):
        def fake_getaddrinfo(host, *a, **k):
            if host == "dead.example":
                raise OSError("Name or service not known")
            return [(2, 1, 6, "", ("1.2.3.4", 443))]

        def fake_connect(addr, timeout=None):
            if addr[0] == "slow.example":
                raise OSError("timed out")
            return contextlib.nullcontext()

        with mock.patch.object(scan.socket, "getaddrinfo", side_effect=fake_getaddrinfo), \
                mock.patch.object(scan.socket, "create_connection", side_effect=fake_connect):
            rows, findings = scan.probe_hosts(["ok.example", "dead.example", "slow.example", "bad host!", "OK.example"])
        names = {r["host"]: r for r in rows}
        self.assertEqual(set(names), {"ok.example", "dead.example", "slow.example"})
        self.assertTrue(names["ok.example"]["tcp"])
        self.assertFalse(names["dead.example"]["dns"])
        self.assertTrue(names["slow.example"]["dns"] and not names["slow.example"]["tcp"])
        self.assertEqual(sorted(f.rule.id for f in findings), ["PRJ-NET-001", "PRJ-NET-001"])
        self.assertEqual({f.severity_override for f in findings}, {"warning"})
        with mock.patch.object(scan.socket, "getaddrinfo", side_effect=fake_getaddrinfo), \
                mock.patch.object(scan.socket, "create_connection", side_effect=fake_connect):
            _, findings = scan.probe_hosts(["ok.example", "dead.example"], log_hosts=["dead.example"])
        self.assertEqual([(f.rule.id, f.severity_override) for f in findings], [("PRJ-NET-001", "error")])

    def test_probe_when_everything_fails_is_one_finding(self):
        with mock.patch.object(scan.socket, "getaddrinfo", side_effect=OSError("tidak ada internet")):
            rows, findings = scan.probe_hosts(["a.example", "b.example", "c.example", "d.example"])
        self.assertEqual(len(rows), 4)
        self.assertEqual([f.rule.id for f in findings], ["PRJ-NET-002"])
        r = engine.build_result(root=ROOT, mode="scan", analyzer=None, static=findings)
        self.assertIn("4 host", r["findings"][0]["cause"])


# ------------------------------------------------------------------------------------------------
class ReportTests(unittest.TestCase):
    def setUp(self):
        self.result = analyze_fixture("kit-dns-dead.log", job_status="failure", steps=[("Build bootstrap archives", "failure")],
                                      context={"Jalur": "A"})

    def test_json_is_valid_and_complete(self):
        data = json.loads(report.to_json(self.result))
        for key in ("tool", "generated_at", "verdict", "primary", "fix_plan", "findings", "sources", "limitations", "steps", "context"):
            self.assertIn(key, data)
        f = data["findings"][0]
        for key in ("id", "rule", "severity", "title", "cause", "fixes", "where", "snippet", "confidence", "role"):
            self.assertIn(key, f)
        self.assertEqual(data["steps"][0]["outcome"], "failure")

    def test_html_is_self_contained_and_mobile_friendly(self):
        doc = report.to_html(self.result)
        self.assertIn('<html lang="id">', doc)
        self.assertIn('name="viewport"', doc)
        self.assertIn("Penyebab utama", doc)
        self.assertNotIn("<script", doc.lower())
        self.assertEqual(re.findall(r'(?:src|href)="(?!#)[^"]*"', doc), [])
        self.assertIn("prefers-color-scheme:dark", doc)

    def test_markdown_sections(self):
        md = report.to_markdown(self.result)
        for heading in ("# Laporan Diagnosis", "## Penyebab utama", "## Rencana perbaikan (urut)", "## Detail temuan", "## Keterbatasan"):
            self.assertIn(heading, md)
        self.assertIn("Cara memperbaiki", md)

    def test_step_summary_respects_size_limit(self):
        log = "\n".join("curl: (6) Could not resolve host: h%d.example" % i for i in range(100))
        r, _ = analyze_text(log + "\n" + "\n".join("a%d.c:1:1: warning: w%d" % (i, i) for i in range(50)))
        text = report.to_step_summary(r, "unduh artifact", max_bytes=1500)
        self.assertLessEqual(len(text.encode("utf-8")), 1500)
        self.assertIn("dipotong", text)
        self.assertIn("Penyebab utama", report.to_step_summary(self.result, "x"))

    def test_annotations_are_escaped_limited_and_single_line(self):
        d = {"rule": "X-1", "title": "a:b,c%d", "severity": "error", "role": "root", "cause": "baris1\nbaris2 %", "fixes": ["perbaiki\r\nini"],
             "where": {"code": {"file": "dir/a,b:c.sh", "line": 7, "column": 2, "in_project": True}}}
        r = {"findings": [dict(d) for _ in range(15)]}
        ann = report.to_annotations(r)
        self.assertEqual(len(ann), 10)
        line = ann[0]
        self.assertNotIn("\n", line)
        self.assertTrue(line.startswith("::error file=dir/a%2Cb%3Ac.sh,line=7,col=2,title="))
        self.assertIn("%0A", line)
        self.assertIn("%25", line)

    def test_console_neutralises_workflow_commands(self):
        self.assertTrue(report.safe_console("::set-output name=x::y").startswith(" ::"))
        self.assertTrue(report.safe_console("##[error]x").startswith(" ##["))
        self.assertEqual(report.safe_console("aman"), "aman")


# ------------------------------------------------------------------------------------------------
class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "diag"

    def tearDown(self):
        self.tmp.cleanup()

    def test_analyze_writes_three_reports(self):
        p = run_cli("analyze", str(FIX / "kit-dns-dead.log"), "--out", str(self.out))
        self.assertEqual(p.returncode, 0, p.stderr)
        for name in ("diagnosis-report.html", "diagnosis-report.md", "diagnosis-report.json"):
            self.assertTrue((self.out / name).stat().st_size > 500, name)
        self.assertIn("Penyebab utama: [NET-001]", p.stdout)
        self.assertIn("diagnosis-report.html", p.stdout)

    def test_exit_code_flag(self):
        failing = run_cli("analyze", str(FIX / "kit-dns-dead.log"), "--out", str(self.out), "--quiet", "--exit-code")
        self.assertEqual(failing.returncode, 1)
        ok = run_cli("analyze", str(FIX / "kit-net-once.log"), "--out", str(self.out), "--quiet", "--exit-code")
        self.assertEqual(ok.returncode, 0)
        strict = run_cli("analyze", str(FIX / "kit-net-once.log"), "--out", str(self.out), "--quiet", "--exit-code", "--strict")
        self.assertEqual(strict.returncode, 1)

    def test_stdin_input(self):
        p = run_cli("analyze", "-", "--out", str(self.out), "--format", "json", "--quiet", stdin=(FIX / "git-push.log").read_text(encoding="utf-8"))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads((self.out / "diagnosis-report.json").read_text(encoding="utf-8"))
        self.assertEqual(data["findings"][0]["rule"], "GIT-001")
        self.assertEqual([f.name for f in self.out.iterdir()], ["diagnosis-report.json"])

    def test_missing_log_still_produces_report(self):
        p = run_cli("analyze", str(Path(self.tmp.name) / "tidak-ada.log"), "--out", str(self.out), "--quiet", "--format", "md")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("tidak ada", (self.out / "diagnosis-report.md").read_text(encoding="utf-8"))

    def test_invalid_format_is_rejected(self):
        self.assertNotEqual(run_cli("analyze", str(FIX / "benign.log"), "--out", str(self.out), "--format", "pdf").returncode, 0)

    def test_scan_real_project_exit_code_zero(self):
        p = run_cli("scan", "--out", str(self.out), "--quiet", "--exit-code", "--no-shellcheck")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_scan_reports_errors_with_exit_code_one(self):
        proj = copy_project(Path(self.tmp.name) / "p")
        (proj / "VERSION").write_text("x\n", encoding="utf-8")
        p = run_cli("scan", "--root", str(proj), "--out", str(self.out), "--quiet", "--exit-code", "--no-shellcheck")
        self.assertEqual(p.returncode, 1)
        self.assertIn("PRJ-VER-001", (self.out / "diagnosis-report.md").read_text(encoding="utf-8"))

    def test_rules_explain_and_catalog(self):
        p = run_cli("rules", "--markdown")
        self.assertEqual(p.stdout, (ROOT / "docs" / "ERROR-CATALOG.md").read_text(encoding="utf-8"))
        listing = run_cli("rules")
        self.assertGreater(len(listing.stdout.splitlines()), 150)
        self.assertIn("Cara memperbaiki", run_cli("explain", "net-001").stdout)
        self.assertEqual(run_cli("explain", "XXX-999").returncode, 2)

    def test_github_mode_writes_summary_and_annotations(self):
        summary = Path(self.tmp.name) / "summary.md"
        env = clean_env(GITHUB_STEP_SUMMARY=str(summary), GITHUB_RUN_NUMBER="7", GITHUB_ACTIONS="true")
        log = Path(self.tmp.name) / "inj.log"
        log.write_text("::error::injected-by-log\n##[error]Process completed with exit code 143.\ncurl: (6) Could not resolve host: codeberg.org\n")
        p = run_cli("analyze", str(log), "--out", str(self.out), "--github", "--job-status", "failure", "--step", "Build=failure", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        text = summary.read_text(encoding="utf-8")
        self.assertIn("Diagnosis build", text)
        self.assertIn("termux-destian-diagnosis-7", text)
        for line in p.stdout.splitlines():
            if line.startswith("::"):
                self.assertRegex(line, r"^::(error|warning) .*title=")
        self.assertNotIn("::error::injected-by-log", p.stdout)

    def test_context_and_steps_are_recorded(self):
        run_cli("analyze", str(FIX / "benign.log"), "--out", str(self.out), "--format", "json", "--quiet",
                "--context", "Jalur=A", "--step", "Build bootstrap archives=success", "--job-status", "success")
        data = json.loads((self.out / "diagnosis-report.json").read_text(encoding="utf-8"))
        self.assertEqual(data["context"], {"Jalur": "A"})
        self.assertEqual(data["steps"], [{"name": "Build bootstrap archives", "outcome": "success"}])
        self.assertEqual(data["verdict"]["job_status"], "success")

    def test_inputs_from_environment_are_validated(self):
        env = clean_env(IN_NAME="com.my_app.x", IN_TYPE="f-droid", IN_ARCHITECTURES="aarch64")
        p = run_cli("analyze", str(FIX / "benign.log"), "--out", str(self.out), "--format", "json", "--quiet", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads((self.out / "diagnosis-report.json").read_text(encoding="utf-8"))
        self.assertEqual(data["findings"][0]["rule"], "PRJ-IN-001")


# ------------------------------------------------------------------------------------------------
class ExitTrapAfterSuccessTests(unittest.TestCase):
    """Run 6 (6 Des 2026, kit 1.3.5): bootstrap aarch64 SELESAI dibangun (23 menit), tetapi kit mencatat "Build gagal".

    Penyebab: EXIT trap upstream keluar dengan kode 1. Dulu Doctor menunjuk pesan `start-stop-daemon ... polkitd`
    dari image-build.log (tidak berbahaya) sebagai penyebab utama.
    """

    def setUp(self):
        self.r = analyze_fixture("gha-exit-trap-run6.log", job_status="failure")

    def test_primary_cause_is_success_reported_as_failure(self):
        d = primary(self.r)
        self.assertIsNotNone(d)
        self.assertEqual(d["rule"], "DTP-020")
        self.assertEqual(d["role"], "root")
        self.assertIn("sudah berhasil dibangun", d["title"])
        self.assertIn("bootstrap-aarch64.zip", d["cause"])
        self.assertTrue(any("1.3.6" in f for f in d["fixes"]))

    def test_earlier_ndk_failure_is_not_mistaken_for_the_cause(self):
        # Percobaan pertama (sebelum image dibangun ulang) memang gagal karena NDK, tetapi itu sudah dipulihkan.
        d = primary(self.r)
        self.assertNotEqual(d["rule"], "DTP-002")

    def test_failure_without_a_finished_bootstrap_stays_a_symptom(self):
        log = (
            "[2026-12-06 03:00:21 UTC] Build percobaan 1 dari 2...\n"
            "[*] Finished successfully (bootstrap-aarch64.zip).\n"
            "[2026-12-06 03:06:20 UTC] Build percobaan 2 dari 2...\n"
            "[*] Building 'nano' exited with exit code 1\n"
            "[ERROR] Build gagal setelah 2 percobaan. Cari 'Failed to build package' dan 'Failed to download' di build.log.\n"
        )
        r, _ = analyze_text(log, job_status="failure")
        found = by_rule(r, "DTP-020")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["role"], "symptom")
        self.assertNotIn("sudah berhasil dibangun", found[0]["title"])

    def test_polkitd_start_stop_daemon_message_is_harmless_info(self):
        log = "start-stop-daemon: unable to stat /usr/libexec/polkitd (No such file or directory)\n"
        r, _ = analyze_text(log, name="image-build.log", job_status="failure")
        found = by_rule(r, "SHL-015")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "info")
        self.assertEqual(found[0]["role"], "note")
        self.assertFalse(by_rule(r, "SHL-012"))

    def test_rescue_message_from_the_kit_is_an_info_note(self):
        log = ("[2026-12-06 03:29:51 UTC] Upstream keluar dengan kode 1, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP utuh. "
               "Dianggap BERHASIL (EXIT trap upstream melaporkan kode 1 walau build sukses).\n")
        r, _ = analyze_text(log, job_status="success")
        found = by_rule(r, "DTP-028")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["severity"], "info")
        self.assertEqual(found[0]["role"], "note")
        self.assertIn("kode 1", found[0]["cause"])


class StaleResourceCompileTests(unittest.TestCase):
    """Kutipan log NYATA run 13 (10 Desember 2026, kit 1.5.2): `AnimasiLatarView.java` sudah dihapus dari kit sejak 1.4.0,
    tetapi masih ada di repo (push hanya menimpa berkas), jadi javac gagal di `R.string.animasi_memuat`.

    Dulu Doctor hanya menyebut "cannot find symbol" dan menyuruh memeriksa penggantian nama jalur B, padahal penyebabnya
    berkas sisa versi lama.
    """

    JAVA = "app/src/main/java/com/destian/termux/app/Foo.java"

    def setUp(self):
        self.r = analyze_fixture("gha-gradle-stale-resource-run13.log", job_status="failure")

    def test_names_the_missing_resource_and_pinpoints_the_file(self):
        d = primary(self.r)
        self.assertIsNotNone(d)
        self.assertEqual(d["rule"], "GRD-008")
        self.assertTrue(d["where"]["code"]["file"].endswith("tampilan/AnimasiLatarView.java"), d["where"]["code"]["file"])
        self.assertEqual(d["where"]["code"]["line"], 841)
        self.assertIn("R.string.animasi_memuat", d["cause"])
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]), "placeholder yang belum terisi")

    def test_first_advice_is_the_stale_leftover_file_not_the_path_b_rename(self):
        d = primary(self.r)
        self.assertIn("SISA versi lama", d["fixes"][0])
        self.assertTrue(any("config/removed-files.txt" in f and "git rm dtp-app/app/src/main/java" in f for f in d["fixes"]))
        self.assertFalse(any("replace_termux_name" in f for f in d["fixes"]),
                         "saran penggantian nama jalur B menyesatkan untuk resource yang tidak ada")

    def test_snippet_shows_symbol_and_location_lines(self):
        texts = [s["text"] for s in primary(self.r)["snippet"]]
        self.assertTrue(any("symbol:" in t and "animasi_memuat" in t for t in texts))
        self.assertTrue(any("location: class string" in t for t in texts))

    def test_other_resource_types_are_recognised(self):
        log = ("%s:30: error: cannot find symbol\n        View v = findViewById(R.id.tombol_lama);\n"
               "                                      ^\n  symbol:   variable tombol_lama\n  location: class id\n" % self.JAVA)
        d = by_rule(analyze_text(log)[0], "GRD-008")[0]
        self.assertIn("R.id.tombol_lama", d["cause"])
        self.assertIn("SISA versi lama", d["fixes"][0])

    def test_plain_missing_class_keeps_the_generic_advice(self):
        log = ("%s:10: error: cannot find symbol\n        Bar b = null;\n        ^\n  symbol:   class Bar\n  location: class Foo\n" % self.JAVA)
        d = by_rule(analyze_text(log)[0], "GRD-008")[0]
        self.assertNotIn("resource Android", d["cause"])
        self.assertTrue(any("replace_termux_name" in f for f in d["fixes"]))

    def test_java_lang_string_is_not_mistaken_for_r_string(self):
        # javac menulis `location: class String` (huruf besar) untuk java.lang.String; resource selalu huruf kecil.
        log = ("%s:11: error: cannot find symbol\n        String.fooBar();\n              ^\n"
               "  symbol:   variable fooBar\n  location: class String\n" % self.JAVA)
        d = by_rule(analyze_text(log)[0], "GRD-008")[0]
        self.assertNotIn("resource Android", d["cause"])
        self.assertNotIn("R.String", d["cause"])

    def test_symbol_and_location_beyond_four_lines_are_not_guessed(self):
        log = ("%s:12: error: cannot find symbol\n        a();\n        ^\n  note 1\n  note 2\n"
               "  symbol:   variable x\n  location: class string\n" % self.JAVA)
        d = by_rule(analyze_text(log)[0], "GRD-008")[0]
        self.assertNotIn("resource Android", d["cause"])


class MissingSubpackageDebTests(unittest.TestCase):
    """Kutipan log NYATA run 16 (11 Desember 2026, kit 1.5.3): profile minimal + `python,openssh,curl,tar,which,ca-certificates`.

    SEMUA paket sukses dibangun (python, openssh, which, ca-certificates keluar dengan kode 0), lalu perakitan bootstrap berhenti dengan
    `No deb file found for package 'ncurses-ui-libs'` karena opsi Skip unneeded subpackages melewatkan subpackage itu saat `ncurses`
    dibangun untuk bash. Doctor 1.5.3 menunjuk pesan sepele `itcl4.2.4/configure: ... -I...: No such file or directory` (SHL-012)
    sebagai penyebab utama dan membuat pengguna mengejar hal yang salah.
    """

    def setUp(self):
        self.r = analyze_fixture("gha-missing-deb-run16.log", job_status="failure")

    def test_primary_cause_is_the_missing_subpackage_not_the_itcl_noise(self):
        d = primary(self.r)
        self.assertIsNotNone(d)
        self.assertEqual(d["rule"], "DTP-030")
        self.assertIn("ncurses-ui-libs", d["cause"])
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]), "placeholder yang belum terisi")

    def test_first_advice_is_to_turn_off_skip_unneeded_subpackages(self):
        d = primary(self.r)
        self.assertIn("Skip unneeded subpackages", d["fixes"][0])
        self.assertIn("DIMATIKAN", d["fixes"][0])
        self.assertTrue(any("ncurses-ui-libs" in f and "Not building subpackage" in f for f in d["fixes"]),
                        "saran harus menunjuk baris bukti di build.log untuk subpackage yang hilang")

    def test_itcl_configure_message_is_only_a_note(self):
        hits = by_rule(self.r, "DTP-031")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "info")
        self.assertEqual(hits[0]["role"], "note")
        self.assertEqual(by_rule(self.r, "SHL-012"), [], "pesan itcl tidak boleh lagi dilaporkan sebagai 'berkas tidak ditemukan'")

    def test_packages_that_exited_with_code_zero_are_not_failures(self):
        self.assertEqual(by_rule(self.r, "DTP-022"), [])
        self.assertEqual(by_rule(self.r, "DTP-021"), [])

    def test_other_missing_file_errors_are_still_reported(self):
        # DTP-031 hanya untuk pola itcl; 'No such file' lain (termasuk configure paket lain) tidak boleh ikut tertelan.
        a = analyze_text("cd: termux-apps-main/termux-app: No such file or directory\n")[0]
        self.assertTrue(by_rule(a, "SHL-012"))
        b = analyze_text("/home/builder/.termux-build/foo/src/configure: line 12: -I/x/y: No such file or directory\n")[0]
        self.assertEqual(by_rule(b, "DTP-031"), [])
        self.assertTrue(by_rule(b, "SHL-012"))

    def test_the_rule_is_silent_when_every_dependency_deb_exists(self):
        log = "[*] python dependencies: gdbm ncurses ncurses-ui-libs zlib \n[*] ncurses-ui-libs dependencies: ncurses \n"
        self.assertEqual(by_rule(analyze_text(log)[0], "DTP-030"), [])

    def test_other_package_names_are_filled_in(self):
        d = by_rule(analyze_text("No deb file found for package 'libandroid-support-static'\n")[0], "DTP-030")[0]
        self.assertIn("libandroid-support-static", d["cause"])
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]))


class CommandNotFoundGenerateDbTests(unittest.TestCase):
    """Kutipan log NYATA run 4 (26 Desember 2026, kit 1.6.22): keempat arsitektur berhenti di command-not-found dengan
    `Package name not found for path`. Laporan 1.6.22 menunjuk `fatal: not a git repository` (libevent) sebagai penyebab utama.
    """

    def setUp(self):
        self.r = analyze_fixture("gha-cnf-generate-db-run4.log", job_status="failure")

    def test_primary_cause_is_generate_db(self):
        d = primary(self.r)
        self.assertEqual((d["rule"], d["role"]), ("DTP-036", "root"))
        self.assertIn("bin/xfce4-session", d["cause"])
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]))

    def test_error_inside_a_package_that_finished_is_only_a_warning(self):
        git = by_rule(self.r, "GIT-007")
        self.assertEqual(len(git), 1)
        self.assertEqual(git[0]["severity"], "warning")
        self.assertTrue(git[0]["recovered"])

    def test_apk_errors_are_consequences(self):
        hits = by_rule(self.r, "DTP-037")
        self.assertTrue(hits)
        self.assertTrue(all(h["role"] == "symptom" and h["severity"] == "error" for h in hits))

    def test_skipped_dependency_does_not_close_the_parent_package(self):
        text = ("[*] Building package 'foo'...\n[*] Building package 'libc++'...\n"
                "libc++@28c built - skipping (rm /data/data/.built-packages/libc++ to force rebuild)\n"
                "fatal: not a git repository (or any of the parent directories): .git\n")
        git = by_rule(analyze_text(text)[0], "GIT-007")
        self.assertEqual(git[0]["severity"], "error")
        done = by_rule(analyze_text(text + "termux - build of 'foo' done\n")[0], "GIT-007")
        self.assertEqual(done[0]["severity"], "warning")

    def test_same_error_outside_a_package_stays_an_error(self):
        line = "fatal: not a git repository (or any of the parent directories): .git\n"
        text = "[*] Building package 'foo'...\n" + line + "termux - build of 'foo' done\n" + line
        self.assertEqual(by_rule(analyze_text(text)[0], "GIT-007")[0]["severity"], "error")


class SwigLibunboundTests(unittest.TestCase):
    """Kutipan log NYATA run 20 (12 Desember 2026, kit 1.6.0): profile minimal + `python,openssh,curl,tar,which,ca-certificates`.

    Percobaan 1 gagal karena NDK (image dibangun ulang, pulih). Percobaan berikutnya gagal pada `gpgv` -> `gnupg` -> `libunbound`:
    resep memasang swig dari PyPI tanpa batas versi (4.5.1) dan `libunbound_wrap.c` berisi `$function` mentah. Doctor 1.2.0 hanya
    melaporkan "Kompiler menolak kode ... baris 5641" (aturan umum) dan ringkasan kit menyebut "baca error pertama" tanpa menunjuk penyebabnya.
    """

    def setUp(self):
        self.r = analyze_fixture("gha-swig-libunbound-run20.log", job_status="failure")

    def test_primary_cause_is_the_swig_function_placeholder(self):
        d = primary(self.r)
        self.assertIsNotNone(d)
        self.assertEqual(d["rule"], "DTP-032")
        self.assertEqual(d["role"], "root")
        self.assertIn("libunbound", d["cause"])
        self.assertIn("swig", d["cause"])
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]), "placeholder yang belum terisi")

    def test_it_says_this_is_not_the_extra_packages_network_or_ndk(self):
        d = primary(self.r)
        self.assertIn("bukan masalah jaringan, NDK, maupun paket tambahan", d["cause"])
        self.assertIn("SEMUA profile", d["cause"])

    def test_first_fix_points_to_the_kit_patch(self):
        d = primary(self.r)
        self.assertIn("1.6.2", d["fixes"][0])
        self.assertIn("patch-destian-upstream.py", d["fixes"][0])
        self.assertTrue(any("[PATCH] libunbound" in f for f in d["fixes"]), "saran harus menunjuk baris [PATCH] libunbound di build.log")

    def test_package_failure_lines_are_symptoms_not_the_cause(self):
        for rule in ("DTP-021", "DTP-022", "DTP-020"):
            hits = by_rule(self.r, rule)
            self.assertTrue(hits, rule)
            self.assertTrue(all(h["role"] == "symptom" for h in hits), rule)
        self.assertNotEqual(primary(self.r)["rule"], "DTP-021")

    def test_the_generic_compiler_rule_does_not_take_over_this_line(self):
        gen = [d for d in self.r["findings"] if d["rule"].startswith("GEN-")]
        self.assertEqual(gen, [], "baris `$function` harus dicocokkan aturan spesifik DTP-032, bukan aturan kompiler umum")

    def test_recovered_ndk_warning_does_not_become_the_primary_cause(self):
        ndk = by_rule(self.r, "DTP-002")
        self.assertEqual(len(ndk), 1)
        self.assertEqual(ndk[0]["severity"], "warning")
        self.assertTrue(ndk[0]["recovered"])

    def test_rule_matches_only_the_function_placeholder(self):
        # error kompilasi lain di libunbound_wrap.c tidak boleh dianggap kasus ini
        other = analyze_text("libunbound/python/libunbound_wrap.c:10:3: error: use of undeclared identifier 'foo'\n")[0]
        self.assertEqual(by_rule(other, "DTP-032"), [])
        mine = analyze_text("libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '$function'\n")[0]
        self.assertEqual(len(by_rule(mine, "DTP-032")), 1)


class ApkBootstrapAndPrefixRuleTests(unittest.TestCase):
    """Keluaran `scripts/verify-apk-bootstrap.py` dan `scripts/verify-bootstrap.sh` (kit 1.6.1)."""

    def test_apk_with_official_bootstrap_is_reported_with_the_architecture(self):
        log = ("[ERROR] app-debug.apk (arm64-v8a): APK memuat bootstrap yang BERBEDA dari dist/bootstrap-aarch64.zip "
               "(2 berkas beda isi, 0 hanya di APK, 0 hanya di dist). Bootstrap di APK memuat prefix /data/data/com.termux/ (2 berkas) dan TIDAK memuat "
               "/data/data/com.destian.termux/: itu bootstrap RESMI Termux.\n"
               "[ERROR] Isi APK tidak sesuai dengan bootstrap buatan workflow. APK ini jangan dipasang.\n")
        r = analyze_text(log, job_status="failure")[0]
        d = primary(r)
        self.assertEqual(d["rule"], "DTP-033")
        self.assertIn("bootstrap-aarch64.zip", d["cause"])
        self.assertTrue(any("idResmiTermux" in f for f in d["fixes"]))
        self.assertTrue(any("JANGAN memasang" in f for f in d["fixes"]))
        self.assertNotIn("{", d["cause"] + "".join(d["fixes"]))

    def test_stale_core_prefix_names_archive_and_app(self):
        log = ("[VERIFY ERROR] berkas inti masih menyebut /data/data/com.termux/:\n  - bin/login\n"
               "[VERIFY ERROR] Bootstrap dist/bootstrap-aarch64.zip berprefix com.termux, bukan com.destian.termux. App akan gagal jalan "
               "(exec login: No such file or directory). Bangun ulang bootstrap; jangan memakai bootstrap resmi Termux.\n")
        d = by_rule(analyze_text(log, job_status="failure")[0], "DTP-034")
        self.assertEqual(len(d), 1)
        self.assertIn("dist/bootstrap-aarch64.zip", d[0]["cause"])
        self.assertIn("com.destian.termux", d[0]["cause"])
        self.assertNotIn("{", d[0]["cause"] + "".join(d[0]["fixes"]))

    def test_missing_new_prefix_is_also_dtp_034(self):
        log = ("[VERIFY ERROR] Tidak ada satu pun berkas di dist/bootstrap-aarch64.zip yang memuat prefix /data/data/com.destian.termux/: "
               "bootstrap ini bukan untuk com.destian.termux.\n")
        d = by_rule(analyze_text(log, job_status="failure")[0], "DTP-034")
        self.assertEqual(len(d), 1)
        self.assertIn("com.destian.termux", d[0]["cause"])

    def test_documentation_only_warning_is_not_an_error(self):
        log = "[PERINGATAN] berkas non-inti masih menyebut /data/data/com.termux/ (tidak menggagalkan build):\n  - share/doc/contoh/README\n"
        r = analyze_text(log)[0]
        self.assertEqual(by_rule(r, "DTP-034"), [])
        self.assertEqual(by_rule(r, "DTP-033"), [])


class GradleOfficialIdScanTests(unittest.TestCase):
    """PRJ-GRADLE-001 (kit 1.6.1): pembanding ID resmi di build.gradle ikut terganti saat penggantian massal nama package."""

    @staticmethod
    def light_copy(dest):
        shutil.copytree(str(ROOT), str(dest), ignore=shutil.ignore_patterns(".git", ".work", "dist", "diagnosis", "__pycache__", "termux-packages"))
        return Path(dest)

    def test_fixed_project_has_no_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.light_copy(Path(tmp) / "proj")
            self.assertEqual([d for d in scan_result(root)["findings"] if d["rule"] == "PRJ-GRADLE-001"], [])

    def test_kit_160_bug_is_reported_with_line_and_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.light_copy(Path(tmp) / "proj")
            gradle = root / "dtp-app" / "app" / "build.gradle"
            text = gradle.read_text(encoding="utf-8")
            self.assertEqual(text.count("idAplikasi != project.ext.idResmiTermux"), 1)
            gradle.write_text(text.replace("idAplikasi != project.ext.idResmiTermux", 'idAplikasi != "com.destian.termux"'), encoding="utf-8")
            hits = [d for d in scan_result(root)["findings"] if d["rule"] == "PRJ-GRADLE-001"]
            self.assertEqual(len(hits), 1)
            self.assertIn("com.destian.termux", hits[0]["cause"])
            self.assertIn("idResmiTermux", hits[0]["cause"])
            self.assertEqual(hits[0]["severity"], "error")
            self.assertNotIn("{", hits[0]["cause"] + "".join(hits[0]["fixes"]))

    def test_both_comparisons_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.light_copy(Path(tmp) / "proj")
            gradle = root / "dtp-app" / "app" / "build.gradle"
            text = gradle.read_text(encoding="utf-8").replace("idAplikasi == project.ext.idResmiTermux", 'idAplikasi == "com.destian.termux"')
            gradle.write_text(text, encoding="utf-8")
            hits = [d for d in scan_result(root)["findings"] if d["rule"] == "PRJ-GRADLE-001"]
            self.assertEqual(len(hits), 1, "pembanding task clean juga harus dilaporkan")


if __name__ == "__main__":
    unittest.main(verbosity=1)
