"""Check a test file's labels against the catalogue: does `target` really fit `filters`, and is it
the only product (or the cheapest) that does? Writes a cleaned copy with bad rows dropped.

    python tools/check_labels.py tests/external/rupa/stress.jsonl [--out cleaned.jsonl]
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT = list(csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv")))
for p in CAT:
    p["price"] = int(p["price"])
BY_ID = {p["product_id"]: p for p in CAT}


def fits(p, f):
    for k in ("category", "colour", "size", "brand"):
        v = f.get(k)
        if v is None:
            continue
        if isinstance(v, list):
            if p[k] not in v:
                return False
        elif p[k].lower() != str(v).lower():
            return False
    return f.get("max_price") is None or p["price"] <= f["max_price"]


def check(r):
    f = r["filters"]
    m = [p for p in CAT if fits(p, f)]
    t = BY_ID.get(r.get("target"))
    if t is None or not fits(t, f):
        return "target does not fit filters"
    if len(m) > 1:
        return f"{len(m)} products fit (ambiguous)"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.path) if l.strip()]
    bad = {}
    for r in rows:
        e = check(r)
        if e:
            bad[r["id"]] = e
    print(f"{a.path}: {len(rows)} rows, {len(bad)} bad labels")
    for k, v in list(bad.items())[:5]:
        print("   ", k, v)
    if a.out:
        with open(a.out, "w") as fh:
            for r in rows:
                if r["id"] not in bad:
                    r.setdefault("words", r["text"].split())
                    r.setdefault("earliest", len(r["words"]))
                    r.setdefault("tags", [])
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
