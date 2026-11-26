"""Build anticipate/futures.json (the library of real endings) and cross-validate the futures gate.

    python tools/fit_futures.py              # CV report on dev, then fit on all dev and write the table
    python tools/fit_futures.py --synth 0    # without synthetic endings
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "anticipate"))
import csv                                       # noqa: E402
from parser import Lexicon, parse               # noqa: E402
from logic import Facets                         # noqa: E402
from futures import FIELDS, key, state_of        # noqa: E402

fac = Facets(ROOT / "ps1-anticipatory-commerce/catalogue.csv")
lex = Lexicon(fac.brands)
PID = {(r["category"], r["colour"], r["size"], r["brand"], int(r["price"])): r["product_id"]
       for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv"))}


def walk(req):
    """Every commit-eligible word: (t, state, words_after, overturned)."""
    w = req["words"]
    out = []
    for t in range(1, len(w) + 1):
        P = parse(w[:t], lex)
        if P.pending or not any(P.slots.values()):
            continue
        _, poss = fac.possible(P.slots)
        if len(poss) != 1:
            continue
        out.append((t, state_of(w[:t], P), len(w) - t, PID[poss[0]] != req["target"]))
    return out


def build(walks, weight=1):
    lib = defaultdict(list)
    for st in walks:
        for t, s, after, bad in st:
            if s["safe"]:
                continue
            for d in range(len(FIELDS) + 1):
                lib[key(s, d)].extend([[after, bad]] * weight)
    return dict(lib)


def score(walks, model):
    tot = 0.0
    for st in walks:
        s_req = 0.4
        for t, s, after, bad in st:
            if model.commit(s, t):
                n = t + after
                s_req = 0.4 - 1.0 if bad else 0.4 + 0.6 * after / n
                break
        tot += s_req
    return 100 * tot / len(walks)


class M:
    def __init__(self, lib, margin=0.0, min_support=8):
        from futures import FutureModel
        self.inner = FutureModel.__new__(FutureModel)
        self.inner.lib, self.inner.margin, self.inner.min_support = lib, margin, min_support

    def commit(self, s, t):
        return self.inner.commit(s, t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synth", type=int, default=0, help="how many synthetic requests to add to the library")
    a = ap.parse_args()
    dev = [json.loads(l) for l in open(ROOT / "ps1-anticipatory-commerce/dev.jsonl")]
    D = [walk(r) for r in dev]
    S = []
    if a.synth:
        syn = [json.loads(l) for l in open(ROOT / "tests/synth.jsonl")][:a.synth]
        S = [walk(r) for r in syn]
    idx = list(range(len(D)))
    random.Random(0).shuffle(idx)
    folds = [idx[i::5] for i in range(5)]
    for margin in (-0.02, 0.0, 0.02, 0.04, 0.06):
        for sup in (5, 10, 20):
            tot = 0.0
            for k in range(5):
                test = set(folds[k])
                lib = build([D[i] for i in range(len(D)) if i not in test] + S)
                tot += score([D[i] for i in folds[k]], M(lib, margin, sup)) * len(folds[k])
            print(f"margin={margin:+.2f} support={sup:>2}  5-fold CV dev score {tot / len(D):.2f}")
    lib = build(D + S)
    (ROOT / "anticipate/futures.json").write_text(json.dumps({"fields": FIELDS, "library": lib}))
    print("in-sample (all dev) margin 0:", round(score(D, M(lib, 0.0)), 2))
    print("wrote anticipate/futures.json with", sum(len(v) for k, v in lib.items() if k == ""), "endings")


if __name__ == "__main__":
    main()
