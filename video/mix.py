"""Mix the narration, the earshot sound cues and a ducked music bed into video/mix.wav (48 kHz stereo).
Runs with the earshot venv's Python (numpy, soundfile, soxr)."""
import json
from pathlib import Path
import numpy as np, soundfile as sf, soxr

D = Path(__file__).parent
SR = 48000
meta = json.loads((D / "cues.json").read_text())
N = int((meta["T"] + 1) * SR)


def load(p):
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    return soxr.resample(x, sr, SR) if sr != SR else x


def put(buf, x, t, g):
    i = int(t * SR)
    if i >= len(buf): return
    x = x[: len(buf) - i]
    buf[i:i + len(x)] += x * g


voice = np.zeros(N, np.float32)
for v in meta["voice"]:
    x = load(D / f"vo2_{v['id']}.wav")
    put(voice, x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * 0.1, v["t"], 1.0)     # every scene at the same loudness

fx = np.zeros(N, np.float32)
cache = {}
for c in meta["sfx"]:
    if c["g"] <= 0: continue
    if c["name"] not in cache: cache[c["name"]] = load(D / "sfx" / f"{c['name']}.flac")
    x = cache[c["name"]]
    if c["name"] == "riser": x = x[: int(1.4 * SR)] * np.linspace(0, 1, int(1.4 * SR)) ** 2
    put(fx, x, c["t"], c["g"] * 0.55)

# music bed: loop, then duck under the voice
bed = load(D / "sfx" / "bed.flac")
bed = np.tile(bed, N // len(bed) + 1)[:N]
env = np.abs(voice)
k = int(0.25 * SR)
env = np.convolve(env, np.ones(k) / k, mode="same")
duck = 1.0 - 0.6 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
fade = np.minimum(1, np.minimum(np.arange(N) / (1.5 * SR), (N - np.arange(N)) / (2.5 * SR)))
bed = bed * 0.14 * duck * fade

mix = voice + fx + bed
mix /= max(1e-9, np.abs(mix).max() / 0.92)
sf.write(str(D / "mix.wav"), np.stack([mix, mix], 1), SR)
print("mix", round(N / SR, 1), "s, cues", len(meta["sfx"]))
