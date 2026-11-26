"""Ablation: what each piece adds, scored with the official evaluate.py on every test set.

    python tools/ablation.py > results/ablation.md
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "ps1-anticipatory-commerce"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(ROOT / "anticipate"))
os.chdir(KIT)
import evaluate                      # noqa: E402
import agent as A                    # noqa: E402


class LiteralUnique(A.Agent):
    """Commit only when exactly one product fits what was said, price included (no cheapest logic)."""

    def observe(self, word):
        self.words.append(word)
        P = A.parse(self.words, self.lex)
        known = {s: v for s, v in P.slots.items() if s not in P.pending}
        out = None
        if any(known.values()) and not P.pending:
            c = [it for it in self.facets.candidates(known) if P.max_price is None or it[4] <= P.max_price]
            if len(c) == 1 and P.tail_at is not None and self.committed is None:
                prod = self._fetch(c[0])
                if prod:
                    self.committed = prod
                    out = {"commit": prod["product_id"]}
        return out


class GateNoCheapest(A.Agent):
    """Risk gate + futures, but 'unique' means exactly one product fits, price included."""

    def __init__(self, tools):
        super().__init__(tools)
        fac = self.facets
        orig = fac.possible

        def literal(slots, _orig=orig):
            c = fac.candidates(slots)
            price = getattr(self, "_price", None)
            c = [it for it in c if price is None or it[4] <= price]
            return c, c
        fac.possible = literal

    def observe(self, word):
        self._price = A.parse(self.words + [word], self.lex).max_price
        return super().observe(word)


class TailOnly(A.Agent):
    def _safe(self, P):
        return P.tail_at is not None and not (P.cues and P.cues[-1] >= P.tail_at)

    def observe(self, word):
        old = self.futures.margin
        self.futures.margin = -9
        try:
            return super().observe(word)
        finally:
            self.futures.margin = old


class RuleOnly(A.Agent):
    def __init__(self, tools):
        super().__init__(tools)
        self.futures.margin = -9


SETS = [("dev", KIT / "dev.jsonl"), ("fresh (Saathi)", ROOT / "tests/external/saathi_fresh_wording.jsonl"),
        ("hand (Saathi)", ROOT / "tests/external/saathi_hand_converted.jsonl"), ("wild (ours)", ROOT / "tests/wild.jsonl"),
        ("synth", ROOT / "tests/synth.jsonl"), ("synth novel", ROOT / "tests/synth_novel.jsonl")]
VARIANTS = [("baseline (kit)", evaluate.BaselineAgent), ("+ parser, literal match, commit in closing phrase", LiteralUnique),
            ("+ cheapest-product catalogue logic", TailOnly),
            ("risk gate + futures, WITHOUT cheapest logic", GateNoCheapest), ("+ structural risk gate", RuleOnly),
            ("+ imagined-futures dial (0.05)", A.Agent)]


def main():
    data = {name: [json.loads(l) for l in open(p)] for name, p in SETS}
    print("| variant | " + " | ".join(n for n, _ in SETS) + " |")
    print("|---|" + "---|" * len(SETS))
    for vname, cls in VARIANTS:
        cells = []
        for sname, _ in SETS:
            res, _ = evaluate.run(cls, data[sname])
            s = evaluate.summarise(res)
            cells.append(f"{s['score']:.1f} ({s['wrong_commits']}w, {100 * s['accuracy']:.0f}%)")
        print(f"| {vname} | " + " | ".join(cells) + " |")
    print("\nCells: score (wrong commits, accuracy). Scored with the kit's evaluate.py functions.")


if __name__ == "__main__":
    main()
