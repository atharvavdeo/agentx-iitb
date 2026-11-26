"""Unit checks for the variant index and the parser that uses it.

    python tools/test_variants.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "anticipate"))
from parser import Lexicon, parse      # noqa: E402
from logic import Facets                # noqa: E402

F = json.load(open(ROOT / "anticipate/variants.json"))["forms"]
lex = Lexicon(Facets(ROOT / "ps1-anticipatory-commerce/catalogue.csv").brands)

MUST_MAP = {  # typed form -> canonical word it must reach (best entry)
    "blk": "black", "nvy": "navy", "snkrs": "sneakers", "sneekers": "sneakers",
    "hodie": "hoodie", "kurtha": "kurta", "blcak": "black", "pacivo": "pacevo", "kudowa": "kudova",
    "urbanix": "urbanyx", "lomsy": "loomsy", "shooes": "shoes", "grean": "green", "bleu": "blue",
    "sliperz": "slippers", "bakpak": "backpack",
}
MUST_NOT = ["wht", "ton", "nay", "wife", "jaldi", "yaar", "kavali", "wale", "paas", "snickers", "brother", "office"]
PARSES = [  # request -> expected slots subset
    ("blk pacivo snkrs uk9 undr 4k", {"colour": "black", "brand": "Pacevo", "category": "sneakers", "size": "9"}),
    ("nvy bleu hodie lrage", {"colour": "navy", "category": "hoodies", "size": "L"}),
    ("white kurtha frm tanaro sz M", {"colour": "white", "category": "kurtas", "brand": "Tanaro", "size": "M"}),
    ("for my wife a maroon Mehrin dress", {"colour": "maroon", "brand": "Mehrin", "category": "dresses"}),
    ("bhaiya jaldi kaala joote size 9 dikhao", {"colour": "black", "size": "9"}),
    ("black 6 inch phone", {"colour": "black", "size": None}),
]


def main():
    bad = 0
    for q, want in MUST_MAP.items():
        got = F.get(q, [[None]])[0][0]
        if got != want:
            bad += 1
            print("MAP  ", q, "->", got, "(want", want + ")")
    for q in MUST_NOT:
        if q in F and any(w != q for w, _ in F[q]):      # mapping to itself is fine
            bad += 1
            print("GUARD", q, "->", F[q])
    for text, want in PARSES:
        P = parse(text.split(), lex)
        for k, v in want.items():
            if P.slots.get(k) != v:
                bad += 1
                print("PARSE", repr(text), k, "=", P.slots.get(k), "(want", v, ")")
    total = len(MUST_MAP) + len(MUST_NOT) + sum(len(w) for _, w in PARSES)
    print(f"{total - bad}/{total} checks passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
