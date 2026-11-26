"""Mercury generation jobs (Phase 2). All calls cached in gen_cache/, so reruns are free.

    python tools/mercury_jobs.py spellings     # job A -> gen/mercury_variants.json
    python tools/mercury_jobs.py synonyms      # job B -> gen/mercury_synonyms.json
    python tools/mercury_jobs.py judge         # job E -> filters doubtful variants in place
    python tools/mercury_jobs.py requests tune 5000      # job C -> gen/tune.jsonl
    python tools/mercury_jobs.py requests holdout 2000   # job D -> tests/mercury_holdout.jsonl
    python tools/mercury_jobs.py spent
"""
import csv
import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "anticipate"))
from mercury import ask_json, spent                 # noqa: E402
from mercury_pilot import dl                        # noqa: E402
from langpacks import PACKS                         # noqa: E402

FAST = {"reasoning_effort": "none"}
GEN = ROOT / "gen"
GEN.mkdir(exist_ok=True)
WORKERS = 3

STYLES = {
    "english": "typing in English on a phone keyboard, in a hurry",
    "hinglish": "typing in romanised Hinglish (Hindi-English mix) on a phone, as people do on WhatsApp",
    "regional": "typing this Indian-language word in Latin letters on a phone (spelling it the way it sounds)",
}
SPELL_PROMPT = """You are helping an Indian shopping app understand messy typing.
Give 40 different ways a shopper might actually type the word "{word}" ({what}) when {style}.
Include common misspellings, phonetic spellings, missing or doubled letters, swapped letters and casual forms.
Only forms a real person would plausibly type for this word. Latin letters only, lowercase, no explanations.
Return JSON only: {{"variants": ["...", "..."]}}"""


def run(fn, items):
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        return list(ex.map(fn, items))


