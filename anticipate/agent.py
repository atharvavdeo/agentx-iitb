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
from futures import FutureModel, state_of   # noqa: E402
from decoder import Decoder                 # noqa: E402

USE_DECODER = os.environ.get("AGENT_DECODER", "1") != "0"
STRICT = os.environ.get("AGENT_STRICT") == "1"             # tests: surface internal errors instead of hiding them
DECODER_CLASH = os.environ.get("AGENT_DECODER_CLASH", "0") != "0"   # block commits on clashes (off: costs earliness)

# Risk dial: commit only if the imagined-futures gain beats this. 0.05 default (score flat from -0.05 to 0.05, fewer wrong commits), higher = safer.
RISK_MARGIN = float(os.environ.get("AGENT_RISK_MARGIN", "0.05"))
# Search budget per request (stretch goal: tunable limit on wasted searches).
MAX_SEARCHES = int(os.environ.get("AGENT_MAX_SEARCHES", "2"))

SLOT_TRAILERS = {"number", "size", "saiz", "uk", "waist", "kamar", "komor", "ka", "ki", "ke", "wala", "wali",
                 "colour", "color", "rang", "brand", "ji", "da", "di", "na", "nu", "ni", "no", "chi", "cha", "che"}
PRICE_START = {"under", "below", "within", "max", "budget", "upto", "up", "less", "not", "rs", "₹"}


def _find_catalogue():
    for p in (HERE / "catalogue.csv", HERE.parent / "catalogue.csv",
              HERE.parent / "ps1-anticipatory-commerce" / "catalogue.csv", Path.cwd() / "catalogue.csv"):
        if p.exists():
            return p
    raise FileNotFoundError("catalogue.csv not found")


