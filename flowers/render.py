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

from sims import audio, nature
from sims.render import loudness

from .film import Film
from .pad import mix

COLOUR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
_job, _film = None, (None, None)
# What each flower's notes are made of, and where it grows
SOUND = {"jasmine": ("kalimba", "forest"), "rose": ("kalimba", "brook"), "sunflower": ("wood", "forest"),
         "lotus": ("drop", "brook"), "cherry_blossom": ("kalimba", "forest"), "lavender": ("glass", "forest"),
         "tulip": ("wood", "brook"), "dahlia": ("kalimba", "rain"), "orchid": ("drop", "rain"), "hibiscus": ("wood", "ocean")}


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


def write_sound(rounds, infos, path):
    """Notes, chords and one nature background for the whole video, written round by round to keep memory low."""
    long, at = infos[0]["mode"] == "long", 0
    place = nature.Ambience(SOUND[infos[0]["flower"]][1], rounds[0].seed)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(audio.SR)
        for r, info in zip(rounds, infos):
            film = Film(r, info, .1)
            scale, root = film.kind.SCALE, film.kind.ROOT
            part = nature.render_round(film.sound(), r.total, scale, root, "", 3, kind=SOUND[info["flower"]][0])
            if info.get("pad", True):
                part = mix(part, r.total, scale, root, r.end, loop=not long)
            part = part + (place.part(at, len(part)) if long else place.circle(len(part)))
            at += len(part)
            w.writeframes((np.clip(part, -1, 1) * 32767).astype("<i2").tobytes())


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
        write_sound(rounds, infos, wav)
        gain = -16 - loudness(wav)               # one fixed gain: quiet moments stay quiet
        listing = Path(tmp) / "list.txt"
        listing.write_text("".join(f"file '{Path(t[3]).name}'\n" for t in tasks))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(listing), "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.8:level=false",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{frames / fps:.4f}",
                        "-movflags", "+faststart", str(out)], check=True)
    log(f"  saved {out} ({os.path.getsize(out) / 1e6:.0f} MB) after {time.time() - start:.0f} s")
