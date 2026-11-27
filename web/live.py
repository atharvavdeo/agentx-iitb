"""Browser entry point (runs inside Pyodide in a Web Worker). Same agent as the submission."""
import json
import sys
import time

sys.path[:0] = ["/app/ps1-anticipatory-commerce", "/app/anticipate"]

from search import load_catalogue, search   # noqa: E402
import agent as agent_mod                    # noqa: E402

CAT = {p["product_id"]: p for p in load_catalogue()}


class Tools:
    def __init__(self):
        self.searches = 0

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        return search(query, filters, k)

    def record_search(self, n=1):
        self.searches += n


TOOLS = Tools()
AG = agent_mod.Agent(TOOLS)
VOCAB = sorted({b for b in AG.facets.brands}
               | {p["category"] for p in CAT.values()} | {p["colour"] for p in CAT.values()}
               | {"running shoes", "sneakers", "slides", "floaters", "hoodie", "t-shirt", "tee", "joggers",
                  "trackpants", "denims", "jacket", "kurta", "dress", "backpack", "rucksack", "cap", "wallet",
                  "watch", "headphones", "navy blue", "olive green", "size", "under", "below", "within",
                  "budget", "small", "medium", "large", "extra large", "extra small"}, key=str.lower)
KNOWN = {v.lower() for v in VOCAB}


def run(words):
    TOOLS.searches = 0
    AG.start("live")
    commit_at, commit_id, per = None, None, []
    for i, w in enumerate(words, 1):
        t = time.perf_counter()
        out = AG.observe(w) or {}
        per.append((time.perf_counter() - t) * 1000)
        if out.get("commit") and commit_at is None:
            commit_at, commit_id = i, out["commit"]
    final_id = AG.finish() if words else None
    tr = AG.trace[-1] if AG.trace else {}
    slots = tr.get("slots", {}) or {}
    return final_id, commit_at, commit_id, slots, per


def live(text):
    text = text[:300]
    words = text.split()
    ends = text.endswith(" ")
    partial = "" if ends or not words else words[-1]
    t0 = time.perf_counter()

    def attempt(ws):
        if not ws:
            return None, None, None, {}, []
        return run(ws)

    def pick(res):
        final_id, commit_id, slots = res[0], res[2], res[3]
        # show a product once we know what kind of thing it is (even if still two kinds), or the brand
        return bool(final_id and (commit_id or slots.get("category") or slots.get("brand")))

    # try the unfinished last word too (the agent fixes typos like "shos"); fall back to the finished words
    use = words
    res = attempt(words)
    if partial and not pick(res):
        use = words[:-1]
        res = attempt(use)
    final_id, commit_at, commit_id, slots, per = res
    ms = (time.perf_counter() - t0) * 1000
    ghost = ""
    if partial:
        pl = partial.lower()
        hit = next((v for v in VOCAB if v.lower().startswith(pl) and v.lower() != pl), None)
        if hit:
            ghost = hit[len(partial):]
    p = CAT.get(final_id) if pick(res) else None
    sugg = None
    if p:
        size = p["size"]
        if size and size.isdigit():
            size = ("UK " + size) if int(size) < 20 else (size + " waist")
        sugg = {"id": p["product_id"], "title": p["title"], "price": p["price"], "size": size,
                "brand": p["brand"], "colour": p["colour"], "category": p["category"]}
    unknown = []
    if not sugg and use and AG.decoder:
        try:
            unknown = [t for _, t in AG.decoder.unknown_tokens(use)]
        except Exception:                     # noqa: BLE001
            unknown = []
    return json.dumps({"ghost": ghost, "s": sugg, "unknown": unknown, "locked": bool(commit_id and commit_id == final_id),
                       "at": commit_at, "n": len(use), "ms": round(ms, 3),
                       "word_ms": round(max(per), 4) if per else 0,
                       "mean_ms": round(sum(per) / len(per), 4) if per else 0}, ensure_ascii=False)


live("warm up black running shoes size 9 ")
