"""Decides what to make from flowers/settings.json (edited on docs/flowers.html), then makes it."""
from __future__ import annotations

import copy
import importlib
import json
import multiprocessing as mp
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sims.schedule import next_slot, parse_iso, to_iso

ROOT = Path(__file__).resolve().parent.parent
# id -> name, plural for titles. Each id is a module in this folder; docs/flowers.html lists the same ones.
FLOWERS = {
    "jasmine": ("Jasmine", "Jasmine Flowers"), "rose": ("Rose", "Roses"), "sunflower": ("Sunflower", "Sunflowers"),
    "lotus": ("Lotus", "Lotus Flowers"), "cherry_blossom": ("Cherry Blossom", "Cherry Blossoms"),
    "lavender": ("Lavender", "Lavender Sprigs"), "tulip": ("Tulip", "Tulips"), "dahlia": ("Dahlia", "Dahlias"),
    "orchid": ("Orchid", "Orchids"), "hibiscus": ("Hibiscus", "Hibiscus Flowers"),
}
DEFAULTS = {
    "short": {"fps": 60, "buds": 100, "hook": "Can it open all {buds}?", "days": [], "publish_time": ""},
    "long": {"fps": 30, "minutes": [12, 15], "buds": [80, 140], "hook": "Which flower is your favourite?", "days": [], "publish_time": ""},
    "flower_size": "medium", "show_counter": True, "drifting_flowers": True, "mascot": True, "background_pad": True,
    "guess": True, "guess_text": "Can you guess which number will be last?",
    "ask_total": True, "total_text": "How many flowers will open in total?", "scheduled_runs_upload": False, "flowers": {},
}
SECRETS = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def load_settings(root=ROOT):
    out = copy.deepcopy(DEFAULTS)
    for k, v in load(root / "flowers" / "settings.json", {}).items():
        out[k] = {**out[k], **v} if isinstance(v, dict) and k in out else v
    return out


def due(settings, cfg, now):
    """Video types ticked for today, in the audience's timezone."""
    day = now.astimezone(ZoneInfo(cfg.get("timezone", "America/New_York"))).weekday()
    return [m for m in ("short", "long") if day in settings[m]["days"]]


def chosen(settings, mode):
    return [f for f in FLOWERS if settings["flowers"].get(f, {}).get(mode, True)]


def pick_flower(settings, state, wanted):
    """The wanted flower, or for "next" the ticked one that has waited longest."""
    if wanted != "next":
        if wanted not in FLOWERS:
            raise SystemExit(f"Unknown flower '{wanted}'. Choose one of: {', '.join(FLOWERS)}.")
        return wanted
    ready = chosen(settings, "short")
    if not ready:
        raise SystemExit(f"No flower is ticked for Short on the settings page.")
    made = [v["flower"] for v in state["videos"] if v["mode"] == "short"]
    return min(ready, key=lambda f: max((i for i, m in enumerate(made) if m == f), default=-1))


def plan(settings, mode, flower, seed):
    """What each round is: (flower, buds, seconds, seed)."""
    if mode == "short":
        n = int(settings["short"]["buds"])
        if settings["ask_total"]:               # always the same number would be easy to guess
            n = min(150, max(40, n + random.Random(seed).randint(-5, 5)))
        # many or big flowers need a little longer, or the balls would have to rush
        extra = {"large": 4, "xlarge": 8}.get(settings["flower_size"], 0)
        return [(flower, n, 40 + max(0, n - 100) * .2 + extra, seed)]
    ready = chosen(settings, "long")
    if not ready:
        raise SystemExit(f"No flower is ticked for Long on the settings page.")
    lo, hi = settings["long"]["minutes"]
    b0, b1 = settings["long"]["buds"]
    target = min((lo + hi) / 2, 14.9) * 60     # over 15 minutes needs a verified channel
    rng = random.Random(seed)
    count = max(1, round(target / 58))
    buds = [rng.randint(int(b0), int(b1)) for _ in range(count)]
    share = [.8 + .4 * (n - b0) / max(1, b1 - b0) for n in buds]   # more buds, longer round
    start = rng.randrange(len(ready))
    return [(ready[(start + k) % len(ready)], n, target * s / sum(share), seed + 5000 * (k + 1))
            for k, (n, s) in enumerate(zip(buds, share))]


