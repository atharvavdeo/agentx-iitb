# AgentX Challenge 1 — Winning Strategy

Draft 1, 2026-11-26. Based on our own analysis of the official kit (`ps1-anticipatory-commerce/`), plus RESEARCH.md.
Rezolve is no longer required → pure benchmark + pitch game. Borrowing open code is allowed.

---

## 1. What the data actually says (measured, not guessed)

Baseline run on official kit: **20.0** (acc 0.527, 1.53 searches). Top public competitor (team-saathi): **46.6**, 100% acc, earliness 13.9%, 5 wrong commits. Kit "oracle" (commit at `earliest`): **49.8**.

### F1. Price never decides the product — the target is always the CHEAPEST match
For every dev request with a price cap where the other slots leave >1 candidate: **target = cheapest candidate, 127/127, no ties**. When no price is given, other slots are already unique. Structural reason: a max-price cap can only cut expensive items, so a cap that leaves exactly one product leaves the cheapest.
- Accuracy no longer depends on parsing "saadhe teen hazaar" / "1.1k" / "pandrah sau" correctly. Price parse becomes a sanity check only → big robustness win on unseen wording.
- We can commit **before the price phrase is spoken**.

### F2. Catalogue logic beats the kit's own "oracle"
`earliest` = when the words so far pin down the target *literally*. But using the generator's guarantee ("exactly one product fits the final filters") we can commit earlier: a candidate is *possible* only if it is the cheapest among products sharing its values on the still-unsaid slots. When exactly one candidate is possible → it is the target (unless a correction comes).
- Brand often implies category (Mehrin→dresses, Sonquil→headphones; category is redundant in 209/300).
- **Upper bound with perfect parsing + this logic: 53.2** (vs oracle 49.8, competitor 46.6). Logical earliness share 0.25 vs oracle 0.163 vs competitor 0.139.

### F3. Late constraints are harmless; only corrections are dangerous
Once the candidate is logically unique, a late constraint ("oh, and in blue") must agree with it (the target satisfies every filter). So late_constraint requests need no special waiting.
Corrections are the only real danger: **34/300 (11.3%) requests correct a slot *after all slot types were already said*** ("…size 8 UK, sorry, size 7 UK"; "…below eight hundred. no, change that to large"). Commit at that moment → wrong commit (−1.0, and earliness zeroed).

### F4. Requests are template-generated
Shape: `[opener] [slots + price in random order] [correction | late constraint]? [tail]?`
- Openers: "hi, I want", "show me", "can you find me", "kya aapke paas"…
- Tails (closed set, ~20): "for a wedding", "for office", "if you have it", "need it this week", "for my dad/brother", "for the gym", "thanks", "as a gift", "please", "nothing too flashy", "chahiye (please)", "dikhao na", "milega?", "hai kya?".
- Correction cues: no / no no / oops / sorry / I mean(t) / make that / make it / change that to / wait / actually / or rather / nahi / matlab. Zero cue false-positives in non-correction requests.
- A mid-request "." precedes 32/35 correction/late cases (text-only artefact).
- Hidden set = "same kinds of requests over the same catalogue, with some wording not in dev".

### F5. The battleground is correction-hazard estimation (~10 points)
Simulated policies (gold slots, approximate):
| Policy | Score |
|---|---|
| Wait to end (perfect parse) | 40.0 |
| Commit at logical point, ignore corrections | ~41 (34 wrong commits eat the gain) |
| Commit only once tail filler starts (safe) | ~43 |
| Commit at logical point with a *perfect* correction predictor | ~52.8 |

Everything between 43 and 53 is decided by how well we predict "is a correction still coming?".

---

## 2. Architecture

```
word ──► L1 PARSER ──► L2 CATALOGUE LOGIC ──► L3 HAZARD ──► L4 DECISION ──► commit (1 search)
         revocable       possible-set via        P(correction    EV rule +      │
         slot beliefs    cheapest rule           still ahead)    risk dial      ▼
                                                                         finish(): L5 VERIFY
```

**L1 — Incremental parser (deterministic, stdlib, <1 ms/word)**
- Slot beliefs: category, colour, size, brand (+ price as sanity only). Last mention wins; per-slot value stack (ADD/REVOKE) for corrections; "pending" states ("navy"→maybe "navy blue", "extra"→XS/XL, "double"→XXL, "Kesar"→"Kesar Loom", bare number).
- Lexicon expanded **offline** for unseen wording: catalogue values + mined synonyms (LLM brainstorm, embeddings, QueryNER/ESCI, Hinglish-TOP), Hindi colours/numbers, size phrasings. Frozen to JSON.
- Borrow: competitor parsers are public (team-saathi, Rithish, vedlad10) → take the best vocab/number reader as a starting point, then extend.

**L2 — Catalogue logic engine (our main edge)**
- Offline facet table: (category, colour, size, brand) → sorted prices. No product IDs at runtime (kit rule).
- Possible set = candidates that are cheapest within their group of still-unsaid slot values. |possible| = 1 → logically identified.
- Also yields: which slots could still change the answer, and the remaining-slot count.

