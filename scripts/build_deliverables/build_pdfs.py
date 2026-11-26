"""Convert the Markdown sources in docs/deliverables_src/ to PDF deliverables.

Markdown -> HTML (python-markdown, tables, code, TOC) with a print stylesheet ->
PDF with headless Microsoft Edge / Chrome (--print-to-pdf).

Usage: python scripts/build_deliverables/build_pdfs.py [name ...]
"""
from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "deliverables_src"
OUT = ROOT / "deliverables"
sys.path.insert(0, str(ROOT / "scripts"))

DOCS = {
    "02_Technical_Architecture_and_Description": "Technical Architecture and Description",
    "04_Reproduction_Guide": "Reproduction Guide",
    "05_Installation_Execution_and_Testing_Guide": "Installation, Execution and Testing Guide",
    "07_Generative_AI_Usage_Report": "Generative AI Usage Report",
}

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Segoe UI", Inter, Arial, sans-serif; font-size: 10.3pt; line-height: 1.5; color: #1e293b; }
h1 { font-size: 20pt; color: #0f2747; border-bottom: 3px solid #0f2747; padding-bottom: 4px; margin-top: 0; page-break-before: always; }
h1:first-of-type { page-break-before: avoid; }
h2 { font-size: 14pt; color: #0f2747; margin-top: 18pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px; }
h3 { font-size: 11.5pt; color: #17355e; margin-top: 12pt; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #0f2747; color: #fff; text-align: left; padding: 4px 6px; }
td { border-bottom: 1px solid #e2e8f0; padding: 3.5px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #f8fafc; }
code { font-family: Consolas, "Cascadia Mono", monospace; font-size: 8.8pt; background: #eef2f7; padding: 0 3px; border-radius: 3px; }
pre { background: #0f172a; color: #e2e8f0; padding: 8px 10px; border-radius: 6px; font-size: 8.6pt; line-height: 1.4; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; color: inherit; padding: 0; }
img { max-width: 100%; display: block; margin: 8pt auto; page-break-inside: avoid; }
blockquote { border-left: 4px solid #257de0; background: #eef5fd; margin: 8pt 0; padding: 6px 10px; color: #1e3a5f; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover .kicker { color: #008a17; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; font-size: 10pt; }
.cover h1 { border: none; font-size: 30pt; margin: 8pt 0; page-break-before: avoid; }
.cover .meta { margin-top: 24pt; color: #475569; font-size: 11pt; line-height: 1.8; }
.cover .bar { height: 6px; width: 80px; background: #0f2747; margin: 12pt 0; }
.toc { page-break-after: always; }
.toc ul { list-style: none; padding-left: 12pt; } .toc > ul { padding-left: 0; }
.toc a { color: #0f2747; text-decoration: none; }
.note { font-size: 9pt; color: #64748b; }
"""

TEAM = "Amina Jebari · Fedi Hadj Taieb · Hend Zouch · Khalifa Bouneb · Mohsen Lhouja"


def build(name: str, title: str) -> Path:
    from capture_screenshots import find_browser

    md_text = (SRC / f"{name}.md").read_text(encoding="utf-8")
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists", "attr_list"],
                           extension_configs={"toc": {"toc_depth": "1-2"}})
    body = md.convert(md_text)
    cover = f"""<section class="cover"><div class="kicker">Proj1 – Demand Response (DR)</div>
      <h1>{title}</h1><div class="bar"></div>
      <div>GridFlex DR – No-wire Demand Response Management Platform</div>
      <div class="meta">Team: {TEAM}<br>Document generated: {date.today().isoformat()}<br>
      Submission deadline: 4 December 2026<br>All customer data used in this project is synthetic; prices are illustrative.</div></section>"""
    toc = f'<section class="toc"><h2>Contents</h2>{md.toc}</section>'
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
      <base href="{SRC.as_uri()}/"><style>{CSS}</style></head><body>{cover}{toc}{body}</body></html>"""
    tmp = SRC / f"_{name}.html"
    tmp.write_text(html, encoding="utf-8")
    pdf = (OUT / f"{name}.pdf").resolve()
    subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--virtual-time-budget=5000", f"--print-to-pdf={pdf}", tmp.resolve().as_uri()],
                   check=False, capture_output=True, timeout=180)
    tmp.unlink(missing_ok=True)
    print(("ok   " if pdf.is_file() else "FAIL ") + str(pdf))
    return pdf


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    names = sys.argv[1:] or list(DOCS)
    for n in names:
        build(n, DOCS[n])
