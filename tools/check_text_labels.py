"""Drop rows whose text doesn't mention the labelled product (generated batches can come back shuffled).

Rule: the label's brand must appear in the text (allowing one typo), and no *other* brand may appear
unless the row is a correction (the shopper named the wrong brand first).

    python tools/check_text_labels.py in.jsonl out.jsonl
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANDS = sorted({r["brand"].lower() for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv"))})


def near(a, b):
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def brands_in(text):
    t = " " + re.sub(r"[^a-z ]", " ", text.lower()) + " "
    toks = t.split()
    found = set()
    for b in BRANDS:
        parts = b.split()
        if " " + b + " " in t or (len(parts) == 1 and any(near(x, b) for x in toks if len(x) >= 4)):
            found.add(b)
    return found


def main(src, dst):
    keep = drop = 0
    with open(dst, "w", encoding="utf-8") as out:
        for line in open(src, encoding="utf-8"):
            r = json.loads(line)
            want = (r["filters"].get("brand") or "").lower()
            found = brands_in(r["text"])
            if want:
                ok = want in found and (len(found) == 1 or "correction" in r.get("tags", []))
            else:                              # no brand asked for: just make sure none sneaked in
                ok = not found or "correction" in r.get("tags", [])
            if ok:
                out.write(line)
                keep += 1
            else:
                drop += 1
    print(f"{src}: kept {keep}, dropped {drop}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
