"""Render one video spec to an MP4: simulate -> synthesise audio -> draw frames -> ffmpeg."""
from __future__ import annotations

import os
import random
import re
import subprocess
import tempfile
import time
import wave

import numpy as np

from . import audio, nature
from .draw import Stage
from .scenes import SCENES
from .planner import HOOKS
from .theory import PALETTES

FORMATS = {"short": (1080, 1920), "wide": (1920, 1080)}
SHORT_MAX = 175.0  # YouTube treats vertical videos up to 3 minutes as Shorts; stay safely under
MAX_REPS = 10


def fresh_look(sub: dict, spec: dict, k: int) -> dict:
    """Round k > 0 of a video: other colours and another opening line, so no two rounds look the same."""
    if k:
        rest = [p for p in PALETTES if p != spec.get("palette", "neon")]
        random.Random(int(spec.get("seed", 1))).shuffle(rest)
        sub["palette"] = rest[(k - 1) % len(rest)]
        if spec.get("hook"):  # a video without a hook stays without one
            lines = [h for h in HOOKS[sub["scene"]] if h != spec["hook"]] or [spec["hook"]]
            sub["hook"] = lines[(k - 1) % len(lines)]
    return sub


def plan_short(spec: dict, cfg: dict, fps: int, verbose: bool = True) -> list:
    """A vertical Short with exactly `reps` rounds of one scene, each with its own seed, in under 3 minutes."""
    reps = max(1, min(MAX_REPS, int(spec.get("reps") or 1)))
    room = min(45.0, SHORT_MAX / reps)
    W, H = FORMATS["short"]
    rounds, seed = [], int(spec.get("seed", 1))
    for k in range(reps):
        best = None
        for attempt in range(8):
            s = seed + 104729 * k + 7919 * attempt
            sub = fresh_look(dict(spec, seed=s), spec, k)
            sc = SCENES[spec["scene"]](sub, cfg, W, H, fps, s, (0, -1, -2, -3)[min(3, attempt // 2)])
            if not sc.simulate() or sc.duration < 8:
                continue
            sc.seed_used = s
            if best is None or sc.duration < best.duration:
                best = sc
            if best.duration <= room:
                break
        if best is None:
            raise RuntimeError(f"Could not simulate {spec['scene']} for a Short")
        rounds.append(best)
    speed = max(1.0, sum(r.duration for r in rounds) / SHORT_MAX)
    start = 0.0
    for k, sc in enumerate(rounds):
        sc.speed, sc.start_t = speed, start
        sc.round_label = f"{k + 1} / {reps}" if reps > 1 else ""
        start += sc.duration
    if verbose:
        print(f"  Short: {reps} rep(s) of {spec['scene']}, {start:.1f}s, playback x{speed:.2f}")
    return rounds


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
        fresh_look(sub, spec, len(rounds))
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


def loudness(wav: str) -> float:
    """Integrated loudness (LUFS) of a sound file."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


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
    fmt = spec.get("format") or cfg.get("format", "wide")
    short = spec.get("format") == "short"  # asked for as a Short, with a number of reps
    W, H = FORMATS[fmt]
    scale = 0.4 if preview else 1.0
    pw, ph = int(round(W * scale / 2)) * 2, int(round(H * scale / 2)) * 2
    t0 = time.time()
    rcfg = {k: v for k, v in cfg.items() if not (single and k == "target_minutes")}
    rounds = plan_short(spec, rcfg, fps, verbose) if short else plan_rounds(spec, rcfg, fps, fmt, verbose)
    duration = sum(r.duration for r in rounds)
    n_total = sum(r.n_drawn for r in rounds)
    if verbose:
        print(f"  simulated {len(rounds)} round(s), {n_total} frames ({duration/60:.2f} min)")

    sig = rounds[0].seed_used
    stats = dict(rounds[0].stats, reps=len(rounds)) if short else _round_stats(rounds)
    ambience = nature.Ambience(nature.place_for(rounds[0].spec["scene"], sig), sig)
    at = 0
    tmp = tempfile.mkdtemp(prefix="sims_")
    wav_path = os.path.join(tmp, "audio.wav")
    with wave.open(wav_path, "wb") as w:  # streamed round by round: 15 min never sits in RAM at once
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(audio.SR)
        for sc in rounds:
            events = [dict(e, t=e["t"] / sc.speed) for e in sc.events]
            part = nature.render_round(events, sc.duration, spec.get("scale", "pentatonic_major"),
                                       spec.get("root", "C"), sc.spec["scene"], seed=sc.seed_used)
            part = part + ambience.part(at, len(part))  # one place for the whole video, no seam between rounds
            at += len(part)
            w.writeframes((np.clip(part, -1, 1) * 32767).astype("<i2").tobytes())

    gain = -16 - loudness(wav_path)  # one fixed gain: quiet moments stay quiet instead of being pumped up
    crf = "26" if preview else str(cfg.get("crf", 18))
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{pw}x{ph}", "-r", str(fps), "-i", "-",
        "-i", wav_path,
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-g", str(fps * 2),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-af", f"volume={gain:.2f}dB,alimiter=limit=0.8:level=false",
        "-movflags", "+faststart", "-shortest", out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    done = 0
    try:
        for ri, sc in enumerate(rounds):
            stage = Stage(W, H, pw, ph, PALETTES[sc.spec.get("palette", "neon")], seed=sc.seed_used)
            blink = int(0.2 * fps)
            for j in range(sc.n_drawn):
                sc.draw(stage, min(len(sc.frames) - 1, int(j * sc.speed)))
                dark = max(1 - j / blink if ri else 0, 1 - (sc.n_drawn - 1 - j) / blink if ri < len(rounds) - 1 else 0)
                if dark > 0:  # quick dip between rounds
                    stage.ctx.set_source_rgba(0, 0, 0, dark)
                    stage.ctx.paint()
                proc.stdin.write(stage.frame_bytes())
            done += sc.n_drawn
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
