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
    "flytrap": [
        "This Flytrap Turns Every Ball Into {multiplier} More",
        "{bites} Bites Until The Ring Is Full ({balls} Balls)",
    ],
    "magnets": ["{red} vs {blue}: Two Magnets Split {balls} Balls", "Two Magnets Fight Over {balls} Steel Balls"],
    "merge_rainbow": ["{merges} Merges To Make One Rainbow Ball", "Small Balls Merge Until They Turn Rainbow"],
    "glass_core": ["{tiles} Glass Tiles Guard One Hard Core", "Smashing {shells} Shells Of Rainbow Glass"],
    "giant_vs_tiny": ["{tiny} Tiny Balls Attack One Giant", "Can {tiny} Tiny Balls Beat A Giant?"],
    "vortex_lights": ["A Comet Hunts {lights} Lights In A Vortex", "{lights} Lights Caught In {seconds} Seconds"],
    "three_gates": ["{keys} Keys, {gates} Gates, One Portal", "The Ball Needs {keys} Keys To Reach The Portal"],
    "river_pebbles": [
        "How {rocks} Sharp Rocks Become Round Pebbles",
        "From {start_round}% To {end_round}% Round: River Rocks",
    ],
    "shrinking_hoop": ["{scores} Baskets Through A Hoop That Keeps Shrinking", "The Hoop Shrinks After Every Basket"],
    "saw_obsidian": ["Saw Blade vs {layers} Layers Of Rainbow Obsidian", "Each Rainbow Layer Is Harder To Cut"],
    "unbreakable_metal": ["{tests} Materials vs One Block Of Metal", "Wood, Glass, Ruby, Diamond: What Breaks The Metal?"],
    "pearl_peel": [
        "Peeling A Giant Pearl, {layers} Layers Deep",
        "Something Is Hidden Under {layers} Layers Of Pearl",
    ],
    "squared_square": [
        "{squares} Different Squares Make One Perfect Square",
        "The Smallest Perfect Squared Square ({squares} Pieces)",
    ],
    "lava_ice": ["Lava And Ice Fight Over {cells} Cells", "Lava Melts, Ice Freezes: {flips} Cells Flipped"],
    "water_maze": ["Rainbow Water Solves A {maze_cells}-Cell Maze", "Water Fills Every Dead End Of This Maze"],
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
    "flytrap": [
        "A Hungry Flytrap Turns A Few Balls Into {balls} | {minutes} Min Satisfying",
        "{rounds} Flytraps Fill Their Rings ({minutes} Minutes Of Relaxing Physics)",
    ],
    "magnets": [
        "Two Magnets Fight Over {balls} Steel Balls | {minutes} Min Satisfying",
        "Red vs Blue Magnet: {rounds} Rounds ({minutes} Minutes Of Relaxing Physics)",
    ],
    "merge_rainbow": [
        "{merges} Merges, {rounds} Rainbow Balls | {minutes} Min Satisfying",
        "Balls Merge Until They Turn Rainbow x{rounds} ({minutes} Minutes)",
    ],
    "glass_core": [
        "Smashing {tiles} Tiles Of Rainbow Glass | {minutes} Min Satisfying ASMR",
        "{rounds} Hard Cores Behind Rainbow Glass ({minutes} Minutes Of Relaxing Sounds)",
    ],
    "giant_vs_tiny": [
        "Giant vs Thousands Of Tiny Balls: {rounds} Battles | {minutes} Min Satisfying",
        "{tiny} Tiny Balls Attack {rounds} Giants ({minutes} Minutes)",
    ],
    "vortex_lights": [
        "A Comet Catches {lights} Lights In The Vortex | {minutes} Min Relaxing",
        "{rounds} Vortexes, {lights} Lights ({minutes} Minutes Of Calm)",
    ],
    "three_gates": [
        "{gates} Gates, {keys} Keys, {rounds} Portals | {minutes} Min Satisfying",
        "A Ball Unlocks Every Gate To The Portal x{rounds} ({minutes} Minutes)",
    ],
    "river_pebbles": [
        "{rocks} Sharp Rocks Become Round Pebbles | {minutes} Min Relaxing River",
        "How A River Rounds Its Rocks x{rounds} ({minutes} Minutes Of Calm)",
    ],
    "shrinking_hoop": [
        "{scores} Baskets Through Shrinking Hoops | {minutes} Min Satisfying",
        "The Hoop Shrinks After Every Basket x{rounds} ({minutes} Minutes)",
    ],
    "saw_obsidian": [
        "Sawing Through {layers} Layers Of Rainbow Obsidian | {minutes} Min Satisfying",
        "Saw vs Rainbow Obsidian: {rounds} Blocks ({minutes} Minutes Of Relaxing Sounds)",
    ],
    "unbreakable_metal": [
        "{tests} Impacts On Solid Metal | {minutes} Min Satisfying",
        "Wood To Diamond vs Metal x{rounds} ({minutes} Minutes Of Satisfying Smashes)",
    ],
    "pearl_peel": [
        "Peeling {rounds} Giant Pearls, {layers} Layers | {minutes} Min Satisfying",
        "What Is Hidden In {rounds} Pearls? ({minutes} Minutes Of Relaxing Peeling)",
    ],
    "squared_square": [
        "{squares} Squares Click Into Place | {minutes} Min Satisfying Puzzle",
        "21 Different Squares, One Perfect Fit x{rounds} ({minutes} Minutes)",
    ],
    "lava_ice": [
        "Lava vs Ice: {rounds} Battles, {flips} Cells Flipped | {minutes} Min",
        "Lava Melts, Ice Freezes x{rounds} ({minutes} Minutes Of Satisfying Physics)",
    ],
    "water_maze": [
        "Rainbow Water Solves {rounds} Mazes | {minutes} Min Relaxing",
        "Water Fills {maze_cells} Maze Cells ({minutes} Minutes Of Satisfying Flow)",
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
    "flytrap": [
        "A flytrap snaps up the balls in its mouth and spits out several new ones for each, until the whole ring is full.",
    ],
    "magnets": ["Two magnets drift through a box of 1,000 loose steel balls and race to collect the most."],
    "merge_rainbow": ["Equal balls merge into the next size up. The last merge makes the rainbow ball."],
    "glass_core": ["Balls crack and smash spinning shells of rainbow glass, then hammer the hard core in the middle."],
    "giant_vs_tiny": [
        "Thousands of tiny balls chip away at one giant. The giant answers with shockwaves. Either side can win.",
    ],
    "vortex_lights": ["A comet rides a glowing vortex and hunts nine drifting lights, one after another."],
    "three_gates": ["A ball has to light every key in a room to open its gate. Behind the third gate waits the portal."],
    "river_pebbles": [
        "Sharp rocks tumble along a river bed. Corners stick out and get hit the most, so they wear away first and every rock ends up round.",
    ],
    "shrinking_hoop": [
        "A ball bounces through a hoop, and the hoop shrinks after every basket until the ball only just fits.",
    ],
    "saw_obsidian": [
        "A saw blade grinds through seven layers of rainbow obsidian, each harder than the last. Sometimes the blade gives out first.",
    ],
    "unbreakable_metal": ["Harder and harder balls smash into one block of metal, from wood up to diamond."],
    "pearl_peel": ["A blade peels a giant pearl one layer at a time, until the thing hidden inside is revealed."],
    "squared_square": [
        "21 squares, no two the same size, fit together into one perfect square. A. J. W. Duijvestijn found this arrangement in 1978, and no perfect squared square uses fewer pieces.",
    ],
    "lava_ice": [
        "Lava melts ice and ice freezes lava, cell by cell. Whoever holds more ground when time runs out wins.",
    ],
    "water_maze": ["Rainbow water floods a maze, fills every dead end and finds the way out."],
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
    "flytrap": "Flytrap",
    "magnets": "Magnets",
    "merge_rainbow": "Merge Rainbow",
    "glass_core": "Glass Core",
    "giant_vs_tiny": "Giant vs Tiny",
    "vortex_lights": "Vortex Lights",
    "three_gates": "Three Gates",
    "river_pebbles": "River Pebbles",
    "shrinking_hoop": "Shrinking Hoop",
    "saw_obsidian": "Saw Obsidian",
    "unbreakable_metal": "Unbreakable Metal",
    "pearl_peel": "Pearl Peel",
    "squared_square": "Squared Square",
    "lava_ice": "Lava vs Ice",
    "water_maze": "Water Maze",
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
    tags = ["#satisfying", "#simulation"] + (["#shorts"] if (spec.get("format") or cfg.get("format", "wide")) == "short" else ["#asmr"])
    lines = [
        rnd.choice(LEADS[scene]),
        "",
        f"Every hit you hear comes from the simulation: each collision plays a soft natural note "
        f"from the {scale} scale in the key of {spec.get('root', 'C')}, over a quiet nature background.",
        "",
        "Made with custom Python physics. Original audio - no samples, no licensed music.",
        "",
    ]
    if fmt.get("reps", 1) > 1:
        lines += [f"{fmt['reps']} rounds, and every one plays out differently.", ""]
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
