"""Antarmuka baris perintah Destian Doctor."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from . import RULESET_DATE, __version__
from . import rules as R
from . import report, scan, sources
from .engine import Analyzer, Finding, build_result, make_static, redact
from .model import ERROR, INFO, SEVERITY_RANK, WARNING

DEFAULT_OUT = "diagnosis"
REPORT_BASENAME = "diagnosis-report"
FORMATS = ("html", "md", "json")


def _default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--root", default=None, help="Folder root project (bawaan: folder induk dari scripts/).")
    p.add_argument("--out", default=DEFAULT_OUT, help="Folder keluaran laporan (bawaan: %(default)s).")
    p.add_argument("--format", default="html,md,json", help="Format laporan: html,md,json atau all (bawaan: html,md,json).")
    p.add_argument("--github", action="store_true", help="Mode GitHub Actions: tulis ringkasan ke $GITHUB_STEP_SUMMARY dan cetak anotasi.")
    p.add_argument("--exit-code", action="store_true", help="Kembalikan kode 1 bila ada error (bawaan: selalu 0).")
    p.add_argument("--strict", action="store_true", help="Dengan --exit-code: peringatan juga dianggap gagal.")
    p.add_argument("--min-severity", choices=("error", "warning", "info"), default="info", help="Tingkat terendah yang ditampilkan.")
    p.add_argument("--context", action="append", default=[], metavar="KUNCI=NILAI", help="Keterangan tambahan di laporan (boleh berulang).")
    p.add_argument("--inputs", choices=("auto", "a", "b", "none"), default="auto",
                   help="Validasi input workflow dari variabel lingkungan: a=jalur A (TERMUX_*), b=jalur B (IN_*), auto=deteksi.")
    p.add_argument("--probe", action="store_true", help="Cek DNS/TCP ke server sumber (butuh internet).")
    p.add_argument("--probe-host", action="append", default=[], metavar="HOST", help="Host tambahan untuk --probe.")
    p.add_argument("--no-shellcheck", action="store_true", help="Lewati shellcheck pada pemindaian proyek.")
    p.add_argument("--quiet", action="store_true", help="Jangan cetak ringkasan ke terminal.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="destian-doctor", description="Detektor error/warning Termux Destian Induk: lokasi, penyebab, cara memperbaiki, laporan unduhan.")
    parser.add_argument("--version", action="version", version="Destian Doctor %s (aturan %s)" % (__version__, RULESET_DATE))
    sub = parser.add_subparsers(dest="command")
    pa = sub.add_parser("analyze", help="Analisis log: berkas, folder, .zip/.gz (arsip log GitHub), atau - untuk stdin.")
    pa.add_argument("logs", nargs="*", help="Berkas/folder log; - membaca stdin. Boleh kosong (hanya status langkah/input/--scan).")
    pa.add_argument("--job-status", default=None, help="Status job: success, failure, cancelled.")
    pa.add_argument("--step", action="append", default=[], metavar="NAMA=HASIL", help="Hasil langkah workflow (boleh berulang).")
    pa.add_argument("--note-file", action="append", default=[], metavar="BERKAS", help="Sertakan isi berkas apa adanya sebagai catatan.")
    pa.add_argument("--scan", action="store_true", help="Sekalian pindai proyek (struktur, YAML, shell, patch, dst).")
    _add_common(pa)
    ps = sub.add_parser("scan", help="Pindai proyek, lingkungan, dan (opsional) input workflow sebelum build/push.")
    _add_common(ps)
    pr = sub.add_parser("rules", help="Tampilkan daftar aturan deteksi.")
    pr.add_argument("--markdown", action="store_true", help="Keluarkan katalog dalam Markdown (dipakai docs/ERROR-CATALOG.md).")
    pr.add_argument("--category", default=None, help="Filter awalan ID, mis. NET atau GRD.")
    pe = sub.add_parser("explain", help="Jelaskan satu aturan (penyebab dan cara memperbaiki).")
    pe.add_argument("rule_id")
    return parser


# --------------------------------------------------------------------------------------------------
def _parse_kv(items: List[str], sep: str = "=") -> Dict[str, str]:
    out: Dict[str, str] = {}
    for item in items:
        if sep in item:
            k, _, v = item.partition(sep)
            out[k.strip()[:60]] = redact(v.strip())[:200]
    return out


def _parse_steps(items: List[str]) -> List[Tuple[str, str]]:
    out = []
    for item in items:
        if "=" in item:
            name, _, outcome = item.rpartition("=")
            out.append((redact(name.strip())[:120], outcome.strip().lower()[:20]))
    return out


def _formats(arg: str) -> List[str]:
    if arg.strip().lower() == "all":
        return list(FORMATS)
    chosen = [f.strip().lower() for f in arg.split(",") if f.strip()]
    bad = [f for f in chosen if f not in FORMATS]
    if bad:
        raise SystemExit("Format tidak dikenal: %s (pilih html, md, json, all)" % ", ".join(bad))
    return chosen or list(FORMATS)


def _hosts_from(analyzer: Optional[Analyzer]) -> List[str]:
    hosts: List[str] = []
    if analyzer:
        for f in analyzer.findings:
            for o in f.occ:
                h = o.groups.get("host") or urlparse(o.groups.get("url", "")).hostname or ""
                if h and h not in hosts:
                    hosts.append(h)
    return hosts


def _read_note(path: str, title_prefix: str = "Catatan dari skrip build") -> Optional[Dict[str, str]]:
    p = Path(path)
    try:
        if not p.is_file() or p.stat().st_size == 0:
            return None
        text = p.read_text(encoding="utf-8", errors="replace")[:20000]
    except OSError:
        return None
    return {"title": "%s: %s" % (title_prefix, p.name), "text": redact(text)}


def _write_reports(result: Dict[str, Any], out_dir: Path, formats: List[str]) -> Dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    writers = {"html": report.to_html, "md": report.to_markdown, "json": report.to_json}
    files: Dict[str, str] = {}
    for fmt in formats:
        path = out_dir / ("%s.%s" % (REPORT_BASENAME, fmt))
        path.write_text(writers[fmt](result), encoding="utf-8")
        files[fmt] = str(path)
    return files


def _download_hints(files: Dict[str, str], github: bool) -> List[str]:
    first = files.get("html") or next(iter(files.values()), "")
    if not first:
        return []
    plat = scan.detect_platform()
    if plat == "GitHub Actions":
        return []
    if plat == "Termux":
        dl = Path.home() / "storage" / "downloads"
        if dl.is_dir():
            return ["Salin ke penyimpanan HP: cp %s ~/storage/downloads/   (lalu buka dari aplikasi File/Peramban)" % first]
        return ["Beri akses penyimpanan dulu: termux-setup-storage, lalu: cp %s ~/storage/downloads/" % first]
    if plat == "Google Cloud Shell":
        return ["Unduh: menu ⋮ (More) di Cloud Shell → Download, lalu isi path: %s" % first]
    return ["Buka %s di peramban untuk membaca laporan." % first]


def _finish(result: Dict[str, Any], args: argparse.Namespace, files: Dict[str, str]) -> int:
    run_no = os.environ.get("GITHUB_RUN_NUMBER", "")
    if args.github:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            hint = ("Laporan lengkap (HTML, Markdown, JSON) ada di artifact **termux-destian-diagnosis-%s** pada halaman run ini."
                    % run_no) if run_no else "Laporan lengkap ada di artifact diagnosis pada halaman run ini."
            try:
                with open(summary_path, "a", encoding="utf-8") as fh:
                    fh.write(report.to_step_summary(result, hint) + "\n")
            except OSError as exc:
                print("Peringatan: gagal menulis ringkasan Actions: %s" % exc, file=sys.stderr)
        for line in report.to_annotations(result):
            print(line)
    if not args.quiet:
        print(report.to_console(result, files, _download_hints(files, args.github)))
    counts = result["verdict"]["counts"]
    if args.exit_code and (counts["error"] or (args.strict and counts["warning"])):
        return 1
    return 0


# --------------------------------------------------------------------------------------------------
def cmd_analyze(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else _default_root()
    analyzer = Analyzer(root)
    static: List[Finding] = []
    for spec in sources.expand(args.logs):
        if spec.status != "ok":
            analyzer.add_skipped(spec.name, spec.status, spec.note, spec.size)
            if spec.status in ("tidak ada", "tidak terbaca", "biner", "terlalu besar"):
                static.append(make_static("PRJ-SRC-001", {"source": spec.name, "detail": "%s (%s)." % (spec.status, spec.note or "dilewati")},
                                          source=spec.name))
            continue
        try:
            with sources.open_lines(spec) as lines:
                analyzer.feed(spec.name, lines, spec.size)
        except (OSError, EOFError, ValueError) as exc:
            analyzer.add_skipped(spec.name, "tidak terbaca", str(exc)[:120], spec.size)
    scan_stats: Dict[str, Any] = {}
    eff_root = root
    if args.scan:
        found, scan_stats, eff_root = scan.scan_project(root, not args.no_shellcheck)
        static += found
    facts, env_findings = scan.collect_environment(
        eff_root, include="all" if args.scan else ("resources" if scan.detect_platform() == "GitHub Actions" else "none"))
    static += env_findings
    if args.scan and scan_stats:
        facts["Pemindaian proyek"] = "%s berkas teks, %s skrip shell, %s workflow, %s patch" % (
            scan_stats.get("berkas_teks", 0), scan_stats.get("skrip_shell", 0), scan_stats.get("workflow_yaml", 0), scan_stats.get("patch", 0))
    if args.inputs != "none":
        static += scan.check_inputs(dict(os.environ), None if args.inputs == "auto" else args.inputs, eff_root)
    steps = _parse_steps(args.step)
    status = (args.job_status or "").strip().lower()
    probe_rows: List[Dict[str, Any]] = []
    if args.probe and status != "success":
        probe_rows, probe_findings = scan.probe_hosts(scan.DEFAULT_PROBE_HOSTS + _hosts_from(analyzer) + args.probe_host,
                                                      log_hosts=_hosts_from(analyzer))
        static += probe_findings
    notes = [n for n in (_read_note(p) for p in args.note_file) if n]
    result = build_result(root=eff_root, mode="analyze", analyzer=analyzer, static=static, job_status=status or None, steps=steps,
                          context=_parse_kv(args.context), environment=facts, probe=probe_rows, notes=notes,
                          min_severity=args.min_severity)
    files = _write_reports(result, Path(args.out), _formats(args.format))
    return _finish(result, args, files)


def cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else _default_root()
    static, stats, eff_root = scan.scan_project(root, not args.no_shellcheck)
    facts, env_findings = scan.collect_environment(eff_root)
    static += env_findings
    facts["Pemindaian proyek"] = "%s berkas teks, %s skrip shell, %s workflow, %s patch" % (
        stats.get("berkas_teks", 0), stats.get("skrip_shell", 0), stats.get("workflow_yaml", 0), stats.get("patch", 0))
    if args.inputs != "none":
        static += scan.check_inputs(dict(os.environ), None if args.inputs == "auto" else args.inputs, eff_root)
    probe_rows: List[Dict[str, Any]] = []
    if args.probe:
        probe_rows, probe_findings = scan.probe_hosts(scan.DEFAULT_PROBE_HOSTS + args.probe_host)
        static += probe_findings
    result = build_result(root=eff_root, mode="scan", analyzer=None, static=static, context=_parse_kv(args.context),
                          environment=facts, probe=probe_rows, min_severity=args.min_severity)
    files = _write_reports(result, Path(args.out), _formats(args.format))
    return _finish(result, args, files)


_PH = re.compile(r"\{([a-z_]+)(?:\|[^{}]*)?\}")


def _catalog_text(text: str) -> str:
    return _PH.sub(lambda m: "‹%s›" % m.group(1), text)


GROUPS = [("DTP", "Project Termux Destian (build bootstrap/APK)"), ("PAT", "Patch"), ("GIT", "Git, push, dan gh CLI"),
          ("GHA", "GitHub Actions"), ("DKR", "Docker"), ("GRD", "Gradle, Java, dan Android"), ("APT", "apt/dpkg"),
          ("PY", "Python"), ("TMX", "Termux"), ("SHL", "Shell/Bash"), ("NET", "Jaringan dan unduhan"),
          ("SYS", "Sumber daya sistem"), ("GEN", "Umum"), ("PRJ", "Pemeriksaan proyek, lingkungan, dan input")]


def catalog_markdown(prefix: Optional[str] = None) -> str:
    out = ["# Katalog aturan Destian Doctor", "",
           "Dibuat otomatis oleh `python3 scripts/destian-doctor.py rules --markdown` (aturan %s). Jangan disunting manual;" % RULESET_DATE,
           "ubah aturan di `scripts/destian_doctor/rules_*.py` lalu buat ulang berkas ini.", "",
           "Jumlah aturan: %d (pola log: %d, pemeriksaan proyek/lingkungan/input: %d)." % (
               len(R.ALL_RULES), len(R.LOG_RULES), len(R.STATIC_RULES)), ""]
    for pfx, title in GROUPS:
        if prefix and not pfx.startswith(prefix.upper()):
            continue
        items = [r for r in R.ALL_RULES if r.id.startswith(pfx + "-")]
        if not items:
            continue
        out += ["## %s (%s)" % (title, pfx), ""]
        for r in items:
            out += ["### %s — %s" % (r.id, _catalog_text(r.title)), "",
                    "- Tingkat: **%s** · peran: %s · keyakinan: %s%s" % (
                        report.SEV_LABEL[r.severity], report.ROLE_LABEL.get(r.role, r.role), r.confidence,
                        " · dibuat oleh kode (bukan pola baris)" if not r.compiled else ""),
                    "- Penyebab: %s" % _catalog_text(r.cause)]
            if r.example:
                out.append("- Contoh yang benar: `%s`" % r.example)
            out.append("- Cara memperbaiki:")
            out += ["  %d. %s" % (i, _catalog_text(f)) for i, f in enumerate(r.fixes, 1)]
            if r.compiled and r.sample:
                first = r.sample.splitlines()[0].replace("`", "'")
                out.append("- Contoh baris yang dikenali: `%s`" % first[:160])
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def cmd_rules(args: argparse.Namespace) -> int:
    if args.markdown:
        sys.stdout.write(catalog_markdown(args.category))
        return 0
    for r in R.ALL_RULES:
        if args.category and not r.id.startswith(args.category.upper()):
            continue
        print("%-13s %-10s %-9s %s" % (r.id, report.SEV_LABEL[r.severity], r.confidence, _catalog_text(r.title)))
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    rule = R.RULES_BY_ID.get(args.rule_id.upper())
    if not rule:
        print("Aturan tidak ditemukan: %s. Lihat daftar: destian-doctor rules" % args.rule_id, file=sys.stderr)
        return 2
    print("%s — %s" % (rule.id, _catalog_text(rule.title)))
    print("Tingkat: %s | kategori: %s | peran: %s | keyakinan: %s" % (
        report.SEV_LABEL[rule.severity], rule.category, report.ROLE_LABEL.get(rule.role, rule.role), rule.confidence))
    print("\nPenyebab:\n  %s" % _catalog_text(rule.cause))
    print("\nCara memperbaiki:")
    for i, f in enumerate(rule.fixes, 1):
        print("  %d. %s" % (i, _catalog_text(f)))
    if rule.example:
        print("\nContoh yang benar: %s" % rule.example)
    if rule.refs:
        print("\nBaca juga: %s" % ", ".join(rule.refs))
    if rule.sample and rule.compiled:
        print("\nContoh baris yang dikenali:\n  %s" % rule.sample.splitlines()[0])
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")      # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        return {"analyze": cmd_analyze, "scan": cmd_scan, "rules": cmd_rules, "explain": cmd_explain}[args.command](args)
    except KeyboardInterrupt:
        print("Dibatalkan.", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0
