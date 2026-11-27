<div align="center">

# Anticipate

### Knowing the product before the request ends

An agent for **AgentX Challenge 1 · Anticipatory Commerce** (Techfest, IIT Bombay). It reads a shopping request one word at a time and commits to the right product the moment the rest of the sentence can no longer change the answer.

[![Dev score](https://img.shields.io/badge/dev%20score-48.8-8fe9dc?style=flat-square&labelColor=0b1013)](outputs/dev/dev_summary.txt)
[![Dev accuracy](https://img.shields.io/badge/dev%20accuracy-300%2F300-8fe9dc?style=flat-square&labelColor=0b1013)](outputs/dev/dev_predictions.csv)
[![Unseen accuracy](https://img.shields.io/badge/unseen%20requests-95.5%25-c7a8ff?style=flat-square&labelColor=0b1013)](outputs/holdout_summary.md)
[![Latency](https://img.shields.io/badge/latency-0.046%20ms%2Fword-ffd27a?style=flat-square&labelColor=0b1013)](#speed-and-cost)
[![Python](https://img.shields.io/badge/python-3.9%2B-f5efe2?style=flat-square&labelColor=0b1013&logo=python&logoColor=f5efe2)](#reproduce-everything)
[![Dependencies](https://img.shields.io/badge/dependencies-standard%20library%20only-f5efe2?style=flat-square&labelColor=0b1013)](#rules-and-compliance)
[![Model calls](https://img.shields.io/badge/model%20calls%20at%20run%20time-0-ff9fb2?style=flat-square&labelColor=0b1013)](#speed-and-cost)
[![Live demo](https://img.shields.io/badge/live%20demo-open-8fe9dc?style=flat-square&labelColor=0b1013)](https://anticipate-valley.courtvision-si.workers.dev)

**[Live demo](https://anticipate-valley.courtvision-si.workers.dev)** ·
**[Abstract (PDF)](submission/abstract.pdf)** ·
**[Summary (PDF)](submission/summary.pdf)** ·
**[Dev set outputs](outputs/dev/)** ·
**[Architecture](#how-it-works)**

<img src="docs/assets/architecture.svg" alt="Architecture: built once offline, then a four-step loop on every word" width="100%">

</div>

---

## Contents

1. [At a glance](#at-a-glance)
2. [The challenge](#the-challenge)
3. [Results](#results)
4. [How it works](#how-it-works)
5. [A request, word by word](#a-request-word-by-word)
6. [Deep dives](#deep-dives)
7. [Comparisons](#comparisons)
8. [Testing](#testing)
9. [Speed and cost](#speed-and-cost)
10. [Robustness](#robustness)
11. [Rules and compliance](#rules-and-compliance)
12. [Outputs on the public dev set](#outputs-on-the-public-dev-set)
13. [Live demo and open data](#live-demo-and-open-data)
14. [Reproduce everything](#reproduce-everything)
15. [Repository layout](#repository-layout)
16. [Development log](#development-log)
17. [Limits and roadmap](#limits-and-roadmap)
18. [FAQ](#faq)
19. [Acknowledgements](#acknowledgements)

---

## At a glance

| | |
|---|---|
| **Dev score** | **48.8** out of 100, against 20.0 for the kit's baseline |
| **Dev accuracy** | 300 of 300 requests right |
| **Earliness** | commits with 16.4% of the request still unsaid; the evaluator's best possible is 16.3% |
| **Unseen data** | 95.5% right on 1,873 language-model-written requests never used for tuning; 98–99.8% on three other teams' sets scored blind |
| **Speed** | 0.046 ms per word on average, 0.31 ms at the 99th percentile, one CPU thread |
| **Cost at run time** | nothing: no model calls, no GPU, no server; the demo runs in the visitor's browser |
| **Languages** | English, Hinglish and seven more Indian languages, in Latin letters or in their own scripts |
| **Beyond the catalogue** | an open-vocabulary map of about 4,800 outside product words and brands: close substitutes are understood, everything else gets an honest "not sold here" |
| **Code** | about 1,600 lines of standard-library Python |

> [!NOTE]
> The demo video and the public release of this repository will follow. Everything here is reproducible with the commands in [Reproduce everything](#reproduce-everything).

---

## The challenge

A customer types a request such as *"hi, I want Loomsy navy blue casual sneakers within forty five hundred, size 7 if you have it"*. The agent receives it **one word at a time**. At any word it may search the 1,074-product catalogue and commit to a product; at the end it gives its final answer.

The official score for each request is

```
(0.4 + 0.6 × earliness, if the final answer is right) − 1.0 × wrong commits − 0.02 × extra searches
```

scaled to 0–100. Being right is worth 0.4, being right early is worth up to 0.6 more, and every commit that later turns out wrong costs a full 1.0. **A wrong guess costs five times what an early right guess earns**, so the task is less about guessing and more about knowing when the answer is settled.

What makes it hard is the way people actually type:

| What people write | What they mean |
|---|---|
| `kaala hoodie medium under 1500` | black hoodie, size M, at most ₹1,500 (Hinglish) |
| `blu jens 32 waist` | blue jeans, waist 32 (typos) |
| `हरा कुर्ता L under 2000` | green kurta, size L (Devanagari) |
| `red kurta, no wait, maroon` | maroon kurta (correction mid-sentence) |
| `… size 10 only Pacevo. sorry, I meant size nine` | size 9, Pacevo (late correction after a full stop) |
| `saadhe teen hazaar tak` | up to ₹3,500 (Indian number words) |

---

## Results

### Official dev set

Scored with the kit's own `evaluate.py`. Full output: [`outputs/dev/dev_summary.txt`](outputs/dev/dev_summary.txt).

| Measure | Anticipate | Kit baseline |
|---|---:|---:|
| **Score** | **48.8** | 20.0 |
| Accuracy | **100%** (300/300) | 52.7% |
| Wrong commits | 3 | 0 |
| Words still unsaid at commit | 16.4% (best possible 16.3%) | — |
| Searches per request | 1.01 | — |
| Latency per word | 0.04 ms (p95 0.23 ms) | — |

| Request type | n | Accuracy | Wrong | Earliness | Score |
|---|---:|---:|---:|---:|---:|
| plain | 177 | 100% | 0 | 18.9% | 51.3 |
| late constraint | 50 | 100% | 0 | 13.1% | 47.9 |
| correction | 55 | 100% | 3 | 13.8% | 42.7 |
| code-mixed | 25 | 100% | 0 | 12.3% | 47.4 |

Every filter the agent reported at the last word matched the gold filters on all 300 requests (category, colour, size, brand and maximum price: 1.00 each). The three wrong commits are all corrections that arrived after a confident commit; they are listed in [`outputs/dev/wrong_commits.md`](outputs/dev/wrong_commits.md).

**Risk setting.** One number controls how cautious the agent is. At the default (0.05) it scores 48.8 with 3 wrong commits. At 0.10 it makes **no wrong commits at all** and scores 46.7 ([`outputs/dev/dev_summary_risk010.txt`](outputs/dev/dev_summary_risk010.txt)).

<img src="docs/assets/chart_commit.svg" alt="How early it commits on dev" width="100%">

The 109 requests that commit only at the last word are mostly ones where the deciding detail (often a size) is the final word, so nothing earlier is possible.

### Beyond the dev set

A score on 300 requests says little about requests nobody has seen, so most of our testing used data we never tuned on. Full table: [`outputs/holdout_summary.md`](outputs/holdout_summary.md).

<img src="docs/assets/chart_heldout.svg" alt="Score on unseen sets against the baseline" width="100%">

| Set | Requests | Source | Accuracy | Wrong | Score | Baseline |
|---|---:|---|---:|---:|---:|---:|
| Mercury held-out | 1,873 | language-model-written, never tuned on | 95.5% | 51 | **50.1** | 33.0 |
| shelfsense holdout | 600 | another team, scored blind | 98.3% | 9 | **44.5** | 19.1 |
| shelfsense stress | 600 | another team, scored blind | 99.3% | 5 | **45.8** | 17.8 |
| shelfsense novel words | 300 | another team, scored blind | 93.0% | 4 | **44.1** | 15.7 |
| Anumaan stress | 600 | another team, scored blind | 99.8% | 4 | **48.0** | 12.3 |
| Rupa stress | 300 | another team | 100% | 6 | **47.8** | 11.9 |
| Typo-noised dev | 300 | ours | 94.0% | 4 | **45.2** | 9.6 |
| Typo-noised holdout | 600 | ours | 93.2% | 8 | **43.8** | 6.5 |
| Hinglish | 80 | ours | 100% | 6 | **46.2** | 22.3 |
| Tamil | 40 | ours | 100% | 3 | **48.3** | 13.8 |

---

## How it works

<img src="docs/assets/architecture.svg" alt="Architecture diagram" width="100%">

The work splits into a part that is **built once, offline** and a part that **runs on every word**.

**Offline**, word lists, eight language packs, rule-based error models and checked language-model suggestions are combined into the files the agent reads at start-up: a spelling index (132,000 spellings), an open-vocabulary map of outside product words, a library of how real requests end, and a table of catalogue attributes and prices with no product IDs.

**On every word**, four steps run in well under a millisecond:

| Step | What it does | Why it matters |
|---|---|---|
| **1 · Normalise** | Turns seven Indian scripts into Latin letters, splits units and glued words, looks every word up in the spelling index, and repairs what is left by edit distance with guards against false fixes. | Typos, transliterations and slang become the words the catalogue uses. |
| **2 · Read the request** | Tracks five filters (product type, colour, size, brand, maximum price), keeps the latest mention of each, understands negation and numbers in words, and notes values still being said. | Corrections resolve themselves; half-said values never trigger a commit. |
| **3 · Catalogue logic** | Keeps only products that fit, and of those, only the cheapest in each group that differs on unsaid filters. | The answer is often known before the price is mentioned. |
| **4 · Commit or wait** | Reads the shape of the sentence and replays real request endings to decide whether waiting could still pay off. | Avoids the −1.0 penalty without giving up earliness. |

When the request ends the agent reads it once more, picks the cheapest fitting product (with no extra search if it matches the commit), falls back to a probabilistic decoder if nothing fits, and never lets an internal error stop the run.

```mermaid
flowchart LR
    W([word arrives]) --> N[Normalise]
    N --> R[Read the request]
    R --> C[Catalogue logic]
    C -->|one product can still be the answer| G{Commit or wait}
    C -->|several| W
    G -->|safe| S[One counted search<br/>product shown]
    G -->|a correction or price may follow| W
```

---

## A request, word by word

A real trace from the agent on dev request `dev-0001`. "Possible" counts products that could still turn out to be the answer.

| # | Word | Understood so far | Fits | Possible | Decision |
|---:|---|---|---:|---:|---|
| 1–3 | hi, I want | nothing yet | — | — | wait |
| 4 | Loomsy | brand Loomsy | 128 | 108 | wait |
| 5–6 | navy blue | + colour navy | 29 | 20 | wait |
| 7–8 | casual sneakers | + sneakers | 9 | 6 | wait |
| 9–12 | within forty five hundred, | + at most ₹4,500 | 9 | 6 | wait: a price phrase is in progress |
| 13–14 | size 7 | + size 7 | 2 | **1** | wait: answer known, but a trailing number may still be corrected |
| 15 | if | closing phrase | 2 | 1 | **commit**: one search, product P0086 |
| 16–18 | you have it | — | — | — | final answer P0086 ✓ |

Two details carry the result. At word 14 only one product can still be the answer, but the agent still waits, because a number at the end of a phrase is where corrections usually land. One word later, "if" opens a closing phrase, nothing can change any more, and it commits with three words to spare.

---

## Deep dives

<details open>
<summary><b>Catalogue reasoning: why the price rarely matters</b></summary>

<br>

In this task every request ends with exactly one product that fits all its filters, and price only ever appears as a maximum. A maximum that leaves exactly one product always leaves the **cheapest** one. So the target is always the cheapest product matching the non-price filters, which held on every one of the 127 dev requests we checked against the catalogue.

That gives a sharp test for each candidate: it can still be the answer only if it is the cheapest among all products that agree with it on every filter not yet mentioned. If a shopper has said "Loomsy navy sneakers", there are nine fitting products, but only six of them are the cheapest of their size, so only six can still win. When that number reaches one, the agent knows the answer, even if the budget has not been said.

The table of attributes and prices is built from the catalogue without product IDs; the product itself is always fetched with a counted search.

</details>

<details>
<summary><b>The commit gate: knowing when the answer is settled</b></summary>

<br>

Knowing the answer is only half the problem; the other half is knowing no correction is coming. The gate combines two signals.

**Sentence structure.** It waits while a price phrase is starting ("under", "within", "budget"), after a full stop that often introduces a correction, while a value is unfinished ("size…", "navy…"), and for one extra word after a value in code-mixed requests. It treats a closing phrase ("if you have it", "please"), an add-on cue, or a correction that has already been resolved as safe.

**Imagined futures.** For situations the rules do not settle, the agent looks up how real requests continued from the same kind of moment: how many words followed and whether a correction overturned the answer. It replays those endings, averages the gain of committing now against waiting, and commits only if the gain beats a small margin. The library was recorded offline; no dev data is read at run time.

</details>

<details>
<summary><b>The spelling index: 132,000 ways to write a catalogue word</b></summary>

<br>

Every word the catalogue knows (product types, colours, brands, sizes, number words and the regional words from eight language packs) was expanded offline into the ways people actually type it:

- sound swaps (`sh/s`, `v/w`, `ee/i`, `oo/u`), single-vowel changes and dropped vowels;
- keyboard slips, swapped letters, deleted and doubled letters;
- plurals, glued phrases (`navyblue`, `tshirt`), and two-step combinations;
- spellings and slang proposed by an external language model, kept only if they pass a filter.

Each variant carries a cost from a simple noisy-channel model. A **collision guard** stops real words from being swallowed: the English dictionary, frequent words from our tuning data, a common-words check and a shipped blocked list. That is how "send" stays "send" instead of becoming "sand", and "can" stays "can" instead of headphones.

At run time the whole index is a single dictionary lookup.

</details>

<details>
<summary><b>Seven scripts, one table</b></summary>

<br>

Devanagari, Bengali, Gurmukhi, Gujarati, Tamil, Telugu and Kannada were laid out from the same Indian standard, so the same letter sits at the same offset in each block. One table turns all seven into Latin letters, with schwa deletion for the northern scripts. `काला`, `কালো` and `ಕಪ್ಪು` therefore reach the same colour lookups as `kaala`, `kalo` and `kappu`.

</details>

<details>
<summary><b>The open-vocabulary map: words the catalogue never uses</b></summary>

<br>

Shoppers search for far more than the catalogue's own words: *pyjama*, *crocs*, *apple watch*, *tunic*, *mamaearth sunscreen*. A script, [`tools/open_vocab.py`](tools/open_vocab.py), builds a map of them offline in four passes:

1. **Seed.** An external model lists the product words and brands Indian shoppers type across 25 shopping areas (clothing, footwear, beauty, electronics, home, grocery and more), plus near-synonyms for each of our 16 product types. A short fixed list adds words we have seen people use.
2. **Label.** Each word is labelled with the product type it is a close substitute for and a confidence, or with what it really is if the store does not sell it. Each brand is labelled with the product types it makes.
3. **Guard.** Nothing the agent already understands may be redefined. A substitute may not contain a colour, size, brand or number (so *black jeans* cannot swallow the colour), single words need four letters (so *bud*, short for budget, never becomes earbuds), and a short hand-reviewed list keeps out mappings that are plausible but wrong for this store (a saree is not a dress, a petrol cap is not a cap).
4. **Tier.** Only substitutes at confidence 0.85 or above reach the agent. Looser matches and everything else are used by the demo alone.

| Tier | Entries | Used by | Example |
|---|---:|---|---|
| Close substitute | 309 | agent and demo | crocs, kolhapuri → sandals; apple watch → watches; anorak → jackets; button-up → shirts |
| Closest we have | 737 | demo | pyjama → track pants; tunic → kurtas; sweater → hoodies |
| Not sold here | 2,487 | demo | sunscreen → skincare; saree, dupatta → ethnic wear |
| Brands | 1,235 | demo | boAt → headphones; Puma → shoes and clothing; Mamaearth → skincare (not sold) |

On the dev set the map changes nothing (48.8, 100%). On shelfsense's novel-words set, built to test unseen product words, accuracy rises from 90.7% to 93.0% and the score from 42.9 to 44.1; every other set moves by at most 0.1. A looser threshold (0.80) gained a little more there but cost 0.7 points on the typo set, so 0.85 stayed. Every gap a visitor hits on the live demo is logged, which becomes the next batch to label.

</details>

<details>
<summary><b>The probabilistic fallback</b></summary>

<br>

When the parser's filters match nothing at the end of a request, a decoder scores every product. Filters the parser did understand count as strong evidence; words it could not place are compared with every colour, product word, brand and size by edit similarity, and close matches count as weak evidence. Scores are normalised, the cheapest-in-group rule is applied, and the top product is used only if it is clearly ahead.

</details>

<details>
<summary><b>Making it fast</b></summary>

<br>

The first version took 0.655 ms per word. The shipped version takes 0.046 ms. The gains came from indexing every phrase lookup by its first word instead of scanning about 2,000 phrases, indexing products by attribute value, caching the set of still-possible products for each state, building all indexes at start-up, and calling `gc.freeze()` after loading so the garbage collector stops rescanning a million long-lived objects (that alone removed rare 20–30 ms spikes).

<img src="docs/assets/chart_latency.svg" alt="Latency v1 vs v2" width="100%">

</details>

---

## Comparisons

### What each idea adds

<img src="docs/assets/chart_ablation.svg" alt="Ablation on dev" width="100%">

| Configuration | Dev score | Wrong commits | Accuracy |
|---|---:|---:|---:|
| Kit baseline | 20.0 | 0 | 53% |
| Parser + exact matching, commit only in a closing phrase | 42.6 | 0 | 100% |
| + cheapest-product catalogue logic | 42.5 | 0 | 100% |
| + sentence-structure commit gate | 49.0 | 8 | 100% |
| + imagined-futures margin (0.05) | 49.1 | 4 | 100% |
| **Shipped agent** | **48.8** | **3** | **100%** |

The catalogue logic barely moves the score on its own, because without a commit gate the agent still waits for a closing phrase. Combined with the gate it is worth two points on dev (47.1 without it, 49.1 with it), because it lets the agent commit before the price is said. The shipped version gives back 0.3 points in exchange for fewer wrong commits, which held up better on unseen data.

### Version 1 against version 2

<img src="docs/assets/chart_v1v2.svg" alt="Accuracy v1 vs v2" width="100%">

Version 2 added the spelling index and the fallback; version 2.1 added the open-vocabulary map. Together they kept the dev score identical while lifting typo-noised accuracy by 9–13 points, the Mercury held-out set from 89.6% to 95.5%, and unseen product words from 89.3% to 93.0%. Full tables: [`results/snapshot_v2.md`](results/snapshot_v2.md) and [`outputs/holdout_summary.md`](outputs/holdout_summary.md).

### Against other approaches

| Approach | Handles typos and Hinglish | Commits early | Cost per million requests | Delay per word |
|---|---|---|---|---|
| Keyword search on the full query | poorly | no | negligible | none |
| Hosted language model on every word | well | yes, if prompted | several billion tokens, hundreds to thousands of US dollars | 0.5 s or more |
| Kit baseline | partly | rarely | negligible | negligible |
| **Anticipate** | **yes, from an offline index** | **yes, with a commit gate** | **about ten CPU-minutes** | **0.05 ms** |

---

## Testing

We tested on roughly 9,000 distinct requests. Sets marked *blind* were scored once, after the agent was frozen.

| Group | Sets | Requests | Notes |
|---|---|---:|---|
| Official | dev | 300 | the kit's public set |
| Other teams, blind | shelfsense ×3, Anumaan ×2 | 2,700 | found on GitHub, labels checked against the catalogue |
| Other teams | Rupa, vedlad ×2, Saathi, Neeraj, Akshit | ~1,000 | used to find bugs |
| Language-model held-out | Mercury held-out | 1,873 | written by an external model, never tuned on |
| Regional languages | Hinglish, Marathi, Gujarati, Punjabi, Bengali, Tamil, Telugu, Kannada | 390 | romanised and native script |
| Typo-noised | dev, heavy, holdout | 1,200 | keyboard and phonetic noise |
| Our own | synthetic, novel synthetic, hand-written, wild | ~1,600 | generator and hand-made |

Every external set was checked with `tools/check_labels.py` and `tools/check_text_labels.py`; 47 rows whose text did not match their product were dropped.

---

## Speed and cost

| | Value |
|---|---|
| Mean time per word | 0.046 ms (dev), 0.050 ms (Mercury held-out) |
| 95th / 99th percentile | 0.25 ms / 0.31 ms |
| Slowest word observed | 1–4 ms |
| A million twelve-word requests | about ten CPU-minutes |
| Run-time model calls | none |
| Hosting of the demo | Cloudflare free tier; the agent runs in the browser |
| One-off build | about one million tokens of an external model (spellings and test requests) |

---

## Robustness

- **Never crashes.** An internal error on a word means "wait"; an error at the end falls back to the committed product, then to a plain search.
- **Fuzzed** with 1,535 malformed requests: empty strings, whitespace, emoji, zero-width characters, a 5,000-character word, 200-word requests, huge numbers, mixed scripts, injection-looking text and repeated cues. No crash, valid IDs, at most three searches. (The fuzzer found one real problem, a 5,000-character word taking 28 s, which is now capped.)
- **Degrades gracefully.** With every offline data file deleted it still runs at 100% dev accuracy and a score of 44.6.
- **Deterministic.** Results are identical under any Python hash seed. While building version 2.1 we found one tie-break that depended on set order (a code-mixed typo such as *navy bluue* could read as navy or blue depending on the run) and fixed it; the full table is now verified under two different seeds.
- **Portable.** Same score on Python 3.9.6 and 3.13; works from the kit folder, the repository root or any other working directory.

---

## Rules and compliance

| Rule | How we meet it |
|---|---|
| No dev or test data at run time | Run-time files are the catalogue, the spelling index, the open-vocabulary map, the code table and the endings library; none contains requests or answers. |
| Products only through counted searches | No product ID appears in any run-time file; every product comes from `tools.search`, capped at two searches per request. |
| No hidden services | No network, subprocess or model call at run time; standard library only. |
| Reproducible | `evaluate.py` from the kit, unchanged; commands below. |

---

## Outputs on the public dev set

Everything in [`outputs/dev/`](outputs/dev/) comes from the unmodified kit evaluator.

| File | What it is |
|---|---|
| [`dev_summary.txt`](outputs/dev/dev_summary.txt) | the evaluator's report at the default risk setting (score 48.8) |
| [`dev_results.jsonl`](outputs/dev/dev_results.jsonl) | one line per request: commits, final answer, earliness, searches, filters reported vs gold |
| [`dev_predictions.csv`](outputs/dev/dev_predictions.csv) | the same as a spreadsheet, with the request text and product titles |
| [`wrong_commits.md`](outputs/dev/wrong_commits.md) | the three wrong commits, explained |
| [`dev_summary_risk010.txt`](outputs/dev/dev_summary_risk010.txt), [`dev_results_risk010.jsonl`](outputs/dev/dev_results_risk010.jsonl) | the cautious setting: 0 wrong commits, score 46.7 |
| [`baseline_summary.txt`](outputs/dev/baseline_summary.txt), [`baseline_results.jsonl`](outputs/dev/baseline_results.jsonl) | the kit's baseline on the same requests (score 20.0) |
| [`../holdout_summary.md`](outputs/holdout_summary.md) | scores on unseen sets |

---

## Live demo and open data

**[anticipate-valley.courtvision-si.workers.dev](https://anticipate-valley.courtvision-si.workers.dev)**: type a request and watch the suggestion change as you type, then scroll through a night valley that explains each step.

- The same Python agent runs **inside the browser** (Pyodide in a Web Worker); nothing you type is sent to a model.
- A tiny Cloudflare Worker stores what people type, anonymously, in a D1 database: no accounts, no cookies, no IP addresses. A privacy window on the page explains exactly what is kept and offers a deletion form.
- A **copy-prompt** button lets visitors ask their own AI assistant to write invented searches in their typing style. Each contributed line is screened, and anything with an email, link, long number or address is discarded.
- After the hackathon we will release the cleaned search text as an **open dataset of Indian shopping search** under CC BY 4.0.

The site's source is in [`web/`](web/): `public/` is the page, `src/worker.js` the API, `schema.sql` the database.

---

## Reproduce everything

```bash
# official dev score (48.8)
cd ps1-anticipatory-commerce
python3 evaluate.py --agent ../anticipate/agent.py --log ../outputs/dev/dev_results.jsonl

# the cautious setting (46.7, no wrong commits)
AGENT_RISK_MARGIN=0.10 python3 evaluate.py --agent ../anticipate/agent.py

# any other set
python3 evaluate.py --agent ../anticipate/agent.py --data ../tests/clean/mercury_holdout.jsonl
```

```bash
# rebuild the spelling index (offline; uses cached model output in gen/)
python3 tools/build_variants.py

# rebuild the open-vocabulary map (cached; a rerun costs no tokens)
python3 tools/open_vocab.py

# the 15-set score table, with and without the map
python3 tools/score_sets.py
AGENT_OPEN_VOCAB=0 python3 tools/score_sets.py

# figures and PDFs in this README
python3 tools/make_docs.py && python3 tools/make_pdfs.py
```

| Setting | Default | Meaning |
|---|---|---|
| `AGENT_RISK_MARGIN` | 0.05 | how much expected gain a commit needs; 0.10 gives zero wrong commits on dev |
| `AGENT_MAX_SEARCHES` | 2 | search budget per request |
| `AGENT_DECODER` | 1 | probabilistic fallback on or off |
| `AGENT_OPEN_VOCAB` | 1 | open-vocabulary substitutes on or off |
| `AGENT_STRICT` | 0 | re-raise internal errors (for testing) |

---

## Repository layout

```
anticipate/                 the agent (run time)
  agent.py                  ties the steps together, commits and searches
  parser.py                 normalisation and the incremental parser
  logic.py                  catalogue reasoning
  futures.py                the endings library and risk estimate
  decoder.py                probabilistic fallback
  lexicon.py, langpacks.py  word lists and eight language packs
  translit.py               seven Indian scripts to Latin letters
  variants.json, codes.json, futures.json, openvocab.json   data built offline
ps1-anticipatory-commerce/  the official kit, unchanged
tools/                      offline builders, test checkers, fuzzing, figures
tests/                      every test set (clean/, external/, multilingual/, typo and synthetic sets)
outputs/                    dev set outputs and scores on unseen sets
results/                    snapshots, ablation, scrutiny notes
submission/                 abstract.pdf, summary.pdf
docs/                       figures and PDF sources
web/                        the live demo (page, Cloudflare Worker, database schema)
```

---

## Development log

Anticipate was built over two days in two versions, with every change scored on the same evaluator. The main steps:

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

---

## Limits and roadmap

**Where it still fails**

- Corrections that arrive after a confident commit (the three wrong commits on dev, and most of the 51 on the Mercury held-out set).
- Product words it has never seen. The open-vocabulary map cut the misses on the shelfsense novel-words set from 28 to 21; the rest are loose descriptions such as "beach footwear" or "zip up" that the map files under the demo's "closest we have" tier rather than trusting them in the agent.
- Typos in the first letter, which we deliberately leave alone because fixing them causes more false matches than it saves. "wht" is not read as "white" because it is just as likely to mean "what".

**What comes next**

- Learn new words and spellings from the live demo's data.
- A small learned model of when corrections tend to follow, to replace part of the hand-written gate.
- More language packs (Malayalam, Odia, Assamese, Urdu) and the open dataset release.

---

## FAQ

<details>
<summary><b>Does it use a language model?</b></summary>
Not at run time. An external model was used once, offline, to suggest spellings and to write test requests. The agent itself is plain Python.
</details>

<details>
<summary><b>Is it overfitted to the dev set?</b></summary>
The dev set was used for tuning, which is why most of the testing went into data we did not tune on: 1,873 model-written requests, five sets from other teams scored blind, typo-noised copies and regional-language sets. Accuracy there ranges from 90.7% to 100%.
</details>

<details>
<summary><b>Why not commit as soon as one product is left?</b></summary>
Because a wrong commit costs 1.0 and an early right one earns at most 0.6. One product being left only means the words so far point to it; the gate also checks that no correction or extra filter is likely to follow.
</details>

<details>
<summary><b>What happens if I type something the store doesn't sell?</b></summary>
The demo answers honestly: a close substitute is shown as "Closest we have to pyjama", a brand gets its product type (boAt shows headphones), and anything else gets "We don't sell skincare here yet". The gap is saved so it can be added to the map. In the competition every request is guaranteed to match a catalogue product.
</details>

---

## Acknowledgements

Thanks to the teams who published their test sets on GitHub (shelfsense, Anumaan, Rupa, vedlad, Saathi, Neeraj and Akshit); scoring blind on their data kept us honest. Thanks to the AgentX organisers at Techfest, IIT Bombay for a well-designed challenge and evaluator.

---

<div align="center">

**Anticipate** · AgentX Challenge 1 · Techfest, IIT Bombay

[Live demo](https://anticipate-valley.courtvision-si.workers.dev) · [Abstract](submission/abstract.pdf) · [Summary](submission/summary.pdf) · [Dev outputs](outputs/dev/)

<sub>Built with standard-library Python, a catalogue and a lot of typos.</sub>

</div>
