| variant | dev | fresh (Saathi) | hand (Saathi) | wild (ours) | synth | synth novel |
|---|---|---|---|---|---|---|
| baseline (kit) | 20.0 (0w, 53%) | 19.1 (0w, 48%) | 24.1 (0w, 62%) | 15.2 (0w, 38%) | 19.4 (0w, 51%) | 17.6 (0w, 46%) |
| + parser, literal match, commit in closing phrase | 42.6 (0w, 100%) | 36.7 (0w, 91%) | 40.0 (0w, 100%) | 40.0 (0w, 100%) | 42.2 (0w, 100%) | 42.0 (0w, 100%) |
| + cheapest-product catalogue logic | 42.5 (0w, 100%) | 37.1 (0w, 91%) | 40.8 (0w, 100%) | 40.0 (0w, 100%) | 42.1 (0w, 100%) | 41.9 (0w, 100%) |
| risk gate + futures, WITHOUT cheapest logic | 47.1 (2w, 100%) | 49.2 (0w, 91%) | 42.5 (0w, 100%) | 28.9 (2w, 100%) | 43.5 (17w, 100%) | 43.4 (8w, 100%) |
| + structural risk gate | 49.0 (8w, 100%) | 56.9 (0w, 91%) | 48.6 (1w, 100%) | 36.5 (2w, 100%) | 43.5 (30w, 100%) | 43.2 (15w, 100%) |
| + imagined-futures dial (0.05) | 49.1 (4w, 100%) | 55.2 (0w, 91%) | 52.2 (0w, 100%) | 35.3 (2w, 100%) | 44.0 (20w, 100%) | 43.8 (10w, 100%) |

Cells: score (wrong commits, accuracy). Scored with the kit's evaluate.py functions.
