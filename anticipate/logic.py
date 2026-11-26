"""Catalogue logic: which products can still be the target?

Built offline from catalogue.csv. Holds attribute combinations and prices only, never product
IDs: products are fetched at run time through counted searches.

Key facts used:
  * Every request ends with exactly one product fitting all its filters.
  * Price only ever appears as a maximum, and a cap that leaves exactly one product always leaves
    the cheapest. So the target is the cheapest product that fits the non-price slots.
  * A candidate can therefore still become the target only if it is the cheapest among products
    that agree with it on every slot not yet mentioned.
"""
import csv
from collections import defaultdict

from parser import SLOTS


class Facets:
    def __init__(self, catalogue_path):
        with open(catalogue_path, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        # (category, colour, size, brand, price) with no product id
        self.items = [(r["category"], r["colour"], r["size"], r["brand"], int(r["price"])) for r in rows]
        self.brands = sorted({r["brand"] for r in rows})
        self.sizes_by_cat = defaultdict(set)
        for it in self.items:
            self.sizes_by_cat[it[0]].add(it[2])

    @staticmethod
    def _ok(item, slots):
        for k, slot in enumerate(SLOTS):
            v = slots.get(slot)
            if v is None:
                continue
            if isinstance(v, tuple):
                if item[k] not in v:
                    return False
            elif item[k].lower() != str(v).lower():
                return False
        return True

    def _index(self):
        if not hasattr(self, "_by"):
            self._by = {}
            for n, it in enumerate(self.items):
                for k in range(4):
                    self._by.setdefault((k, it[k].lower()), set()).add(n)
            self._all = set(range(len(self.items)))
            self._cache = {}
        return self._by

    def candidates(self, slots):
        by = self._index()
        sel = None
        for k, slot in enumerate(SLOTS):
            v = slots.get(slot)
            if v is None:
                continue
            vals = v if isinstance(v, tuple) else (v,)
            s = set()
            for x in vals:
                s |= by.get((k, str(x).lower()), set())
            sel = s if sel is None else sel & s
            if not sel:
                return []
        idx = self._all if sel is None else sel
        return [self.items[n] for n in sorted(idx)]

    def unsaid(self, slots, cands):
        """Slots not yet mentioned that could still matter (size is moot for sizeless items)."""
        out = []
        for k, slot in enumerate(SLOTS):
            v = slots.get(slot)
            if v is None or isinstance(v, tuple):
                if len({it[k] for it in cands}) > 1:
                    out.append(k)
        return out

    def possible(self, slots):
        """Candidates that could still turn out to be the target (memoised per slot state)."""
        self._index()
        key = tuple((s, slots.get(s)) for s in SLOTS)
        hit = self._cache.get(key)
        if hit is None:
            hit = self._possible(slots)
            if len(self._cache) < 50000:
                self._cache[key] = hit
        return hit

    def _possible(self, slots):
        cands = self.candidates(slots)
        if not cands:
            return cands, []
        free = self.unsaid(slots, cands)
        best = {}
        for it in cands:
            key = tuple(it[k] for k in free)
            if key not in best or it[4] < best[key][4]:
                best[key] = it
        return cands, list(best.values())

    def answer(self, slots):
        """Best final guess: the cheapest product that fits the slots (relaxing if nothing fits)."""
        s = dict(slots)
        for drop in (None, "size", "brand", "colour", "category"):
            if drop:
                s[drop] = None
            cands = self.candidates(s)
            if cands:
                return min(cands, key=lambda it: it[4]), s
        return None, s
