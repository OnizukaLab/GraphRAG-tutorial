"""Render scene.html to a silent MP4 (needs: pip install playwright, Microsoft Edge, ffmpeg).
    python render.py OUT.mp4            whole video
    python render.py --stills DIR t1 t2 ...   single frames
"""
import base64, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).parent / "scene.html").resolve().as_uri()
FPS, END, WORKERS = 60, 71.4, 6


def shots(jobs):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        pg.goto(PAGE)
        for t, out in jobs:
            Path(out).write_bytes(base64.b64decode(pg.evaluate("t=>shot(t)", t).split(",")[1]))
        b.close()


if __name__ == "__main__":
    if sys.argv[1] == "--stills":
        shots([(float(t), f"{sys.argv[2]}/still_{k:02}.jpg") for k, t in enumerate(sys.argv[3:])])
    else:
        with tempfile.TemporaryDirectory() as d:
            jobs = [(k / FPS, f"{d}/{k:05}.jpg") for k in range(round(END * FPS))]
            with ProcessPoolExecutor(WORKERS) as ex:
                list(ex.map(shots, [jobs[w::WORKERS] for w in range(WORKERS)]))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{d}/%05d.jpg", "-c:v", "libx264",
                            "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", sys.argv[1]], check=True)
