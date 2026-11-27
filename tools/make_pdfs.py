"""Render the submission PDFs (A4, site theme) from docs/submission/*.md.

    python3 tools/make_docs.py     # figures first
    python3 tools/make_pdfs.py     # -> submission/abstract.pdf, submission/summary.pdf

Needs Python `markdown` and `playwright` with an installed Google Chrome.
"""
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "submission"
ASSETS = ROOT / "docs" / "assets"
OUT = ROOT / "submission"
OUT.mkdir(exist_ok=True)
SITE = "anticipate-valley.courtvision-si.workers.dev"

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Antonio:wght@400;600&family=Manrope:wght@400;500;600;700&display=swap');
@page { size: A4; margin: 0; }
html, body { background: #07090c; }
.bg { position: fixed; top: 0; left: 0; width: 210mm; height: 297mm; background: radial-gradient(120% 60% at 50% 0%, #111a20 0%, #07090c 70%); z-index: -1; }
.wrap { padding: 15mm 16mm 16mm; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
body { margin: 0; color: #ece6d9; font: 400 10.1pt/1.58 Manrope, 'Helvetica Neue', Arial, sans-serif; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.top { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #2a3236; padding-bottom: 7pt; }
.mark { font: 600 11pt Manrope, sans-serif; letter-spacing: -.01em; color: #f5efe2; }
.meta { font-size: 7.6pt; letter-spacing: .16em; text-transform: uppercase; color: #8fe9dc; font-weight: 700; }
h1 { font: 400 34pt/1 Antonio, 'Arial Narrow', sans-serif; color: #f5efe2; margin: 18pt 0 4pt; letter-spacing: -.005em; }
.sub { font-size: 11pt; color: #b9b3a7; margin: 0 0 14pt; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8pt; margin: 4pt 0 14pt; }
.stat { border: 1px solid #263034; border-radius: 9pt; padding: 8pt 10pt; background: #0c1114; }
.stat b { display: block; font: 400 21pt/1 Antonio, sans-serif; color: #f5efe2; }
.stat span { font-size: 7.6pt; color: #a9a49a; }
h2 { font: 400 17pt/1.1 Antonio, 'Arial Narrow', sans-serif; color: #f5efe2; margin: 15pt 0 4pt; break-after: avoid; }
h2::before { content: ''; display: inline-block; width: 6pt; height: 6pt; border-radius: 50%; background: #8fe9dc; margin: 0 7pt 3pt 0; box-shadow: 0 0 8pt #8fe9dc; }
p { margin: 0 0 7pt; } strong { color: #fffaf0; font-weight: 700; } em { color: #f5efe2; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 8.9pt; break-inside: avoid; }
th { text-align: left; font-size: 7.4pt; letter-spacing: .12em; text-transform: uppercase; color: #8fe9dc; font-weight: 700; padding: 5pt 6pt; border-bottom: 1px solid #2f393d; }
td { padding: 5pt 6pt; border-bottom: 1px solid #1b2225; }
th[style*='right'], td[style*='right'] { text-align: right; }
tr:nth-child(even) td { background: #0b1013; }
figure { margin: 10pt 0; break-inside: avoid; }
figure svg { width: 100%; height: auto; display: block; }
figcaption { font-size: 8pt; color: #a9a49a; margin-top: 5pt; }
.arch { break-before: page; }
.arch h2 { margin-top: 0; }
.foot { margin-top: 16pt; padding-top: 7pt; border-top: 1px solid #2a3236; font-size: 7.6pt; color: #8d887f; display: flex; justify-content: space-between; }
"""


def svg(name):
    s = (ASSETS / f"{name}.svg").read_text(encoding="utf-8")
    return s.replace(' width="', ' data-w="', 1)          # let CSS size it


def page(title, sub, kind, body_md, stats, figures_after=None, extra_figs=(), extra_css=""):
    body = markdown.markdown(body_md, extensions=["tables"])
    if figures_after:
        for heading, fig, cap in figures_after:
            marker = f"<h2>{heading}</h2>"
            i = body.index(marker)
            j = body.find("<h2>", i + len(marker))
            j = len(body) if j < 0 else j
            body = body[:j] + f"<figure>{svg(fig)}<figcaption>{cap}</figcaption></figure>" + body[j:]
    stat_html = "".join(f"<div class='stat'><b>{v}</b><span>{k}</span></div>" for v, k in stats)
    figs = "".join(f"<figure>{svg(f)}<figcaption>{c}</figcaption></figure>" for f, c in extra_figs)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{title}</title><style>{CSS}{extra_css}</style></head><body><div class="bg"></div><div class="wrap">
<div class="top"><span class="mark">Anticipate</span><span class="meta">AgentX · Challenge 1 · Techfest, IIT Bombay</span></div>
<h1>{title}</h1><p class="sub">{sub}</p>
<div class="stats">{stat_html}</div>
{body}
<section class="arch"><h2>Architecture</h2>
<p>Built once offline, then the same four steps on every word. Dashed lines show which offline file each step reads.</p>
<figure>{svg('architecture')}</figure>{figs}</section>
<div class="foot"><span>Anticipate · {kind}</span><span>Live demo: {SITE}</span></div>
</div></body></html>"""


STATS = [("48.8", "dev score (baseline 20.0)"), ("300/300", "dev requests right"), ("0.046 ms", "average time per word"),
         ("95.5%", "right on 1,873 unseen requests")]


def main():
    docs = {
        "abstract": page("Anticipate", "Abstract · knowing the product before the request ends",
                         "Abstract", (SRC / "abstract.md").read_text(encoding="utf-8"), STATS,
                         extra_css="body{font-size:9.55pt;line-height:1.5} h1{font-size:30pt;margin-top:12pt} h2{font-size:15pt;margin-top:10pt} .sub{margin-bottom:9pt} .stats{margin-bottom:6pt} p{margin-bottom:5pt}"),
        "summary": page("Anticipate: project summary", "How the agent works, how it was tested, what it costs and what comes next",
                        "Summary", (SRC / "summary.md").read_text(encoding="utf-8"), STATS,
                        figures_after=[("Results beyond the dev set", "chart_heldout", "Score against the kit's baseline on sets we did not tune on."),
                                       ("Speed and cost", "chart_latency", "Milliseconds to read one word on the dev set, first and shipped version.")],
                        extra_figs=[]),
    }
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page()
        for name, html in docs.items():
            (OUT / f"{name}.html").write_text(html, encoding="utf-8")
            pg.set_content(html, wait_until="networkidle")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(500)
            pg.pdf(path=str(OUT / f"{name}.pdf"), format="A4", print_background=True, prefer_css_page_size=True)
            (OUT / f"{name}.html").unlink()
        b.close()
    print("wrote", [f"submission/{n}.pdf" for n in docs])


if __name__ == "__main__":
    main()
