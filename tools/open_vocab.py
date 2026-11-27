"""Open-vocabulary map: what shoppers search for beyond the catalogue's own words.

    python3 tools/open_vocab.py            # seed -> label -> guard -> anticipate/openvocab.json
    python3 tools/open_vocab.py --dry      # show what would be asked, no calls

Offline only. Mercury proposes product words and brands Indian shoppers use, then labels each one:
  near       a close substitute in the catalogue        (pyjama -> track pants)   used by the agent
  close      a loose match, shown as "closest we have"  (night suit -> track pants) demo only
  elsewhere  not sold here, with its real category      (sunscreen -> beauty)      demo only
  brands     outside brands and what they make          (boat -> headphones)       demo only
Every response is cached in gen_cache/, so a rerun costs nothing. The guard keeps every catalogue word,
colour, size and our own brands untouched.
"""
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "anticipate"), str(ROOT / "ps1-anticipatory-commerce")]
os.environ["AGENT_OPEN_VOCAB"] = "0"          # build against the agent's own vocabulary, not a previous map
from mercury import ask_json, spent          # noqa: E402

OUT = ROOT / "anticipate" / "openvocab.json"
NO_THINK = {"reasoning_effort": "none"}
WORKERS = 3
CATS = ["running shoes", "sneakers", "sandals", "t-shirts", "shirts", "jeans", "dresses", "kurtas", "hoodies",
        "jackets", "track pants", "backpacks", "caps", "headphones", "watches", "wallets"]
DOMAINS = ["men's clothing", "women's clothing", "ethnic wear", "innerwear and nightwear", "kids and baby clothing",
           "footwear", "bags and luggage", "jewellery and accessories", "watches and eyewear", "beauty and makeup",
           "skincare and haircare", "personal care and grooming", "mobiles and accessories", "audio and wearables",
           "laptops and computers", "tv and appliances", "home and kitchen", "home decor and furnishing",
           "grocery and snacks", "health and fitness", "sports equipment", "toys and games", "books and stationery",
           "car and bike accessories", "pet supplies"]


# Words we know shoppers use (seen in outside test sets and the live demo) that the seeding may miss.
EXTRA_SEEDS = ["pyjama", "pyjamas", "pajamas", "night pant", "lounge pant", "linen top", "zip up", "zip-up", "button up",
               "button-up", "beach footwear", "flip flop", "tunic", "tunic top", "outerwear", "shorts", "bermuda", "capri",
               "blazer", "sweater", "cardigan", "boots", "loafers", "formal shoes", "crocs", "earbud", "neckband",
               "smart band", "fitness band", "money clip", "duffel bag", "sling bag", "tote bag", "beanie", "bucket hat"]
# Reviewed by hand: plausible to the model, wrong for this store. They stay as "closest we have" in the demo only.
NEAR_BLOCK = {"saree", "sari", "saree for women", "saree with blouse", "satin saree", "kanjeevaram saree", "kanjivaram saree",
              "kasavu saree", "skirt", "pencil skirt", "ghagra", "ghagra choli", "ghagra skirt", "nightie", "nighty", "nightgown",
              "petrol cap", "safety cap", "cargo", "cargos", "bichiya", "buds"}
# Big Indian shopping brands that must be in the brand table even if the seeding misses them.
EXTRA_BRANDS = ["boat", "noise", "boult", "mamaearth", "puma", "adidas", "nike", "zara", "h&m", "campus", "bata", "woodland",
                "wildcraft", "skybags", "titan", "fastrack", "sonata", "roadster", "hrx", "biba", "fabindia", "allen solly",
                "peter england", "levis", "wrangler", "crocs", "sparx", "red tape", "decathlon", "jbl", "sony", "samsung"]
NEAR_MIN = float(next((a.split("=")[1] for a in sys.argv if a.startswith("--near=")), 0.85))


def seed_prompts():
    p = []
    for d in DOMAINS:
        p.append(("terms", f"List 120 different product words that people in India type into an online store's search box "
                           f"for {d}. Include everyday Indian English and Hindi/Hinglish words (e.g. lower, chappal, dupatta), "
                           f"lowercase, singular, 1-3 words each, no brand names, no adjectives alone. "
                           f'Return only JSON: {{"terms": ["...", "..."]}}'))
        p.append(("brands", f"List 80 brands that Indian online shoppers search for in {d}, both Indian and international, "
                            f'lowercase, as people type them. Return only JSON: {{"brands": ["...", "..."]}}'))
    for c in CATS:
        p.append(("terms", f"List 60 other words or short phrases Indian shoppers use for {c}, or for items so similar that a "
                           f"{c} would satisfy them (styles, slang, Hinglish, regional words). lowercase, 1-3 words. "
                           f'Return only JSON: {{"terms": ["...", "..."]}}'))
    return p


LABEL = ("A store sells ONLY these 16 product types: " + ", ".join(CATS) + ".\n"
         "For each search word below, decide what the store should show.\n"
         'Return only JSON: {"rows": [{"t": word, "c": product type from the list or null, "p": 0-1, "r": what it really is}]}\n'
         "- c: the product type a shopper typing this word would happily accept. null if none fits.\n"
         "- p: 0.9+ if it is that product (a name, style or slang for it), 0.6-0.9 if a close substitute, below 0.6 if a stretch.\n"
         "- r: its real shopping category in 1-3 words (e.g. beauty, kitchen, ethnic wear, footwear).\n"
         "Words:\n")