**L3 — Correction-hazard model: P(a correction is still coming | prefix)**
Combine three signals, calibrated together:
1. Rules: open cue, pending slot, "." clause boundary, word right after a slot value, connector words ("and", "also", "aur").
2. Learned classifier (logistic regression / small GBM) on prefix features: words since last slot value, last token type, which template stage we are in (slots / price / tail), punctuation, length so far, code-mixed flag.
3. **Continuation model ("next-token" anticipation)**: a probabilistic grammar of the request generator, fitted to dev (n-gram / PCFG over phrase types), sampled 64× per word → share of futures containing a correction, plus the distribution of remaining length (needed for the earliness term). Pure Python, milliseconds. Optional upgrade: a tiny transformer trained on synthetic data to predict "correction ahead" and "words remaining". Published basis: TAF (NAACL'25), PsFuture (EMNLP'24).

**L4 — Decision rule**
Commit iff logically identified AND `(1−h)·0.6·ê − h > 0` ⇔ `h < 0.6ê / (1 + 0.6ê)`, where h = hazard and ê = expected remaining share. Then a global risk dial λ calibrated with Learn-then-Test on dev + synthetic data → "wrong-commit rate ≤ α with 90% confidence". Earliness-aware: early in the request a commit needs less certainty than late.

**L5 — Commit and verify**
Commit = one counted `tools.search(filters=…, k=2)`. With an empty query `search()` sorts by price, so the cheapest comes first. At `finish()` re-parse the full text; if the cheapest match equals the commit → done, zero extra searches. Else one search (rare).

**Safety net for unseen wording**: if at `finish()` a slot is missing or a content word is unknown, run a fallback (fuzzy match → embedding lookup table → optional LLM call). Accuracy never depends on the hazard model; the worst case is lost earliness.

---

## 3. Infrastructure that makes this generalise

1. **Synthetic request generator** (reverse-engineered templates + new wording variants + Hinglish). Gives unlimited labelled requests with known correction positions → trains L3, calibrates L4, stress-tests L1. This is the "train on the generator's distribution" move; hidden set is from the same generator.
2. **Eval harness**: dev (5-fold CV for anything learned) + synthetic held-out wording + the competitors' public fresh-wording sets (e.g. team-saathi `tests/fresh_wording.jsonl`) + hand-written adversarial cases. Report per tag.
3. **Ablation table** for the abstract: parser only → +cheapest logic → +hazard rules → +learned hazard → +rollouts → +LTT dial.

---

## 4. Targets

| | Score (dev) |
|---|---|
| Floor (parser + logic + tail-safe commits) | ~43 |
| Target (good hazard model) | **49–51** |
| Theoretical (perfect parse + perfect hazard) | 53.2 |
| Competitor best | 46.6 |

Wrong commits target: 0–2 on dev. Searches ≈1.0/request. Latency <1 ms/word without LLM.

---

## 5. Pitch / innovation story

"**Certified Anticipation**: the agent knows what the catalogue already knows."
1. **Catalogue reasoning** commits before the shopper finishes, earlier than the kit's own oracle (and the reason holds in real stores, not just here).
2. **Imagined futures**: we roll out 64 possible endings of the sentence and commit only if no likely future overturns the answer.
3. **Risk dial with a guarantee**: a wrong-commit rate certified at α (Learn-then-Test), with a live slider in the demo.
4. **Explainable trace**: candidate funnel 1074 → 41 → 3 → 1, hazard meter, "why I committed now".
5. Voice + Hinglish demo (Web Speech API / Whisper-Hinglish) for the finals.
6. Cost: ₹0/request, about 5k requests/s on one core.

---

## 6. Risks

| Risk | Mitigation |
|---|---|
| Hidden generator adds `min_price` / "between" / "around" (cheapest rule breaks) | Keep price parsing; if a min/around constraint is parsed, fall back to a literal match |
| Unseen synonyms/phrasing | Offline lexicon expansion, fuzzy match, fallback at finish; test on fresh wording |
| Overfitting hazard model to dev templates | Train on synthetic generator data with wording variety; CV; LTT margin |
| Jury sees "exploiting generator" | Frame as general catalogue inference: a price cap that singles out one product always singles out the cheapest |
| Borrowed code duplicates a public repo | Rewrite/extend; credit sources in README |
| Weights may change in the official script | Decision rule is parameterised from the script's constants |

---

## 7. Build order (Nov 26–30)

1. **Day 1**: parser (borrowed base + lexicon), facet table, logic engine, tail-safe policy → expect ~43, 0 wrong commits.
2. **Day 2**: synthetic generator + eval harness; hazard rules + learned hazard; EV decision → ~48+.
3. **Day 3**: continuation rollouts, LTT calibration, fresh-wording hardening, Hinglish; ablations.
4. **Day 4**: demo UI (trace + voice), abstract, architecture note, video, repo cleanup, `--log` outputs. Submit early.
