import copy
import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from flowers import jobs
from flowers.physics import BALL, OUTRO, RING, best_round, fit, layout, simulate

ROOT = Path(__file__).resolve().parent.parent
CFG = {"timezone": "America/New_York", "slots": ["17:00"], "min_lead_minutes": 60}


def disc(p):
    return np.hypot(p[:, 0], p[:, 1]) < 400


class PhysicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.buds = layout(disc, 40)
        cls.round = best_round(cls.buds, 1, 40, 60, tries=25)

    def test_every_bud_opens_once_and_length_is_exact(self):
        r = self.round
        self.assertEqual(sorted(r.order), list(range(40)))
        self.assertAlmostEqual(r.total, 40, places=6)
        self.assertAlmostEqual(r.end, 40 - OUTRO, delta=.05)
        self.assertTrue(np.all(np.diff(r.opened[r.order]) >= 0))

    def test_balls_stay_inside_and_touch_each_bud_when_it_opens(self):
        r = self.round
        paths = [r.path(np.linspace(0, r.end, 4000), b) for b in range(len(r.paths))]
        self.assertLess(max(np.hypot(*p.T).max() for p in paths), RING - BALL + .01)
        touch = 31 * (100 / 40) ** .5
        for i in r.order:
            d = min(np.hypot(*(r.path(r.opened[i], b) - r.buds[i])) for b in range(len(r.paths)))
            self.assertLess(d, touch + 6)

    def test_balls_never_pass_through_a_closed_bud(self):
        r, ts = self.round, np.linspace(0, self.round.end, 6000)
        touch = 31 * (100 / 40) ** .5
        for b in range(len(r.paths)):
            d = np.hypot(*(r.path(ts, b)[:, None] - r.buds[None]).transpose(2, 0, 1))
            d[ts[:, None] > r.opened[None] - .02] = 1e9
            self.assertGreater(d.min(), touch - .5)

    def test_same_seed_same_round(self):
        a, b = simulate(self.buds, self.round.seed), simulate(self.buds, self.round.seed)
        self.assertEqual(a["order"], b["order"])
        self.assertAlmostEqual(fit(a, self.buds, 1, 52.345, 30).total * 30 % 1, 0, places=6)


class JobTests(unittest.TestCase):
    def setUp(self):
        self.s = copy.deepcopy(jobs.DEFAULTS)

    def test_settings_file_overrides_defaults_only_where_given(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(jobs.load_settings(root), jobs.DEFAULTS)
            (root / "flowers").mkdir()
            (root / "flowers/settings.json").write_text(json.dumps({"short": {"buds": 60}, "flowers": {"rose": {"short": False}}}))
            s = jobs.load_settings(root)
        self.assertEqual((s["short"]["buds"], s["short"]["fps"]), (60, 60))
        self.assertEqual(jobs.chosen(s, "short"), ["jasmine"])

    def test_due_uses_the_audience_weekday(self):
        self.s["short"]["days"], self.s["long"]["days"] = [3], [4]
        friday_utc = datetime(2026, 12, 25, 2, 0, tzinfo=timezone.utc)   # still Thursday in New York
        self.assertEqual(jobs.due(self.s, CFG, friday_utc), ["short"])

    def test_next_takes_turns_and_unfinished_flowers_are_refused(self):
        made = lambda *f: {"videos": [{"mode": "short", "flower": x} for x in f]}
        self.assertEqual(jobs.pick_flower(self.s, made(), "next"), "jasmine")
        self.assertEqual(jobs.pick_flower(self.s, made("jasmine"), "next"), "rose")
        self.assertEqual(jobs.pick_flower(self.s, made("jasmine", "rose"), "next"), "jasmine")
        with self.assertRaises(SystemExit):
            jobs.pick_flower(self.s, made(), "tulip")

    def test_long_plan_and_chapters(self):
        for minutes in ([1, 2], [12, 15], [14, 15]):
            self.s["long"]["minutes"] = minutes
            p = jobs.plan(self.s, "long", "next", 7)
            total = sum(x[2] for x in p)
            self.assertTrue(minutes[0] * 60 <= total <= min(minutes[1] * 60, 894.01), (minutes, total))
            self.assertTrue(all(80 <= x[1] <= 140 and x[2] > 30 for x in p))
        meta = jobs.metadata(self.s, "long", [x[:3] for x in p])
        self.assertIn("\n0:00 Round 1", meta["description"])
        self.assertLessEqual(len(meta["title"]), 100)

    def test_publish_slot_avoids_daily_and_flower_videos(self):
        now = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "state").mkdir()
            (root / "state/history.json").write_text(json.dumps({"videos": [{"publish_at": "2026-12-24T22:00:00Z"}]}))
            state = {"videos": [{"publish_at": "2026-12-25T22:00:00Z"}]}
            self.assertEqual(jobs.publish_slot(self.s, CFG, "short", root, state, now), "2026-12-26T22:00:00Z")
            self.s["short"]["publish_time"] = "12:30"
            self.assertEqual(jobs.publish_slot(self.s, CFG, "short", root, state, now), "2026-12-24T17:30:00Z")

    def test_page_workflow_and_code_list_the_same_flowers(self):
        page = (ROOT / "docs/flowers.html").read_text(encoding="utf-8")
        ready = re.findall(r'"(\w+)"', re.search(r"const READY = new Set\(\[(.*?)\]\)", page).group(1))
        self.assertEqual(ready, list(jobs.READY))
        flow = (ROOT / ".github/workflows/flowers.yml").read_text(encoding="utf-8")
        self.assertIn(f"options: [next, {', '.join(jobs.READY)}]", flow)


if __name__ == "__main__":
    unittest.main()