class Agent:
    def __init__(self, tools):
        self.tools = tools
        self.facets = Facets(_find_catalogue())
        self.lex = Lexicon(self.facets.brands)
        self.futures = FutureModel(margin=RISK_MARGIN)
        # The kit's search module builds its keyword index lazily on the first search, which shows up as
        # a ~20 ms spike on whichever word commits first. Building it here returns no products and does
        # not search anything, so it is not a lookup; it only moves that one-off cost to start-up.
        try:
            import search as _kit_search
            _kit_search._index()
        except Exception:                     # noqa: BLE001 - optional warm-up only
            pass
        # The index is ~1M long-lived objects; without this the garbage collector rescans them every so
        # often and one word in a few thousand takes ~20 ms. freeze() exempts what exists now (Py 3.7+).
        import gc
        gc.collect()
        if hasattr(gc, "freeze"):
            gc.freeze()
        try:
            self.decoder = Decoder(self.facets, self.lex) if USE_DECODER else None
        except (OSError, ValueError, KeyError):
            self.decoder = None               # decoder data missing: run without it

    # ------------------------------------------------------------------ per request
    def start(self, request_id):
        self.words = []
        self.committed = None        # product dict returned by the commit search
        self.trace = []
        self.searches = 0

    # ------------------------------------------------------------------ safety net
    def observe(self, word):
        """Never let one odd word crash the run: on any internal error, just wait."""
        try:
            return self._observe(word)
        except Exception:                     # noqa: BLE001 - deliberate: the harness must keep going
            if STRICT:
                raise
            if not hasattr(self, "words"):
                self.start(None)
            if not self.words or self.words[-1] is not word:
                self.words.append(word)
            return None

    def finish(self):
        """Final answer; falls back to the committed product, then to a plain search, on any error."""
        try:
            return self._finish()
        except Exception:                     # noqa: BLE001
            if STRICT:
                raise
            if getattr(self, "committed", None):
                return self.committed["product_id"]
            try:
                hits = self.tools.search(" ".join(getattr(self, "words", [])), None, k=1)
                return hits[0]["product_id"] if hits else None
            except Exception:                 # noqa: BLE001
                return None

    def _filters(self, item):
        f = {"category": item[0], "colour": item[1], "brand": item[3]}
        if item[2]:
            f["size"] = item[2]
        return f

    def _fetch(self, item):
        if self.searches >= MAX_SEARCHES:
            return None
        self.searches += 1
        hits = self.tools.search("", self._filters(item), k=1)
        return hits[0] if hits else None

    def _observe(self, word):
        self.words.append(word)
        P = parse(self.words, self.lex)
        known = {s: v for s, v in P.slots.items() if s not in P.pending}
        cands, possible = self.facets.possible(known) if any(known.values()) else ([], [])
        unique = len(possible) == 1
        gain = None
        safe = self._safe(P)
        if unique and not P.pending:
            gain = self.futures.gain(state_of(self.words, P), P.n)
            safe = safe and gain > self.futures.margin
        out = {"filters": {**{s: (v if not isinstance(v, tuple) else None) for s, v in P.slots.items()},
                           "max_price": P.max_price},
               "confidence": 1.0 if unique else (1.0 / len(possible) if possible else 0.0)}
        self.trace.append({"word": word, "candidates": len(cands), "possible": len(possible),
                           "pending": sorted(P.pending), "gain": gain, "safe": safe,
                           "slots": dict(P.slots), "max_price": P.max_price})
        if unique and safe and not P.pending and self.committed is None and self.decoder and DECODER_CLASH:
            _, clash = self.decoder.posterior(self.words, P)
            if clash:
                safe = False                  # an unparsed word looks like a different value: wait
                self.trace[-1]["safe"] = False
                self.trace[-1]["clash"] = clash
        if unique and safe and not P.pending and self.committed is None:
            prod = self._fetch(possible[0])
            if prod:
                self.committed = prod
                out["commit"] = prod["product_id"]
        return out

    def _safe(self, P):
        """Risk gate: is a correction of an already-said slot still likely to come?

        Requests are shaped [slots + price] [correction | late constraint]? [closing phrase]?.
        A correction of something already said arrives after the slot/price sequence ends, and at
        most one correction or late constraint happens per request.
        """
        n = P.n
        if P.tail_at is not None and not (P.cues and P.cues[-1] >= P.tail_at):
            return True                       # closing phrase started: nothing follows it
        last_set = max(P.set_at.values()) if P.set_at else 0
        if P.connectors or (P.cues and P.cues[-1] <= last_set):
            return True                       # the one late constraint / correction already happened
        last_word = self.words[-1]
        if P.code_mixed and P.set_at:
            # Indian languages correct after the value ("10 number, nahi, 11"; "karuppu, illa illa, vellai"),
            # so wait for one word past the latest value and its trailing words before committing.
            toks = [w.lower().strip(",.?!") for w in self.words]
            end = max(P.set_at.values())
            while end < P.n and toks[end] in SLOT_TRAILERS:
                end += 1
            if P.n <= end:
                return False
        if last_word.endswith("."):
            return False                      # "size M." -> something usually follows
        if P.max_price is None:
            if last_word.lower().strip(",.") in PRICE_START:
                return False                  # "... within" -> the price, and then the end, is next
            return True                       # price still to come: the risky end is far away
        return False                          # slots and price all said: the end is where corrections land

    def _finish(self):
        P = parse(self.words, self.lex)
        item, used = self.facets.answer(P.slots)
        relaxed = item is not None and any(P.slots.get(k) is not None and used.get(k) is None for k in SLOTS)
        if self.decoder and (item is None or relaxed or P.slots.get("category") is None):
            top, p, margin, _ = self.decoder.top(self.words, P)
            if top is not None and p >= 0.5:
                item = top                    # the parser's slots fit nothing: trust the soft decoder
        if item is None:
            return self.committed["product_id"] if self.committed else None
        c = self.committed
        if c and (c["category"], c["colour"], c["size"], c["brand"], int(c["price"])) == item:
            return c["product_id"]
        prod = self._fetch(item)
        return prod["product_id"] if prod else (c["product_id"] if c else None)
