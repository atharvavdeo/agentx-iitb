# Plan: Variant Index + Probabilistic Catalogue Decoder

Branch: `variant-decoder`. Baseline to beat: tag `v1-rule-agent` (see `results/snapshot_v1.md`).
Status: plan only. No code yet.

---

## 0. Why

The v1 agent understands words through hand-built lists plus edit-distance fixes. It is near-perfect on
the official dev set (48.8, 100% accuracy) and on clean outside sets, but:

| weakness | evidence (v1, risk 0.05) |
|---|---|
| typos | typo_dev 84% acc, typo_dev_heavy 68%, typo_holdout 84% |
| dropped-vowel / texting style (`blk`, `wht`, `snkrs`) | not handled at all |
| phonetic Hinglish spellings outside the packs | only via a crude phonetic key |
| unknown words | parse fails → the agent knows nothing; no graceful ranking |
| wrong commits from a bad correction | 10–17 per 300 on typo sets |

We cannot see the hidden test set, so the goal is **robustness to wording we have never seen**, without
losing anything on the official data, and with **no LLM at run time** (an API call is 500 ms+).

Industry basis: noisy-channel spelling correction (Etsy, Flipkart ACL'23), phonetic correction
(Amazon ECNLP'22), synthetic error data from error classes (Flipkart weak supervision),
teacher-student lexicon distillation (Amazon QUEACO). See RESEARCH.md.

---

## 1. Goals, non-goals, ship gates

### Goals
1. An **offline variant index**: every plausible spelling of every meaningful word → integer code(s)
   with probabilities. Built from rules (free) + Mercury generations (paid, ~3–4M tokens).
2. A **probabilistic catalogue decoder**: P(product | words so far) over all 1,074 products, which never
   breaks on unknown words.
3. **Integration** with the v1 agent: v1 parser stays for structure (corrections, numbers, price,
   cheapest-product rule, risk gate); the decoder adds understanding, agreement checks and a fallback.
4. **Prefix autocomplete** from the same index (demo).

### Non-goals
- No LLM, embedding model or network call at run time.
- No new pip dependencies on the scoring path (standard library only, like the kit).
- No change to the commit/risk logic beyond using the decoder as an extra signal.

### Ship gates (all must hold, else main keeps v1)
| metric | v1 | gate |
|---|---|---|
| dev score (risk 0.05) | 48.8 | **≥ 48.8** |
| dev accuracy | 100% | **100%** |
| dev wrong commits | 3 | **≤ 3** |
| typo_dev accuracy | 84.3% | **≥ 90%** |
| typo_dev_heavy accuracy | 68.0% | **≥ 80%** |
| typo_holdout accuracy | 84.2% | **≥ 90%** |
| every clean outside set + 8 language sets | snapshot_v1 | **no accuracy drop > 0.5 pt, no wrong-commit increase > 1** |
| Mercury held-out set (new, §6) | — | **report; target ≥ 95% acc** |
| latency | 0.64 ms/word | **≤ 2 ms/word mean, ≤ 5 ms p95** |
| index on disk | — | **≤ 10 MB** |
| agent load time | ~0.1 s | **≤ 1 s** |

---

## 2. Code space ("integer payloads")

One table, `anticipate/codes.json`, ~170 entries, fixed ids:

| range | group | examples |
|---|---|---|
| 0–15 | category | 0=running shoes … 15=wallets |
| 16–31 | colour | 16=black … 31=silver |
| 32–49 | brand | 32=Audora … 49=Zentrail |
| 50–67 | size | 50=S, 51=M, … 56=6 … 61=11, 62=28 … 66=36, 67=XXL |
| 68–114 | number word | 68=zero … 88=twenty, tens, 108=hundred, 109=thousand, 110=saadhe(+.5), 111=dedh(1.5)… |
| 115–124 | function class | 115=CORRECTION_CUE, 116=LATE_CUE, 117=TAIL, 118=PRICE_WORD, 119=SIZE_WORD, 120=UNIT, 121=NEGATOR, 122=APPROX, 123=REQUEST_VERB, 124=FILLER |
| 125–169 | reserved | ambiguous groups, e.g. "shoes" = {running shoes, sneakers} |

Ambiguity is not a code. It is a **list** of codes in the index entry (e.g. Marathi `pandhra` → white 0.6,
fifteen 0.4); context resolves it.

---

## 3. Phase 1: rule-generated variants (0 tokens, ~3 h)

### 3.1 Seed forms
All surface forms already in `lexicon.py` + `langpacks.py` (+ catalogue values, brand names), each tagged
with its code(s). Expected: **~1,500 seeds**.

### 3.2 Generators (each yields (variant, cost))
Costs are negative log-probabilities from a hand-set noisy-channel error model (refit in Phase 2).

| class | rule | cost | example |
|---|---|---|---|
| identity | — | 0.0 | black |
| phonetic vowels | ee↔i, oo↔u, aa↔a, ai↔e, au↔o, final a/e/i/o/u swap | 0.5 each | joote→jute, kaala→kala→kale |
| phonetic consonants | w↔v, z↔j, ph↔f, sh↔s, kh→k, gh→g, th→t, dh→d, bh→b, ck→k, c↔k↔q, x→ks | 0.7 each | chappal→chapal, safed→saphed |
| doubling | double↔single letter | 0.6 | sneakers→sneekers, slippers→slipers |
| vowel drop (texting) | drop all inner vowels; keep first letter; min 2 consonants | 1.0 | black→blk, sneakers→snkrs, size→sz, white→wht |
| keyboard slip | one QWERTY-neighbour substitution (not first letter) | 1.5 | black→blsck |
| transposition | swap adjacent (not first letter) | 1.2 | black→blcak |
| deletion / insertion | one letter (not first) | 1.3 | casual→casul, olive→oliive |
| two edits | any two of the above, words ≥ 7 letters | sum + 0.5 | sneakers→snekarz |
| glue | joined with the next seed in a phrase | 0.4 | navy blue→navyblue, t shirt→tshirt |
| plural/singular | ±s, ±es | 0.2 | sneaker, kurtas |
| suffixes | -wala/-wali/-ish/-style/-type | 0.3 | blackish, kicks-style |

Limits: keep the **top 150 variants per seed** by cost; drop any variant with cost > 3.0.

### 3.3 Collision guard
- **Protected words**: ~5k most common English words (from the 3 small word lists we can ship as
  text: our STOP list + a frequency list built from catalogue/descriptions/dev/test texts) and the
  Hinglish function words. A variant equal to a protected word is **dropped** unless it is also a seed
  (e.g. `tan`, `rose`).
- Variant that collides across codes → keep both with their costs; mark `ambiguous`.

### 3.4 Output
`anticipate/variants.json` (built artefact, committed):
```json
{"version": 1, "codes": "codes.json",
 "forms": {"blk": [[16, 1.0]], "kala": [[16, 0.0]], "pandhra": [[17, 0.4], [82, 0.9]], ...}}
```
Expected **~150k forms**, 4–6 MB. Plus `variants_sorted.txt` order for prefix search (or sort at load).

### 3.5 Tools
- `tools/build_variants.py` — seeds → rules → guard → `variants.json`, prints stats
  (forms per code, collisions, size).
- `tools/test_variants.py` — unit checks: blk→black, snkrs→sneakers, joote/jute/joota/juta→shoes,
  kaale→black, wife→(none), jaldi→(none), pandhra→{white, 15}.

---

## 4. Phase 2: Mercury generation (pilot ~30k tokens, full ~3–4M of 50M)

### 4.1 Setup
- Key in env var `INCEPTION_API_KEY` (never committed); model name + base URL confirmed by you.
- `tools/mercury.py`: tiny stdlib HTTP client (urllib), retries, rate limit, **disk cache keyed by
  prompt hash** (`gen_cache/`, git-ignored) so reruns cost 0 tokens. Logs tokens used per job.

### 4.2 Pilot (do first, ~40 calls, ~30k tokens)
- 20 codes (5 categories, 5 colours, 5 brands, 5 sizes) × 2 languages (Hinglish, English).
- Measure: latency/call, tokens/call, JSON validity rate, % plausible (hand-check 100 items), overlap
  with rule variants (want ≥ 30% new, < 10% junk).
- Go/no-go: if junk > 20% or JSON invalid > 10%, adjust prompts or fall back to rules + Claude subagents.

### 4.3 Jobs (after pilot passes)
| job | calls | ~tokens | output |
|---|---|---|---|
| A. spellings per code × language (English, Hinglish, Marathi, Gujarati, Punjabi, Bengali, Tamil, Telugu, Kannada) | ~1,350 | 0.8M | candidate variants |
| B. synonyms/slang per category (kicks, lowers, bag-pack, frock…) | ~200 | 0.2M | new seeds |
| C. full requests for tuning (5,000; plain/correction/late/code-mixed/typo-heavy) | ~500 | 1.0M | `gen/tune.jsonl` |
| D. **held-out test** (2,000; different prompt templates, seed, temperature) | ~200 | 0.4M | `tests/mercury_holdout.jsonl` |
| E. judge pass: "is ⟨variant⟩ a way someone types ⟨value⟩?" yes/no in batches of 50 | ~700 | 0.6M | filter |
| **total** | | **~3–4M** | |

### 4.4 Prompt templates (sketch)
A (spellings):
```
You are helping an Indian shopping app understand messy typing.
List 50 different ways a shopper might type the colour "black" in {language} on a phone,
including common misspellings, phonetic spellings, abbreviations and casual forms.
Romanised (Latin letters) only. Return JSON: {"variants": ["...", ...]}. No explanations.
```
C/D (requests): give the product's attributes + style (typo rate, language, correction / late add-on)
and ask for one natural request; we compute labels ourselves from the attributes and verify uniqueness
with `tools/check_labels.py` (cheapest-product rule).

### 4.5 Merging into the index
- Variant weight = min(rule cost, Mercury cost), where Mercury cost = −log(frequency share across
  generations) clipped to [0.2, 2.5]; judge-rejected variants removed.
- Job B synonyms become new seeds → rerun Phase 1 rules on them.
- Same collision guard as §3.3.

---

## 5. Phase 3: decoder (~5 h)

### 5.1 Token → code distribution
For token `t` (after the existing normaliser and script romaniser):
1. exact hit in `forms` → list of (code, cost);
2. else bounded fuzzy: SymSpell deletes (≤ 2) over the index keys, verify with Damerau distance,
   cost = entry cost + 1.2 × distance (first-letter change forbidden);
3. else → FILLER.
Convert costs to probabilities: p(code | t) ∝ exp(−cost); keep top 3.
Cache per token string.

### 5.2 Product scoring
Each product = (category, colour, size, brand, price).
Running log-score per product, updated incrementally per word:
```
for each word token t with code distribution D(t):
    if D(t) has attribute codes:
        for each product: score += log( ε + Σ_{c in D(t)} p(c|t) · [c matches product's attribute] )
                                   − log( ε + p_background(c) )        # likelihood ratio vs filler
    else: no change (filler)
```
- ε (≈0.02) keeps one bad token from killing a product.
- `p_background(c)` = share of products having that attribute value (so rare values are stronger evidence).
- Corrections: when the v1 parser marks a value as overridden ("black, no wait, white"), the decoder
  **drops that token's contribution** (we keep per-token contributions, so this is a subtraction).
- Price: not scored (cheapest-product rule handles it); only used as a soft filter at finish.
- Posterior: softmax over products of the scores; also group by (cat, colour, size, brand) and apply
  the cheapest-in-group rule so "possible products" matches v1 logic.

Cost: 1,074 products × ≤ 4 attribute checks per word, vectorised by precomputed
`products_by_code[c]` lists → only touch products that have code c. Expect ~0.2–0.5 ms/word.

### 5.3 Integration with v1 (`anticipate/agent.py`)
| situation | action |
|---|---|
| v1 says unique AND decoder top-1 = same product AND decoder margin ≥ m | commit (as v1) |
| v1 says unique, decoder disagrees or margin < m | **wait** (new: blocks mis-correction commits) |
| v1 not unique, decoder posterior ≥ 0.97 on one product, no open cue, risk gate OK | commit (new: earliness on unparsed wording) — behind flag, tuned on tune set only |
| `finish()`: v1 parse complete | v1 answer (unchanged) |
| `finish()`: v1 parse incomplete / empty candidates | decoder top-1 (new fallback) |

All new behaviours behind flags (`AGENT_DECODER=0/1`, thresholds in one place) so we can A/B.

### 5.4 Autocomplete (demo)
- Prefix search: `bisect` over sorted index keys for the unfinished word → codes → canonical value names,
  ranked by (cost, how many current candidate products have that value).
- Ghost text = top suggestion; chips = next 5.

### 5.5 Files
```
anticipate/codes.json          code table (small)
anticipate/variants.json       built index (~5 MB)
anticipate/decoder.py          token→codes, product scoring, posterior, prefix search
anticipate/agent.py            integration (flags)
tools/build_variants.py        Phase 1 (+ merge of Phase 2 outputs)
tools/mercury.py               Phase 2 client + jobs + cache
tools/test_variants.py         index unit checks
tests/mercury_holdout.jsonl    Phase 2 job D (held out)
gen/                           tuning data (committed), gen_cache/ (ignored)
```

---

## 6. Phase 4: evaluation and tuning (~2 h)

1. Unit tests (`tools/test_variants.py`) pass.
2. Full table like `results/snapshot_v1.md` on: dev, all clean outside sets, 8 language sets, typo
   sets, synth, wild, **Mercury held-out** — at risk 0.05 and 0.10, `AGENT_DECODER=0` vs `1`.
3. Tune only on `gen/tune.jsonl` + typo_dev (never on dev, held-out, or Mercury held-out): ε, fuzzy
   weight, agreement margin m, posterior commit threshold.
4. Latency + load-time + index-size check.
5. Write `results/snapshot_v2.md` + ablation rows (v1 → +index → +decoder agreement → +decoder fallback
   → +decoder early commit).
6. Gate check (§1). Pass → merge to main, tag `v2-decoder`. Fail → keep v1 on main, keep branch for the
   pitch ("explored, here's why we didn't ship").

---

## 7. Risks and mitigations

| risk | mitigation |
|---|---|
| false corrections (wife→wine) | protected-word guard, first-letter rule, decoder agreement check, ε floor |
| index too big / slow load | cap variants per seed, cost cutoff, JSON → compact list format if needed |
| Mercury junk / format errors | pilot gate, JSON validation, judge pass, cache |
| leakage (tuning on the test) | held-out generated separately; tune only on tune set; dev never used for tuning thresholds |
| decoder changes dev behaviour | flags; ship gate requires dev ≥ 48.8 and 100% acc |
| time | Phase 1 + 3 alone (no Mercury) already address typos/texting; Mercury is additive |
| key handling | env var only; `.gitignore` gen_cache; never print the key |

---

## 8. Timeline

| when | what |
|---|---|
| Nov 27 AM | Phase 1 (rules, guard, index, unit tests); Mercury pilot |
| Nov 27 PM | Phase 2 jobs A, B, E; merge; jobs C, D |
| Nov 27 night – Nov 28 AM | Phase 3 decoder + integration + demo autocomplete |
| Nov 28 PM | Phase 4 eval, tuning, gate, merge or not |
| Nov 28–29 | abstract, architecture note, README, video (Day 4) |
| Nov 30 | submit (deadline 23:59 IST) with buffer |

## 9. Needed from you
- Mercury: model name, base URL, key in `INCEPTION_API_KEY`.
- Go-ahead on the token budget (~3–4M of 50M), pilot first.
