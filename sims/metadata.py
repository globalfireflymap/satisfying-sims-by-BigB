"""Titles / descriptions / tags built from the REAL stats of each render.

Because the numbers come from the simulation (bounces, rings, winner...), every
title and description is genuinely different and truthful - no clickbait lies.
"""
from __future__ import annotations

import random

TITLES = {
    "grow_ball": [
        "This Ball Grows With Every Bounce ({bounces} Bounces)",
        "{bounces} Bounces To Fill The Circle",
        "Will It Fit? The Ball Keeps Growing...",
        "Every Bounce Makes It Bigger (Satisfying Sound)",
        "It Took {bounces} Bounces To Fill The Ring",
    ],
    "ring_escape": [
        "Can The Ball Escape {rings} Rings?",
        "Ball vs {rings} Spinning Rings (Satisfying Escape)",
        "Breaking Out Of {rings} Rings, One Gap At A Time",
        "{rings} Rings, One Ball, One Way Out",
        "Escaping {rings} Rings Took {escape_seconds} Seconds",
    ],
    "ball_multiply": ["Every Bounce Adds A Ball ({balls} Balls)", "1 Ball Becomes {balls} Balls"],
    "brick_break": ["No Paddle, Just Physics: {bricks} Bricks", "One Ball vs {bricks} Bricks"],
    "pendulum_wave": ["{pendulums} Pendulums Fall Back Into Sync", "Watch {pendulums} Pendulums Make Waves"],
    "plinko": ["{balls} Balls Through {rows} Rows Of Pegs", "Watch The Bell Curve Build Itself"],
    "string_art": ["Every Bounce Ties A String ({strings} Strings)", "A Ball Draws String Art"],
    "polyrhythm": ["{lanes} Balls, One Perfect Landing", "Watch This Polyrhythm Line Up"],
    "polygon_countdown": ["{sides} Sides To Zero", "Every Few Bounces It Loses A Side"],
    "dot_eater": ["A Hungry Ball Eats {dots} Dots", "It Grows With Every Dot"],
    "laser_star": ["A Laser Draws A {points}-Point Star", "{points} Reflections, One Star"],
    "lissajous": ["A {ratio} Lissajous Curve Draws Itself", "Watch Math Draw Itself"],
    "paint_fill": ["Bouncing Balls Paint {cells} Squares", "Paint Every Square"],
    "escape_split": ["Every Escape Releases Two More Balls", "{escapes} Escapes Through One Gap"],
    "battle_royale": [
        "{balls} Balls, Only One Survives",
        "Last Ball Standing: {balls}-Ball Battle Royale",
        "Ball #{winner} Wins a {balls}-Ball Battle (Satisfying)",
        "{balls} Balls Enter. One Leaves.",
    ],
}

