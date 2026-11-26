"""Fuzz the agent with hostile and odd input. Run with AGENT_STRICT=1 so any internal error surfaces.

    AGENT_STRICT=1 python tools/fuzz_agent.py
"""
import csv
import random
import string
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ps1-anticipatory-commerce"))
sys.path.insert(0, str(ROOT / "anticipate"))
from search import search                         # noqa: E402
import agent                                      # noqa: E402

IDS = {r["product_id"] for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv"))}


class Tools:
    def __init__(self):
        self.searches = 0

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        return search(query, filters, k)

    def record_search(self, n=1):
        self.searches += n


HOSTILE = [
    [], [""], [" "], ["   ", ""], ["."], [",,,", "!!!", "???"], ["₹"], ["₹₹₹", "Rs.", "INR"],
    ["9" * 40], ["1e10", "nan", "inf", "-5", "0", "0.0.0", "1,2,3,4", "12,345,678"],
    ["no"] * 30, ["not", "not", "not", "black"], ["size", "size", "size"], ["under", "under"],
    ["black"] * 200, ["😀", "👟", "🔥🔥"], ["​", " ", "\t", "\n"], ["ẞ", "ﬁ", "Ⅸ", "①"],
    ["मुझे", "", "काला", "؟"], ["ಕಪ್ಪು", "ಬಿಳಿ"], ["ĀĒĪŌŪ"], ["<script>", "DROP", "TABLE;"],
    ["a" * 5000], ["black", "Pacevo", "sneakers", "size", "9"] * 20, ["nahi", "nahi", "illa", "kaadu"],
    ["and", "also", "aur", "plus"], ["kesar"], ["Kesar", "Loom"], ["extra"], ["double"], ["waist"],
    ["6inch", "128gb", "5000mah", '6"', "uk9", "size9"], ["-ish", "-style"], ["k"], ["2k-ish", "~", "~~"],
]


def check(words, label):
    tools = Tools()
    a = agent.Agent(tools)
    a.start("fuzz")
    t0 = time.perf_counter()
    for w in words:
        out = a.observe(w)
        if out is not None:
            assert isinstance(out, dict), (label, "observe returned", type(out))
            if out.get("commit"):
                assert out["commit"] in IDS, (label, "bad commit id", out["commit"])
    fin = a.finish()
    assert fin is None or fin in IDS, (label, "bad final id", fin)
    assert tools.searches <= 3, (label, "too many searches", tools.searches)
    return (time.perf_counter() - t0) * 1000


def main():
    rng = random.Random(0)
    worst = 0.0
    n = 0
    for i, ws in enumerate(HOSTILE):
        worst = max(worst, check(ws, f"hostile#{i}"))
        n += 1
    alphabet = string.ascii_letters + string.digits + string.punctuation + " ₹।॥" + "".join(map(chr, range(0x900, 0x97F)))
    for i in range(1500):
        words = ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 12))) for _ in range(rng.randint(0, 25))]
        worst = max(worst, check(words, f"random#{i}"))
        n += 1
    print(f"fuzz ok: {n} requests, no crashes, all ids valid, searches <= 3, slowest request {worst:.1f} ms")


if __name__ == "__main__":
    main()