BRAND = ("A store sells ONLY these product types: " + ", ".join(CATS) + ".\n"
         'For each brand below return only JSON: {"rows": [{"b": brand, "c": [product types from the list it is known for], '
         '"r": what it mainly sells in 1-3 words}]}. Use [] if none of the list fits. Brands:\n')


def norm(s):
    s = re.sub(r"[^a-z0-9&' -]", "", str(s).lower()).strip()
    return re.sub(r"\s+", " ", s)


def run(prompts, tag):
    def one(p):
        data, usage, cached = ask_json(p, max_tokens=4000, extra=NO_THINK, tag=tag)
        return data or {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        return list(ex.map(one, prompts))


def protected():
    """Words the map must never redefine: everything the agent already knows."""
    from search import load_catalogue
    import agent as agent_mod
    rows = load_catalogue()

    class T:
        def search(self, *a, **k):
            return []
    ag = agent_mod.Agent(T())
    known = set(ag.lex.known_words)
    tables = dict(ag.lex.tables)
    cat_of = {w: v for phrase, v in tables["category"] for w in phrase} | {" ".join(p): v for p, v in tables["category"]}
    filt = {w for name in ("colour", "size", "brand") for phrase, _ in tables[name] for w in phrase}
    for r in rows:
        known |= {norm(r["category"]), norm(r["colour"]), norm(r["brand"]), norm(r["size"])}
    for _, table in ag.lex.tables:
        for phrase, _ in table:
            known.add(" ".join(phrase))
    return known, {norm(r["brand"]) for r in rows}, cat_of, filt


def main(dry=False):
    seeds = seed_prompts()
    if dry:
        print(len(seeds), "seed calls, e.g.\n", seeds[0][1][:300])
        return
    print("seeding:", len(seeds), "calls")
    out = run([p for _, p in seeds], "ov:seed")
    terms, brands = set(), set()
    for (kind, _), d in zip(seeds, out):
        for x in d.get(kind, []) if isinstance(d, dict) else []:
            x = norm(x)
            if 3 <= len(x) <= 30 and len(x.split()) <= 3:
                (terms if kind == "terms" else brands).add(x)
    terms |= {norm(t) for t in EXTRA_SEEDS}
    known, own_brands, cat_of, filt = protected()

    def safe_near(t, c):
        """A substitute phrase must not swallow a colour, size, brand or number, nor contradict a product word we know."""
        toks = t.replace("-", " ").split()
        if len(toks) == 1 and len(t) < 4:
            return False                       # 3-letter words are usually abbreviations ("bud" = budget, not earbud)
        if any(w in filt or any(ch.isdigit() for ch in w) for w in toks):
            return False
        return all(cat_of.get(w, c) == c for w in toks)
    terms = sorted(t for t in terms if t not in known)
    brands = sorted(b for b in brands if b not in own_brands and b not in known)
    print(f"candidates: {len(terms)} terms, {len(brands)} brands (after removing words we already know)")

    tb = [terms[i:i + 50] for i in range(0, len(terms), 50)]
    bb = [brands[i:i + 50] for i in range(0, len(brands), 50)]
    extra = [b for b in EXTRA_BRANDS if b not in own_brands]
    bb.append(extra)                           # own batch, so the cached batches above stay unchanged
    print("labelling:", len(tb) + len(bb), "calls")
    tl = run([LABEL + "\n".join(b) for b in tb], "ov:label")
    bl = run([BRAND + "\n".join(b) for b in bb], "ov:brand")

    near, close, elsewhere, brand_map = {}, {}, {}, {}
    for batch, d in zip(tb, tl):
        ok = set(batch)
        for r in (d.get("rows", []) if isinstance(d, dict) else []):
            t, c = norm(r.get("t", "")), r.get("c")
            try:
                p = float(r.get("p") or 0)
            except (TypeError, ValueError):
                p = 0.0
            if t not in ok:
                continue                       # only label what we asked about
            if c in CATS and p >= NEAR_MIN and safe_near(t, c) and t not in NEAR_BLOCK:
                near[t] = [c, round(p, 2)]
            elif c in CATS and p >= 0.6:
                close[t] = [c, round(p, 2)]
            elif r.get("r"):
                elsewhere[t] = norm(r["r"])[:30]
    for batch, d in zip(bb, bl):
        ok = set(batch)
        for r in (d.get("rows", []) if isinstance(d, dict) else []):
            b = norm(r.get("b", ""))
            if b in ok:
                cs = [c for c in (r.get("c") or []) if c in CATS]
                brand_map[b] = {"c": cs, "r": norm(r.get("r", ""))[:30]}

    OUT.write_text(json.dumps({"version": 1, "near": dict(sorted(near.items())), "close": dict(sorted(close.items())),
                               "elsewhere": dict(sorted(elsewhere.items())), "brands": dict(sorted(brand_map.items()))},
                              ensure_ascii=True, indent=0), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: near {len(near)}, close {len(close)}, elsewhere {len(elsewhere)}, brands {len(brand_map)}")
    print("mercury so far:", spent())
    for name, d in (("near", near), ("close", close)):
        print(f"\n{name} sample:", ", ".join(f"{k}->{v[0]}" for k, v in list(d.items())[:25]))


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
