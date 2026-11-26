"""Imagined futures: is it worth committing now?

We keep a library of real request endings, recorded offline from labelled requests (dev.jsonl and
synthetic data) at every word where the product was already pinned down. Each entry stores the
situation at that word (a coarse state), how many words followed, and whether a correction later
changed something already said.

At run time, for the current situation we replay every matching ending on top of the words heard so
far and average the score of committing now against waiting:

    commit now : +0.6 * (words left / total words)   if no correction follows
                 -1.0                                 if a correction overturns the answer
    wait       : roughly 0 extra (accuracy is earned either way)

Commit when the average gain exceeds the risk dial `margin`. No dev data is read at run time, only
the derived table in futures.json.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRICE_START = {"under", "below", "within", "max", "budget", "upto", "up", "less", "not", "rs", "₹"}

# Coarse-to-fine state keys; the model backs off to a coarser key when a fine one is rare.
FIELDS = ("price_said", "price_starting", "period", "comma")


def state_of(words, P):
    last = words[-1]
    lw = last.lower().strip(",.")
    last_set = max(P.set_at.values()) if P.set_at else 0
    return {
        "safe": bool(P.tail_at is not None or P.connectors or (P.cues and P.cues[-1] <= last_set)),
        "price_said": P.max_price is not None,
        "price_starting": P.max_price is None and lw in PRICE_START,
        "period": last.endswith("."),
        "comma": last.endswith(","),
    }


def key(state, depth):
    return "|".join(f"{f}={int(state[f])}" for f in FIELDS[:depth])


class FutureModel:
    def __init__(self, path=HERE / "futures.json", margin=0.0, min_support=8):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {"library": {}}            # no table: gain() returns -1 unless the rule gate says safe
        self.lib = data["library"]          # key -> list of [words_after, overturned]
        self.margin = margin
        self.min_support = min_support

    def endings(self, state):
        for depth in range(len(FIELDS), -1, -1):
            k = key(state, depth)
            if len(self.lib.get(k, [])) >= self.min_support:
                return self.lib[k]
        return []

    def gain(self, state, t):
        """Expected score gain of committing at word t (vs waiting), averaged over replayed endings."""
        if state["safe"]:
            return 1.0
        ends = self.endings(state)
        if not ends:
            return -1.0
        tot = 0.0
        for after, overturned in ends:
            tot += -1.0 if overturned else 0.6 * after / (t + after)
        return tot / len(ends)

    def commit(self, state, t):
        return self.gain(state, t) > self.margin
