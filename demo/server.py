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
        if self.path != "/api/run":
            return self._send(404, "not found", "text/plain")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        res = run(body.get("text", "")[:500], float(body.get("margin", agent_mod.RISK_MARGIN)))
        self._send(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")


if __name__ == "__main__":
    print(f"demo on http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
