"""Render film2.html frame by frame, mix voice + earshot sounds + music bed, drop in the live demo clip.

    python3 video/tts.py                                  # voice + word timings (Sarvam)
    python3 video/render2.py media/anticipate-demo.mp4    # -> media/anticipate-demo-v2.mp4
    python3 video/render2.py --stills 5 20 40             # PNG stills only, for checking
"""
import json, os, subprocess, sys, math
from pathlib import Path
from playwright.sync_api import sync_playwright

D = Path(__file__).parent
FPS = 30
TIMING = json.loads((D / "timing.json").read_text())
MIXPY = Path(os.environ.get("MIX_PYTHON", sys.executable))   # any Python with numpy, soundfile and soxr


def open_page(p):
    br = p.chromium.launch(channel="chrome")
    pg = br.new_page(viewport={"width": 1920, "height": 1080})
    pg.add_init_script(f"window.__TIMING__ = {json.dumps(TIMING)};")
    pg.goto("file://" + str(D / "film2.html"), wait_until="networkidle")
    pg.wait_for_function("window.__READY__ === true", timeout=20000)
    return br, pg


def stills(times):
    with sync_playwright() as p:
        br, pg = open_page(p)
        for t in times:
            pg.evaluate(f"window.seekTo({t})")
            pg.screenshot(path=str(D / f"still_{t}.png"))
        br.close()


def render():
    with sync_playwright() as p:
        br, pg = open_page(p)
        meta = pg.evaluate("({T: window.__T__, sfx: window.__SFX__, voice: window.__VOICE__, demo: window.__DEMO__})")
        n = math.ceil(meta["T"] * FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(D / "visual2.mp4")], stdin=subprocess.PIPE)
        for f in range(n):
            pg.evaluate(f"window.seekTo({f / FPS})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92, timeout=10000))
            if f % 300 == 0:
                print(f"frame {f}/{n}", flush=True)
        ff.stdin.close(); ff.wait()
        br.close()
    return meta


if __name__ == "__main__":
    if sys.argv[1] == "--stills":
        stills([float(x) for x in sys.argv[2:]]); sys.exit()
    meta = render()
    (D / "cues.json").write_text(json.dumps(meta))
    subprocess.run([str(MIXPY), str(D / "mix.py")], check=True)
    demo, src = meta["demo"], sys.argv[1]
    dur = demo["end"] - demo["start"]
    out = D.parent / "media" / "anticipate-demo-v2.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(D / "visual2.mp4"), "-ss", "40.5", "-t", f"{dur:.2f}", "-i", src, "-i", str(D / "mix.wav"),
                    "-filter_complex",
                    f"[1:v]scale={demo['w']}:{demo['h']},fade=t=in:st=0:d=0.3:alpha=1,format=yuva420p,setpts=PTS-STARTPTS+{demo['start']:.2f}/TB[d];"
                    f"[0:v][d]overlay={demo['x']}:{demo['y']}:eof_action=pass:enable='between(t,{demo['start']:.2f},{demo['end']:.2f})'[v];"
                    "[2:a]loudnorm=I=-15:TP=-1.2[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    print("done", out, round(meta["T"], 1), "s")
