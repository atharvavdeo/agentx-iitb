"""Anticipatory shopping agent (AgentX Challenge 1).

    python evaluate.py --agent ../anticipate/agent.py
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from parser import Lexicon, parse, SLOTS  # noqa: E402
from logic import Facets                    # noqa: E402


def _find_catalogue():
    for p in (HERE / "catalogue.csv", HERE.parent / "ps1-anticipatory-commerce" / "catalogue.csv",
              Path.cwd() / "catalogue.csv"):
        if p.exists():
            return p
    raise FileNotFoundError("catalogue.csv not found")


class Agent:
    def __init__(self, tools):
        self.tools = tools
        self.facets = Facets(_find_catalogue())
        self.lex = Lexicon(self.facets.brands)

    # ------------------------------------------------------------------ per request
    def start(self, request_id):
        self.words = []
        self.committed = None        # product dict returned by the commit search
        self.trace = []

    def _filters(self, item):
        f = {"category": item[0], "colour": item[1], "brand": item[3]}
        if item[2]:
            f["size"] = item[2]
        return f

    def _fetch(self, item):
        hits = self.tools.search("", self._filters(item), k=1)
        return hits[0] if hits else None

    def observe(self, word):
        self.words.append(word)
        P = parse(self.words, self.lex)
        known = {s: v for s, v in P.slots.items() if s not in P.pending}
        cands, possible = self.facets.possible(known) if any(known.values()) else ([], [])
        unique = len(possible) == 1
        safe = self._safe(P)
        out = {"filters": {**{s: (v if not isinstance(v, tuple) else None) for s, v in P.slots.items()},
                           "max_price": P.max_price},
               "confidence": 1.0 if unique else (1.0 / len(possible) if possible else 0.0)}
        self.trace.append((word, len(cands), len(possible), sorted(P.pending), safe))
        if unique and safe and not P.pending and self.committed is None:
            prod = self._fetch(possible[0])
            if prod:
                self.committed = prod
                out["commit"] = prod["product_id"]
        return out

    def _safe(self, P):
        """Day-1 risk gate: only commit once the closing phrase has started (nothing follows it)."""
        if P.tail_at is None:
            return False
        if P.cues and P.cues[-1] >= P.tail_at:
            return False
        return True

    def finish(self):
        P = parse(self.words, self.lex)
        item, used = self.facets.answer(P.slots)
        if item is None:
            return self.committed["product_id"] if self.committed else None
        c = self.committed
        if c and (c["category"], c["colour"], c["size"], c["brand"], int(c["price"])) == item:
            return c["product_id"]
        prod = self._fetch(item)
        return prod["product_id"] if prod else (c["product_id"] if c else None)
