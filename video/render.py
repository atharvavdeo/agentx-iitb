"""Render film.html frame by frame (deterministic, synced to the voice), then add the demo clip and narration."""
import json, subprocess, sys, math
from multiprocessing import Pool
from pathlib import Path
from playwright.sync_api import sync_playwright

D = Path(__file__).parent
FPS = 30
SCRIPT = json.loads((D / "script.json").read_text())
PAD = 0.9
TOTAL = sum(s["dur"] + PAD for s in SCRIPT)
N = math.ceil(TOTAL * FPS)
W = 1

def chunk(k):
    a, b = k * N // W, (k + 1) * N // W
    out = D / f"part{k}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome")
        pg = br.new_page(viewport={"width": 1920, "height": 1080})
        pg.add_init_script(f"window.__SCRIPT__ = {json.dumps(SCRIPT)};")
        pg.goto("file://" + str(D / "film.html"), wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_function("window.__READY__ === true")
        for f in range(a, b):
            pg.evaluate(f"window.seekTo({f / FPS})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92, timeout=10000))
            if f % 300 == 0:
                print(f"frame {f}/{N}", flush=True)
        demo = pg.evaluate("window.__DEMO__")
        br.close()
    ff.stdin.close(); ff.wait()
    return demo

if __name__ == "__main__":
    demos = [chunk(0)]
    demo = demos[0]
    (D / "parts.txt").write_text("".join(f"file 'part{k}.mp4'\n" for k in range(W)))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(D / "parts.txt"), "-c", "copy", str(D / "visual.mp4")], check=True)
    # narration: each scene's voice followed by the pause the timeline uses
    ins, fl = [], []
    for i, s in enumerate(SCRIPT):
        ins += ["-i", str(D / f"vo_{s['id']}.aiff")]
        fl.append(f"[{i}:a]aresample=48000,apad=pad_dur={PAD}[a{i}]")
    fl.append("".join(f"[a{i}]" for i in range(len(SCRIPT))) + f"concat=n={len(SCRIPT)}:v=0:a=1,loudnorm=I=-16:TP=-1.5[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(fl), "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(D / "voice.m4a")], check=True)
    # live demo footage into the browser frame (x 980, y 340, 860x484)
    src = sys.argv[1]
    dur = demo["end"] - demo["start"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(D / "visual.mp4"), "-ss", "40.5", "-t", f"{dur:.2f}", "-i", src, "-i", str(D / "voice.m4a"),
                    "-filter_complex", f"[1:v]scale={demo['w']}:{demo['h']},setpts=PTS-STARTPTS+{demo['start']:.2f}/TB[d];[0:v][d]overlay={demo['x']}:{demo['y']}:eof_action=pass:enable='between(t,{demo['start']:.2f},{demo['end']:.2f})'[v]",
                    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
                    "-movflags", "+faststart", str(D.parent / "media" / "anticipate-demo-3min.mp4")], check=True)
    print("done", round(TOTAL, 1), "s", demo)
