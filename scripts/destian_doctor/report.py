"""Penulis laporan: JSON, Markdown, HTML mandiri, ringkasan GitHub Actions, anotasi, dan tampilan terminal."""
from __future__ import annotations

import html
import json
import re
from typing import Any, Dict, List, Optional, Tuple

TITLE = "Laporan Diagnosis — Termux Destian Induk"
SEV_LABEL = {"error": "ERROR", "warning": "PERINGATAN", "info": "INFO"}
ROLE_LABEL = {"root": "penyebab", "symptom": "akibat dari masalah lain", "note": "catatan"}
MODE_LABEL = {"analyze": "analisis log", "scan": "pemindaian proyek"}


# --------------------------------------------------------------------------------------------------
# Bahan bersama
# --------------------------------------------------------------------------------------------------
def location_rows(d: Dict[str, Any]) -> List[Tuple[str, str]]:
    w = d["where"]
    rows: List[Tuple[str, str]] = []
    if w.get("source") and w.get("line"):
        extra = ""
        if d["count"] > 1:
            shown = ", ".join(str(n) for n in w["lines"][:8]) + ("…" if len(w["lines"]) > 8 else "")
            extra = " (muncul %d× — baris %s)" % (d["count"], shown)
        rows.append(("Di log", "%s baris %s%s" % (w["source"], w["line"], extra)))
    elif w.get("source") and w["source"] != "-":
        rows.append(("Sumber", w["source"]))
    if w.get("stage_text"):
        rows.append(("Tahap", w["stage_text"]))
    c = w.get("code")
    if c and c.get("file"):
        loc = c["file"] + (":%s" % c["line"] if c.get("line") else "") + (":%s" % c["column"] if c.get("column") else "")
        rows.append(("Di kode", loc + ("" if c.get("in_project") else " (di luar project ini)")))
    return rows


def counts_text(r: Dict[str, Any]) -> str:
    c = r["verdict"]["counts"]
    return "%d error · %d peringatan · %d info" % (c["error"], c["warning"], c["info"])


def meta_line(r: Dict[str, Any]) -> str:
    t = r["tool"]
    return "Dibuat %s · Destian Doctor %s · kit %s · mode: %s" % (
        r["generated_at"], t["version"], t["kit_version"], MODE_LABEL.get(r["mode"], r["mode"]))


def fence(text: str) -> str:
    longest = max([len(m.group(0)) for m in re.finditer(r"`+", text)] + [2])
    return "`" * max(3, longest + 1)


def code_block(lines: List[str]) -> str:
    body = "\n".join(lines)
    f = fence(body)
    return "%s\n%s\n%s" % (f, body, f)


def snippet_lines(d: Dict[str, Any]) -> List[str]:
    width = max([len(str(s["line"])) for s in d["snippet"]] + [1])
    return ["%s %s | %s" % (">" if s["match"] else " ", str(s["line"]).rjust(width), s["text"]) for s in d["snippet"]]


def code_snippet_lines(c: Dict[str, Any]) -> List[str]:
    rows = c.get("snippet") or []
    width = max([len(str(s["line"])) for s in rows] + [1])
    return ["%s %s | %s" % (">" if s["match"] else " ", str(s["line"]).rjust(width), s["text"]) for s in rows]


def md_cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def finding_by_id(r: Dict[str, Any], fid: Optional[str]) -> Optional[Dict[str, Any]]:
    for d in r["findings"]:
        if d["id"] == fid:
            return d
    return None


