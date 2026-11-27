# Scores beyond the dev set

Official `evaluate.py`, risk setting 0.05, same agent as the dev run. None of these sets were used to tune the agent
except where noted. Score is the evaluator's 0–100 score; accuracy is the share of requests whose final answer is right.

| Set | Requests | Source | Accuracy | Wrong commits | Score | Baseline score |
|---|---:|---|---:|---:|---:|---:|
| Official dev | 300 | kit | 100.0% | 3 | **48.8** | 20.0 |
| Mercury held-out | 1,873 | LLM-written, never tuned on | 95.5% | 51 | **50.1** | 33.0 |
| shelfsense holdout | 600 | another team, scored blind | 98.3% | 9 | **44.5** | 19.1 |
| shelfsense novel words | 300 | another team, scored blind | 93.0% | 4 | **44.1** | 15.7 |
| shelfsense stress | 600 | another team, scored blind | 99.3% | 5 | **45.8** | 17.8 |
| Anumaan stress | 600 | another team, scored blind | 99.8% | 4 | **48.0** | 12.3 |
| Rupa stress | 300 | another team (informed fixes) | 100.0% | 6 | **47.8** | 11.9 |
| Typo-noised dev | 300 | ours | 94.0% | 4 | **45.2** | 9.6 |
| Typo-noised holdout | 600 | ours | 93.2% | 8 | **43.8** | 6.5 |
| Hinglish | 80 | ours (agent-written) | 100.0% | 6 | **46.2** | 22.3 |
| Tamil (romanised + script) | 40 | ours (agent-written) | 100.0% | 3 | **48.3** | 13.8 |

Includes the open-vocabulary map (version 2.1). With the map switched off (`AGENT_OPEN_VOCAB=0`) the only material
difference is shelfsense novel words: 90.7% / 42.9. Side-by-side table: `gen/score_open_vocab_off.txt` vs `gen/score_open_vocab_on.txt`.

Full per-set history (v1 vs v2, 24 sets): `results/snapshot_v2.md`.
