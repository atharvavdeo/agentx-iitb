"""Probabilistic catalogue decoder: P(product | words so far), and it never breaks on unknown words.

The parser turns words into slot values (with corrections already resolved). The decoder turns those
into a score for every product, and adds *soft* evidence from words the parser could not place:
each unknown word is compared (character trigrams) with every colour / product word / brand / size
the store knows, and a close match counts as weak evidence for that value.

    score(product) = sum over evidence e of  log( eps + w_e * [product has value_e] )
    posterior      = softmax over products, then the cheapest-in-group rule

Uses:
  * disagreement check: an unknown word that looks like a *different* value of a slot the parser already
    filled ("blk" when the parser read "blue") means "don't commit yet";
  * fallback at the end of a request when the parser's slots match nothing.
Standard library only, ~0.2 ms per call with caching.
"""
import json
import math
from pathlib import Path

from parser import SLOTS, STOP, norm_word

HERE = Path(__file__).resolve().parent
EPS = 0.02
SLOT_OF_GROUP = {"category": "category", "colour": "colour", "brand": "brand", "size": "size"}


def _dl(a, b):
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def trigrams(w):
    w = f"^{w}$"
    return {w[i:i + 3] for i in range(len(w) - 2)}


class Decoder:
    def __init__(self, facets, lex):
        self.facets = facets
        self.lex = lex
        words = json.loads((HERE / "codes.json").read_text(encoding="utf-8"))["words"]
        # surface word -> list of (slot, value)
        self.surface = {}
        for w, codes in words.items():
            vals = []
            for c in codes:
                g, _, v = c.partition(":")
                if g in SLOT_OF_GROUP and "|" not in v:
                    vals.append((SLOT_OF_GROUP[g], v))
            if vals and len(w) >= 3:
                self.surface[w] = vals
        self._cache = {}

    # ------------------------------------------------------------------ soft evidence
    def soft(self, token):
        """Closest known surface word by edit similarity -> [(slot, value, weight)] or [].

        similarity = 1 - DamerauDistance / max(len); a different first letter is allowed only when one
        edit explains it ("qwhite" -> white). Needs a clear winner over the next different value.
        """
        if token in self._cache:
            return self._cache[token]
        scored = []
        for w in self.surface:
            if abs(len(w) - len(token)) > 3:
                continue
            d = _dl(token, w)
            if w[0] != token[0] and d > 1:
                continue
            scored.append((1 - d / max(len(w), len(token)), w))
        scored.sort(reverse=True)
        out = []
        if scored and scored[0][0] >= 0.55:
            sim, w = scored[0]
            vals = set(self.surface[w])
            runner = next((s2 for s2, w2 in scored[1:] if set(self.surface[w2]) != vals), 0.0)
            if sim - runner >= 0.1:
                out = [(sl, v, round(min(0.9, sim), 2)) for sl, v in self.surface[w]]
        self._cache[token] = out
        return out

    def unknown_tokens(self, words):
        out = []
        for i, w in enumerate(words):
            t = norm_word(w)
            if len(t) < 3 or not t.isalpha() or t in STOP or t in self.lex.known_words:
                continue
            if self.lex.lookup_variant(t) or self.lex.fix(t) or self.lex.split(t) or self.lex.fuzzy_brand(t):
                continue
            out.append((i, t))
        return out

    # ------------------------------------------------------------------ scoring
    def evidence(self, words, P):
        ev = []
        for s in SLOTS:
            v = P.slots.get(s)
            if v is None or s in P.pending:
                continue
            vals = set(v) if isinstance(v, tuple) else {v}
            ev.append((s, vals, 1.0, "parse"))
        for i, t in self.unknown_tokens(words):
            for s, v, w in self.soft(t):
                ev.append((s, {v}, w, t))
        return ev

    def posterior(self, words, P):
        """Return (ranked [(item, prob)], disagreement list)."""
        ev = self.evidence(words, P)
        items = self.facets.items
        scores = []
        for it in items:
            sc = 0.0
            for s, vals, w, _ in ev:
                k = SLOTS.index(s)
                hit = it[k] in vals or (it[k].lower() in {str(x).lower() for x in vals})
                sc += math.log(EPS + (w if hit else 0.0)) - math.log(EPS + w)
            scores.append(sc)
        m = max(scores) if scores else 0.0
        # cheapest product in each attribute group carries the group's mass (price caps keep the cheapest)
        best = {}
        for it, sc in zip(items, scores):
            key = it[:4]
            if key not in best or it[4] < best[key][0][4]:
                best[key] = (it, sc)
        z = sum(math.exp(sc - m) for _, sc in best.values()) or 1.0
        ranked = sorted(((it, math.exp(sc - m) / z) for it, sc in best.values()), key=lambda t: -t[1])
        # disagreement: soft evidence for a different value of a slot the parser already filled
        parsed = {s: vals for s, vals, w, src in ev if src == "parse"}
        clash = [(src, s, sorted(vals)) for s, vals, w, src in ev
                 if src != "parse" and s in parsed and not (vals & parsed[s]) and w >= 0.6]
        return ranked, clash

    def top(self, words, P):
        ranked, clash = self.posterior(words, P)
        if not ranked:
            return None, 0.0, 0.0, clash
        p1 = ranked[0][1]
        p2 = ranked[1][1] if len(ranked) > 1 else 0.0
        return ranked[0][0], p1, p1 - p2, clash
