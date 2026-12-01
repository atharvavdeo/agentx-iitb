"""Narration with Sarvam (bulbul:v4-flash, the cheapest TTS) and word timings from Sarvam STT (saaras:v4).

    python3 video/tts.py            # -> video/vo2_<id>.wav and video/timing.json

Reads SARVAM_API_KEY from the git-ignored .env. Skips scenes whose wav already exists.
"""
import base64, difflib, json, re, subprocess, uuid, urllib.request
from pathlib import Path

D = Path(__file__).parent
ENV = dict(l.split("=", 1) for l in (D.parent / ".env").read_text().split("\n") if "=" in l and not l.startswith("#"))
KEY = ENV["SARVAM_API_KEY"].strip()
SPEAKER, PACE = "shubh_en_ads", 1.15
SCRIPT = json.loads((D / "script2.json").read_text())


def tts(text, out):
    body = json.dumps({"text": text, "language_code": "en-IN", "model": "bulbul:v4-flash", "speaker": SPEAKER,
                       "pace": PACE, "speech_sample_rate": 22050, "output_audio_codec": "wav"}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", body,
                                 {"api-subscription-key": KEY, "Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=120).read())
    out.write_bytes(b"".join(base64.b64decode(a) for a in r["audios"]))


def stt_words(wav):
    b = "----" + uuid.uuid4().hex
    parts = []
    for k, v in {"model": "saaras:v4", "mode": "transcribe", "language_code": "en-IN", "timestamp_granularity": "word"}.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
                 + wav.read_bytes() + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request("https://api.sarvam.ai/speech-to-text", b"".join(parts),
                                 {"api-subscription-key": KEY, "Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def duration(wav):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)]))


def align(script_words, stt, dur):
    """Give every script word a start/end: copy times from matching STT words, interpolate the rest."""
    hyp = [w for w in (stt.get("words") or []) if w.get("start") is not None]
    a, b = [norm(w) for w in script_words], [norm(w["text"]) for w in hyp]
    t = [None] * len(script_words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = (hyp[blk.b + k]["start"], hyp[blk.b + k]["end"])
    # fill gaps by spreading by character length between known anchors
    i = 0
    while i < len(t):
        if t[i] is None:
            j = i
            while j < len(t) and t[j] is None:
                j += 1
            lo = t[i - 1][1] if i > 0 else 0.0
            hi = t[j][0] if j < len(t) else dur
            lens = [max(1, len(norm(w))) for w in script_words[i:j]]
            tot, acc = sum(lens), lo
            for k, L in enumerate(lens):
                step = (hi - lo) * L / tot
                t[i + k] = (acc, acc + step)
                acc += step
            i = j
        else:
            i += 1
    return [{"w": w, "s": round(s, 3), "e": round(e, 3)} for w, (s, e) in zip(script_words, t)]


def main():
    out = []
    for s in SCRIPT:
        wav = D / f"vo2_{s['id']}.wav"
        if not wav.exists():
            tts(s["text"], wav)
        dur = duration(wav)
        cache = D / f"stt_{s['id']}.json"
        if not cache.exists():
            cache.write_text(json.dumps(stt_words(wav)))
        stt = json.loads(cache.read_text())
        words = s["text"].split()
        al = align(words, stt, dur)
        matched = sum(1 for w in stt.get("words") or [])
        out.append({"id": s["id"], "dur": round(dur, 3), "words": al})
        print(f"{s['id']:10s} {dur:5.1f}s  script {len(words)} words, stt {matched}")
    (D / "timing.json").write_text(json.dumps(out, indent=1))
    print("total", round(sum(x["dur"] for x in out), 1), "s")


if __name__ == "__main__":
    main()
