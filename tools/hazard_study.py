"""Learn P(a correction will overturn a commit made now) from labelled requests.

For each request, walk the words; at every word where the product is logically unique and no slot
is pending, record features and whether committing then would be wrong. Fit a tiny logistic
regression (stdlib) and compare commit policies with cross-validation on dev.

    python tools/hazard_study.py
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "anticipate"))
from parser import Lexicon, parse            # noqa: E402
from logic import Facets                      # noqa: E402
import csv                                    # noqa: E402

fac = Facets(ROOT / "ps1-anticipatory-commerce/catalogue.csv")
lex = Lexicon(fac.brands)
PID = {(r["category"], r["colour"], r["size"], r["brand"], int(r["price"])): r["product_id"]
       for r in csv.DictReader(open(ROOT / "ps1-anticipatory-commerce/catalogue.csv"))}
PRICE_START = {"under", "below", "within", "max", "budget", "upto", "up", "less", "not", "rs", "₹"}


def feats(words, P):
    last = words[-1]
    lw = last.lower().strip(",.")
    last_set = max(P.set_at.values()) if P.set_at else 0
    return {
        "bias": 1.0,
        "price_said": float(P.max_price is not None),
        "price_starting": float(P.max_price is None and lw in PRICE_START),
        "period": float(last.endswith(".")),
        "comma": float(last.endswith(",")),
        "late_done": float(bool(P.connectors)),
        "corr_done": float(bool(P.cues) and P.cues[-1] <= last_set),
        "tail": float(P.tail_at is not None),
        "since_slot": min(P.n - last_set, 4) / 4,
        "t": min(P.n, 20) / 20,
        "n_slots": len(P.set_at) / 4,
        "brand_said": float("brand" in P.set_at),
        "size_said": float("size" in P.set_at),
    }


def states(req):
    """Yield (t, features, wrong, n) at every commit-eligible word."""
    w = req["words"]
    out = []
    for t in range(1, len(w) + 1):
        P = parse(w[:t], lex)
        if P.pending:
            continue
        known = {s: v for s, v in P.slots.items()}
        if not any(known.values()):
            continue
        _, poss = fac.possible(known)
        if len(poss) != 1:
            continue
        out.append((t, feats(w[:t], P), PID[poss[0]] != req["target"], len(w)))
    return out


def fit(X, y, wts, l2=1.0, iters=400, lr=0.5):
    keys = list(X[0])
    beta = {k: 0.0 for k in keys}
    for _ in range(iters):
        grad = {k: l2 * beta[k] / len(X) for k in keys}
        for x, yi, wi in zip(X, y, wts):
            z = sum(beta[k] * x[k] for k in keys)
            p = 1 / (1 + math.exp(-z))
            for k in keys:
                grad[k] += wi * (p - yi) * x[k] / len(X)
        for k in keys:
            beta[k] -= lr * grad[k] * 10
    return beta


def prob(beta, x):
    z = sum(beta[k] * x.get(k, 0) for k in beta)
    return 1 / (1 + math.exp(-z))


def tail_e(req_states, n):
    """Earliness the safe policy would get: first eligible word inside the closing phrase."""
    for t, f, wrong, _ in req_states:
        if f["tail"] and not wrong:
            return (n - t) / n
    return 0.0


def policy_score(reqs_states, decide):
    tot = 0
    for st in reqs_states:
        if not st:
            tot += 0.4
            continue
        n = st[0][3]
        s = 0.4
        for t, f, wrong, _ in st:
            if decide(t, f, n):
                s = 0.4 + 0.6 * (n - t) / n if not wrong else 0.4 - 1.0
                break
        tot += s
    return 100 * tot / len(reqs_states)


def rule(t, f, n):
    if f["tail"] or f["late_done"] or f["corr_done"]:
        return True
    if f["period"] or f["price_said"] or f["price_starting"]:
        return False
    return True


def main():
    dev = [json.loads(l) for l in open(ROOT / "ps1-anticipatory-commerce/dev.jsonl")]
    syn = [json.loads(l) for l in open(ROOT / "tests/synth.jsonl")]
    D = [states(r) for r in dev]
    S = [states(r) for r in syn]
    print("dev  rule:", round(policy_score(D, rule), 2), " tail-only:",
          round(policy_score(D, lambda t, f, n: f["tail"]), 2))
    print("synth rule:", round(policy_score(S, rule), 2))
    # expected remaining share per state, for the EV rule: estimated from dev
    idx = list(range(len(D)))
    random.Random(0).shuffle(idx)
    folds = [idx[i::5] for i in range(5)]
    for w_syn in (0.0, 0.3, 1.0):
        for margin in (0.0, 0.03, 0.06):
            tot = 0
            for k in range(5):
                test = set(folds[k])
                X, y, wt = [], [], []
                for i in range(len(D)):
                    if i in test:
                        continue
                    for t, f, wrong, n in D[i]:
                        X.append(f); y.append(float(wrong)); wt.append(1.0)
                for st in S:
                    for t, f, wrong, n in st:
                        X.append(f); y.append(float(wrong)); wt.append(w_syn)
                if w_syn == 0.0:
                    X, y, wt = X, y, wt
                beta = fit(X, y, wt)

                def decide(t, f, n, beta=beta):
                    if f["tail"]:
                        return True
                    h = prob(beta, f)
                    rem = 4.0 if not f["price_said"] else 2.0     # typical words left (dev)
                    e = rem / (t + rem)
                    return (1 - h) * 0.6 * e - h > margin
                tot += policy_score([D[i] for i in folds[k]], decide) * len(folds[k])
            print(f"learned  w_syn={w_syn} margin={margin}: CV dev {tot / len(D):.2f}")


if __name__ == "__main__":
    main()