# Long-form (12-15 min compilations of many rounds). Numbers are the real totals.
TITLES_LONG = {
    "grow_ball": [
        "{rounds} Balls Grow Until They Fill The Circle | {minutes} Min Satisfying ASMR",
        "{bounces} Bounces Of Pure Satisfaction ({minutes} Minutes Of Growing Balls)",
        "Every Bounce Makes It Bigger: {rounds} Rounds, {minutes} Minutes Of Relaxing Sounds",
        "Will It Fit? x{rounds} | {minutes} Min Oddly Satisfying Simulation",
    ],
    "ring_escape": [
        "A Ball Escapes {rings} Spinning Rings | {minutes} Min Satisfying Simulation",
        "{rounds} Ring Escapes In A Row ({minutes} Minutes, Relaxing Sounds)",
        "Find The Gap: {rounds} Rounds Of Ring Escape | {minutes} Min ASMR",
    ],
    "battle_royale": [
        "{rounds} Battle Royales, {rounds} Winners | {minutes} Min Satisfying Collisions",
        "Last Ball Standing x{rounds} ({minutes} Minutes Of Oddly Satisfying Physics)",
        "{balls} Balls Fight In {rounds} Rounds | {minutes} Min Relaxing Simulation",
    ],
    "ball_multiply": [
        "Every Bounce Adds A Ball: {rounds} Rounds, {balls} Balls | {minutes} Min",
        "1 Ball Becomes Many x{rounds} ({minutes} Minutes Of Satisfying Bounces)",
    ],
    "brick_break": [
        "A Ball Smashes {bricks} Bricks With No Paddle | {minutes} Min Satisfying",
        "{rounds} Walls Of Bricks, One Ball ({minutes} Minutes Of Relaxing Sounds)",
    ],
    "pendulum_wave": [
        "Pendulums Fall In And Out Of Sync {rounds} Times | {minutes} Min Relaxing ASMR",
        "Pendulum Waves x{rounds}: Watch Them Line Up ({minutes} Minutes)",
    ],
    "plinko": [
        "{balls} Balls Drop Through The Pegs | {minutes} Min Satisfying Plinko",
        "Watch The Bell Curve Build Itself x{rounds} ({minutes} Minutes)",
    ],
    "string_art": [
        "Every Bounce Ties A String: {rounds} Pieces Of String Art | {minutes} Min",
        "A Bouncing Ball Draws {strings} Strings ({minutes} Minutes Of Satisfying Art)",
    ],
    "polyrhythm": [
        "Bouncing Polyrhythm: They All Land Together x{rounds} | {minutes} Min",
        "Out Of Sync, Then Perfect: {rounds} Polyrhythms ({minutes} Minutes)",
    ],
    "polygon_countdown": [
        "Every Few Bounces The Shape Loses A Side | {minutes} Min Satisfying",
        "Octagon To Triangle To Nothing x{rounds} ({minutes} Minutes Of Relaxing Physics)",
    ],
    "dot_eater": [
        "A Hungry Ball Eats {dots} Dots | {minutes} Min Satisfying Simulation",
        "It Grows With Every Dot x{rounds} ({minutes} Minutes Of Relaxing Sounds)",
    ],
    "laser_star": [
        "A Laser Bounces Around A Circle And Draws A Star x{rounds} | {minutes} Min",
        "{points} Reflections, One Perfect Star ({minutes} Minutes Of Satisfying Light)",
    ],
    "lissajous": [
        "{rounds} Lissajous Curves Draw Themselves | {minutes} Min Relaxing ASMR",
        "Watch Math Draw Itself: {rounds} Lissajous Figures ({minutes} Minutes)",
    ],
    "paint_fill": [
        "Bouncing Balls Paint {cells} Squares | {minutes} Min Satisfying",
        "Paint Every Square x{rounds} ({minutes} Minutes Of Oddly Satisfying Color)",
    ],
    "escape_split": [
        "Every Ball That Escapes Releases Two More | {minutes} Min Satisfying",
        "{escapes} Escapes Through One Spinning Gap ({minutes} Minutes Of Chaos)",
    ],
    "mix": [
        "{rounds} Satisfying Simulations In One Video | {minutes} Min Compilation",
        "{scene_count} Kinds Of Oddly Satisfying Physics, {rounds} Rounds | {minutes} Min",
        "The Most Satisfying {minutes} Minutes: {rounds} Physics Simulations",
    ],
}

