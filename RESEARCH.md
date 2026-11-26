# AgentX Challenge 1 — Research & Innovation Plan

Compiled 2026-11-26. Sources: two research passes (~65 web searches, ~200 GitHub lookups, ~60 HF queries) + reading the public starter kit.

---

## 1. Ground truth: what the scorer rewards

From `evaluate.py` (public copies exist in other teams' repos; get the official kit too):

```
per request = (0.4 + 0.6 * early_share  if final == target else 0)
              - 1.0  * wrong_commits
              - 0.02 * min(searches - 1, 10)
score = 100 * mean
```

- `early_share` = (n − first_correct_commit_word) / n, and is **0 if any wrong commit** happened.
- Agent API: `Agent(tools)`, `start(id)`, `observe(word) -> None | {"commit": pid, "filters": {...}, "confidence": c}`, `finish() -> pid`. Count every external (Rezolve) search with `tools.record_search()`.
- README rule: catalogue is a "remote store" — read `catalogue.csv` offline to build vocab/models, but look products up at runtime through **counted** searches. "The jury reads the code."
- Catalogue 1,074 rows (one row per size), 16 categories, ~16 colours, ~18 fictional brands. Kit is stdlib-only; per-word latency is printed.

### Dev-set facts
| Fact | Value |
|---|---|
| Requests / mean length | 300 / 13.3 words |
| Tags | plain 177, correction 55, late_constraint 50, code_mixed 25 |
| Baseline | score 20.0, accuracy 0.527 |
| **Oracle** (commit at `earliest`, 100% acc) | **49.8** |
| Max earliness prize | ~9.8 pts (mean achievable share 0.163; 102/300 allow none) |
| Accuracy 0.53 → 1.0 | ~+19 pts — biggest lever |
| Searching every word | up to −20 pts |
| 1% wrong-commit rate | −1 pt |

- `dev.jsonl` has an `earliest` field per request → free supervised label for the stopping policy.
- Earliness mostly = trailing filler ("for a wedding", "if you have it", "for my dad", "chahiye please", "milega?") + constraints made redundant by the catalogue.
- **Trap:** corrections often arrive after all slots are filled ("…below eight hundred. no, change that to large").
- Hazard cue: a mid-request "." → 32/35 are correction/late_constraint (text-only artefact; absent in voice).
- Must normalise: "saadhe teen hazaar", "pandrah sau", "das number", "1.1k", "₹3,000", "Rs. 1500", "UK 7", "double XL"; synonyms floaters/slides→sandals, runners→running shoes, denims→jeans; kaala/laal/gulabi.

### Competitive landscape (important)
At least 10 teams have public repos. Self-reported dev scores: **46.6** (arykv/team-saathi-agentx, 0 wrong), 46.5, ~45.2, 44.9, 42.2, 41.9, 40.5. Nearly all = hand-written lexicon from reading dev.jsonl + risk gate + one search.

**Implication:** dev headroom is ~3 pts. Winning comes from:
1. **Generalising to unseen hidden-set wording** (others likely overfit dev).
2. **Zero wrong commits, with a stated guarantee.**
3. Innovation story + Rezolve-native use + Hinglish/voice + latency/cost numbers (60 of 100 pts are not benchmark).

Do **not** copy competitor code (originality rule; jury reads code).

---

## 2. Rezolve Labs (required capability)

- Site https://rezolvelabs.com (docs behind login: rezolvelabs.com/docs). Free tier reportedly 1,000 credits/month (unverified).
- **Official examples repo:** https://github.com/rezolved/rezolve-labs-examples (pushed 2026-11-25): getting-started (verify key, chat, speech, streaming, voice agent), `hosted-store/` (store create, catalogue upload, shop), `site-setup/setup-06-catalogue` (load catalogue into product-search collection), `speech/` (TTS/ASR, sound-alike fixing), `live-call/` (LiveKit). Env var `LABS_API_KEY`.
- Endpoints seen in a third-party script (verify against docs): base `https://api.rezolvelabs.com/api/v1`, header `X-API-KEY`; `POST /developer-platform/knowledge-bases`, `POST .../{kb}/documents` (multipart catalogue), `GET .../documents/{id}` poll until ready, `POST /product-discovery/search {knowledgeBaseId, query, limit}`.
- Sponsor research code: https://github.com/rezolved/conversational-commerce-benchmark-framework (RecSys'26, Apache-2.0) — txtai retrieval + rerank, grounding rubric.
- Pitch hooks: **Rezolve "Auditable AI"** (2026-07-07) — explains every recommendation and *asks for clarification when intent can't be confidently determined* (= our commit-or-wait thesis). TraceWare audits agent actions. brainpowa commerce LLMs on Microsoft Foundry.
- Don't confuse with docs.rezolve.ai (different company, IT service desk).

---

## 3. Borrowable science (cite these)

| Idea | Source | Use |
|---|---|---|
| Cost-aware early classification (ECONOMY) | arXiv 2005.09945 | Minimise expected future cost (misclass + delay) — matches scorer exactly |
| **Early classification w/ accuracy-gap control (Learn-then-Test)** | Ringel et al. ICML'24, arXiv 2402.00857 | Closest published analogue; certified stopping rule |
| Learn-then-Test / Conformal Risk Control | arXiv 2110.01052, 2208.02814; code aangelopoulos/conformal-risk | Pick threshold with P(wrong-commit rate > α) ≤ δ |
| SPRT | Wald | Per-word log-likelihood ratio top-1 vs rest, asymmetric bound |
| **TAF: sample future continuations, act on majority** | NAACL'25, arXiv 2410.22499 | Monte Carlo rollouts of the rest of the request |
| PsFuture: pseudo-future suffix probing | EMNLP'24, arXiv 2410.04075 | Append adversarial suffixes ("no wait, white") → does decision flip? |
| Local agreement / stability | arXiv 2309.06706; aeon early classifiers | Commit only if top product stable k words |
| Incremental Units (ADD/REVOKE) | Schlangen & Skantze | Revocable slot belief state |
| Slot overwrite DST (SOM-DST, TripPy) | clovaai/som-dst; arXiv 2005.02877 | UPDATE/CARRYOVER per slot on repair |
| Incremental repair detection (STIR), ScratchThat | arXiv 1408.6788; karan-ahuja.com/scratchthat | Typed overwrite from "no wait …" |
| Semantic stability gating | Amazon patent US10102851; Alexa Predictive ASR arXiv 2305.13794 | Act on partial when intent stable; prefetch + verify |
| Temporal-consistency training | arXiv 2505.16548 | Better-calibrated prefix probabilities |
| Amazon QUEACO (span tag → normalise) | arXiv 2108.08468 | Parser architecture |
| Flipkart Hinglish (don't translate brands) | arXiv 2208.03713 | Hinglish pipeline |
| AmazonQAC (prefix→final query) | HF amazon/AmazonQAC | Priors for "will more constraints follow?" |
| "When Agents Commit Too Soon" | arXiv 2606.22936 | Abstract framing |

### Derived decision rule (ours)
Let p = P(top candidate is target | prefix), e = remaining word fraction. Commit EV = 0.6·e·p − (1−p). Waiting EV ≈ 0 (accuracy still earned later). So

**commit iff p > 1/(1 + 0.6·e)** → e=0.5 needs p>0.77, e=0.2 → 0.89, e=0.1 → 0.94.

Earliness-aware threshold, combined with a certified floor: commit iff p > max(τ(ê), 1−α). ê predicted from template/length features.
Honest bound: with n≈300 and zero observed errors, certifiable α ≈ ln(1/δ)/n ≈ 0.8% at δ=0.1. Expand calibration set with paraphrases to tighten.

---

## 4. Our innovation stack — "Certified Anticipation"

Ranked by (score impact × judge memorability) / build cost.

1. **Generalisation engine (accuracy, biggest lever).** Typed incremental parser (QUEACO-style tag → normalise) whose lexicon is **mined offline, not hand-typed from dev**: Rezolve semantic search over the catalogue KB + embeddings (bge-small / multilingual-e5) + QueryNER/ESCI/Hinglish-TOP surface forms → frozen JSON. Runtime stays stdlib, sub-ms. Fallback for unknown content words: one counted Rezolve semantic search.
2. **Fresh-wording stress set ("paraphrase factory").** Generate thousands of new requests (plain / correction / late / Hinglish) from catalogue rows via local LLM + templates + LARD disfluency rules. Report score on **dev AND unseen-wording set** — the claim competitors can't make.
3. **Future rollouts (TAF/PsFuture).** Per word, sample N=32–64 continuations from a grammar fitted to dev + adversarial suffixes; p = share of futures that end at the same product. Pure Python, ms. Visual: "we imagined 64 ways you might finish".
4. **Certified risk dial.** Calibrated commit gate (features: rollout agreement, candidate count, slot stability, hazard, cue flags, position) + earliness-aware τ(e) + Learn-then-Test α. Live slider in demo: risk ↔ earliness curve.
5. **Repair radar + revocable belief state.** Per-slot value stack (IU ADD/REVOKE, SOM-DST overwrite). Repair cues ("no", "wait", "I meant", "make that", "nahi", "matlab") open typed overwrite; additive cues ("and", "also", "aur") open add-slot; both raise hazard and add cooldown.
6. **Catalogue redundancy.** Offline facet *counts* (no product IDs) tell when unmentioned slots can't change the answer → commit before redundant price cap. Then one counted search to fetch + verify.
7. **Value-of-information search scheduler.** Search only when expected decision change × value > 0.02; cache by filter tuple; invalidate on revoke. Tunable budget B (stretch goal). Target ≈1 search/request.
8. **Auditable commit trace UI** (mirrors Rezolve Auditable AI): per-word slot beliefs, candidate funnel 1074→41→6→1, rollout fan, hazard meter, τ(e) line, one-line "why I committed".
9. **Voice + Hinglish demo.** Rezolve live transcription (or Chrome Web Speech fast path; `Oriserve/Whisper-Hindi2Hinglish-Swift` for romanised Hinglish). ASR partial revisions → IU REVOKE. Optional Rezolve TTS reply.
10. **Agentic-commerce framing.** Committed product emitted as UCP `search_catalog`/`lookup_catalog` result → AP2-style intent mandate. Abstract-only.

Target (estimate): dev ≈ 46–48, wrong commits 0, ≈1 search/request, and a strong unseen-wording score.

---

## 5. Open-source shortlist

| Need | Pick |
|---|---|
| Conformal / LTT | aangelopoulos/conformal-risk (MIT), MAPIE (BSD-3) — or ~30 lines ourselves |
| Early-stop pattern | aeon ProbabilityThresholdEarlyClassifier / TEASER (pattern only) |
| Query NER data | HF bltlab/queryner (CC-BY-4.0), Amazon ESCI (Apache-2.0) |
| Zero-shot slot fallback | GLiNER2 (Apache-2.0) — offline / finish() only |
| Embeddings (offline synonym map) | fastembed + BAAI/bge-small-en-v1.5, intfloat/multilingual-e5-small, Marqo ecommerce embeddings |
| Paraphrase factory | ollama/llama.cpp + Qwen3 small + outlines/xgrammar constrained JSON |
| Disfluency augmentation | LARD templates, SALT-NLP generator, clp-research/deep_disfluency |
| Hinglish | Hinglish-TOP (Apache-2.0), hinglishNorm, tanmay0401/code-mixed-search-benchmark (348 queries), custom roman number parser |
| Fuzzy match | RapidFuzz or stdlib difflib |
| Voice | Web Speech API; faster-whisper / WhisperLiveKit; Oriserve Whisper-Hindi2Hinglish; Silero VAD |
| Rezolve | rezolved/rezolve-labs-examples (hosted-store, catalogue, speech) |

Full tables (benchmarks, protocols, datasets, ASR) in the agent reports; licences marked unverified need a check before use.

---

## 6. Open items
- Get official starter kit + Rezolve Labs account/coupon + register team (deadline 2026-11-30 23:59 IST).
- Verify Rezolve endpoints and credit cost in logged-in docs.
- Confirm scoring weights unchanged in official kit.
