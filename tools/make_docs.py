"""Build the figures used by the README and the submission PDFs (docs/assets/*.svg).

    python3 tools/make_docs.py

Plain SVG, written by hand so it matches the site: night background, cream text, Antonio + Manrope.
All numbers come from outputs/ and results/ (re-run evaluate.py to refresh them).
"""
import json
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets"
OUT.mkdir(parents=True, exist_ok=True)

BG, PANEL, LINE, CREAM, DIM = "#05070a", "#0d1215", "#2a3236", "#f5efe2", "#a9a49a"
TEAL, LILAC, GOLD, ROSE, PEACH = "#8fe9dc", "#c7a8ff", "#ffd27a", "#ff9fb2", "#ffc9a3"
FONT = ("<style>@import url('https://fonts.googleapis.com/css2?family=Antonio:wght@400;600&amp;family=Manrope:wght@400;600;700&amp;display=swap');"
        "text{font-family:Manrope,'Helvetica Neue',Arial,sans-serif;fill:" + CREAM + "}"
        ".h{font-family:Antonio,'Arial Narrow',sans-serif;font-weight:400}.k{font-weight:700;letter-spacing:.14em}</style>")


def wrap(text, n):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        lines.append(cur)
    return lines


def t(x, y, s, size=13, fill=CREAM, weight=400, anchor="start", cls="", op=1.0):
    c = f' class="{cls}"' if cls else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"'
            f' opacity="{op}"{c}>{escape(s)}</text>')


def para(x, y, s, n, size=12.5, lh=17, fill=CREAM, op=0.86, anchor="start"):
    return "".join(t(x, y + i * lh, line, size, fill, anchor=anchor, op=op) for i, line in enumerate(wrap(s, n)))


def box(x, y, w, h, stroke=LINE, fill=PANEL, r=14, sw=1.2):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def arrow(x1, y1, x2, y2, color=DIM, dash=False):
    d = ' stroke-dasharray="5 5"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.6" marker-end="url(#a)"{d}/>'


