# Snapshot v2 (variant index + decoder fallback) — 2026-11-27

Branch variant-decoder. Official evaluate.py. Cells: score / accuracy / wrong commits (risk 0.05). v1 = tag v1-rule-agent.

| set | n | v1 | v2 |
|---|---|---|---|
| dev | 300 | 48.8 / 100.0% / 3 | 48.8 / 100.0% / 3 |
| mercury_holdout | 1873 | 46.5 / 89.6% / 48 | 50.1 / 95.5% / 51 |
| typo_dev | 300 | 38.6 / 84.3% / 10 | 45.2 / 94.0% / 4 |
| typo_dev_heavy | 300 | 28.5 / 68.0% / 17 | 38.6 / 80.7% / 5 |
| typo_holdout | 600 | 38.2 / 84.2% / 15 | 43.4 / 92.5% / 9 |
| claude_written | 74 | 48.9 / 100.0% / 2 | 49.1 / 100.0% / 2 |
| holdout_anumaan_stress | 600 | 48.0 / 99.8% / 5 | 48.0 / 99.8% / 5 |
| holdout_anumaan_stress2 | 600 | 48.3 / 99.7% / 1 | 48.3 / 99.7% / 1 |
| neeraj_stress_combined | 49 | 46.0 / 98.0% / 1 | 47.4 / 100.0% / 1 |
| rupa_stress | 300 | 47.8 / 100.0% / 6 | 47.8 / 100.0% / 6 |
| saathi_fresh_wording | 46 | 55.3 / 91.3% / 0 | 55.3 / 91.3% / 0 |
| vedlad_stress_paraphrase | 300 | 47.9 / 100.0% / 4 | 47.9 / 100.0% / 4 |
| vedlad_stress_unknown | 300 | 28.9 / 64.7% / 2 | 29.0 / 65.7% / 3 |
| bengali | 50 | 48.7 / 100.0% / 3 | 48.7 / 100.0% / 3 |
| gujarati | 50 | 41.5 / 98.0% / 4 | 41.5 / 98.0% / 4 |
| hinglish | 80 | 46.3 / 100.0% / 6 | 46.1 / 100.0% / 6 |
| kannada | 35 | 46.5 / 100.0% / 4 | 46.5 / 100.0% / 4 |
| marathi | 50 | 49.6 / 100.0% / 2 | 49.6 / 100.0% / 2 |
| punjabi | 50 | 47.7 / 96.0% / 3 | 48.5 / 98.0% / 3 |
| tamil | 40 | 48.3 / 100.0% / 3 | 48.3 / 100.0% / 3 |
| telugu | 35 | 47.1 / 97.1% / 3 | 47.1 / 97.1% / 3 |
| synth | 1000 | 44.0 / 99.7% / 17 | 44.0 / 99.7% / 18 |
| synth_novel | 500 | 43.6 / 100.0% / 9 | 43.7 / 100.0% / 9 |
| wild | 13 | 42.0 / 100.0% / 1 | 42.0 / 100.0% / 1 |
