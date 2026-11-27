## What we built

Anticipate is an agent for AgentX Challenge 1, Anticipatory Commerce. A shopping request arrives one word at a time, the way a customer would speak or type it, and the agent has to name the right product from a fixed catalogue of 1,074 items. The score rewards being right, rewards being right early, and charges heavily for committing to a wrong product, so the real problem is judgement: knowing the moment when the rest of the sentence can no longer change the answer.

The agent is right on every one of the 300 requests in the public dev set and scores **48.8**, against **20.0** for the baseline that ships with the kit. It commits with 16.4% of the words still unsaid, which matches the 16.3% the evaluator reports as the best possible on that set. It does all of this without calling any model at run time: every word is read in about 0.05 milliseconds by plain Python.

## The problem, in the shopper's words

Real requests are messy. People write *kaala hoodie medium under 1500*, *blu jens 32 waist*, *हरा कुर्ता L*, or *red kurta, no wait, maroon*. They add constraints at the end ("only Pacevo"), change their minds after the agent may already have acted, and spell brand names the way they sound. A keyword search waits for the whole sentence and still misses most of this. An agent that guesses too early pays a penalty five times larger than the reward for being early.

## How it works

Each word goes through the same four steps, shown in the diagram at the end of this document.

**Normalise.** Words in Devanagari, Bengali, Gujarati, Gurmukhi, Tamil, Telugu or Kannada script are turned into Latin letters with one shared table, because the seven scripts share the same underlying layout. Units and glued words are separated ("6inch", "uk9"). Every remaining word is looked up in a spelling index of 132,000 variants, built offline, which maps typos, phonetic spellings and slang to the words the catalogue uses. What the index does not know is repaired by edit distance, with guards that stop ordinary words being turned into products. A separate open-vocabulary map, also built offline, covers words the catalogue never uses: *crocs* and *kolhapuri* are read as sandals, *apple watch* as a watch, *anorak* as a jacket.

**Read the request.** An incremental parser tracks five filters: product type, colour, size, brand and maximum price. It keeps the latest mention of each, so "blue, no wait, black" simply ends with black. It understands negation, numbers written as words (including Indian forms such as *saadhe teen hazaar*), and it notes values that are still being said, such as a trailing "size" or "navy…".

**Catalogue logic.** This is the key observation. In this task the target is always the cheapest product that matches the filters other than price. So a product can still turn out to be the answer only if it is the cheapest among all products that agree with it on everything not yet said. When a single product survives that test, the answer is known, often before the shopper has mentioned a budget at all.

**Commit or wait.** Knowing the answer is not enough; the agent must also be confident that no correction is coming. A gate reads the shape of the sentence: it waits while a price phrase is starting, after a full stop that may introduce a correction, or while a value is unfinished, and it treats a closing phrase or a settled correction as safe. It also replays a library of real request endings from the current situation and commits only when the expected gain is larger than a small risk margin. A second setting of that margin removes every wrong commit on dev at a cost of two points.

When the request ends, the agent reads it once more, picks the cheapest fitting product, and spends no extra search if that is the product it already committed to. If nothing fits, a probabilistic fallback scores every product from partial and fuzzy evidence. A safety net makes sure an internal error never stops the run.

## Results on the dev set

| Measure | Anticipate | Kit baseline |
|---|---:|---:|
| Score (0–100) | **48.8** | 20.0 |
| Accuracy | **100%** (300 of 300) | 52.7% |
| Wrong commits | 3 | 0 |
| Words still unsaid at commit | 16.4% (best possible 16.3%) | — |
| Searches per request | 1.01 | — |
| Time per word | 0.046 ms (99th percentile 0.31 ms) | — |

All three wrong commits are corrections that arrived after the agent had committed ("size 8, sorry, size 7"). The final answer was still right in each case. With the stricter risk setting the agent makes no wrong commits at all and scores 46.7.

## Results beyond the dev set

A score on 300 requests says little about requests nobody has seen, so most of our effort went into testing on data we did not tune on.

| Test set | Requests | Accuracy | Score | Baseline |
|---|---:|---:|---:|---:|
| Language-model-written held-out | 1,873 | 95.5% | 50.1 | 33.0 |
| Another team's holdout (scored blind) | 600 | 98.3% | 44.5 | 19.1 |
| Another team's stress set (scored blind) | 600 | 99.3% | 45.8 | 17.8 |
| Another team's novel-words set (scored blind) | 300 | 93.0% | 44.1 | 15.7 |
| A fourth team's stress set (scored blind) | 600 | 99.8% | 48.0 | 12.3 |
| Typo-noised held-out | 600 | 93.2% | 43.8 | 6.5 |
| Hinglish | 80 | 100% | 46.2 | 22.3 |

