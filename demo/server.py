"""Local demo: type a request, watch the agent read it word by word.

    python demo/server.py            # then open http://localhost:8787
Standard library only.
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "ps1-anticipatory-commerce"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(ROOT / "anticipate"))

from search import load_catalogue, search   # noqa: E402
import agent as agent_mod                    # noqa: E402
from translit import has_indic, romanise    # noqa: E402

CATALOGUE = {p["product_id"]: p for p in load_catalogue()}
PORT = 8787


class Tools:
    def __init__(self):
        self.searches = 0

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        return search(query, filters, k)

    def record_search(self, n=1):
        self.searches += n


def run(text, margin):
    tools = Tools()
    ag = agent_mod.Agent(tools)
    ag.futures.margin = margin
    ag.start("demo")
    words = text.split()
    steps, commit = [], None
    t0 = time.perf_counter()
    for i, w in enumerate(words, 1):
        out = ag.observe(w) or {}
        tr = ag.trace[-1] if ag.trace else {}
        slots = dict(tr.get("slots", {}))
        for k, v in slots.items():
            if isinstance(v, tuple):
                slots[k] = " / ".join(v)
        step = {"i": i, "word": w, "roman": romanise(w) if has_indic(w) else None,
                "slots": slots, "max_price": tr.get("max_price"), "candidates": tr.get("candidates"),
                "possible": tr.get("possible"), "pending": tr.get("pending", []), "gain": tr.get("gain"),
                "safe": tr.get("safe"), "commit": None}
        if out.get("commit"):
            p = CATALOGUE[out["commit"]]
            commit = {"at": i, "product": p}
            step["commit"] = p["product_id"]
        steps.append(step)
    final_id = ag.finish() if words else None
    ms = (time.perf_counter() - t0) * 1000
    final = CATALOGUE.get(final_id)
    n = len(words)
    early = (n - commit["at"]) / n if commit and final and commit["product"]["product_id"] == final_id else 0
    return {"steps": steps, "commit": commit, "final": final, "searches": tools.searches, "ms": round(ms, 2),
            "words": n, "earliness": round(early, 3),
            "code_mixed": bool(agent_mod.parse(words, ag.lex).code_mixed) if words else False}


# ----------------------------------------------------------------------------- live typing
_AG = agent_mod.Agent(Tools())
VOCAB = sorted({b for b in _AG.facets.brands}
               | {p["category"] for p in CATALOGUE.values()} | {p["colour"] for p in CATALOGUE.values()}
               | {"running shoes", "sneakers", "slides", "floaters", "hoodie", "t-shirt", "tee", "joggers",
                  "trackpants", "denims", "jacket", "kurta", "dress", "backpack", "rucksack", "cap", "wallet",
                  "watch", "headphones", "navy blue", "olive green", "size", "under", "below", "within",
                  "budget", "small", "medium", "large", "extra large", "extra small", "double XL"}, key=str.lower)
SLOT_ORDER = ("category", "colour", "brand", "size")
CATEGORIES = sorted({p["category"] for p in CATALOGUE.values()})
from parser import norm_word, STOP                   # noqa: E402
from langpacks import REGIONAL_MARKERS              # noqa: E402
_TEXT = [(p["category"], (p["title"] + " " + p["category"]).lower(), p["description"].lower()) for p in CATALOGUE.values()]


def unknown_words(words):
    """Content words the agent could not place, with catalogue categories whose text mentions them."""
    out = []
    lex = _AG.lex
    toks = [norm_word(w) for w in words]
    text = " " + " ".join(toks) + " "
    standalone = {p[0] for _, table in lex.tables for p, _ in table if len(p) == 1}
    multi = [p for _, table in lex.tables for p, _ in table if len(p) > 1]
    for w, t in zip(words, toks):
        if len(t) < 3 or not t.isalpha() or t in STOP or t in REGIONAL_MARKERS or t in standalone:
            continue
        if t in lex.known_words and (t not in {x for p in multi for x in p}
                                     or any(t in p and " " + " ".join(p) + " " in text for p in multi)):
            continue                           # a cue word, or part of a phrase that is really there
        if lex.canon(t) != t or lex.fuzzy_brand(t) or lex.fix(t) or lex.split(t):
            continue                           # it was understood after a spelling fix
        cats = {}
        stem = t[:-1] if t.endswith("s") else t
        for c, title, desc in _TEXT:
            if stem in title:
                cats[c] = cats.get(c, 0) + 10      # named in the product title: strong hint
            elif stem in desc:
                cats[c] = cats.get(c, 0) + 1
        out.append({"word": w.strip(",.?!"), "near": [c for c, k in sorted(cats.items(), key=lambda x: -x[1])[:2]]})
    return out


def _fmt_size(v):
    return v if not v or not v.isdigit() else ("UK " + v if int(v) < 20 else v + " waist")


def live(text, margin):
    """State after the words typed so far (the unfinished last word is used only for completions)."""
    ends_with_space = text.endswith(" ")
    words = text.split()
    partial = "" if ends_with_space or not words else words[-1]
    done_words = words if ends_with_space else words[:-1]
    res = run(" ".join(done_words), margin) if done_words else {"steps": [], "commit": None, "final": None,
                                                                 "searches": 0, "ms": 0, "words": 0,
                                                                 "earliness": 0, "code_mixed": False}
    last = res["steps"][-1] if res["steps"] else None
    slots = dict(last["slots"]) if last else {}
    pending = set(last["pending"]) if last else set()
    # a slot that already has a value stays (a trailing number only *might* relabel it)
    pending = {k for k in pending if not slots.get(k)}
    known = {k: v for k, v in slots.items() if v and " / " not in str(v)}
    # products matching what is understood so far (display only)
    match = [p for p in CATALOGUE.values() if all(str(p[k]).lower() == str(v).lower() for k, v in known.items())]
    if last and last.get("max_price"):
        match = [p for p in match if p["price"] <= last["max_price"]] or match
    match.sort(key=lambda p: p["price"])
    seen, cards = set(), []
    for p in match:
        key = (p["title"], p["size"])
        if key in seen:
            continue
        seen.add(key)
        cards.append(p)
        if len(cards) == 6:
            break
    # completions for the unfinished word
    comp = []
    if partial:
        pl = partial.lower()
        comp = [v for v in VOCAB if v.lower().startswith(pl) and v.lower() != pl][:6]
    # what to add next: the missing slot that splits the matches most
    add = []
    if match and len(match) > 1:
        for k in SLOT_ORDER:
            if k in known:
                continue
            vals = {}
            for p in match:
                if p[k]:
                    vals[p[k]] = vals.get(p[k], 0) + 1
            if len(vals) > 1:
                add = [{"slot": k, "value": v, "label": _fmt_size(v) if k == "size" else v, "n": n}
                       for v, n in sorted(vals.items(), key=lambda t: -t[1])[:8]]
                break
    return {**res, "partial": partial, "slots": slots, "pending": sorted(pending),
            "max_price": last["max_price"] if last else None, "matches": len(match), "cards": cards,
            "completions": comp, "add": add, "unknown": unknown_words(done_words), "categories": CATEGORIES,
            "fixes": [{"from": w.strip(",.?!"), "to": " ".join(_AG.lex.tokens_for(w, False))} for w in done_words
                      if norm_word(w) and " ".join(_AG.lex.tokens_for(w, False)) != norm_word(w)
                      and norm_word(w).isalpha()],
            "possible": last["possible"] if last else None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (Path(__file__).parent / "index.html").read_text(encoding="utf-8"),
                       "text/html; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path not in ("/api/run", "/api/live"):
            return self._send(404, "not found", "text/plain")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        fn = live if self.path == "/api/live" else run
        res = fn(body.get("text", "")[:500], float(body.get("margin", agent_mod.RISK_MARGIN)))
        self._send(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")


if __name__ == "__main__":
    print(f"demo on http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
