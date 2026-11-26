"""Phase 1: build the offline variant index from rules (no LLM).

Every word the agent understands ("canonical word") is expanded into the ways people actually type it:
phonetic swaps, dropped vowels, keyboard slips, swaps, doubled letters, plurals, glued phrases.
Each variant gets a noisy-channel cost (lower = more likely). Variants that are ordinary words people
use for something else ("wife", "jaldi") are blocked by a protected-word guard.

    python tools/build_variants.py            # writes anticipate/codes.json and anticipate/variants.json

Index format (variants.json):
    {"forms": {"blk": [["black", 1.0]], "jute": [["joote", 0.5], ["jute", 0.0]], ...}}
    form -> list of [canonical word, cost]; codes.json maps canonical words to integer codes.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "anticipate"))
import lexicon as LX                                   # noqa: E402
from parser import STOP, UNIT_WORDS, NEGATORS         # noqa: E402
from langpacks import REGIONAL_MARKERS                 # noqa: E402

MAX_PER_WORD = 250
MAX_COST = 3.0
VOWELS = set("aeiou")

# ----------------------------------------------------------------------------- error model
PHONETIC = [  # (a, b, cost): a can be typed as b and vice versa
    ("ee", "i", .5), ("ee", "ea", .5), ("i", "y", .6), ("oo", "u", .5), ("oo", "o", .6), ("aa", "a", .4),
    ("ai", "e", .6), ("ai", "ay", .5), ("au", "o", .6), ("ou", "u", .6), ("ea", "e", .6),
    ("w", "v", .7), ("z", "j", .7), ("z", "s", .7), ("ph", "f", .6), ("sh", "s", .7), ("ch", "c", .8),
    ("kh", "k", .6), ("gh", "g", .6), ("th", "t", .6), ("dh", "d", .6), ("bh", "b", .6), ("ck", "k", .5),
    ("c", "k", .6), ("k", "q", .9), ("x", "ks", .6), ("s", "z", .7), ("er", "ar", .6), ("er", "a", .9),
    ("or", "ar", .8), ("y", "ie", .7), ("tion", "shan", .9), ("ture", "char", .9),
    ("e", "i", .8), ("a", "e", .9), ("o", "u", .8), ("i", "e", .8), ("u", "a", .9),
]
ENDINGS = ["a", "e", "i", "o", "u"]
ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
NEAR = defaultdict(set)
for r, row in enumerate(ROWS):
    for c, ch in enumerate(row):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = r + dr, c + dc
                if (dr or dc) and 0 <= rr < 3 and 0 <= cc < len(ROWS[rr]):
                    NEAR[ch].add(ROWS[rr][cc])


def phonetic(w):
    out = []
    for a, b, cost in PHONETIC:
        for x, y in ((a, b), (b, a)):
            start = 0
            while True:
                i = w.find(x, start)
                if i < 0:
                    break
                if i > 0 or x[0] == y[0]:           # leave the first letter alone
                    out.append((w[:i] + y + w[i + len(x):], cost))
                start = i + 1
    # changing endings: kala/kali/kale/kalo
    if len(w) >= 4 and w[-1] in VOWELS:
        out += [(w[:-1] + e, .5) for e in ENDINGS if e != w[-1]]
        out.append((w[:-1], .7))
    return out


def vowel_drop(w):
    if len(w) < 4:
        return []
    core = w[0] + "".join(ch for ch in w[1:] if ch not in VOWELS)
    out = []
    if len(core) >= 2 and core != w:
        out.append((core, 1.0))                     # sneakers -> snkrs, white -> wht
    short = re.sub(r"(.)\1", r"\1", core.replace("ck", "k").replace("ch", "c").replace("sh", "s"))
    if len(short) >= 2 and short not in (core, w):
        out.append((short, 1.1))                    # black -> blck -> blk, slippers -> slprs
    if w[-1] in VOWELS and len(core) >= 2:
        out.append((core + w[-1], 1.1))             # size -> sze
    return out


def keyboard(w):
    out = []
    for i in range(1, len(w)):
        for ch in NEAR.get(w[i], ()):
            out.append((w[:i] + ch + w[i + 1:], 1.5))
    return out


def edits(w):
    out = []
    for i in range(1, len(w) - 1):                  # swap, not the first letter
        if w[i] != w[i + 1]:
            out.append((w[:i] + w[i + 1] + w[i] + w[i + 2:], 1.2))
    for i in range(1, len(w)):                      # drop a letter
        out.append((w[:i] + w[i + 1:], 1.3))
    for i in range(1, len(w)):                      # double a letter / undouble
        out.append((w[:i] + w[i] + w[i:], .6))
        if i + 1 < len(w) and w[i] == w[i + 1]:
            out.append((w[:i] + w[i + 1:], .6))
    return out


def variants_of(w):
    best = {w: 0.0}

    def add(v, c):
        if c <= MAX_COST and len(v) >= 2 and v.replace("-", "").isalpha() and (v not in best or c < best[v]):
            best[v] = c
    first = [(v, c) for g in (phonetic, vowel_drop, keyboard, edits) for v, c in g(w)]
    for v, c in first:
        add(v, c)
    # plurals
    if w.endswith("s") and len(w) > 4:
        add(w[:-1], .2)
    elif len(w) > 3:
        add(w + "s", .2)
    # two cheap changes for longer words (phonetic + phonetic / edit)
    if len(w) >= 6:
        cheap = sorted(first, key=lambda t: t[1])[:60]
        for v, c in cheap:
            for v2, c2 in phonetic(v) + [(x, y) for x, y in edits(v) if y <= .6]:
                add(v2, c + c2 + .3)
    ranked = sorted(best.items(), key=lambda t: (t[1], t[0]))
    return ranked[:MAX_PER_WORD]


# ----------------------------------------------------------------------------- seeds and codes
def build_codes():
    cat = list(csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")))
    codes, idx = {}, 0

    def code(name):
        nonlocal idx
        if name not in codes:
            codes[name] = idx
            idx += 1
        return codes[name]
    for group in ("category", "colour", "brand"):
        for v in sorted({r[group] for r in cat}):
            code(f"{group}:{v}")
    for v in ["S", "M", "L", "XL", "XS", "XXL", "6", "7", "8", "9", "10", "11", "28", "30", "32", "34", "36"]:
        code(f"size:{v}")
    for cls in ("NUMBER", "CORRECTION", "LATE", "TAIL", "PRICE_WORD", "SIZE_WORD", "UNIT", "NEGATOR", "APPROX",
                "REQUEST", "FILLER"):
        code(f"class:{cls}")
    code("category:running shoes|sneakers")
    return codes


def seed_words(codes):
    """canonical word -> set of code names it signals ("component" words of phrases get none)."""
    seeds = defaultdict(set)

    def add_phrases(table, group):
        for value, phrases in table.items():
            name = f"{group}:{'|'.join(value) if isinstance(value, tuple) else value}"
            for p in phrases:
                toks = p.lower().split()
                if len(toks) == 1:
                    seeds[toks[0]].add(name)
                else:
                    for t in toks:
                        seeds[t]                    # component, no code by itself
    add_phrases(LX.CATEGORY_PHRASES, "category")
    add_phrases(LX.COLOUR_PHRASES, "colour")
    for k, v in LX.LETTER_SIZE_PHRASES.items():
        if v:
            toks = k.split()
            if len(toks) == 1:
                seeds[toks[0]].add(f"size:{v}")
            else:
                for t in toks:
                    seeds[t]
    cat = list(csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")))
    for b in sorted({r["brand"] for r in cat}):
        toks = b.lower().split()
        if len(toks) == 1:
            seeds[toks[0]].add(f"brand:{b}")
        else:
            for t in toks:
                seeds[t].add(f"brand:{b}")
    for w in list(LX.UNITS) + list(LX.SCALES) + list(LX.FRACTIONS) + list(LX.MODIFIERS):
        seeds[w].add("class:NUMBER")
    for c in LX.CORRECTION_CUES:
        for w in c:
            seeds[w].add("class:CORRECTION") if len(c) == 1 else seeds[w]
    for c in LX.LATE_CUES:
        for w in c:
            seeds[w].add("class:LATE") if len(c) == 1 else seeds[w]
    for t in LX.TAIL_TRIGGERS:
        for w in t:
            seeds[w].add("class:TAIL") if len(t) == 1 else seeds[w]
    for w in LX.PRICE_CUES_BEFORE | LX.PRICE_CUES_AFTER:
        seeds[w].add("class:PRICE_WORD")
    for w in LX.SIZE_CUES_BEFORE | LX.SIZE_CUES_AFTER:
        seeds[w].add("class:SIZE_WORD")
    for w in UNIT_WORDS:
        seeds[w].add("class:UNIT")
    for w in NEGATORS:
        seeds[w].add("class:NEGATOR")
    for w in ("approx", "approximately", "around", "about", "roughly", "nearly"):
        seeds[w].add("class:APPROX")
    return {w: s for w, s in seeds.items() if re.fullmatch(r"[a-z][a-z\-]*", w)}


def _dl(a, b):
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


# very common short words in English / Hinglish / Punjabi requests that must never be read as products
COMMON = """the a an and or but to of in on at by for from with is are was am be it its this that than then
them they there their these those what when where which who why how not no yes yeah ok okay pls plz
want need show find get give buy have has had any some one two size under over below above about only
also just very more less much many like love good nice best new old my me you your our his her
ton te tak se kam hai haan na nahi ji da di de ka ki ke ko mein main bhi aur ya to jo woh yeh ek
than thn then nay nah nope tan""".split()


def too_close_to_ordinary(v, target, ordinary_by_len):
    """Short forms that sit closer to an everyday word than to the target ('ton', 'tahn', 'nay') are unsafe."""
    if len(v) > 5:
        return False
    dt = _dl(v, target)
    for L in (len(v) - 1, len(v), len(v) + 1):
        for o in ordinary_by_len.get(L, ()):
            if o != target and _dl(v, o) < dt and _dl(v, o) <= 1:
                return True
    return False


def protected_words(seeds):
    """Ordinary words people type for other things: never treated as a variant of something else."""
    prot = set(STOP) | set(REGIONAL_MARKERS)
    # only clean text: test sets with deliberate misspellings must not protect those misspellings
    for f in ["ps1-anticipatory-commerce/dev.jsonl", "tests/synth.jsonl"]:
        p = ROOT / f
        if not p.exists():
            continue
        for line in open(p, encoding="utf-8"):
            for w in json.loads(line)["words"]:
                t = re.sub(r"[^a-z\-]", "", w.lower())
                if t:
                    prot.add(t)
    for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")):
        prot |= set(re.findall(r"[a-z]+", (r["title"] + " " + r["description"]).lower()))
    # real English words (system dictionary, build time only) and words real requests use a lot
    # (Mercury tuning set, never the held-out set): "send" must not become "sand", "amra" not "akra"
    d = Path("/usr/share/dict/words")
    if d.exists():
        prot |= {w.strip().lower() for w in d.open() if w.strip().isalpha() and len(w.strip()) >= 3}
    tune = ROOT / "gen/tune_clean.jsonl"
    if tune.exists():
        cnt = defaultdict(int)
        for line in open(tune, encoding="utf-8"):
            for w in json.loads(line)["words"]:
                t = re.sub(r"[^a-z]", "", w.lower())
                if len(t) >= 3:
                    cnt[t] += 1
        frequent = {w for w, c in cnt.items() if c >= 3}
        # a frequent word that is just a cheap misspelling of a known word ("snkrs", "nvy") is not protected
        cheap = set()
        for s in seeds:
            cheap |= {v for v, c in variants_of(s) if c <= 1.2}
        prot |= frequent - cheap
    return prot - set(seeds)                         # a seed is never "protected" against itself


def main():
    codes = build_codes()
    seeds = seed_words(codes)
    prot = protected_words(seeds)
    forms = defaultdict(dict)                        # form -> {canonical: cost}
    ordinary = set(COMMON)
    ordinary_by_len = defaultdict(set)
    for o in ordinary:
        ordinary_by_len[len(o)].add(o)
    blocked = set()
    for w in sorted(seeds):
        for v, c in variants_of(w):
            if v in prot or (v != w and too_close_to_ordinary(v, w, ordinary_by_len)):
                if v != w and len(v) >= 3:
                    blocked.add(v)              # a real word that looks like a misspelling: never "fix" it
                continue
            if v in seeds and v != w:
                continue                             # a variant must not overwrite another real word
            if v not in forms or w not in forms[v] or c < forms[v][w]:
                forms[v][w] = round(c, 2)
    # glued phrases: "navyblue", "tshirt", "runningshoes"
    for table in (LX.CATEGORY_PHRASES, LX.COLOUR_PHRASES):
        for value, phrases in table.items():
            for p in phrases:
                toks = p.lower().split()
                if len(toks) == 2 and all(t.isalpha() for t in toks):
                    g = "".join(toks)
                    if g not in prot and g not in seeds:
                        forms[g]["+".join(toks)] = 0.4
    # ---- Phase 2: Mercury-generated spellings and synonyms (if present)
    mv = ROOT / "gen/mercury_variants.json"
    added = 0
    if mv.exists():
        for v, ws in json.load(open(mv)).items():
            if v in prot or not v.isalpha() or len(v) < 3:
                continue
            for w, n in ws.items():
                if w not in seeds or (v in seeds and v != w) or too_close_to_ordinary(v, w, ordinary_by_len):
                    continue
                c = round(max(0.3, 1.2 - 0.15 * (n - 1)), 2)   # proposed more often -> more likely
                if w not in forms[v] or c < forms[v][w]:
                    forms[v][w] = c
                    added += 1
    ms = ROOT / "gen/mercury_synonyms.json"
    syn = 0
    if ms.exists():
        canon_of = {}
        for value, phrases in LX.CATEGORY_PHRASES.items():
            if isinstance(value, str):
                canon_of[value] = next((p for p in phrases if " " not in p), None)
        for catname, terms in json.load(open(ms)).items():
            cw = canon_of.get(catname)
            if not cw:
                continue
            for t in terms:
                g = t.replace(" ", "").replace("-", "")
                if not g.isalpha() or len(g) < 3 or g in prot or g in seeds:
                    continue
                forms[g][cw] = min(forms[g].get(cw, 9), 0.5)
                syn += 1
    print(f"mercury: +{added} spelling entries, +{syn} synonym entries")
    # words from requests that the runtime fallbacks might wrongly split or fix
    for f in ("gen/tune_clean.jsonl", "ps1-anticipatory-commerce/dev.jsonl"):
        p = ROOT / f
        if p.exists():
            for line in open(p, encoding="utf-8"):
                for w in json.loads(line)["words"]:
                    t = re.sub(r"[^a-z]", "", w.lower())
                    if t in prot and len(t) >= 5:
                        blocked.add(t)
    out = {"version": 1, "blocked": sorted(blocked), "forms": {f: sorted(d.items(), key=lambda t: t[1]) for f, d in forms.items()}}
    (ROOT / "anticipate/codes.json").write_text(json.dumps(
        {"codes": codes, "words": {w: sorted(s) for w, s in sorted(seeds.items())}}, indent=0))
    (ROOT / "anticipate/variants.json").write_text(json.dumps(out, separators=(",", ":")))
    amb = sum(1 for d in forms.values() if len({tuple(sorted(seeds.get(w.split("+")[0], ()))) for w in d}) > 1)
    size = (ROOT / "anticipate/variants.json").stat().st_size
    print(f"codes {len(codes)}  canonical words {len(seeds)}  forms {len(forms)}  ambiguous {amb}  "
          f"protected {len(prot)}  size {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
