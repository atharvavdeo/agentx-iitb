# Scrutiny of v2 (branch `variant-decoder`) before merging — 2026-11-27

## Verdict
Safe to merge: no score regression anywhere, faster, and harder to break than v1.

## 1. Scores (official evaluate.py, risk 0.05; full table in snapshot_v2.md)
- dev: 48.8 / 100% / 3 wrong (identical to v1)
- Mercury held-out (1,873 realistic requests, never tuned on): 46.5 -> **50.1**, 89.6% -> **95.5%**
- typo sets: +6.6 to +10.1 score, wrong commits 10/17/15 -> 4/5/9
- every other outside / language set: same or better (all re-run in AGENT_STRICT=1, zero internal errors)

## 2. Latency (per word, this Mac, Python 3.13)
| set | words | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| dev | 3,987 | 0.046 ms | 0.025 | 0.252 | 0.314 | 1.4 |
| Mercury held-out | 28,090 | 0.050 ms | 0.029 | 0.238 | 0.299 | 3.3 |
| synth | 14,223 | 0.039 ms | 0.022 | 0.240 | 0.270 | 3.8 |
| Anumaan held-out | 8,735 | 0.041 ms | 0.024 | 0.242 | 0.267 | 0.9 |
v1 was 0.655 ms mean, p99 1.5 ms. Python 3.9.6: 0.09 ms mean, p95 0.40 ms.
p95 is dominated by the kit's own search.py (one counted search on the commit word scans 1,074 rows).

What changed for speed: phrase / cue / closing-phrase lookups indexed by first word (was a linear scan over
~2,000 phrases per word); products indexed per attribute value and possible-set memoised per slot state;
per-word token memo; phrase indexes and the kit's search index built at start-up; gc.freeze() after loading
(the ~1M-object index made the garbage collector cause rare 20-30 ms spikes; max is now 1-4 ms).

## 3. Rules compliance
- No dev/test data read at run time; runtime files: catalogue.csv, variants.json, codes.json, futures.json.
- Zero product ids in any runtime data file (grep `P\d{4}` = 0); every product comes from a counted
  tools.search; search cap AGENT_MAX_SEARCHES (default 2), fuzz confirms <= 3 incl. the safety fallback.
- No network, subprocess or LLM at run time. Standard library only.
- Index built offline from: our lexicon + rules, Mercury spellings/synonyms (cached), the system English
  dictionary and frequent words of the Mercury *tuning* set as protected words. Held-out sets are not used
  to build anything.

## 4. Portability
- Python 3.9.6 (system) and 3.13: same score 48.8. Grammar checked for 3.8/3.9 (ast feature_version);
  no 3.12-only f-strings.
- Works from the kit dir, the repo root, an unrelated cwd, and when the `anticipate/` folder is dropped into
  a fresh copy of the kit (catalogue found next to it or in cwd).
- All file reads are explicit UTF-8; JSON written ASCII-only.

## 5. Robustness
- Safety net: observe() never raises (waits on internal error); finish() falls back to the committed product,
  then a plain search. AGENT_STRICT=1 re-raises for testing.
- Missing data files (variants.json, codes.json, futures.json all deleted): runs, 100% acc, 44.6 (rules only).
- Fuzz (tools/fuzz_agent.py): 1,535 requests (empty, whitespace, emoji, zero-width chars, 5,000-char word,
  200-word request, huge numbers, mixed scripts, injection-looking text, repeated cues): no crash, ids valid,
  searches <= 3. Found and fixed: a 5,000-char word took 28 s (corrector/splitter now skip tokens > 30 chars).
- Deterministic: two runs produce byte-identical logs.

## 6. Bugs found during this pass (all fixed)
- "send" -> "sand" (beige), "amra" -> "akra", Bengali "chaichhi" split into chai + chhai (grey): protected
  dictionary + tuning-set words, shipped blocked list, short split halves must be exact.
- "can" -> headphones (from slang "cans" + automatic singular): removed "cans"; no singular/plural form may be
  a common English word.
- 47 held-out rows had text paired with the wrong product (shuffled generation batches): dropped by
  tools/check_text_labels.py.

## 7. Known limits (not fixed)
- Wrong commits on Mercury held-out 48 -> 51 (mostly "X—no, actually Y" corrections after we commit).
- "wht" is deliberately not read as white (equally likely "what").
- Typos in the first letter are mostly not corrected (by design: too many false fixes).
