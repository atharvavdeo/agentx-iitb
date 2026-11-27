"""Score the agent on the main sets with the official evaluate.py and print one table.

    python3 tools/score_sets.py                 # current agent
    AGENT_OPEN_VOCAB=0 python3 tools/score_sets.py   # without the open-vocabulary map
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "ps1-anticipatory-commerce"
SETS = ["ps1-anticipatory-commerce/dev.jsonl", "tests/clean/mercury_holdout.jsonl", "tests/clean/shelfsense_holdout.jsonl",
        "tests/clean/shelfsense_novel_words.jsonl", "tests/clean/shelfsense_stress.jsonl", "tests/clean/holdout_anumaan_stress.jsonl",
        "tests/clean/holdout_anumaan_stress2.jsonl", "tests/clean/rupa_stress.jsonl", "tests/clean/vedlad_stress_paraphrase.jsonl",
        "tests/clean/vedlad_stress_unknown.jsonl", "tests/typo_dev.jsonl", "tests/typo_holdout.jsonl",
        "tests/multilingual/hinglish.jsonl", "tests/synth.jsonl", "tests/synth_novel.jsonl"]
print(f"{'set':34} {'n':>5} {'acc':>7} {'wrong':>6} {'score':>6}")
for s in SETS:
    out = subprocess.run([sys.executable, "evaluate.py", "--agent", "../anticipate/agent.py", "--data", str(ROOT / s), "--no-baseline"],
                         cwd=KIT, capture_output=True, text=True).stdout
    g = lambda pat: (re.search(pat, out) or [None, "?"])[1]
    print(f"{Path(s).stem:34} {g(r'requests\s+(\d+)'):>5} {g(r'accuracy\s+([\d.]+)'):>7} {g(r'wrong commits\s+(\d+)'):>6} {g(r'SCORE\s+([\d.]+)'):>6}", flush=True)
