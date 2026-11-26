"""Tiny Mercury (Inception Labs) client: stdlib only, disk cache, token log.

Reads INCEPTION_API_KEY / INCEPTION_BASE_URL / INCEPTION_MODEL from the environment or ./.env
(never committed). Every response is cached by prompt hash in gen_cache/, so reruns cost 0 tokens.

    from mercury import ask_json
    data, usage = ask_json("List ... Return JSON {...}")
"""
import hashlib
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "gen_cache"
LOG = CACHE / "usage.jsonl"


def _env():
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    env.update({k: v for k, v in os.environ.items() if k.startswith("INCEPTION_")})
    return env


def ask(prompt, max_tokens=4000, temperature=None, tag="", retries=10, extra=None):
    """Return (text, usage, cached). Raises after `retries` failures."""
    env = _env()
    body = {"model": env.get("INCEPTION_MODEL", "mercury-3"), "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}]}
    if temperature is not None:
        body["temperature"] = temperature
    if extra:
        body.update(extra)
    key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:24]
    CACHE.mkdir(exist_ok=True)
    cpath = CACHE / f"{key}.json"
    if cpath.exists():
        r = json.loads(cpath.read_text())
        return r["text"], r["usage"], True
    url = env.get("INCEPTION_BASE_URL", "https://api.inceptionlabs.ai/v1") + "/chat/completions"
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
            "Authorization": "Bearer " + env["INCEPTION_API_KEY"], "Content-Type": "application/json"})
        t0 = time.time()
        try:
            r = json.load(urllib.request.urlopen(req, timeout=90))
        except urllib.error.HTTPError as e:
            last = e
            wait = 2 ** min(attempt, 5)
            if e.code == 429:                  # rate limited: honour Retry-After if given
                ra = e.headers.get("Retry-After")
                wait = float(ra) if ra and ra.replace(".", "").isdigit() else max(wait, 5)
            time.sleep(wait + random.random())
            continue
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
            continue
        text = r["choices"][0]["message"].get("content") or ""
        usage = r.get("usage", {})
        usage["latency_s"] = round(time.time() - t0, 2)
        cpath.write_text(json.dumps({"prompt": prompt, "text": text, "usage": usage}))
        with open(LOG, "a") as fh:
            fh.write(json.dumps({"tag": tag, "key": key, **usage}) + "\n")
        return text, usage, False
    raise RuntimeError(f"mercury failed: {last}")


def ask_json(prompt, **kw):
    text, usage, cached = ask(prompt, **kw)
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return (json.loads(m.group(0)) if m else None), usage, cached
    except json.JSONDecodeError:
        return None, usage, cached


def spent():
    if not LOG.exists():
        return {"calls": 0, "tokens": 0}
    rows = [json.loads(l) for l in open(LOG)]
    return {"calls": len(rows), "tokens": sum(r.get("total_tokens", 0) for r in rows),
            "reasoning": sum((r.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) for r in rows)}