def to_json(r: Dict[str, Any]) -> str:
    return json.dumps(r, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


# --------------------------------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------------------------------
def _md_finding(d: Dict[str, Any], level: str = "###") -> List[str]:
    out = ["%s [%s] %s — `%s`" % (level, d["id"], d["title"], d["rule"]), ""]
    meta = "**%s**" % SEV_LABEL[d["severity"]]
    meta += " · %s · keyakinan %s" % (ROLE_LABEL.get(d["role"], d["role"]), d["confidence"])
    if d["recovered"]:
        meta += " · **pulih** (%s)" % (d.get("recovered_note") or "build akhirnya berhasil")
    out += [meta, ""]
    for label, text in location_rows(d):
        out.append("- **%s:** %s" % (label, text if label != "Di kode" else "`%s`" % text))
    if d["message"]:
        out.append("- **Pesan asli:** `%s`" % d["message"].replace("`", "'"))
    out += ["", "**Penyebab:** %s" % d["cause"], ""]
    if d["example"]:
        out += ["**Contoh yang benar:** `%s`" % d["example"], ""]
    if d["fixes"]:
        out.append("**Cara memperbaiki:**")
        out += ["%d. %s" % (i, f) for i, f in enumerate(d["fixes"], 1)]
        out.append("")
    if d["snippet"]:
        out += ["Cuplikan log:", "", code_block(snippet_lines(d)), ""]
    c = d["where"].get("code")
    if c and c.get("snippet"):
        out += ["Cuplikan kode `%s`:" % c["file"], "", code_block(code_snippet_lines(c)), ""]
    if d["refs"]:
        out += ["Baca juga: " + ", ".join("`%s`" % x for x in d["refs"]), ""]
    return out


def _md_table(headers: List[str], rows: List[List[Any]]) -> List[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        out.append("| " + " | ".join(md_cell(c) for c in row) + " |")
    return out + [""]


def to_markdown(r: Dict[str, Any]) -> str:
    v = r["verdict"]
    out = ["# %s" % TITLE, "", "> **%s**  " % v["label"], "> %s" % counts_text(r), "", meta_line(r) + "  "]
    if r["context"]:
        out.append("Konteks: " + "; ".join("%s=%s" % (k, val) for k, val in r["context"].items()))
    out.append("")
    primary = finding_by_id(r, r["primary"])
    if primary:
        out += ["## Penyebab utama", ""] + _md_finding(primary, "###")
    if r["fix_plan"]:
        out += ["## Rencana perbaikan (urut)", ""]
        out += ["%d. %s  _(%s)_" % (i, p["text"], ", ".join(p["from"])) for i, p in enumerate(r["fix_plan"], 1)]
        out.append("")
    if r["findings"]:
        out += ["## Ringkasan temuan", ""]
        out += _md_table(["ID", "Tingkat", "Aturan", "Judul", "Lokasi"],
                         [[d["id"], SEV_LABEL[d["severity"]], d["rule"], d["title"],
                           "; ".join("%s: %s" % kv for kv in location_rows(d) if kv[0] in ("Di log", "Di kode", "Sumber"))]
                          for d in r["findings"]])
        out += ["## Detail temuan", ""]
        for d in r["findings"]:
            if d["id"] != r["primary"]:
                out += _md_finding(d)
    else:
        out += ["## Temuan", "", "Tidak ada temuan.", ""]
    if r["overflow"]:
        out += ["_Temuan tambahan yang tidak ditampilkan (batas per aturan): %s._" % ", ".join(
            "%s ×%d" % (k, n) for k, n in sorted(r["overflow"].items())), ""]
    if r["steps"]:
        out += ["## Langkah workflow", ""] + _md_table(["Langkah", "Hasil"], [[s["name"], s["outcome"]] for s in r["steps"]])
    if r["probe"]:
        out += ["## Pemeriksaan jaringan (saat diagnosis)", ""]
        out += _md_table(["Host", "DNS", "TCP 443", "Waktu", "Keterangan"],
                         [[p["host"], "ok" if p["dns"] else "GAGAL", "ok" if p["tcp"] else "GAGAL",
                           ("%d ms" % p["ms"]) if p["ms"] is not None else "-", p["detail"]] for p in r["probe"]])
    if r["environment"]:
        out += ["## Lingkungan", ""] + _md_table(["Item", "Nilai"], [[k, v] for k, v in r["environment"].items()])
    if r["sources"]:
        out += ["## Sumber yang dianalisis", ""]
        out += _md_table(["Sumber", "Baris", "Ukuran", "Status", "Temuan"],
                         [[s["name"], s["lines"], ("%d B" % s["size"]) if s["size"] is not None else "-",
                           s["status"] + (": " + s["note"] if s["note"] else ""), s["findings"]] for s in r["sources"]])
    for note in r["notes"]:
        out += ["## %s" % note["title"], "", code_block(note["text"].splitlines()[:60]), ""]
    out += ["## Keterbatasan", ""] + ["- %s" % x for x in r["limitations"]] + [""]
    return "\n".join(out)


# --------------------------------------------------------------------------------------------------
# Ringkasan GitHub Actions (dibatasi ukuran)
# --------------------------------------------------------------------------------------------------
def to_step_summary(r: Dict[str, Any], artifact_hint: str = "", max_bytes: int = 60000) -> str:
    v = r["verdict"]
    icon = {"gagal": "❌", "peringatan": "⚠️", "bersih": "✅"}.get(v["status"], "ℹ️")
    out = ["## %s Diagnosis build — %s" % (icon, v["label"]), "", counts_text(r) + "  ", meta_line(r), ""]
    primary = finding_by_id(r, r["primary"])
    if primary:
        out += ["### Penyebab utama", "", "**[%s] %s** (`%s`)" % (primary["id"], primary["title"], primary["rule"]), ""]
        for label, text in location_rows(primary):
            out.append("- **%s:** %s" % (label, text))
        if primary["message"]:
            out.append("- **Pesan asli:** `%s`" % primary["message"].replace("`", "'")[:200])
        out += ["", primary["cause"], ""]
        if primary["fixes"]:
            out += ["**Cara memperbaiki:**"] + ["%d. %s" % (i, f) for i, f in enumerate(primary["fixes"], 1)] + [""]
    others = [d for d in r["findings"] if d["id"] != r["primary"] and d["severity"] in ("error", "warning")]
    if others:
        out += ["### Temuan lain", ""]
        out += _md_table(["ID", "Tingkat", "Judul", "Lokasi"],
                         [[d["id"], SEV_LABEL[d["severity"]], d["title"],
                           "; ".join("%s" % t for k, t in location_rows(d) if k in ("Di log", "Di kode"))] for d in others[:15]])
        if len(others) > 15:
            out += ["_… dan %d temuan lain ada di laporan lengkap._" % (len(others) - 15), ""]
    if artifact_hint:
        out += ["📥 " + artifact_hint, ""]
    text = "\n".join(out)
    data = text.encode("utf-8")
    if len(data) > max_bytes:
        trailer = "\n\n_(ringkasan dipotong; lihat laporan lengkap pada artifact)_\n"
        text = data[:max(0, max_bytes - len(trailer.encode("utf-8")))].decode("utf-8", errors="ignore") + trailer
    return text


# --------------------------------------------------------------------------------------------------
# Anotasi GitHub Actions
# --------------------------------------------------------------------------------------------------
def _esc_data(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _esc_prop(s: str) -> str:
    return _esc_data(s).replace(":", "%3A").replace(",", "%2C")


def to_annotations(r: Dict[str, Any], limit: int = 10) -> List[str]:
    out: List[str] = []
    used = {"error": 0, "warning": 0}
    for d in r["findings"]:
        if d["severity"] not in used or used[d["severity"]] >= limit or d["role"] == "note" or d["rule"].startswith("PRJ-NET"):
            continue
        used[d["severity"]] += 1
        props = ["title=%s" % _esc_prop("%s %s" % (d["rule"], d["title"])[:120])]
        c = d["where"].get("code")
        if c and c.get("in_project") and c.get("file"):
            props.insert(0, "file=%s" % _esc_prop(c["file"]))
            if c.get("line"):
                props.insert(1, "line=%s" % c["line"])
                if c.get("column"):
                    props.insert(2, "col=%s" % c["column"])
        msg = d["cause"][:400]
        if d["fixes"]:
            msg += " — Perbaikan: " + d["fixes"][0][:200]
        out.append("::%s %s::%s" % ("error" if d["severity"] == "error" else "warning", ",".join(props), _esc_data(msg)))
    return out


# --------------------------------------------------------------------------------------------------
# HTML mandiri (tanpa JavaScript, tanpa aset eksternal)
# --------------------------------------------------------------------------------------------------
_CSS = """
:root{--bg:#fff;--fg:#1f2328;--muted:#59636e;--card:#f6f8fa;--line:#d1d9e0;--err:#cf222e;--warn:#9a6700;--info:#0969da;--ok:#1a7f37;--code:#eff2f5}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--card:#151b23;--line:#3d444d;--err:#ff7b72;--warn:#d29922;--info:#58a6ff;--ok:#3fb950;--code:#212830}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:920px;margin:0 auto;padding:16px 14px 56px}
h1{font-size:1.45rem;margin:.2rem 0 .3rem}h2{font-size:1.2rem;margin:2rem 0 .6rem;padding-bottom:.3rem;border-bottom:1px solid var(--line)}
h3{font-size:1.05rem;margin:0 0 .5rem;line-height:1.35}
.meta{color:var(--muted);font-size:.86rem}
.banner{border-radius:12px;padding:14px 16px;margin:14px 0;border:1px solid var(--line);background:var(--card);border-left:6px solid var(--muted)}
.banner.gagal{border-left-color:var(--err)}.banner.peringatan{border-left-color:var(--warn)}.banner.bersih{border-left-color:var(--ok)}
.banner b{font-size:1.1rem}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.chip{border:1px solid var(--line);border-radius:999px;padding:2px 12px;font-size:.85rem;background:var(--bg)}
.chip.e{color:var(--err)}.chip.w{color:var(--warn)}.chip.i{color:var(--info)}
article{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin:12px 0;border-left-width:6px}
article.error{border-left-color:var(--err)}article.warning{border-left-color:var(--warn)}article.info{border-left-color:var(--info)}
article.primary{box-shadow:0 0 0 2px var(--err) inset}
.badge{display:inline-block;font-size:.72rem;font-weight:700;letter-spacing:.03em;padding:1px 8px;border-radius:6px;color:#fff;vertical-align:middle}
.badge.error{background:var(--err)}.badge.warning{background:var(--warn)}.badge.info{background:var(--info)}
.rid{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.8rem;color:var(--muted)}
dl{margin:.4rem 0}dt{font-weight:600;margin-top:.55rem}dd{margin:.1rem 0 0}
ol{margin:.3rem 0 .3rem 1.2rem;padding:0}li{margin:.25rem 0}
code{background:var(--code);padding:1px 5px;border-radius:5px;font:.88em ui-monospace,Menlo,Consolas,monospace;word-break:break-word}
pre{background:var(--code);padding:10px 12px;border-radius:8px;overflow-x:auto;font:.8rem/1.45 ui-monospace,Menlo,Consolas,monospace;margin:.4rem 0;white-space:pre-wrap;word-break:break-word}
pre .m{background:rgba(207,34,46,.18);display:block;margin:0 -12px;padding:0 12px}
details{margin:.45rem 0}summary{cursor:pointer;color:var(--info);font-size:.92rem}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.88rem}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}th{background:var(--card)}
.ok{color:var(--ok)}.bad{color:var(--err)}
.muted{color:var(--muted)}footer{margin-top:2rem}
"""


def _h(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _rich(text: str) -> str:
    """Escape HTML lalu ubah `kode` dan **tebal** menjadi tag. Aman karena escape dilakukan lebih dulu."""
    s = html.escape(str(text), quote=True)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def _pre(rows: List[Dict[str, Any]]) -> str:
    width = max([len(str(s["line"])) for s in rows] + [1])
    body = ""
    for i, s in enumerate(rows):
        line = "%s | %s" % (str(s["line"]).rjust(width), html.escape(s["text"]))
        if s["match"]:
            body += '<span class="m">%s</span>' % line      # elemen blok sudah berakhir di baris baru: tanpa "\n" tambahan
        else:
            body += line + ("\n" if i < len(rows) - 1 else "")
    return "<pre>%s</pre>" % body


def _html_finding(d: Dict[str, Any], primary: bool) -> str:
    cls = "%s%s" % (d["severity"], " primary" if primary else "")
    out = ['<article class="%s" id="%s">' % (cls, _h(d["id"])),
           '<h3><span class="badge %s">%s</span> <span class="rid">%s · %s</span><br>%s</h3>' % (
               d["severity"], SEV_LABEL[d["severity"]], _h(d["id"]), _h(d["rule"]), _rich(d["title"]))]
    meta = "%s · keyakinan %s" % (ROLE_LABEL.get(d["role"], d["role"]), d["confidence"])
    if d["recovered"]:
        meta = _h(meta) + " · <b>pulih</b> (%s)" % _h(d.get("recovered_note") or "build akhirnya berhasil")
    else:
        meta = _h(meta)
    out.append('<div class="meta">%s</div><dl>' % meta)
    for label, text in location_rows(d):
        out.append("<dt>%s</dt><dd>%s</dd>" % (_h(label), "<code>%s</code>" % _h(text) if label == "Di kode" else _h(text)))
    if d["message"]:
        out.append("<dt>Pesan asli</dt><dd><code>%s</code></dd>" % _h(d["message"]))
    out.append("<dt>Penyebab</dt><dd>%s</dd>" % _rich(d["cause"]))
    if d["example"]:
        out.append("<dt>Contoh yang benar</dt><dd><code>%s</code></dd>" % _h(d["example"]))
    if d["fixes"]:
        out.append("<dt>Cara memperbaiki</dt><dd><ol>%s</ol></dd>" % "".join("<li>%s</li>" % _rich(f) for f in d["fixes"]))
    out.append("</dl>")
    if d["snippet"]:
        a, b = d["snippet"][0]["line"], d["snippet"][-1]["line"]
        out.append("<details%s><summary>Cuplikan log (baris %s–%s)</summary>%s</details>" % (
            " open" if primary else "", a, b, _pre(d["snippet"])))
    c = d["where"].get("code")
    if c and c.get("snippet"):
        out.append("<details open><summary>Cuplikan kode %s</summary>%s</details>" % (_h(c["file"]), _pre(c["snippet"])))
    if d["refs"]:
        out.append('<div class="meta">Baca juga: %s</div>' % ", ".join("<code>%s</code>" % _h(x) for x in d["refs"]))
    out.append("</article>")
    return "".join(out)


def _html_table(headers: List[str], rows: List[List[str]]) -> str:
    head = "".join("<th>%s</th>" % _h(x) for x in headers)
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
    return '<div class="tw"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, body)


def to_html(r: Dict[str, Any]) -> str:
    v = r["verdict"]
    c = v["counts"]
    out = ['<!doctype html><html lang="id"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           "<title>%s</title><style>%s</style></head><body><main>" % (_h(TITLE), _CSS),
           "<h1>%s</h1>" % _h(TITLE), '<div class="meta">%s</div>' % _h(meta_line(r))]
    if r["context"]:
        out.append('<div class="meta">Konteks: %s</div>' % _h("; ".join("%s=%s" % kv for kv in r["context"].items())))
    out.append('<div class="banner %s"><b>%s</b><div class="chips"><span class="chip e">%d error</span>'
               '<span class="chip w">%d peringatan</span><span class="chip i">%d info</span></div></div>' % (
                   _h(v["status"]), _h(v["label"]), c["error"], c["warning"], c["info"]))
    primary = finding_by_id(r, r["primary"])
    if primary:
        out.append("<h2>Penyebab utama</h2>" + _html_finding(primary, True))
    if r["fix_plan"]:
        out.append("<h2>Rencana perbaikan (urut)</h2><ol>%s</ol>" % "".join(
            "<li>%s <span class=\"muted\">(%s)</span></li>" % (_rich(p["text"]), _h(", ".join(p["from"]))) for p in r["fix_plan"]))
    rest = [d for d in r["findings"] if d["id"] != r["primary"]]
    if r["findings"]:
        rows = []
        for d in r["findings"]:
            loc = "; ".join(t for k, t in location_rows(d) if k in ("Di log", "Di kode", "Sumber"))
            rows.append(['<a href="#%s">%s</a>' % (_h(d["id"]), _h(d["id"])), _h(SEV_LABEL[d["severity"]]), _h(d["rule"]),
                         _rich(d["title"]), _h(loc)])
        out.append("<h2>Ringkasan temuan</h2>" + _html_table(["ID", "Tingkat", "Aturan", "Judul", "Lokasi"], rows))
        out.append("<h2>Detail temuan</h2>" + "".join(_html_finding(d, False) for d in rest))
    else:
        out.append("<h2>Temuan</h2><p>Tidak ada temuan.</p>")
    if r["overflow"]:
        out.append('<p class="meta">Temuan tambahan yang tidak ditampilkan (batas per aturan): %s.</p>' % _h(
            ", ".join("%s ×%d" % (k, n) for k, n in sorted(r["overflow"].items()))))
    if r["steps"]:
        out.append("<h2>Langkah workflow</h2>" + _html_table(["Langkah", "Hasil"], [
            [_h(s["name"]), '<span class="%s">%s</span>' % ("ok" if s["outcome"] == "success" else "bad" if s["outcome"] == "failure" else "muted", _h(s["outcome"]))]
            for s in r["steps"]]))
    if r["probe"]:
        out.append("<h2>Pemeriksaan jaringan (saat diagnosis)</h2>" + _html_table(
            ["Host", "DNS", "TCP 443", "Waktu", "Keterangan"],
            [[_h(p["host"]), '<span class="%s">%s</span>' % ("ok" if p["dns"] else "bad", "ok" if p["dns"] else "GAGAL"),
              '<span class="%s">%s</span>' % ("ok" if p["tcp"] else "bad", "ok" if p["tcp"] else "GAGAL"),
              _h("%d ms" % p["ms"] if p["ms"] is not None else "-"), _h(p["detail"])] for p in r["probe"]]))
    if r["environment"]:
        out.append("<h2>Lingkungan</h2>" + _html_table(["Item", "Nilai"], [[_h(k), _h(val)] for k, val in r["environment"].items()]))
    if r["sources"]:
        out.append("<h2>Sumber yang dianalisis</h2>" + _html_table(
            ["Sumber", "Baris", "Ukuran", "Status", "Temuan"],
            [[_h(s["name"]), _h(s["lines"]), _h("%d B" % s["size"] if s["size"] is not None else "-"),
              _h(s["status"] + (": " + s["note"] if s["note"] else "")), _h(s["findings"])] for s in r["sources"]]))
    for note in r["notes"]:
        out.append("<h2>%s</h2><pre>%s</pre>" % (_h(note["title"]), _h("\n".join(note["text"].splitlines()[:60]))))
    out.append('<footer><h2>Keterbatasan</h2><ul>%s</ul></footer></main></body></html>' % "".join(
        "<li>%s</li>" % _h(x) for x in r["limitations"]))
    return "".join(out)


# --------------------------------------------------------------------------------------------------
# Terminal
# --------------------------------------------------------------------------------------------------
def safe_console(text: str) -> str:
    """Netralkan baris yang akan dibaca GitHub Actions sebagai perintah workflow (::cmd:: atau ##[cmd])."""
    s = str(text).replace("\r", " ")
    return (" " + s) if s.startswith(("::", "##[")) else s


def to_console(r: Dict[str, Any], files: Dict[str, str], hints: Optional[List[str]] = None, max_other: int = 6) -> str:
    v = r["verdict"]
    out = ["", "Destian Doctor %s — %s" % (r["tool"]["version"], MODE_LABEL.get(r["mode"], r["mode"])),
           "Hasil : %s" % v["label"], "        %s" % counts_text(r)]
    p = finding_by_id(r, r["primary"])
    if p:
        out += ["", "Penyebab utama: [%s] %s" % (p["rule"], p["title"])]
        for label, text in location_rows(p):
            out.append("  %-7s: %s" % (label.lower(), text))
        if p["message"]:
            out.append("  pesan  : %s" % p["message"][:160])
        out.append("  cara memperbaiki:")
        out += ["    %d. %s" % (i, re.sub(r"[`*]", "", f)) for i, f in enumerate(p["fixes"][:4], 1)]
    others = [d for d in r["findings"] if d["id"] != r["primary"] and d["severity"] != "info"][:max_other]
    if others:
        out += ["", "Temuan lain:"]
        for d in others:
            loc = "; ".join(t for k, t in location_rows(d) if k in ("Di log", "Di kode"))
            out.append("  [%s] %-10s %s%s" % (d["rule"], SEV_LABEL[d["severity"]], d["title"][:70], (" — " + loc[:70]) if loc else ""))
    if files:
        out += ["", "Laporan (bisa diunduh/dibuka):"] + ["  %s" % path for path in files.values()]
    for h in hints or []:
        out.append("  " + h)
    out.append("")
    return "\n".join(safe_console(line) for line in "\n".join(out).split("\n"))
