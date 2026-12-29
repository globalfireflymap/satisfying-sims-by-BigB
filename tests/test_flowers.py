import copy
import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from flowers import jobs
from flowers.physics import (BALL, OUTRO, RING, SIZES, best_round, fit, flower_sizes, layout, make_room, simulate,
                             touch_radius)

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


class MascotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        buds = make_room(layout(disc, 60), touch_radius(60, np.ones(60)))
        cls.r = best_round(buds, 1, 40, 30, tries=40)

    def test_feelings_follow_the_story(self):
        from flowers.mascot import mood
        r = self.r
        self.assertGreater(mood(r, 0)["wave"], .9)                    # says hello
        self.assertGreater(mood(r, r.end + .8)["happy"], .9)          # celebrates
        self.assertGreater(mood(r, r.end + 2.2)["spark"], .9)         # admires the giant flower
        for m in r.near:
            self.assertGreater(mood(r, m)["open"], 1.2)               # holds its breath at a near miss

    def test_feelings_change_smoothly_and_loop(self):
        from flowers.mascot import mood
        r = self.r
        for key in ("open", "mouth", "arms", "curve"):
            v = np.array([mood(r, t)[key] for t in np.arange(0, r.total, 1 / 60)])
            self.assertLess(np.abs(np.diff(v)).max(), .35, key)
        a, b = mood(r, 0), mood(r, r.total)
        for key in a:
            self.assertAlmostEqual(a[key], b[key], places=3)


