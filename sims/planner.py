"""Auto-plan the queue with enforced variety (scene, palette, key, scale, melody, hook).

Variety is not decoration: YouTube's "inauthentic content" policy targets channels
whose videos look templated. The planner never repeats the same scene more than
twice in a row, rotates palettes and keys, and gives every video a different
hook line and melody seed. You should still edit hooks / add new scenes by hand.
"""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone

from .scenes import SCENES
from .theory import PALETTES, ROOTS, SCALES

HOOKS = {
    "grow_ball": [
        "Will it fit in the circle?", "It gets bigger every bounce", "Watch the last 5 seconds",
        "How many bounces to fill it?", "Wait for the last note", "Can you guess the final bounce count?",
    ],
    "ring_escape": [
        "Can the ball escape every ring?", "Find the gap", "Watch the gaps line up",
        "One way out", "Will it make it out?", "Count the rings",
    ],
    "battle_royale": [
        "Only one ball survives", "Pick your winner", "Who is the last ball standing?",
        "Every hit costs HP", "The arena keeps shrinking", "Bet on a number",
    ],
    "ball_multiply": ["Every bounce adds a ball", "How many balls at the end?", "1 ball becomes many"],
    "brick_break": ["No paddle needed", "Which brick goes last?", "Watch it clear the wall"],
    "pendulum_wave": ["Wait for them to line up", "Watch the waves form", "They all meet again"],
    "plinko": ["Where will it land?", "Watch the bell curve grow", "Pick a bin"],
    "string_art": ["Every bounce ties a string", "Watch the art appear", "Wait for the last string"],
    "polyrhythm": ["Wait for them to land together", "Listen to the rhythm", "They all meet again"],
    "polygon_countdown": ["It loses a side every few bounces", "Watch it shatter", "Count the sides"],
    "dot_eater": ["It grows with every dot", "Which dot is last?", "Feed the ball"],
    "laser_star": ["Watch the star appear", "Count the reflections", "Wait for the last line"],
    "lissajous": ["Math drawing itself", "Watch the loop close", "Guess the shape"],
    "paint_fill": ["Which colour wins?", "Paint every square", "Watch the last square"],
    "escape_split": ["Every escape makes two more", "Find the gap", "It gets crazy fast"],
}


def _recent(items, key, k):
    return [i.get(key) for i in items[-k:]]


def plan(queue_items: list, history: list, cfg: dict, n: int = 7, seed: int | None = None) -> list:
    rng = random.Random(seed)
    context = [x for x in history] + [x for x in queue_items]
    new: list = []
    scenes = [s for s in SCENES if s in (cfg.get("enabled_scenes") or list(SCENES))]
    for _ in range(n):
        ctx = context + new
        last_scenes = _recent(ctx, "scene", 2)
        choices = [s for s in scenes if not (len(last_scenes) == 2 and last_scenes[0] == last_scenes[1] == s)]
        # prefer the scene used least in the last 6 videos
        recent6 = _recent(ctx, "scene", 6)
        choices.sort(key=lambda s: (recent6.count(s), rng.random()))
        scene = choices[0]
        palettes = [p for p in PALETTES if p not in _recent(ctx, "palette", 2)]
        roots = [r for r in ROOTS if r not in _recent(ctx, "root", 2)]
        scales = [s for s in SCALES if s not in _recent(ctx, "scale", 1)]
        hooks = [h for h in HOOKS[scene] if h not in _recent(ctx, "hook", 6)] or HOOKS[scene]
        new.append({
            "id": datetime.now(timezone.utc).strftime("%Y%m%d") + "-" + uuid.UUID(int=rng.getrandbits(128)).hex[:5],
            "scene": scene,
            "seed": rng.randint(1, 999999),
            "palette": rng.choice(palettes),
            "scale": rng.choice(scales),
            "root": rng.choice(roots),
            "hook": rng.choice(hooks),
            "title": "",
            "params": {},
            "scene_mode": "single",
            "status": "queued",
            "notes": "",
        })
    return new
