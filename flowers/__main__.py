"""python -m flowers --mode short --flower rose     make a video in out/
python -m flowers --mode long --preview          quick low-quality draft
python -m flowers --scheduled                    make what is ticked for today on the settings page
"""
import argparse
from datetime import datetime, timezone

from . import jobs


def main():
    ap = argparse.ArgumentParser(prog="flowers", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["short", "long"], default="short")
    ap.add_argument("--flower", default="next", help="a flower id, or next (Shorts only; long videos mix them)")
    ap.add_argument("--upload", action="store_true", help="schedule it on YouTube")
    ap.add_argument("--preview", action="store_true", help="small, fast draft")
    ap.add_argument("--out")
    ap.add_argument("--scheduled", action="store_true")
    ap.add_argument("--due", action="store_true", help="only print true or false: is anything ticked for today?")
    a = ap.parse_args()
    if a.scheduled or a.due:
        settings, cfg = jobs.load_settings(), jobs.load(jobs.ROOT / "config.json", {})
        modes = jobs.due(settings, cfg, datetime.now(timezone.utc))
        if a.due:
            print(str(bool(modes)).lower())
            return
        upload = settings["scheduled_runs_upload"] and cfg.get("upload_mode") == "api"
        for mode in modes:
            jobs.make(mode, upload=upload)
    else:
        jobs.make(a.mode, a.flower, a.upload, a.preview, a.out)


if __name__ == "__main__":
    main()
