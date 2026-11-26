"""Synthetic request generator, reverse-engineered from dev.jsonl.

Shape of a request:  [opener] [slots and price, shuffled] [correction | late constraint]? [closing]?
Every request has exactly one product that fits its final filters, like the official data.

    python tools/generate.py --n 2000 --seed 7 --out tests/synth.jsonl
    python tools/generate.py --n 500 --novel --out tests/synth_novel.jsonl   # extra unseen wording
"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT_PATH = ROOT / "ps1-anticipatory-commerce" / "catalogue.csv"

OPENERS = ["looking for", "get me", "hey, do you have any", "show me", "I need", "hi, I want", "do you have",
           "can you find me", "I'm looking for", "I'd like", ""]
OPENERS_HI = ["mujhe", "mere liye", "kya aapke paas", "bhaiya, dikhao", "ek"]
OPENERS_NOVEL = ["yo, need", "please find", "could you show me", "searching for", "want to buy", "any chance you have"]

CAT_WORDS = {
    "running shoes": ["running shoes", "runners", "jogging shoes", "running sneakers"],
    "sneakers": ["sneakers", "casual shoes", "casual sneakers"],
    "sandals": ["slides", "floaters", "sandals"],
    "kurtas": ["kurta"], "dresses": ["dress"], "headphones": ["headphones", "headset"],
    "hoodies": ["hoodie", "hooded sweatshirt"], "t-shirts": ["tshirt", "t shirt", "tee", "t-shirt"],
    "shirts": ["shirt", "casual shirt"], "track pants": ["trackpants", "joggers", "track pants"],
    "jeans": ["denims", "jeans", "pair of jeans"], "jackets": ["jacket"], "watches": ["wrist watch", "watch"],
    "caps": ["cap"], "wallets": ["wallet"], "backpacks": ["bag pack", "rucksack", "backpack"],
}
CAT_NOVEL = {"sandals": ["flip flops", "chappals"], "track pants": ["lowers", "sweatpants"],
             "dresses": ["frock"], "hoodies": ["hoody"], "sneakers": ["kicks"], "backpacks": ["school bag"],
             "caps": ["baseball cap"], "headphones": ["earphones"], "kurtas": ["kurti"], "watches": ["wristwatch"]}
COL_WORDS = {"navy": ["navy", "navy blue"], "olive": ["olive", "olive green"], "grey": ["grey", "gray"],
             "gold": ["gold", "golden"]}
COL_HI = {"black": ["kaala"], "red": ["laal"], "pink": ["gulabi"], "brown": ["bhura"], "white": ["safed"],
          "blue": ["neela"], "yellow": ["peela"], "green": ["hara"]}
LETTER = {"S": ["S", "small", "S size", "size S"], "M": ["M", "medium", "M size", "size M"],
          "L": ["L", "large", "L size", "size L"], "XL": ["XL", "extra large", "size XL"],
          "XS": ["XS", "extra small", "size XS"], "XXL": ["XXL", "double XL", "2XL"]}
NUMW = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 28: "twenty eight",
        30: "thirty", 32: "thirty two", 34: "thirty four", 36: "thirty six"}
HI_NUM = {6: "chhe", 7: "saat", 8: "aath", 9: "nau", 10: "das"}
PRICE_CUE = ["under", "below", "within", "max", "budget", "up to", "less than", "not more than", "for under"]
PRICE_CUE_NOVEL = ["no more than", "at most", "not exceeding", "upto", "around"]
TAILS = ["for a wedding", "for office", "if you have it", "need it this week", "for my dad", "for the gym",
         "for my brother", "thanks", "as a gift", "please", "nothing too flashy", "thank you"]
TAILS_HI = ["chahiye please", "chahiye", "dikhao na", "milega?", "hai kya?"]
TAILS_NOVEL = ["for my trip", "it's urgent", "for my sister", "thanks a lot"]
HESIT = ["um", "uh", "hmm", "like"]
UNITS = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def words_under_100(n):
    if n < 20:
        return UNITS[n]
    return TENS[n // 10] + ("" if n % 10 == 0 else " " + UNITS[n % 10])


def say_price(p, rng, hindi=False):
    styles = ["digits", "comma", "k", "words", "hundreds", "rupee"]
    if hindi:
        styles += ["hi"] * 2
    s = rng.choice(styles)
    if s == "digits":
        return str(p)
    if s == "comma":
        return f"{p:,}"
    if s == "rupee":
        return rng.choice(["₹", "Rs. ", "rs "]) + (f"{p:,}" if rng.random() < .5 else str(p))
    if s == "k":
        v = p / 1000
        return (f"{v:g}" if v != int(v) else str(int(v))) + "k"
    if s == "hundreds" and p % 100 == 0 and 1000 < p < 10000 and p % 1000:
        return words_under_100(p // 100) + " hundred"
    if s == "hi" and p % 100 == 0:
        h, r = divmod(p, 1000)
        if r == 500 and h:
            return ("dedh hazaar" if h == 1 else "dhai hazaar" if h == 2 else
                    f"saadhe {['', 'ek', 'do', 'teen', 'chaar', 'paanch', 'chhe'][min(h, 6)]} hazaar")
        if r == 0 and h:
            return f"{['', 'ek', 'do', 'teen', 'chaar', 'paanch', 'chhe', 'saat'][min(h, 7)]} hazaar"
        return {15: "pandrah sau", 17: "satrah sau", 12: "barah sau"}.get(p // 100, str(p))
    th, rest = divmod(p, 1000)
    out = []
    if th:
        out.append(words_under_100(th) + " thousand")
    if rest >= 100:
        out.append(words_under_100(rest // 100) + " hundred")
    if rest % 100:
        out.append(words_under_100(rest % 100))
    return " ".join(out) or str(p)


class Gen:
    def __init__(self, seed=0, novel=False):
        self.rng = random.Random(seed)
        self.novel = novel
        with open(CAT_PATH, newline="", encoding="utf-8") as fh:
            self.cat = list(csv.DictReader(fh))
        for r in self.cat:
            r["price"] = int(r["price"])
        self.brands = sorted({r["brand"] for r in self.cat})

    def match(self, f):
        out = []
        for p in self.cat:
            if any(f.get(k) is not None and p[k] != f[k] for k in ("category", "colour", "size", "brand")):
                continue
            if f.get("max_price") is not None and p["price"] > f["max_price"]:
                continue
            out.append(p)
        return out

    # ---------------------------------------------------------------- surface forms
    def w_cat(self, c):
        opts = list(CAT_WORDS[c]) + (CAT_NOVEL.get(c, []) if self.novel else [])
        return self.rng.choice(opts)

    def w_col(self, c, hindi):
        opts = COL_WORDS.get(c, [c]) + (COL_HI.get(c, []) if hindi and self.rng.random() < .5 else [])
        w = self.rng.choice(opts)
        return w if self.rng.random() < .6 else "in " + w

    def w_size(self, s, cat, hindi):
        r = self.rng
        if s in LETTER:
            return r.choice(LETTER[s])
        n = int(s)
        word = r.choice([s, NUMW[n]] + ([HI_NUM[n]] if hindi and n in HI_NUM else []))
        if cat == "jeans":
            return r.choice([f"waist {word}", f"{word} waist", f"size {word}"])
        if hindi and word in HI_NUM.values():
            return f"{word} number"
        return r.choice([f"size {word}", f"UK {word}", f"size {word} UK", f"{word} UK"])

    def w_brand(self, b, hindi):
        forms = [b, f"by {b}", f"from {b}", f"only {b}", f"{b} brand"] + ([f"{b} ka", f"{b} wala"] if hindi else [])
        return self.rng.choice(forms)

    def w_price(self, p, hindi):
        r = self.rng
        num = say_price(p, r, hindi)
        if hindi and r.random() < .5:
            return f"{num} {r.choice(['tak', 'se kam', 'ke andar'])}"
        cues = PRICE_CUE + (PRICE_CUE_NOVEL if self.novel else [])
        return f"{r.choice(cues)} {num}"

    # ---------------------------------------------------------------- one request
    def request(self, idx):
        r = self.rng
        while True:
            t = r.choice(self.cat)
            # which slots to mention: category and colour always; brand/size/price as needed
            f = {"category": t["category"], "colour": t["colour"], "size": t["size"] or None, "brand": t["brand"],
                 "max_price": None}
            for k in ("brand", "size"):
                if f[k] and r.random() < 0.12:
                    g = dict(f, **{k: None})
                    if len(self.match(g)) and min(p["price"] for p in self.match(g)) == t["price"]:
                        f = g
            group = self.match(f)
            if min(p["price"] for p in group) != t["price"]:
                continue                       # target must be the cheapest of its group
            others = sorted(p["price"] for p in group if p is not t and p["price"] > t["price"])
            if len(group) > 1 or r.random() < 0.75:
                hi = others[0] - 1 if others else int(t["price"] * 2)
                step = 100 if t["price"] >= 1000 else 50
                start = -(-t["price"] // step) * step
                caps = list(range(start, hi + 1, step))
                nice = [c for c in caps if c % 500 == 0] + [c for c in caps if c % 100 == 0]
                pool = nice[:4] or caps[:4] or [t["price"]]
                f["max_price"] = r.choice(pool)
            if len(self.match(f)) == 1 and self.match(f)[0] is t:
                break
        hindi = r.random() < 0.09
        kind = r.choices(["plain", "correction", "late_constraint"], [0.59, 0.18, 0.17])[0]
        parts = []                                     # (slot, text)
        for k in ("category", "colour", "size", "brand", "max_price"):
            if f[k] is None:
                continue
            txt = {"category": lambda: self.w_cat(f[k]), "colour": lambda: self.w_col(f[k], hindi),
                   "size": lambda: self.w_size(f[k], t["category"], hindi),
                   "brand": lambda: self.w_brand(f[k], hindi), "max_price": lambda: self.w_price(f[k], hindi)}[k]()
            parts.append((k, txt))
        r.shuffle(parts)
        late = None
        if kind == "late_constraint":
            cand = [i for i, (k, _) in enumerate(parts) if k in ("colour", "size", "brand")]
            if cand:
                late = parts.pop(r.choice(cand))
            else:
                kind = "plain"
        tags = [kind] if kind != "plain" else []
        if hindi:
            tags.append("code_mixed")
        seq = []
        for i, (k, txt) in enumerate(parts):
            if r.random() < 0.05:
                seq.append(r.choice(HESIT))
            seq.append(txt + ("," if r.random() < 0.3 and i < len(parts) - 1 else ""))
        if kind == "correction":
            slots = [i for i, (k, _) in enumerate(parts) if k in ("colour", "size", "brand", "category")]
            i = r.choice(slots)
            k = parts[i][0]
            wrong = self.wrong_value(k, f, t)
            if wrong is None:
                tags.remove("correction")
            else:
                wtxt = {"category": self.w_cat, "colour": lambda v: self.w_col(v, hindi),
                        "size": lambda v: self.w_size(v, t["category"], hindi),
                        "brand": lambda v: self.w_brand(v, hindi)}[k](wrong)
                fix = {"category": self.w_cat, "colour": lambda v: self.w_col(v, hindi),
                       "size": lambda v: self.w_size(v, t["category"], hindi),
                       "brand": lambda v: self.w_brand(v, hindi)}[k](f[k])
                if r.random() < 0.45:          # inline: "black, oops, grey"
                    cue = r.choice(["oops,", "no no,", "I mean", "make that", "sorry,", "or rather"] +
                                   (["nahi,", "matlab"] if hindi else []))
                    seq[seq.index(next(s for s in seq if s.rstrip(",") == parts[i][1]))] = f"{wtxt}, {cue} {fix}"
                else:                           # at the end: "... no, change that to large"
                    seq = [s if s.rstrip(",") != parts[i][1] else wtxt for s in seq]
                    cue = r.choice(["no, change that to", "sorry, I meant", "actually, make it", "wait, I meant",
                                    "I mean", "make that"])
                    sep = r.choice([". ", ", ", " "])
                    seq[-1] = seq[-1].rstrip(",") + sep.rstrip()
                    seq.append(f"{cue} {fix}")
        if late:
            conn = r.choice(["oh, and", "and", "and make sure it's", "also,", "one more thing,", "and it has to be",
                             "oh and"] + (["aur", "aur haan,", "ek aur baat,"] if hindi else []))
            sep = r.choice([". ", ", ", " "])
            seq[-1] = seq[-1].rstrip(",") + sep.rstrip()
            seq.append(f"{conn} {late[1]}")
        opener = r.choice((OPENERS_HI if hindi else OPENERS) + (OPENERS_NOVEL if self.novel else []))
        tail = ""
        if r.random() < 0.55:
            tail = r.choice((TAILS_HI if hindi else TAILS) + (TAILS_NOVEL if self.novel else []))
        text = " ".join(x for x in [opener, " ".join(seq), tail] if x).strip().replace("  ", " ")
        words = text.split()
        filters = {k: (str(v) if k == "size" and v is not None else v) for k, v in f.items()}
        return {"id": f"syn-{idx:05d}", "text": text, "words": words, "filters": filters,
                "target": t["product_id"], "earliest": len(words), "tags": tags}

    def wrong_value(self, k, f, t):
        r = self.rng
        if k == "colour":
            pool = sorted({p["colour"] for p in self.cat if p["category"] == t["category"]} - {f[k]})
        elif k == "size":
            pool = sorted({p["size"] for p in self.cat if p["category"] == t["category"] and p["size"]} - {f[k]})
        elif k == "brand":
            pool = sorted({p["brand"] for p in self.cat if p["category"] == t["category"]} - {f[k]})
        else:
            pool = sorted(set(CAT_WORDS) - {f[k]})
        return r.choice(pool) if pool else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--novel", action="store_true", help="add wording that never appears in dev.jsonl")
    ap.add_argument("--out", default=str(ROOT / "tests" / "synth.jsonl"))
    a = ap.parse_args()
    g = Gen(a.seed, a.novel)
    with open(a.out, "w", encoding="utf-8") as fh:
        for i in range(a.n):
            fh.write(json.dumps(g.request(i), ensure_ascii=False) + "\n")
    print("wrote", a.n, "requests to", a.out)


if __name__ == "__main__":
    main()