class QuizTests(unittest.TestCase):
    def test_answer_is_always_one_of_three_and_varies(self):
        from flowers.quiz import choose
        r, answers = best_round(layout(disc, 40), 1, 40, 30, tries=25), set()
        for seed in range(30):
            r.seed = seed
            picks = choose(r)
            self.assertEqual(list(picks), [1, 2, 3])
            self.assertEqual(len(set(picks.values())), 3)
            self.assertIn(r.order[-1], picks.values())
            self.assertGreaterEqual(min(r.order.index(i) for i in picks.values()), len(r.order) // 2)
            answers.update(k for k, i in picks.items() if i == r.order[-1])
        self.assertEqual(answers, {1, 2, 3})


class PadTests(unittest.TestCase):
    def test_every_pad_note_belongs_to_the_scale(self):
        from flowers.pad import CHORDS, notes
        from sims.theory import ROOTS, SCALES
        for scale in CHORDS:
            for root in ROOTS:
                for f in sum(notes(scale, root), []):
                    midi = 69 + 12 * np.log2(f / 440)
                    self.assertAlmostEqual(midi, round(midi), places=6)
                    self.assertIn((round(midi) - ROOTS[root]) % 12, SCALES[scale])
                    self.assertTrue(55 < f < 600, f)

    def test_loops_without_a_click_and_stays_under_the_melody(self):
        from flowers.pad import mix, pad
        p = pad(40, "pentatonic_major", "D", 34, True)
        inside = np.abs(np.diff(p, axis=0)).max()
        self.assertLessEqual(np.abs(p[0] - p[-1]).max(), inside * 1.1)
        melody = np.random.default_rng(1).normal(0, .1, p.shape).astype(np.float32)
        out = mix(melody, 40, "pentatonic_major", "D", 34, True)
        self.assertEqual(out.shape, melody.shape)
        self.assertLessEqual(np.abs(out).max(), .951)
        long = pad(58, "pentatonic_minor", "A", 52, False)
        self.assertLess(np.abs(long[:50]).max() + np.abs(long[-50:]).max(), .01)


class NatureSoundTests(unittest.TestCase):
    def test_every_flower_has_a_sound(self):
        from flowers.render import SOUND
        from sims.nature import Ambience, _MODES
        self.assertEqual(set(SOUND), set(jobs.FLOWERS))
        for kind, place in SOUND.values():
            self.assertTrue(kind == "drop" or kind in _MODES)
            self.assertTrue(hasattr(Ambience, "_" + place))

    def test_background_of_a_short_loops_without_a_click(self):
        from sims.nature import Ambience
        y = Ambience("brook", 2).circle(44100 * 41)
        self.assertEqual(len(y), 44100 * 41)
        self.assertLessEqual(np.abs(y[0] - y[-1]).max(), np.abs(np.diff(y, axis=0)).max())


class TotalTests(unittest.TestCase):
    def test_choices(self):
        import random
        from flowers.quiz import total_choices
        places = set()
        for seed in range(60):
            c = total_choices(100, random.Random(seed))
            self.assertEqual((len(set(c)), c), (3, sorted(c)))
            self.assertIn(100, c)
            self.assertLessEqual(c[2] - c[0], 7)
            places.add(c.index(100))
        self.assertEqual(places, {0, 1, 2})

    def test_number_varies_and_is_never_given_away(self):
        s = copy.deepcopy(jobs.DEFAULTS)
        counts = {jobs.plan(s, "short", "rose", seed)[0][1] for seed in range(80)}
        self.assertEqual(counts, set(range(95, 106)))
        for guess in (True, False):
            s["guess"] = guess
            meta = jobs.metadata(s, "short", [("rose", 102, 40)], [100, 102, 105])
            text = meta["title"] + meta["description"]
            self.assertEqual(text.count("102"), text.count("105"))
            self.assertIn("100, 102 or 105?", meta["description"])
        self.assertNotIn(" buds\n", jobs.metadata(s, "long", [("rose", 91, 50)] * 3)["description"].split("Rounds:")[1])
        s["ask_total"] = False
        self.assertEqual(jobs.plan(s, "short", "rose", 5)[0][1], 100)
        self.assertIn("All 100 Roses", jobs.metadata(s, "short", [("rose", 100, 40)])["title"])


class SizeTests(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(set(flower_sizes("medium", 50)), {1.0})
        mixed = flower_sizes("random", 100)
        self.assertAlmostEqual(mixed.min(), SIZES["small"])
        self.assertAlmostEqual(mixed.max(), SIZES["xlarge"])
        self.assertGreater(len(set(mixed)), 90)

    def test_every_size_can_be_played_and_hits_match_the_flower(self):
        for option in ("small", "xlarge", "random"):
            for n in (40, 150):
                with self.subTest(option=option, n=n):
                    sizes = flower_sizes(option, n)
                    touch = touch_radius(n, sizes)
                    buds = make_room(layout(disc, n), touch)
                    r = best_round(buds, 1, 45, 30, tries=12, sizes=sizes)
                    self.assertEqual(len(set(r.order)), n)
                    for i in r.order:
                        d = min(np.hypot(*(r.path(r.opened[i], b) - buds[i])) for b in range(len(r.paths)))
                        self.assertLess(abs(d - touch[i]), 6)


class JobTests(unittest.TestCase):
    def setUp(self):
        self.s = copy.deepcopy(jobs.DEFAULTS)

    def test_settings_file_overrides_defaults_only_where_given(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(jobs.load_settings(root), jobs.DEFAULTS)
            (root / "flowers").mkdir()
            (root / "flowers/settings.json").write_text(json.dumps({"short": {"buds": 60}, "flowers": {f: {"short": False} for f in jobs.FLOWERS if f != "jasmine"}}))
            s = jobs.load_settings(root)
        self.assertEqual((s["short"]["buds"], s["short"]["fps"]), (60, 60))
        self.assertEqual(jobs.chosen(s, "short"), ["jasmine"])

    def test_due_uses_the_audience_weekday(self):
        self.s["short"]["days"], self.s["long"]["days"] = [3], [4]
        friday_utc = datetime(2026, 12, 25, 2, 0, tzinfo=timezone.utc)   # still Thursday in New York
        self.assertEqual(jobs.due(self.s, CFG, friday_utc), ["short"])

    def test_next_takes_turns_and_unknown_flowers_are_refused(self):
        made = lambda *f: {"videos": [{"mode": "short", "flower": x} for x in f]}
        self.assertEqual(jobs.pick_flower(self.s, made(), "next"), "jasmine")
        self.assertEqual(jobs.pick_flower(self.s, made("jasmine"), "next"), "rose")
        self.assertEqual(jobs.pick_flower(self.s, made(*jobs.FLOWERS), "next"), "jasmine")
        with self.assertRaises(SystemExit):
            jobs.pick_flower(self.s, made(), "daisy")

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
        block = re.search(r"const FLOWERS = \[(.*?)\];", page, re.S).group(1)
        self.assertEqual(re.findall(r'\["(\w+)", "([^"]+)"\]', block), [(k, v[0]) for k, v in jobs.FLOWERS.items()])
        sizes = re.findall(r'\["(\w+)"', re.search(r"const SIZES = \[(.*?)\];", page).group(1))
        self.assertEqual(sizes, [*SIZES, "random"])
        self.assertIn('flower_size: "medium"', page)
        self.assertEqual(jobs.DEFAULTS["flower_size"], "medium")
        self.assertIn("drifting_flowers: true", page)
        self.assertIs(jobs.DEFAULTS["drifting_flowers"], True)
        self.assertIn("mascot: true", page)
        self.assertIn("ask_total: true", page)
        self.assertIn(f'total_text: "{jobs.DEFAULTS["total_text"]}"', page)
        self.assertIn("background_pad: true", page)
        self.assertIn("guess: true", page)
        self.assertIn(f'guess_text: "{jobs.DEFAULTS["guess_text"]}"', page)
        self.assertIs(jobs.DEFAULTS["mascot"], True)
        flow = (ROOT / ".github/workflows/flowers.yml").read_text(encoding="utf-8")
        self.assertIn(f"options: [next, {', '.join(jobs.FLOWERS)}]", flow)


if __name__ == "__main__":
    unittest.main()
