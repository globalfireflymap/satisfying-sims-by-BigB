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
        "How many bounces to fill it?", "It grows with every bounce", "Wait for the last note", "Can you guess the final bounce count?",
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
    "flytrap": [
        "One goes in, many come out",
        "Do not feed the flytrap",
        "It eats, then it erupts",
        "How many bites to fill the ring?",
    ],
    "magnets": ["2 magnets vs 1,000 balls", "Red or blue?", "Which magnet is stronger?", "Pick your magnet"],
    "merge_rainbow": [
        "Merge into the rainbow ball",
        "Two equal balls become one",
        "Wait for the rainbow",
        "Can it reach size 9?",
    ],
    "glass_core": [
        "Rainbow glass vs the hard core",
        "Every tile takes two hits",
        "How long will the core last?",
        "Break the glass, reach the core",
    ],
    "giant_vs_tiny": [
        "1 giant vs 3,000 tiny",
        "Who are you betting on?",
        "Can the tiny ones win?",
        "The giant is shrinking",
    ],
    "vortex_lights": [
        "The vortex: catch all 9 lights",
        "Follow the comet",
        "9 lights, one comet",
        "Which light is last?",
    ],
    "three_gates": [
        "Three gates to the portal",
        "Light every key",
        "Can it reach the portal?",
        "Every gate needs more keys",
    ],
    "river_pebbles": [
        "Why are river pebbles round?",
        "Watch the corners disappear",
        "Sharp rocks go in...",
        "Which one is round first?",
    ],
    "shrinking_hoop": [
        "The shrinking hoop",
        "Every basket makes it smaller",
        "Will it still fit?",
        "Wait for the last shot",
    ],
    "saw_obsidian": [
        "Can the saw cut the rainbow obsidian?",
        "7 layers, each one harder",
        "Will the blade survive?",
        "Watch the blade wear down",
    ],
    "unbreakable_metal": [
        "The unbreakable metal?",
        "What can break it?",
        "Wood, glass, ruby... diamond?",
        "Wait for the diamond",
    ],
    "pearl_peel": [
        "What's inside the pearl?",
        "Peel every layer",
        "Guess what is hidden inside",
        "Something is in there",
    ],
    "squared_square": [
        "21 squares, all different",
        "Will they all fit?",
        "No two are the same size",
        "Wait for the last piece",
    ],
    "lava_ice": ["Lava vs ice", "Pick a side", "Who owns more at zero?", "Fire or frost?"],
    "water_maze": ["Rainbow water maze", "Can water solve a maze?", "Watch every dead end fill", "Which way is out?"],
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