def _make_round(job):
    from .physics import best_round, flower_sizes, layout, make_room, touch_radius
    flower, n, seconds, seed, fps, size = job
    sizes = flower_sizes(size, n)
    buds = make_room(layout(importlib.import_module("flowers." + flower).inside, n), touch_radius(n, sizes))
    return best_round(buds, seed, seconds, fps, sizes=sizes)


def metadata(settings, mode, rounds, choices=None):
    """rounds: list of (flower, buds, seconds); choices: the three numbers of a Short's total question."""
    flower, n, _ = rounds[0]
    total = sum(r[1] for r in rounds)
    names = [FLOWERS[f][0] for f in dict.fromkeys(r[0] for r in rounds)]
    if mode == "short":
        own = settings["flowers"].get(flower, {}).get("title", "").strip()
        asked = choices and "{}, {} Or {}?".format(*choices)
        title = own or (f"Guess Which {FLOWERS[flower][0]} Opens Last: 1, 2 Or 3?" if settings["guess"]
                        else f"How Many {FLOWERS[flower][1]} Will Open: {asked}" if asked
                        else f"Can One Ball Open All {n} {FLOWERS[flower][1]}?")
        lines = [f"One glowing ball, {'a ring full of' if asked else n} closed buds. Will it open every one of them?"]
        if asked:
            lines.append(f"How many flowers open in total: {asked.replace('Or', 'or')} Write your guess in the comments!")
        tags = "#shorts #satisfying #flowers"
    else:
        listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        minutes = round(sum(r[2] for r in rounds) / 60)
        title = f"{total} Flowers Bloom One By One | {minutes} Min Satisfying {' & '.join(names) if len(names) < 4 else str(len(names)) + ' Kinds Of Flowers'}"
        lines = [f"{listed}: {len(rounds)} rounds, {total} buds, and every one has to open."]
        if len(rounds) >= 3:       # YouTube shows chapters from three upwards
            lines += ["", "Rounds:"]
            t = 0.0
            for k, (f, b, s) in enumerate(rounds):
                lines.append(f"{int(t) // 60}:{int(t) % 60:02d} Round {k + 1} - {FLOWERS[f][0]}" + ("" if settings["ask_total"] else f", {b} buds"))
                t += s
        tags = "#satisfying #flowers #asmr"
    if settings["guess"]:                       # never gives the answer away
        lines.insert(1, "Which number opens last: 1, 2 or 3? Write your guess in the comments!")
    lines += ["", "The melody is played by the simulation itself: each bud that opens adds a note"
              + (", over soft chords and a quiet nature background." if settings["background_pad"] else ", over a quiet nature background."),
              "Made with custom Python physics. Original audio, no samples.", "", tags]
    clean = lambda s: s.replace("<", "").replace(">", "")      # YouTube rejects these
    return {"title": clean(title)[:100], "description": clean("\n".join(lines)),
            "tags": ["satisfying", "oddly satisfying", "flowers", "flower bloom", "relaxing", "physics simulation", *[x.lower() for x in names]]}


def publish_slot(settings, cfg, mode, root, state, now):
    """Next free publish time, never one that another video of this channel already has."""
    taken = [v["publish_at"] for v in load(root / "state" / "history.json", {"videos": []})["videos"] if v.get("publish_at")]
    taken += [i["publish_at"] for i in load(root / "queue" / "queue.json", {"items": []})["items"]
              if i.get("status") == "queued" and i.get("publish_at")]
    taken += [v["publish_at"] for v in state["videos"] if v.get("publish_at")]
    at = settings[mode].get("publish_time")
    if at:
        cfg = {**cfg, "slots": [at], "slots_by_weekday": {}}
    return to_iso(next_slot(cfg, now, [parse_iso(t) for t in taken]))


