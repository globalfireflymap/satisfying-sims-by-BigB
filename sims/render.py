"""Render one video spec to an MP4: simulate -> synthesise audio -> draw frames -> ffmpeg."""
from __future__ import annotations

import os
import random
import subprocess
import tempfile
import time
import wave

import numpy as np

from . import audio
from .draw import Stage
from .scenes import SCENES
from .theory import PALETTES

FORMATS = {"short": (1080, 1920), "wide": (1920, 1080)}


def simulate_spec(spec: dict, cfg: dict, fps: int, fmt: str | None = None, verbose: bool = True):
    """Run physics until a seed gives a duration inside the configured window."""
    W, H = FORMATS[fmt or cfg.get("format", "wide")]
    lo, hi = cfg.get("target_seconds", [20, 60])
    cls = SCENES[spec["scene"]]
    bias = 0
    last = None
    for attempt in range(14):
        seed = int(spec.get("seed", 1)) + attempt * 7919
        scene = cls(spec, cfg, W, H, fps, seed, bias)
        ok = scene.simulate()
        dur = scene.duration if ok else 999
        last = (attempt, seed, dur)
        if verbose:
            print(f"  sim attempt {attempt}: seed={seed} bias={bias:+d} duration={dur:.1f}s ok={ok}")
        if ok and lo <= dur <= hi:
            scene.seed_used = seed
            return scene
        bias = 1 if (ok and dur < lo) else -1  # too short -> make it longer, else shorter
        bias = max(-3, min(3, bias * (1 + attempt // 4)))
    raise RuntimeError(f"Could not produce a {lo}-{hi}s video for {spec['scene']} (last={last})")


def plan_rounds(spec: dict, cfg: dict, fps: int, fmt: str | None = None, verbose: bool = True) -> list:
    """Long-form: chain rounds of the scene (new seed each) until the video is inside
    `target_minutes`. Without `target_minutes` this is a single-round Short."""
    mins = cfg.get("target_minutes")
    if not mins:
        return [simulate_spec(spec, cfg, fps, fmt, verbose)]
    lo, hi = float(mins[0]) * 60, float(mins[1]) * 60
    hi = min(hi, 14.9 * 60)  # >15:00 needs a verified YouTube account; stay safely under
    rounds: list = []
    total, k, misses = 0.0, 0, 0
    base_seed = int(spec.get("seed", 1))
    order = scene_order(cfg, spec["scene"], spec.get("scenes"))
    mode = spec.get("scene_mode", "single")
    pick = random.Random(base_seed)
    while total < lo:
        if k > 400 or misses > 20:
            raise RuntimeError(f"Could not fill {lo/60:.0f}-{hi/60:.0f} min with {spec['scene']} rounds")
        sub = dict(spec, seed=base_seed + 104729 * k)
        if mode == "all":        # every scene, one after another, starting with the chosen one
            sub["scene"] = order[len(rounds) % len(order)]
        elif mode == "random":   # a random scene each round (never the same twice in a row)
            prev = rounds[-1].spec["scene"] if rounds else None
            sub["scene"] = spec["scene"] if not rounds else pick.choice([s for s in order if s != prev] or order)
        if rounds:
            sub["hook"] = ""  # hook line only on the opening round
        k += 1
        sc = simulate_spec(sub, cfg, fps, fmt, verbose=False)
        if total + sc.duration > hi:
            misses += 1
            continue
        sc.start_t = total
        rounds.append(sc)
        total += sc.duration
        if verbose:
            print(f"  round {len(rounds)}: seed={sc.seed_used} {sc.duration:.1f}s  total={total/60:.2f} min")
    for i, sc in enumerate(rounds):
        sc.round_label = f"Round {i + 1} / {len(rounds)}" if len(rounds) > 1 else ""
    return rounds


def scene_order(cfg: dict, first: str, only: list | None = None) -> list:
    """Scenes a mixed video may use, starting with `first`. `only` is the video's own list
    (`scenes` in the queue); without it every enabled scene is allowed."""
    order = [s for s in (only or cfg.get("enabled_scenes") or list(SCENES)) if s in SCENES]
    if only and not order:
        raise ValueError(f"None of this video's scenes exist: {only}")
    order = order or list(SCENES)
    if first in order:
        i = order.index(first)
        order = order[i:] + order[:i]
    else:
        order = [first] + order
    return order


def _round_stats(rounds: list) -> dict:
    if len(rounds) == 1 and not hasattr(rounds[0], "start_t"):
        return dict(rounds[0].stats)
    stats: dict = {"rounds": len(rounds), "minutes": int(round(sum(r.duration for r in rounds) / 60))}
    stats["scene_count"] = len({r.spec["scene"] for r in rounds})
    for key in ("bounces", "rings", "balls", "bricks", "pendulums", "strings", "dots", "points", "cells", "escapes",
                "merges", "tiles", "tiny", "lights", "gates", "keys", "rocks", "scores", "layers", "tests", "squares", "flips",
                "maze_cells"):
        vals = [r.stats[key] for r in rounds if key in r.stats]
        if vals:
            stats[key] = int(sum(vals))
    stats["chapters"] = [[round(r.start_t, 2), r.spec["scene"]] for r in rounds]
    return stats


def render_spec(spec: dict, cfg: dict, out_path: str, preview: bool = False, verbose: bool = True,
                single: bool = False) -> dict:
    fps = 30 if preview else int(cfg.get("fps", 30))
    fmt = cfg.get("format", "wide")
    W, H = FORMATS[fmt]
    scale = 0.4 if preview else 1.0
    pw, ph = int(round(W * scale / 2)) * 2, int(round(H * scale / 2)) * 2
    t0 = time.time()
    rcfg = {k: v for k, v in cfg.items() if not (single and k == "target_minutes")}
    rounds = plan_rounds(spec, rcfg, fps, fmt, verbose)
    duration = sum(r.duration for r in rounds)
    n_total = sum(len(r.frames) for r in rounds)
    if verbose:
        print(f"  simulated {len(rounds)} round(s), {n_total} frames ({duration/60:.2f} min)")

    sig = rounds[0].seed_used
    stats = _round_stats(rounds)
    tmp = tempfile.mkdtemp(prefix="sims_")
    wav_path = os.path.join(tmp, "audio.wav")
    with wave.open(wav_path, "wb") as w:  # streamed round by round: 15 min never sits in RAM at once
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(audio.SR)
        for sc in rounds:
            part = audio.render_audio(sc.events, sc.duration, spec.get("scale", "pentatonic_major"),
                                      spec.get("root", "C"), seed=sc.seed_used)
            w.writeframes((np.clip(part, -1, 1) * 32767).astype("<i2").tobytes())

    stage = Stage(W, H, pw, ph, PALETTES[spec.get("palette", "neon")], seed=sig)
    crf = "26" if preview else str(cfg.get("crf", 18))
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{pw}x{ph}", "-r", str(fps), "-i", "-",
        "-i", wav_path,
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-g", str(fps * 2),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-movflags", "+faststart", "-shortest", out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    done = 0
    try:
        for ri, sc in enumerate(rounds):
            for i in range(len(sc.frames)):
                sc.draw(stage, i)
                proc.stdin.write(stage.frame_bytes())
            done += len(sc.frames)
            rounds[ri] = None  # free that round's frames as we go
            if verbose and len(rounds) > 1:
                print(f"  drawn round {ri + 1}/{len(rounds)} ({done}/{n_total} frames, {time.time() - t0:.0f}s)")
        proc.stdin.close()
        rc = proc.wait()
    except BrokenPipeError:
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {rc}")
    info = {
        "duration": round(duration, 2), "fps": fps, "size": f"{pw}x{ph}",
        "seed_used": sig, "stats": stats, "render_seconds": round(time.time() - t0, 1),
        "file_mb": round(os.path.getsize(out_path) / 1e6, 2),
    }
    if verbose:
        print(f"  rendered {out_path}: {info}")
    return info