LEADS = {
    "grow_ball": [
        "One ball, one circle. The ball grows a little with every bounce until there is no room left.",
        "Watch the ball swell on every hit and race to fill the circle.",
    ],
    "ring_escape": [
        "A ball is trapped inside spinning rings. It can only leave when a gap lines up.",
        "Ring after ring, the ball hunts for the gap and breaks free.",
    ],
    "battle_royale": [
        "Every collision costs HP. The arena shrinks as balls are knocked out.",
        "A tiny battle royale: bounce, collide, survive.",
    ],
    "ball_multiply": ["One ball bounces in a circle, and every bounce releases one more ball."],
    "brick_break": ["No paddle, no player: one ball bounces around a box until every brick is gone."],
    "pendulum_wave": ["Pendulums of different lengths swing out of step, make waves, and fall back into sync."],
    "plinko": ["Balls drop through a triangle of pegs and slowly build a bell curve in the bins."],
    "string_art": ["A ball bounces in a circle and every bounce ties a new string to it, until it has drawn a piece of string art."],
    "polyrhythm": ["Balls bounce in lanes at slightly different speeds. The rhythm drifts apart, then they all land together."],
    "polygon_countdown": ["A ball bounces inside a spinning shape. Every few bounces the shape loses a side, until the triangle shatters."],
    "dot_eater": ["A hungry ball hunts every dot in the circle and grows with each one it eats."],
    "laser_star": ["A laser bounces around a circle. Every reflection adds a line, until the path closes into a star."],
    "lissajous": ["A glowing pen draws a Lissajous curve, two simple waves at different speeds, until the loop closes."],
    "paint_fill": ["Coloured balls bounce around a grid and paint every square they touch until nothing is left bare."],
    "escape_split": ["Balls bounce inside a ring with a spinning gap. Every ball that gets out releases two more."],
    "mix": ["A long mix of different satisfying physics simulations, one round after another."],
}

TAGS = ["satisfying", "oddly satisfying", "asmr", "physics simulation", "bouncing ball",
        "relaxing", "satisfying sounds", "python", "2d simulation", "calming"]

SCENE_LABEL = {
    "grow_ball": "Growing Ball", "ring_escape": "Ring Escape", "battle_royale": "Battle Royale",
    "ball_multiply": "Ball Multiply", "brick_break": "Brick Break", "pendulum_wave": "Pendulum Wave",
    "plinko": "Plinko", "string_art": "String Art", "polyrhythm": "Polyrhythm",
    "polygon_countdown": "Polygon Countdown", "dot_eater": "Dot Eater", "laser_star": "Laser Star",
    "lissajous": "Lissajous", "paint_fill": "Paint Fill", "escape_split": "Escape Split",
}

SCALE_LABEL = {
    "pentatonic_major": "major pentatonic", "pentatonic_minor": "minor pentatonic",
    "major": "major", "dorian": "dorian", "lydian": "lydian",
}


def build(spec: dict, stats: dict, cfg: dict) -> dict:
    rnd = random.Random(spec.get("id", "x"))
    scene = spec["scene"]
    fmt = dict(stats)
    long_form = "rounds" in fmt
    mixed = long_form and fmt.get("scene_count", 1) > 1
    if mixed:
        scene = "mix"
    pool = TITLES_LONG[scene] if long_form else TITLES[scene]
    title = (spec.get("title") or "").strip() or rnd.choice(pool).format(**fmt)
    title = title[:100]
    scale = SCALE_LABEL.get(spec.get("scale", "pentatonic_major"), "pentatonic")
    tags = ["#satisfying", "#simulation"] + (["#shorts"] if cfg.get("format", "wide") == "short" else ["#asmr"])
    lines = [
        rnd.choice(LEADS[scene]),
        "",
        f"Every sound is generated by the simulation itself: each collision plays a note "
        f"from the {scale} scale in the key of {spec.get('root', 'C')}.",
        "",
        "Made with custom Python physics. Original audio - no samples, no licensed music.",
        "",
    ]
    chapters = fmt.get("chapters") or []
    if long_form and len(chapters) >= 3:  # YouTube chapters: first at 0:00, >= 3 of them, each >= 10 s
        lines.append("Rounds:")
        for i, ch in enumerate(chapters):
            st, name = (ch[0], ch[1]) if isinstance(ch, (list, tuple)) else (ch, "")
            st = int(st)
            label = f" - {SCENE_LABEL.get(name, name)}" if mixed and name else ""
            lines.append(f"{st // 60}:{st % 60:02d} Round {i + 1}{label}")
        lines.append("")
    lines.append(" ".join(tags))
    extra = [t for t in rnd.sample(TAGS, 7)]
    return {"title": title, "description": "\n".join(lines), "tags": extra}
