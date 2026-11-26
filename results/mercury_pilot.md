# Mercury pilot (2026-11-26)

20 words (5 product types, 5 colours, 5 brands, 3 sizes, 2 numbers) x 2 typing styles (English, Hinglish),
40 variants asked per call. Model `mercury-3`.

| setting | valid JSON | tokens/call | latency | note |
|---|---|---|---|---|
| default (reasoning on) | 13/40 | 3,439 | 7.4 s | ~95% of tokens are hidden reasoning; runs out of budget |
| `reasoning_effort: "none"` | **38/40** | **341** | **1.5 s** | use this |

Quality (reasoning off):
- 937 variants, **53% new** vs the rule-built index (e.g. snikar, snikrz, jantrail, sentrail, midum, bej, kertta, bckpac)
- filter (length >= 3, >= half the word, same/phonetic first letter, distance <= half the word) keeps 827 (88%);
  dropped junk is mostly abbreviations like "p", "pv", "pco" for Pacevo
- the current agent already understands **62%** of the kept human-style spellings; Mercury fills the rest

Token projection for the full run (reasoning off):
| job | calls | tokens |
|---|---|---|
| A spellings: ~400 meaningful words x 4 styles | ~1,600 | ~0.6M |
| B synonyms/slang per category | ~100 | ~0.05M |
| C 5,000 tuning requests (10 per call) | ~500 | ~0.75M |
| D 2,000 held-out requests (separate prompts) | ~200 | ~0.3M |
| E judge filter | ~300 | ~0.3M |
| total | | **~2M of 50M** |

Spent in the pilot (incl. the failed reasoning-on run and probes): ~158k tokens.
Decision: **go**, with reasoning off, the filter above, and the collision guard.
