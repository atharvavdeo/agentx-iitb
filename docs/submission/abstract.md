## Impact

Indian shoppers type the way they speak: Hinglish, romanised Marathi or Tamil, native scripts and corrections mid-sentence. Most search boxes wait for the whole query and match keywords, so these requests fail or land on the wrong product. Anticipate reads a request one word at a time and commits to a product as soon as the words still to come can no longer change the answer. On the official dev set it is right on all 300 requests and scores 48.8, against 20.0 for the kit's baseline. It commits with 16.4% of the request still unsaid, matching the evaluator's best possible of 16.3%. On 1,873 realistic requests that were never used for tuning it is right 95.5% of the time, and on an unseen 600-request stress set written by another team, 99.3%.

## Cost estimate

It needs no model calls, GPU or server at run time. One word takes 0.046 ms on average (99th percentile 0.31 ms) on a single CPU thread, so a million twelve-word requests take about ten CPU-minutes, a fraction of a cent on any cloud. The public demo runs the same code in the visitor's browser, on Cloudflare's free tier. The one-off build used about one million tokens of an external language model to suggest spellings and write test requests: a few US dollars at most. Calling even a small hosted model on every word for the same million requests would use several billion tokens, costing hundreds to thousands of dollars and adding half a second or more per word.

## Innovation

The first idea is catalogue reasoning: in this task the target is always the cheapest product that fits the filters other than price, so a product can still be the answer only if it is the cheapest among products that agree on everything not yet said. So it can commit before the price is mentioned. The second is a commit gate that reads the shape of the sentence (a price phrase starting, a correction cue, a closing phrase) and replays how real requests end to judge whether waiting could still pay off. The third is an offline spelling index of 132,000 variants across eight Indian languages and seven scripts, built from rule-based error models and filtered language-model suggestions, so that typos, transliterations and slang become catalogue words through a single lookup.

## Build

The agent is about 1,600 lines of standard-library Python with no dependencies. Each word passes through four stages: normalisation (script transliteration, spelling repair, units), an incremental parser that keeps the latest value of each filter so corrections resolve themselves, catalogue logic, and the commit gate. A probabilistic fallback scores every product when the parser cannot place a word. It was tested on about 9,000 distinct requests, including seven other teams' public test sets, typo-noised copies, eight regional-language sets and held-out data, and fuzzed with 1,500 malformed inputs without a crash. A live demo collects anonymous typing data, with a clear privacy notice, towards an open dataset of how India searches.
