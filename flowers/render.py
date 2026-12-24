"""Rounds -> MP4. Each CPU core draws and encodes its own pieces, which are joined at the end."""
from __future__ import annotations

import multiprocessing as mp
import os
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from sims import audio

from .film import Film
from .pad import mix

COLOUR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
_job, _film = None, (None, None)


def _init(job):
    global _job
    _job = job


def _piece(task):
    """Draw frames a..b of one round into its own small video file."""
    global _film
    number, a, b, path = task
    rounds, infos, fps, scale, quality = _job
    if _film[0] != number:
        _film = number, Film(rounds[number], infos[number], scale)
    film = _film[1]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{film.pw}x{film.ph}", "-r", str(fps), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", *quality,
                          "-profile:v", "high", "-g", str(fps * 2), "-threads", "1", *COLOUR, "-f", "mpegts", path], stdin=subprocess.PIPE)
    try:
        for i in range(a, b):
            p.stdin.write(film.frame(i / fps).get_data())
        p.stdin.close()
    except (BrokenPipeError, OSError):
        pass
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on round {number + 1}")
    return b - a


def workers():
    n = os.cpu_count() or 2
    return n if os.environ.get("CI") else max(1, n - 2)   # leave a personal computer usable


def render(rounds, infos, out, fps, preview=False, log=print):
    start, long = time.time(), infos[0]["mode"] == "long"
    quality = ["-preset", "veryfast", "-crf", "26"] if preview else \
        ["-preset", "medium", "-crf", "17"] if long else ["-preset", "slow", "-crf", "14"]
    with tempfile.TemporaryDirectory(prefix="flowers_", ignore_cleanup_errors=True) as tmp:
        tasks = []
        for k, r in enumerate(rounds):
            n = round(r.total * fps)
            for a in range(0, n, fps * 6):
                tasks.append((k, a, min(n, a + fps * 6), str(Path(tmp) / f"{len(tasks):05d}.ts")))
        frames, done = sum(t[2] - t[1] for t in tasks), 0
        with mp.Pool(min(workers(), len(tasks)), _init, ((rounds, infos, fps, .4 if preview else 1.0, quality),)) as pool:
            for k, n in enumerate(pool.imap_unordered(_piece, tasks)):
                done += n
                if k % 10 == 0 or done == frames:
                    log(f"  {done}/{frames} frames, {time.time() - start:.0f} s")
        wav = str(Path(tmp) / "audio.wav")
        with wave.open(wav, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(audio.SR)
            for r, info in zip(rounds, infos):   # one round at a time keeps memory low
                film = Film(r, info, .1)
                part = audio.render_audio(film.sound(), r.total, film.kind.SCALE, film.kind.ROOT, seed=3)
                if info.get("pad", True):
                    part = mix(part, r.total, film.kind.SCALE, film.kind.ROOT, r.end, loop=not long)
                w.writeframes((np.clip(part, -1, 1) * 32767).astype("<i2").tobytes())
        listing = Path(tmp) / "list.txt"
        listing.write_text("".join(f"file '{Path(t[3]).name}'\n" for t in tasks))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(listing), "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{frames / fps:.4f}",
                        "-movflags", "+faststart", str(out)], check=True)
    log(f"  saved {out} ({os.path.getsize(out) / 1e6:.0f} MB) after {time.time() - start:.0f} s")