def make(mode, flower="next", upload=False, preview=False, out=None, root=ROOT, log=print):
    settings, cfg = load_settings(root), load(root / "config.json", {})
    state_file = root / "state" / "flowers.json"
    state = load(state_file, {"videos": []})
    if upload and preview:
        raise SystemExit("A preview is low quality, so it can't be uploaded.")
    if upload:   # fail in seconds, not after a long render
        missing = [k for k in SECRETS if not os.environ.get(k)]
        if missing:
            raise SystemExit(f"Missing GitHub secret(s): {', '.join(missing)}. Add them in Settings -> Secrets and variables -> Actions.")
    now = datetime.now(timezone.utc)
    seed = random.randrange(1, 10 ** 6)
    if mode == "short":
        flower = pick_flower(settings, state, flower)
    fps = 30 if preview else int(settings[mode]["fps"])
    size = settings["flower_size"]
    if size not in ("small", "medium", "large", "xlarge", "random"):
        raise SystemExit(f"Unknown flower size '{size}' in flowers/settings.json.")
    todo = plan(settings, mode, flower, seed)
    log(f"{mode}: {len(todo)} round(s), {size} flowers, choosing the best simulations ...")
    from .quiz import total_choices
    from .render import render, workers
    with mp.Pool(min(workers(), len(todo))) as pool:
        rounds = pool.map(_make_round, [(*t, fps, size) for t in todo], chunksize=1)
    infos = []
    for k, (f, n, *_) in enumerate(todo):
        hook = settings[mode]["hook"] if k == 0 else ""       # long videos show it once
        if mode == "short":
            hook = settings["flowers"].get(f, {}).get("hook", "").strip() or hook
        total = None
        if settings["ask_total"]:
            total = (settings["total_text"].strip() or DEFAULTS["total_text"], total_choices(n, random.Random(seed + k)))
        infos.append({"mode": mode, "flower": f, "name": FLOWERS[f][0], "hook": hook.replace("{buds}", "???" if total else str(n)), "total": total,
                      "counter": bool(settings["show_counter"]),
                      "drifting": bool(settings["drifting_flowers"]), "mascot": bool(settings["mascot"]), "pad": bool(settings["background_pad"]),
                      "guess": settings["guess"] and (settings["guess_text"].strip() or DEFAULTS["guess_text"]), "number": k + 1, "rounds": len(todo)})
        log(f"  round {k + 1}: {f}, {n} buds, {rounds[k].total:.1f} s, seed {rounds[k].seed}")
    meta = metadata(settings, mode, [(t[0], t[1], r.total) for t, r in zip(todo, rounds)],
                    infos[0]["total"][1] if mode == "short" and infos[0]["total"] else None)
    vid = f"flower-{mode}-{now:%Y%m%d-%H%M%S}"
    out = Path(out) if out else root / "out" / f"{vid}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    render(rounds, infos, out, fps, preview, log)
    log(f"  title: {meta['title']}")
    if preview:
        return meta
    rec = {"id": vid, "mode": mode, "flower": flower if mode == "short" else "mix", "title": meta["title"],
           "made_at": to_iso(now), "seconds": round(sum(r.total for r in rounds), 1), "status": "rendered"}
    if upload:
        from sims import youtube
        slot = publish_slot(settings, cfg, mode, root, state, datetime.now(timezone.utc))
        up = youtube.upload(str(out), meta, slot, {**cfg, "format": "short" if mode == "short" else "wide"}, log=log)
        rec.update(status="scheduled", publish_at=slot, video_id=up["video_id"], url=up["url"])
        log(f"  scheduled for {slot}: {up['url']}")
    out.with_suffix(".json").write_text(json.dumps({**meta, **rec}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    state["videos"].append(rec)
    state_file.parent.mkdir(exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"### {meta['title']}\n\n{rec['status']} {rec.get('publish_at', '')} {rec.get('url', '')}\n\nThe MP4 is under Artifacts.\n\n")
    return rec