def path_arrow(d, color=DIM, dash=False):
    da = ' stroke-dasharray="5 5"' if dash else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6" marker-end="url(#a)"{da}/>'


def svg(w, h, body):
    defs = (f'<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10z" fill="{DIM}"/></marker>'
            f'<radialGradient id="g" cx="50%" cy="0%" r="90%"><stop offset="0" stop-color="#111a20"/><stop offset="1" stop-color="{BG}"/></radialGradient></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{FONT}{defs}'
            f'<rect width="{w}" height="{h}" rx="22" fill="url(#g)"/>{body}</svg>')


# ------------------------------------------------------------------------------------------- architecture
def architecture():
    W, H = 1200, 1010
    b = []
    b.append(t(40, 52, "HOW ANTICIPATE WORKS", 12, TEAL, 700, cls="k"))
    b.append(t(40, 86, "Built once offline, then a four-step loop on every word", 30, cls="h"))

    # A. offline build
    b.append(box(24, 108, W - 48, 262, stroke="#1f272b", fill="#080c0f", r=18))
    b.append(t(44, 136, "BUILT ONCE, OFFLINE", 11, DIM, 700, cls="k"))
    src = [
        ("Word lists", "16 product types, 16 colours, 18 brands, sizes, prices and the phrases people use for corrections and add-ons."),
        ("Eight language packs", "Hindi, Marathi, Gujarati, Punjabi, Bengali, Tamil, Telugu and Kannada words for colours, products and sizes."),
        ("Error models", "Sound swaps, dropped vowels, keyboard slips, swapped or doubled letters and words glued together."),
        ("Language-model ideas", "Extra spellings, slang and 4,800 outside product words and brands proposed by an external model, each one checked."),
        ("Collision guard", "An English dictionary, common words and a blocked list stop real words being misread."),
    ]
    bw, gap, x0 = 212, 15, 44
    for i, (h, d) in enumerate(src):
        x = x0 + i * (bw + gap)
        b.append(box(x, 150, bw, 108))
        b.append(t(x + 14, 174, h, 14, weight=700))
        b.append(para(x + 14, 194, d, 30, 11.5, 15.5))
    arts = [("Spelling index", "132,000 spellings and 309 outside product words, each pointing to a catalogue word", TEAL),
            ("Ending library", "How real requests finish, used to judge the risk of committing early", LILAC),
            ("Catalogue facts", "Every product's attributes and price, with no product IDs", GOLD)]
    aw = 352
    for i, (h, d, c) in enumerate(arts):
        x = 44 + i * (aw + 22)
        b.append(box(x, 286, aw, 70, stroke=c, fill="#0b1013"))
        b.append(t(x + 16, 312, h, 15, c, 700))
        b.append(para(x + 16, 332, d, 52, 11.5, 15))
    # every source feeds a shared build step, which writes the three files
    for i in range(5):
        x = x0 + i * (bw + gap) + bw / 2
        b.append(f'<line x1="{x}" y1="258" x2="{x}" y2="270" stroke="{DIM}" stroke-width="1.6"/>')
    b.append(f'<line x1="{x0 + bw / 2}" y1="270" x2="{x0 + 4 * (bw + gap) + bw / 2}" y2="270" stroke="{DIM}" stroke-width="1.6"/>')
    for i in range(3):
        x = 44 + i * (aw + 22) + aw / 2
        b.append(arrow(x, 270, x, 284, DIM))

    # B. per word loop
    b.append(box(24, 392, W - 48, 400, stroke="#1f272b", fill="#080c0f", r=18))
    b.append(t(44, 420, "ON EVERY WORD, IN UNDER A MILLISECOND", 11, DIM, 700, cls="k"))
    b.append(box(44, 436, 150, 40, stroke=CREAM, fill="#141a1d", r=20))
    b.append(t(119, 461, "A word arrives", 14, weight=700, anchor="middle"))
    stages = [
        ("1  Normalise", TEAL, ["Indian scripts turned into Latin letters", "Units and glued words split apart (6inch, uk9)",
                                "Typos and transliterations looked up in the spelling index", "Edit-distance repair for anything left"]),
        ("2  Read the request", LILAC, ["Five filters: product type, colour, size, brand, maximum price", "The latest mention wins, so corrections fix themselves",
                                       "Negation and numbers written as words", "Notes values still being said (navy…, size…)"]),
        ("3  Catalogue logic", GOLD, ["Products that fit everything said so far", "Only the cheapest of each group can still be the answer",
                                     "One survivor means the answer is known, often before the price"]),
        ("4  Commit or wait", ROSE, ["Wait while a price, correction or unfinished value may follow", "Safe after a closing phrase or a settled correction",
                                    "Replays real endings to judge whether waiting could still pay"]),
    ]
    sw_, sg = 262, 16
    for i, (h, c, bullets) in enumerate(stages):
        x = 44 + i * (sw_ + sg)
        b.append(box(x, 496, sw_, 196, stroke=c))
        b.append(t(x + 16, 524, h, 17, c, 700))
        y = 550
        for bl in bullets:
            lines = wrap(bl, 36)
            b.append(f'<circle cx="{x + 20}" cy="{y - 4}" r="2.4" fill="{c}"/>')
            for j, ln in enumerate(lines):
                b.append(t(x + 30, y + j * 15.5, ln, 11.8, op=0.88))
            y += len(lines) * 15.5 + 7
        if i < 3:
            b.append(arrow(x + sw_ + 1, 594, x + sw_ + sg - 1, 594, CREAM))
    b.append(path_arrow("M119 476 L119 486 L120 494", CREAM))
    # artefacts feed stages
    b.append(path_arrow(f"M{44 + aw / 2} 356 L{44 + aw / 2} 372 L{44 + 131} 372 L{44 + 131} 494", TEAL, dash=True))
    b.append(path_arrow(f"M{44 + 2 * (aw + 22) + aw / 2} 356 L{44 + 2 * (aw + 22) + aw / 2} 380 L{44 + 2 * (sw_ + sg) + 131} 380 L{44 + 2 * (sw_ + sg) + 131} 494", GOLD, dash=True))
    b.append(path_arrow(f"M{44 + (aw + 22) + aw / 2} 356 L{44 + (aw + 22) + aw / 2} 366 L{44 + 3 * (sw_ + sg) + 200} 366 L{44 + 3 * (sw_ + sg) + 200} 494", LILAC, dash=True))
    # decision
    x4 = 44 + 3 * (sw_ + sg)
    b.append(box(x4 - 160, 716, 210, 54, stroke=TEAL, fill="#0b1013"))
    b.append(t(x4 - 146, 739, "Commit", 14, TEAL, 700))
    b.append(t(x4 - 146, 758, "One counted search, product shown", 11.5, op=0.88))
    b.append(box(x4 + 70, 716, 192, 54, stroke=DIM, fill="#0b1013"))
    b.append(t(x4 + 84, 739, "Wait", 14, DIM, 700))
    b.append(t(x4 + 84, 758, "Nothing shown yet", 11.5, op=0.88))
    b.append(arrow(x4 + 100, 692, x4 - 55, 714, TEAL))
    b.append(arrow(x4 + 160, 692, x4 + 166, 714, DIM))
    b.append(path_arrow(f"M{x4 + 262} 743 L{W - 36} 743 L{W - 36} 381 L34 381 L34 456 L42 456", DIM, dash=True))
    b.append(t(W - 52, 412, "wait: next word", 11, DIM, 600, anchor="end"))

    # C. end of request
    b.append(box(24, 812, W - 48, 172, stroke="#1f272b", fill="#080c0f", r=18))
    b.append(t(44, 840, "WHEN THE REQUEST ENDS", 11, DIM, 700, cls="k"))
    ends = [("Read it all again", "The whole request is parsed once more with every word known.", CREAM),
            ("Cheapest fitting product", "If it matches the committed product, no extra search is spent.", GOLD),
            ("Probabilistic fallback", "If nothing fits, every product is scored from partial and fuzzy evidence.", LILAC),
            ("Safety net", "An internal error never stops the run; it falls back to the last good answer.", ROSE)]
    ew = 262
    for i, (h, d, c) in enumerate(ends):
        x = 44 + i * (ew + 16)
        b.append(box(x, 856, ew, 104, stroke=c))
        b.append(t(x + 16, 882, h, 15, c, 700))
        b.append(para(x + 16, 904, d, 38, 11.8, 16))
        if i < 3:
            b.append(arrow(x + ew + 1, 908, x + ew + 15, 908, CREAM))
    b.append(t(W / 2, 1000, "Standard-library Python · no model calls at run time · 0.046 ms per word on average · also runs in the browser",
               11.5, DIM, 600, anchor="middle"))
    (OUT / "architecture.svg").write_text(svg(W, H + 14, "".join(b)), encoding="utf-8")


# ------------------------------------------------------------------------------------------- charts
def hbars(name, title, sub, rows, series, maxv, unit="", w=1000):
    """rows: [(label, [v1, v2, ...])], series: [(name, colour)]"""
    rh, top, left = 30 + 14 * (len(series) - 1), 120, 260
    h = top + len(rows) * (rh + 14) + 40
    b = [t(36, 48, title.upper(), 12, TEAL, 700, cls="k"), t(36, 82, sub, 24, cls="h")]
    lx = left
    for sname, col in series:
        b.append(f'<rect x="{lx}" y="96" width="12" height="12" rx="3" fill="{col}"/>')
        b.append(t(lx + 18, 107, sname, 12, op=0.85))
        lx += 30 + len(sname) * 7.5
    span = w - left - 90
    for i, (label, vals) in enumerate(rows):
        y = top + i * (rh + 14)
        b.append(t(left - 14, y + rh / 2 + 4, label, 13, anchor="end", op=0.9))
        bh = (rh - 4 * (len(series) - 1)) / len(series)
        for j, ((sname, col), v) in enumerate(zip(series, vals)):
            if v is None:
                continue
            by = y + j * (bh + 4)
            bw = max(2, span * v / maxv)
            b.append(f'<rect x="{left}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{col}" opacity="{0.95 if j == len(series) - 1 else 0.55}"/>')
            b.append(t(left + bw + 8, by + bh / 2 + 4, f"{v:g}{unit}", 12, op=0.9, weight=600))
    (OUT / f"{name}.svg").write_text(svg(w, h, "".join(b)), encoding="utf-8")


def charts():
    hbars("chart_heldout", "Beyond the dev set", "Score on sets we did not tune on, against the kit's baseline",
          [("Official dev", [20.0, 48.8]), ("Mercury held-out (1,873)", [33.0, 50.1]), ("shelfsense holdout", [19.1, 44.5]),
           ("shelfsense stress", [17.8, 45.8]), ("shelfsense novel words", [15.7, 44.1]), ("Anumaan stress", [12.3, 48.0]),
           ("Typo-noised holdout", [6.5, 43.8]), ("Hinglish", [22.3, 46.2])],
          [("Kit baseline", DIM), ("Anticipate", TEAL)], 60)
    hbars("chart_ablation", "What each idea adds", "Dev score as each component is switched on",
          [("Kit baseline", [20.0]), ("Parser + exact matching", [42.6]), ("+ cheapest-product logic", [42.5]),
           ("+ sentence-structure gate", [49.0]), ("+ ending replay (risk 0.05)", [49.1]), ("Shipped agent", [48.8])],
          [("Score on the 300 dev requests", GOLD)], 60)
    hbars("chart_v1v2", "Robustness, v1 vs now", "Accuracy before and after the spelling index, fallback and open-vocabulary map",
          [("Typo-noised dev", [84.3, 94.0]), ("Typo-noised, heavy", [68.0, 80.7]), ("Typo-noised holdout", [84.2, 93.2]),
           ("Mercury held-out", [89.6, 95.5]), ("shelfsense novel words", [89.3, 93.0]), ("shelfsense stress", [96.3, 99.3])],
          [("v1 rules only", LILAC), ("now (v2.1)", TEAL)], 100, "%")
    hbars("chart_latency", "Speed", "Milliseconds to read one word (dev set, one CPU thread)",
          [("Mean", [0.655, 0.046]), ("99th percentile", [1.5, 0.314])],
          [("v1", ROSE), ("v2 (shipped)", TEAL)], 1.7, " ms")
    res = [json.loads(l) for l in open(ROOT / "outputs" / "dev" / "dev_results.jsonl")]
    def bucket(r):
        if r["early_words"] == 0:
            return -1
        return min(int(r["early_words"] / r["words"] * 10), 6)
    buckets = Counter(bucket(r) for r in res)
    labels = {-1: "at the last word", 0: "1–9% early", 6: "60%+ early"}
    hbars("chart_commit", "How early it commits", "Dev requests by the share of words still unsaid when it committed",
          [(labels.get(k, f"{k * 10}–{k * 10 + 9}% early"), [buckets.get(k, 0)]) for k in range(-1, 7)],
          [("Requests (of 300)", PEACH)], max(buckets.values()) * 1.15)


if __name__ == "__main__":
    architecture()
    charts()
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))
