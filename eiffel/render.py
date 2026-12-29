"""Simulate, draw on every core, add sound, join.

python -m eiffel --out out/eiffel.mp4 [--preview] [--stills 5,30,...]"""
from __future__ import annotations

import argparse
import multiprocessing as mp
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from sims.audio import write_wav

from . import sound
from .film import Film
from .physics import World

COLOUR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
_film = None


def _init(sim, scale):
    global _film
    _film = Film(sim, scale)


def _piece(task):
    a, b, fps, quality, path = task
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{_film.pw}x{_film.ph}", "-r", str(fps), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264",
                          *quality, "-g", str(fps * 2), "-threads", "1", *COLOUR, "-f", "mpegts", path],
                         stdin=subprocess.PIPE)
    for f in range(a, b):
        p.stdin.write(_film.frame(f))
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
    return b - a


def loudness(wav):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/eiffel.mp4")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--preview", action="store_true", help="small, 30 fps")
    ap.add_argument("--stills", help="comma-separated seconds: write PNGs instead of a video")
    a = ap.parse_args()
    fps, scale = (30, .4) if a.preview else (a.fps, 1.0)
    quality = ["-preset", "veryfast", "-crf", "25"] if a.preview else ["-preset", "medium", "-crf", "17"]
    start = time.time()
    sim = World(fps).run()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        film = Film(sim, scale)
        for s in a.stills.split(","):
            film.frame(min(sim["frames"] - 1, round(float(s) * fps)))
            film.surface.write_to_png(f"{Path(a.out).with_suffix('')}-{float(s):06.1f}.png")
        return
    with tempfile.TemporaryDirectory(prefix="eiffel_", ignore_cleanup_errors=True) as tmp:
        step = fps * 4
        tasks = [(f, min(sim["frames"], f + step), fps, quality, str(Path(tmp) / f"{f:06d}.ts"))
                 for f in range(0, sim["frames"], step)]
        cores = os.cpu_count() or 2
        done = 0
        with mp.Pool(cores if os.environ.get("CI") else max(1, cores - 2), _init, (sim, scale)) as pool:
            for k, n in enumerate(pool.imap_unordered(_piece, tasks)):
                done += n
                if k % 8 == 0 or done == sim["frames"]:
                    print(f"  {done}/{sim['frames']} frames, {time.time() - start:.0f} s", flush=True)
        wav = str(Path(tmp) / "a.wav")
        write_wav(wav, sound.render(sim))
        gain = -15 - loudness(wav)                      # one fixed gain, so quiet moments stay quiet
        listing = Path(tmp) / "list.txt"
        listing.write_text("".join(f"file '{Path(t[4]).name}'\n" for t in tasks))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(listing), "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"volume={gain:.2f}dB,alimiter=limit=0.72:level=false",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{sim['frames'] / fps:.4f}",
                        "-movflags", "+faststart", a.out], check=True)
    print(f"  saved {a.out} ({os.path.getsize(a.out) / 1e6:.0f} MB) after {time.time() - start:.0f} s")

