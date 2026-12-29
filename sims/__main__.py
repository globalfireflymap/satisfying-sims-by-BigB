"""CLI:  python -m sims <command>

  render    render one video locally (great for testing a new scene)
  run-next  the daily job (render + upload/schedule the next queued videos)
  plan      append auto-planned, varied videos to the queue
  schedule  show the next publish slots in your timezone and in UTC
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import planner
from .pipeline import load_json, run_next, save_json
from .render import MAX_REPS, render_spec
from .scenes import SCENES
from .schedule import next_slots

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sims")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="render one video")
    r.add_argument("--scene", default="grow_ball")
    r.add_argument("--seed", type=int, default=random.randint(1, 99999))
    r.add_argument("--palette", default="neon")
    r.add_argument("--scale", default="pentatonic_major")
    r.add_argument("--root", default="D")
    r.add_argument("--hook", default="Will it fit?")
    r.add_argument("--preview", action="store_true", help="low-res 30fps draft")
    r.add_argument("--mode", choices=["single", "random", "all"], default="single",
                   help="scenes in the video: only --scene, random scenes, or all scenes one by one")
    r.add_argument("--scenes", default="",
                   help="comma-separated scenes that --mode random/all may use (default: every enabled scene)")
    r.add_argument("--single", action="store_true", help="one round only (quick look), not the full 12-15 min video")
    r.add_argument("--reps", type=int, default=0,
                   help="make a vertical Short with this many rounds of --scene (1-10) instead of a normal video")
    r.add_argument("--out", default="out/test.mp4")

    n = sub.add_parser("run-next", help="daily job")
    n.add_argument("--count", type=int, default=None)
    n.add_argument("--dry-run", action="store_true")
    n.add_argument("--preview", action="store_true")
    n.add_argument("--mode", choices=["api", "artifact"], default=None)
    n.add_argument("--scene-mode", choices=["single", "random", "all"], default=None,
                   help="override the queue's scene mode for the videos made in this run")

    p = sub.add_parser("plan", help="auto-plan queue items")
    p.add_argument("--days", type=int, default=14)

    s = sub.add_parser("schedule", help="show upcoming slots")
    s.add_argument("--n", type=int, default=10)

    a = ap.parse_args(argv)
    cfg = load_json(ROOT / "config.json", {})

    if a.cmd == "render":
        only = [s.strip() for s in a.scenes.split(",") if s.strip()]
        unknown = [s for s in only if s not in SCENES]
        if unknown:
            ap.error(f"unknown scene(s): {', '.join(unknown)}")
        spec = {"id": "manual", "scene": a.scene, "seed": a.seed, "palette": a.palette, "scale": a.scale,
                "root": a.root, "hook": a.hook, "scene_mode": a.mode, "scenes": only}
        if a.scene not in SCENES:
            ap.error(f"unknown scene: {a.scene}")
        if a.reps:
            if not 1 <= a.reps <= MAX_REPS:
                ap.error(f"--reps must be 1 to {MAX_REPS}")
            spec.update(format="short", reps=a.reps)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        render_spec(spec, cfg, a.out, preview=a.preview, single=a.single)
    elif a.cmd == "run-next":
        run_next(ROOT, count=a.count, dry_run=a.dry_run, mode=a.mode, preview=a.preview, scene_mode=a.scene_mode)
    elif a.cmd == "plan":
        q = load_json(ROOT / "queue" / "queue.json", {"version": 1, "items": []})
        h = load_json(ROOT / "state" / "history.json", {"videos": []})
        new = planner.plan(q["items"], h["videos"], cfg, n=a.days)
        q["items"].extend(new)
        save_json(ROOT / "queue" / "queue.json", q)
        print(f"added {len(new)} items; queue now has {len(q['items'])}")
    elif a.cmd == "schedule":
        h = load_json(ROOT / "state" / "history.json", {"videos": []})
        taken = [v["publish_at"] for v in h["videos"] if v.get("publish_at")]
        tz = ZoneInfo(cfg["timezone"])
        for dt in next_slots(cfg, datetime.now(timezone.utc), taken, a.n):
            print(dt.strftime("%Y-%m-%d %H:%M UTC"), "=", dt.astimezone(tz).strftime("%a %Y-%m-%d %H:%M %Z"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