def keep(v, c):
    """Cheap junk filter from the pilot."""
    v = v.replace(" ", "").replace("-", "")
    if len(v) < 3 or len(v) < 0.5 * len(c) or not v.isalpha():
        return False
    if v[0] != c[0] and not ({v[0], c[0]} <= {"z", "j", "s"} or {v[0], c[0]} <= {"c", "k"}):
        return False
    return dl(v, c) <= max(2, len(c) // 2)


# ----------------------------------------------------------------------------- job A
def spell_jobs():
    words = json.load(open(ROOT / "anticipate/codes.json"))["words"]
    pack_words = {w for p in PACKS.values() for g in ("colours", "categories") for ws in p[g].values()
                  for x in ws for w in x.split()}
    jobs = []
    for w, codes in sorted(words.items()):
        groups = {c.split(":")[0] for c in codes}
        what = None
        if "category" in groups:
            what = "a word for a kind of product"
        elif "colour" in groups:
            what = "a colour"
        elif "brand" in groups:
            what = "a clothing/shoe brand name"
        elif "size" in groups:
            what = "a clothing size"
        if not what or len(w) < 3:
            continue
        styles = ["regional"] if w in pack_words else ["english", "hinglish"]
        jobs += [(w, what, s) for s in styles]
    for w in ["six", "seven", "eight", "nine", "ten", "eleven", "twenty", "thirty", "forty", "fifty", "hundred",
              "thousand", "size", "under", "below", "budget", "within", "rupees", "medium", "large", "small"]:
        jobs += [(w, "a word used in a shopping request (number, size or price)", s) for s in ("english", "hinglish")]
    return jobs


def spellings():
    jobs = spell_jobs()
    print("job A calls:", len(jobs))

    def one(job):
        w, what, style = job
        data, _, _ = ask_json(SPELL_PROMPT.format(word=w, what=what, style=STYLES[style]), tag=f"A:{style}",
                              extra=FAST, max_tokens=1500)
        return w, [v.strip().lower() for v in (data or {}).get("variants", []) if isinstance(v, str)]
    out = defaultdict(lambda: defaultdict(int))
    kept = total = 0
    for w, vs in run(one, jobs):
        for v in set(vs):
            total += 1
            if keep(v, w):
                kept += 1
                out[v.replace(" ", "")][w] += 1
    (GEN / "mercury_variants.json").write_text(json.dumps(out, indent=0, ensure_ascii=False))
    print(f"variants {total}, kept {kept}, distinct forms {len(out)}")


# ----------------------------------------------------------------------------- job B
SYN_PROMPT = """List 30 words or short phrases Indian online shoppers use for "{cat}" when {style}
(synonyms, slang, regional words, common misspellings). One to three words each, lowercase, Latin letters.
Do not include words that mean a different kind of product.
Return JSON only: {{"terms": ["...", "..."]}}"""


def synonyms():
    cats = sorted({r["category"] for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv"))})
    jobs = [(c, s) for c in cats for s in ("english", "hinglish")]

    def one(job):
        c, s = job
        data, _, _ = ask_json(SYN_PROMPT.format(cat=c, style=STYLES[s]), tag="B", extra=FAST, max_tokens=1200)
        return c, [t.strip().lower() for t in (data or {}).get("terms", []) if isinstance(t, str)]
    out = defaultdict(set)
    for c, ts in run(one, jobs):
        out[c] |= set(ts)
    # a term proposed for two categories is ambiguous: drop it
    owner = defaultdict(set)
    for c, ts in out.items():
        for t in ts:
            owner[t].add(c)
    clean = {c: sorted(t for t in ts if len(owner[t]) == 1) for c, ts in out.items()}
    (GEN / "mercury_synonyms.json").write_text(json.dumps(clean, indent=1, ensure_ascii=False))
    print("job B calls:", len(jobs), "terms:", sum(len(v) for v in clean.values()))


# ----------------------------------------------------------------------------- job E
JUDGE_PROMPT = """For each pair below, answer whether a real Indian shopper typing on a phone could plausibly
write the left form when they mean the right word. Be strict: answer no if it looks like a different word.
{pairs}
Return JSON only: {{"answers": ["yes" or "no", ...]}} in the same order."""


def judge():
    p = GEN / "mercury_variants.json"
    forms = json.load(open(p))
    doubtful = [(v, w) for v, ws in forms.items() for w, n in ws.items() if n == 1 and dl(v, w) >= 2]
    batches = [doubtful[i:i + 60] for i in range(0, len(doubtful), 60)]
    print("job E calls:", len(batches), "pairs:", len(doubtful))

    def one(b):
        txt = "\n".join(f"{i + 1}. {v} -> {w}" for i, (v, w) in enumerate(b))
        data, _, _ = ask_json(JUDGE_PROMPT.format(pairs=txt), tag="E", extra=FAST, max_tokens=1500)
        ans = (data or {}).get("answers", [])
        return [(v, w, (ans[i] if i < len(ans) else "no").lower().startswith("y")) for i, (v, w) in enumerate(b)]
    removed = 0
    for res in run(one, batches):
        for v, w, ok in res:
            if not ok:
                forms[v].pop(w, None)
                removed += 1
    forms = {v: ws for v, ws in forms.items() if ws}
    p.write_text(json.dumps(forms, indent=0, ensure_ascii=False))
    print("removed", removed, "kept forms", len(forms))


# ----------------------------------------------------------------------------- jobs C / D
REQ_PROMPTS = {
    "tune": """Write {n} different shopping requests that Indian customers might type into a store's search box.
Each must ask for exactly the item described, in the style given. Keep them natural: casual, sometimes with
typos, sometimes in Hinglish, word order varies. If a CORRECTION is given, the shopper first says the wrong value,
then corrects it (e.g. "black, no wait, white"). If ADD_LATE is given, that detail comes at the very end,
after the request sounded finished.
{specs}
Return JSON only: {{"requests": ["...", ...]}} in the same order, one per item.""",
    "holdout": """You are simulating real customers of an Indian fashion store typing what they want.
For each numbered brief, write the message that customer would send. Vary tone and wording a lot; use the
customer's language mix and typing habits as described. Follow CORRECTION (say wrong value first, then fix it)
and ADD_LATE (mention that detail only at the end) exactly when present.
{specs}
Return JSON only: {{"requests": ["...", ...]}} with one message per brief, same order.""",
}
STYLE_POOL = ["plain English, neat", "casual English with 1-2 typos", "Hinglish (romanised Hindi + English)",
              "very short, texting style with abbreviations", "polite and wordy", "Hinglish with typos",
              "English with Indian phrasing (e.g. 'size nine only', 'within 2k')", "Marathi-English mix",
              "Tamil-English mix", "Bengali-English mix"]


def make_specs(rng, n, cat):
    """Pick n targets with filters that single them out (cheapest-in-group with a price cap if needed)."""
    def match(f):
        return [p for p in cat if all(f.get(k) in (None, p[k]) for k in ("category", "colour", "size", "brand"))
                and (f.get("max_price") is None or p["price"] <= f["max_price"])]
    specs = []
    while len(specs) < n:
        t = rng.choice(cat)
        f = {"category": t["category"], "colour": t["colour"], "size": t["size"] or None, "brand": t["brand"],
             "max_price": None}
        group = match(f)
        if min(p["price"] for p in group) != t["price"]:
            continue
        others = sorted(p["price"] for p in group if p is not t)
        if others or rng.random() < .7:
            hi = (others[0] - 1) if others else t["price"] * 2
            caps = [c for c in range(-(-t["price"] // 100) * 100, hi + 1, 100)] or [t["price"]]
            f["max_price"] = rng.choice([c for c in caps if c % 500 == 0] or caps)
        if len(match(f)) != 1:
            continue
        kind = rng.choices(["plain", "correction", "late"], [.6, .2, .2])[0]
        spec = {"target": t["product_id"], "filters": f, "style": rng.choice(STYLE_POOL), "kind": kind}
        if kind == "correction":
            slot = rng.choice(["colour", "brand"] + (["size"] if f["size"] else []))
            pool = sorted({p[slot] for p in cat if p["category"] == t["category"] and p[slot]} - {f[slot]})
            spec["correction"] = (slot, rng.choice(pool), f[slot])
        if kind == "late":
            spec["late"] = rng.choice([k for k in ("colour", "brand", "size", "max_price") if f[k]])
        specs.append(spec)
    return specs


def describe(i, s):
    f = s["filters"]
    item = f"{f['colour']} {f['brand']} {f['category']}" + (f", size {f['size']}" if f["size"] else "") + \
           (f", budget up to {f['max_price']} rupees" if f["max_price"] else "")
    line = f"{i + 1}. ITEM: {item}. STYLE: {s['style']}."
    if "correction" in s:
        slot, wrong, right = s["correction"]
        line += f" CORRECTION: first say {slot} '{wrong}', then correct it to '{right}'."
    if "late" in s:
        line += f" ADD_LATE: {s['late'].replace('max_price', 'budget')}."
    return line


def requests(split, total):
    rng = random.Random(11 if split == "tune" else 97)
    cat = list(csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")))
    for p in cat:
        p["price"] = int(p["price"])
    per = 10
    batches = [make_specs(rng, per, cat) for _ in range(total // per)]
    print(f"job {split}: calls {len(batches)}")

    def one(specs):
        txt = "\n".join(describe(i, s) for i, s in enumerate(specs))
        data, _, _ = ask_json(REQ_PROMPTS[split].format(n=len(specs), specs=txt), tag=f"req:{split}",
                              extra=FAST, max_tokens=2500, temperature=0.9 if split == "holdout" else 0.7)
        reqs = (data or {}).get("requests", [])
        return list(zip(specs, reqs)) if len(reqs) == len(specs) else []
    rows = []
    for pairs in run(one, batches):
        for s, text in pairs:
            if not isinstance(text, str) or not text.strip():
                continue
            words = text.split()
            tags = []
            if s["kind"] == "correction":
                tags.append("correction")
            if s["kind"] == "late":
                tags.append("late_constraint")
            if any(k in s["style"] for k in ("Hinglish", "Marathi", "Tamil", "Bengali")):
                tags.append("code_mixed")
            rows.append({"id": f"{split}-{len(rows) + 1:05d}", "text": text, "words": words,
                         "filters": s["filters"], "target": s["target"], "earliest": len(words), "tags": tags,
                         "style": s["style"]})
    dst = GEN / "tune.jsonl" if split == "tune" else ROOT / "tests/mercury_holdout.jsonl"
    with open(dst, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} requests to {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "spellings":
        spellings()
    elif cmd == "synonyms":
        synonyms()
    elif cmd == "judge":
        judge()
    elif cmd == "requests":
        requests(sys.argv[2], int(sys.argv[3]))
    print("spent so far:", spent())