The spelling index and fallback added in the second version raised accuracy on typo-noised requests from 84% to 94% and on the language-model held-out set from 89.6% to 95.5%, without changing the dev score. The open-vocabulary map in version 2.1 then lifted the novel-words set from 90.7% to 93.0%, again with no change on dev.

## Speed and cost

The second version reads a word in 0.046 ms on average, fourteen times faster than the first, mainly by indexing phrase lookups by their first word, caching the set of still-possible products for each state, and freezing the large lookup tables so the garbage collector leaves them alone. At that speed a million twelve-word requests take about ten minutes of one CPU core. Nothing is sent to a model or a server; the public demo runs the same Python inside the visitor's browser. The only paid input was the one-off build, which used about 1.35 million tokens of an external model to propose spellings and write test requests.

## Robustness

The agent gives identical results under any Python hash seed (one seed-dependent tie-break was found and fixed in version 2.1), runs on Python 3.9 and 3.13 with the same score, needs only the standard library, and reads no dev or test data at run time. It was fuzzed with 1,535 malformed requests (empty strings, emoji, zero-width characters, a 5,000-character word, 200-word requests, injection-looking text) without a crash, If its offline data files are deleted it still runs, at 100% accuracy and a score of 44.6.

## Live demo and open data

A public page lets anyone type a request and watch the suggestion change as they type. When someone asks for something the store does not carry, it says so plainly ("We don't sell skincare here yet") or offers the closest product ("Closest we have to pyjama"), using about 4,800 outside product words and brands labelled offline. With a clear privacy notice and no accounts or cookies, it stores what people type, anonymously, together with what the agent suggested. A copy-prompt button lets visitors ask their own AI assistant to write invented searches in their typing style. Every contributed line is checked and any line with an email, link, long number or address is discarded. After the hackathon we will release the cleaned search text as an open dataset of Indian shopping search under a CC BY 4.0 licence.

## How we got here

The agent was built over two days in two versions, with every change scored on the same evaluator. The main steps:

| Step | What we did | Dev score |
|---|---|---:|
| Study the kit | Read the evaluator and catalogue closely and found that the target is always the cheapest fitting product. | 20.0 (baseline) |
| First agent | Incremental parser, catalogue logic, commit only in a closing phrase. | 42.5 |
| Commit gate | Rules that wait for prices, corrections and unfinished values; tested against a learned logistic model, which lost under cross-validation. | 49.0 |
| Imagined futures | Library of request endings and a risk margin; search budget control. | 49.1 |
| Wider language | Negation, Indian number words, units, eight language packs, a seven-script transliterator, code-mixed detection, typo correction. | 48.8, version 1 |
| Outside testing | Collected seven other teams' test sets, built typo-noised and regional sets, and generated 1,873 held-out requests with an external model. | 48.8 |
| Spelling index | 132,000 spellings from rule-based error models plus checked model suggestions, with guards against real words. | 48.8 |
| Fallback and speed | Probabilistic decoder; per-word time cut from 0.66 ms to 0.05 ms; safety net, fuzzing and a blind test on another team's sets. | 48.8, version 2 |
| Live demo | The same agent in the browser, anonymous logging, AI-prompt contributions and a privacy window. | — |
| Open vocabulary | A script-built map of about 4,800 outside product words and brands; a hash-seed bug found and fixed on the way. | 48.8, version 2.1 |

Version 2 deliberately left the dev score unchanged and spent its effort on everything around it: unseen-data accuracy rose from 89.6% to 95.5%, typo-noised accuracy by 8 to 13 points, and speed fourteenfold.

| In numbers | |
|---|---:|
| Test requests run (distinct) | about 9,000 |
| Test sets | 27 |
| Other teams' sets scored | 7 teams, 5 sets scored blind |
| Languages and scripts covered | 8 languages, 7 scripts |
| Spellings in the index | 132,419 |
| External model tokens used (one-off build) | about 1.35 million |
| Malformed inputs fuzzed | 1,535 |
| Mislabelled outside rows found and removed | 47 |
| Commits to the repository | 44 |

**What we tried and dropped.** A language model as a run-time fallback was rejected because a single call takes over half a second, longer than a whole request should. A learned model for the commit decision lost to the rules under cross-validation. Sound-alike matching on every request caused false matches ("saadhe", meaning "and a half", was misread), so it now runs only on code-mixed requests. Correcting typos in the first letter caused more wrong fixes than right ones, so it is switched off. A rewrite in a faster language was unnecessary once the Python version reached 0.05 ms per word.

## Limits and next steps

The remaining errors come from corrections that arrive after a confident commit, loose product descriptions the map does not trust yet (such as "beach footwear" or "zip up"), and typos in the first letter, which we deliberately leave alone because fixing them causes more false matches than it saves. The next steps are to label the gaps visitors hit on the live demo into the open-vocabulary map, add a light learned model of when corrections tend to follow, and widen the language packs beyond the current eight.
