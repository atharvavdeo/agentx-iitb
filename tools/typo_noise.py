"""Make a typo-noised copy of a test file: same labels, misspelt words.

Typo types, as seen on phone keyboards: drop a letter, swap two neighbours, hit a neighbouring key,
double a letter, glue two words together. Brand names, colours, product words and number words get
hit; short words (<4 letters) and digits are left alone.

    python tools/typo_noise.py ps1-anticipatory-commerce/dev.jsonl tests/typo_dev.jsonl --rate 0.35
"""
import argparse
import json
import random

ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
NEAR = {}
for r, row in enumerate(ROWS):
    for c, ch in enumerate(row):
        nb = set()
        for dr in (-1, 0, 1):
            rr = r + dr
            if 0 <= rr < len(ROWS):
                for dc in (-1, 0, 1):
                    cc = c + dc
                    if 0 <= cc < len(ROWS[rr]) and (dr or dc):
                        nb.add(ROWS[rr][cc])
        NEAR[ch] = sorted(nb)


def typo(word, rng):
    core = word.rstrip(",.?!")
    tail = word[len(core):]
    if len(core) < 4 or not core.isalpha():
        return word
    i = rng.randrange(1, len(core) - 1)       # keep first letter (people rarely miss it)
    op = rng.choice(["drop", "swap", "near", "double"])
    if op == "drop":
        core = core[:i] + core[i + 1:]
    elif op == "swap":
        core = core[:i] + core[i + 1] + core[i] + core[i + 2:]
    elif op == "near":
        ch = core[i].lower()
        if ch in NEAR:
            core = core[:i] + rng.choice(NEAR[ch]) + core[i + 1:]
    else:
        core = core[:i] + core[i] + core[i:]
    return core + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--rate", type=float, default=0.35)
    ap.add_argument("--glue", type=float, default=0.05, help="chance to glue a word to the next one")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = open(a.dst, "w", encoding="utf-8")
    for line in open(a.src, encoding="utf-8"):
        r = json.loads(line)
        words = [typo(w, rng) if rng.random() < a.rate else w for w in r["words"]]
        glued = []
        for w in words:
            if glued and rng.random() < a.glue and glued[-1].isalpha() and w.isalpha():
                glued[-1] += w
            else:
                glued.append(w)
        r["words"], r["text"] = glued, " ".join(glued)
        r["id"] = "typo-" + r["id"]
        r["earliest"] = len(glued)
        out.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
