"""The daily job: keep a buffer of scheduled videos, render the next queued spec, upload it."""
from __future__ import annotations

import json
import os
import shutil
import traceback
from datetime import datetime, timezone
from pathlib import Path

from . import metadata, planner
from .render import render_spec
from .schedule import parse_iso, pick_slot, to_iso


def load_json(path: Path, default):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _summary(lines: list[str]) -> None:
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def run_next(root: Path, count: int | None = None, dry_run: bool = False, mode: str | None = None,
             preview: bool = False, now: datetime | None = None, log=print,
             scene_mode: str | None = None) -> list[dict]:
    cfg = load_json(root / "config.json", {})
    q_path, h_path = root / "queue" / "queue.json", root / "state" / "history.json"
    queue = load_json(q_path, {"version": 1, "items": []})
    hist = load_json(h_path, {"videos": []})
    now = now or datetime.now(timezone.utc)
    mode = mode or cfg.get("upload_mode", "api")
    out_dir = root / "out"
    out_dir.mkdir(exist_ok=True)

    ahead = [v for v in hist["videos"] if v.get("publish_at") and parse_iso(v["publish_at"]) > now
             and v.get("status") in ("scheduled", "rendered")]
    if count is None:
        count = min(int(cfg.get("buffer_days", 3)) - len(ahead), int(cfg.get("max_per_run", 2)))
    log(f"[{to_iso(now)}] mode={mode} dry_run={dry_run} already scheduled ahead={len(ahead)} -> to create={count}")
    if count <= 0:
        log("Buffer is full - nothing to do.")
        _summary(["### Satisfying Sims", f"Buffer full ({len(ahead)} videos scheduled ahead). Nothing to do."])
        return []

    if mode == "api" and not dry_run:  # fail in seconds, not after a long render
        missing = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(k)]
        if missing:
            msg = (f"Missing or empty GitHub secret(s): {', '.join(missing)}. Add them in the repo's "
                   "Settings -> Secrets and variables -> Actions (see README), then re-run.")
            _summary(["### Satisfying Sims - FAILED", msg])
            raise SystemExit(msg)

    results: list[dict] = []
    for _ in range(count):
        todo = [i for i in queue["items"] if i.get("status") == "queued"]
        if not todo:
            new = planner.plan(queue["items"], hist["videos"], cfg, n=7)
            log(f"Queue empty -> auto-planned {len(new)} new videos (edit them in the dashboard!)")
            if not dry_run:
                queue["items"].extend(new)
                save_json(q_path, queue)
            todo = new
        spec = todo[0]
        if scene_mode:  # chosen on the "Run workflow" form; saved back so the queue shows what was made
            spec["scene_mode"] = scene_mode
        taken = [v["publish_at"] for v in hist["videos"] if v.get("publish_at")] + [r["publish_at"] for r in results]
        # times picked by hand for other queued videos are reserved too
        taken += [i["publish_at"] for i in queue["items"]
                  if i is not spec and i.get("status") == "queued" and i.get("publish_at")]
        # and so are the times of flower videos, which keep their own history
        taken += [v["publish_at"] for v in load_json(root / "state" / "flowers.json", {"videos": []})["videos"]
                  if v.get("publish_at")]
        slot = pick_slot(cfg, now, taken, spec.get("publish_at"), log=log)
        slot_iso = to_iso(slot)
        log(f"-> {spec['id']} ({spec['scene']}, scenes: {spec.get('scene_mode', 'single')}) will publish at {slot_iso}")
        out_path = out_dir / f"{spec['id']}.mp4"
        try:
            info = render_spec(spec, cfg, str(out_path), preview=preview or dry_run, verbose=True)
            meta = metadata.build(spec, info["stats"], cfg)
            log(f"   title: {meta['title']}")
            if dry_run:
                results.append({"id": spec["id"], "publish_at": slot_iso, "title": meta["title"], "dry_run": True})
                continue
            rec = {"id": spec["id"], "scene": spec["scene"], "scene_mode": spec.get("scene_mode", "single"), "palette": spec["palette"], "root": spec["root"],
                   "scale": spec["scale"], "hook": spec.get("hook", ""), "title": meta["title"],
                   "publish_at": slot_iso, "rendered_at": to_iso(datetime.now(timezone.utc)),
                   "stats": {k: v for k, v in info["stats"].items() if k != "chapters"},
                   "duration": info["duration"]}
            if spec.get("format") == "short":
                rec.update(format="short", reps=info["stats"].get("reps", 1))
            if mode == "api":
                from . import youtube
                up = youtube.upload(str(out_path), meta, slot_iso, cfg, log=log)
                rec.update({"status": "scheduled", "video_id": up["video_id"], "url": up["url"]})
                out_path.unlink(missing_ok=True)  # uploaded; free the disk
            else:  # artifact mode: workflow uploads the MP4 as an artifact for manual Studio scheduling
                save_json(out_dir / f"{spec['id']}.json", {**meta, "publish_at": slot_iso})
                rec["status"] = "rendered"
            hist["videos"].append(rec)
            for it in queue["items"]:
                if it["id"] == spec["id"]:
                    it["status"] = rec["status"]
            save_json(q_path, queue)
            save_json(h_path, hist)
            results.append(rec)
        except Exception as e:  # keep going state-wise: mark failed, surface the error, fail the job
            traceback.print_exc()
            if not dry_run:
                for it in queue["items"]:
                    if it["id"] == spec["id"]:
                        it["status"] = "failed"
                        it["notes"] = f"{type(e).__name__}: {e}"[:300]
                save_json(q_path, queue)
            _summary(["### Satisfying Sims - FAILED", f"`{spec['id']}`: {e}"])
            raise

    lines = ["### Satisfying Sims", "", "| video | scene | publishes (UTC) | title |", "|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r.get('scene', '')} | {r['publish_at']} | {r['title']} |")
    _summary(lines)
    return results
