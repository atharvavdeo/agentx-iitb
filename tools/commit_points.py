"""Dump, per dev request, the state at the first word where the product is logically unique."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "anticipate"))
from parser import Lexicon, parse
from logic import Facets

fac = Facets(ROOT / "ps1-anticipatory-commerce/catalogue.csv")
lex = Lexicon(fac.brands)
P_ID = {}
import csv
for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")):
    P_ID[(r["category"], r["colour"], r["size"], r["brand"], int(r["price"]))] = r["product_id"]

def first_unique(words):
    for t in range(1, len(words) + 1):
        P = parse(words[:t], lex)
        known = {s: v for s, v in P.slots.items() if s not in P.pending}
        if not any(known.values()) or P.pending:
            continue
        _, poss = fac.possible(known)
        if len(poss) == 1:
            return t, P, poss[0]
    return None, None, None

rows = []
for line in open(ROOT / "ps1-anticipatory-commerce/dev.jsonl"):
    r = json.loads(line)
    w = r["words"]; n = len(w)
    t, P, item = first_unique(w)
    if t is None:
        rows.append({"id": r["id"], "t": None}); continue
    rows.append({"id": r["id"], "tags": r["tags"], "n": n, "t": t, "e": (n - t) / n,
                 "wrong": P_ID[item] != r["target"], "price_said": P.max_price is not None,
                 "cue_before": bool(P.cues), "period_before": bool([p for p in P.periods if p <= t]),
                 "punct_last": w[t - 1][-1] in ".,?!", "conn_before": bool(P.connectors),
                 "since_last_slot": t - max(P.set_at.values()), "text": " ".join(w), "commit_at": " ".join(w[:t])})
json.dump(rows, open(sys.argv[1], "w"), indent=0)
