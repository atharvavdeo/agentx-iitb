"""Mercury pilot: 20 words x 2 typing styles. Measures cost, latency, JSON validity, how many variants are
new compared with the rule index, and how many look like junk.

    python tools/mercury_pilot.py
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "anticipate"))
from mercury import ask_json, spent          # noqa: E402

WORDS = [  # (canonical word, what it is)
    ("sneakers", "a product type (casual shoes)"), ("hoodie", "a product type"), ("kurta", "a product type"),
    ("backpack", "a product type"), ("track pants", "a product type"),
    ("black", "a colour"), ("white", "a colour"), ("navy", "a colour (dark blue)"), ("maroon", "a colour"),
    ("beige", "a colour"),
    ("Pacevo", "a shoe/clothing brand name"), ("Strydo", "a sportswear brand name"),
    ("Loomsy", "a clothing brand name"), ("Zentrail", "a clothing brand name"), ("Urbanyx", "a clothing brand name"),
    ("medium", "a clothing size"), ("extra large", "a clothing size"), ("small", "a clothing size"),
    ("nine", "a shoe size number"), ("thousand", "a number used in prices"),
]
STYLES = {
    "english": "typing in English on a phone keyboard, in a hurry",
    "hinglish": "typing in romanised Hinglish (Hindi-English mix) on a phone, as people do on WhatsApp",
}
PROMPT = """You are helping an Indian shopping app understand messy typing.
Give 40 different ways a shopper might actually type the word "{word}" ({what}) when {style}.
Include common misspellings, phonetic spellings, missing or doubled letters, swapped letters,
abbreviations and casual forms. Only forms a real person would plausibly type for this word.
Latin letters only, lowercase, no explanations.
Return JSON only: {{"variants": ["...", "..."]}}"""


def dl(a, b):
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def one(job):
    (word, what), style = job
    t0 = time.time()
    data, usage, cached = ask_json(PROMPT.format(word=word, what=what, style=STYLES[style]), tag=f"pilot:{style}",
                                   extra={"reasoning_effort": "none"}, max_tokens=1500)
    return word, style, data, usage, cached, time.time() - t0


def main():
    forms = json.load(open(ROOT / "anticipate/variants.json"))["forms"]
    jobs = [(w, s) for w in WORDS for s in STYLES]
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(one, jobs))
    out, valid, total_new, total_all, far = {}, 0, 0, 0, 0
    lat, toks = [], []
    for word, style, data, usage, cached, secs in results:
        canon = word.lower().replace(" ", "")
        vs = [v.strip().lower() for v in (data or {}).get("variants", []) if isinstance(v, str) and v.strip()]
        vs = sorted(set(vs))
        valid += bool(vs)
        if not cached:
            lat.append(usage.get("latency_s", secs))
            toks.append(usage.get("total_tokens", 0))
        new = [v for v in vs if v.replace(" ", "") not in forms and v.replace(" ", "") != canon]
        weird = [v for v in vs if dl(v.replace(" ", ""), canon) > max(3, len(canon) // 2)]
        total_new += len(new)
        total_all += len(vs)
        far += len(weird)
        out[f"{word}|{style}"] = {"variants": vs, "new_vs_rules": new, "far": weird}
    (ROOT / "gen").mkdir(exist_ok=True)
    (ROOT / "gen/pilot.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"calls {len(jobs)}  valid JSON {valid}/{len(jobs)}  variants {total_all}  "
          f"new vs rule index {total_new} ({100 * total_new / max(total_all, 1):.0f}%)  "
          f"far-from-word {far} ({100 * far / max(total_all, 1):.0f}%)")
    if lat:
        print(f"latency mean {sum(lat) / len(lat):.2f}s max {max(lat):.2f}s  tokens/call mean {sum(toks) / len(toks):.0f}")
    print("spent so far:", spent())


if __name__ == "__main__":
    main()
