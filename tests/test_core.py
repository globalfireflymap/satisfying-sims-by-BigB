import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sims import metadata, planner  # noqa: E402
from sims import nature  # noqa: E402
from sims.render import SHORT_MAX, _round_stats, plan_rounds, plan_short, scene_order, simulate_spec  # noqa: E402
from sims.scenes import SCENES  # noqa: E402
from sims.theory import PALETTES  # noqa: E402
from sims.schedule import next_slots, parse_iso, pick_slot  # noqa: E402

CFG = json.load(open(Path(__file__).resolve().parent.parent / "config.json"))


class ScheduleTests(unittest.TestCase):
    def test_slot_is_5pm_eastern_in_winter_and_summer(self):
        # winter: 17:00 EST = 22:00 UTC ; summer: 17:00 EDT = 21:00 UTC
        w = next_slots(CFG, datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc), [], 1)[0]
        s = next_slots(CFG, datetime(2026, 7, 10, 12, 0, tzinfo=timezone.utc), [], 1)[0]
        self.assertEqual((w.hour, s.hour), (22, 21))
        self.assertEqual(w.astimezone(ZoneInfo("America/New_York")).hour, 17)
        self.assertEqual(s.astimezone(ZoneInfo("America/New_York")).hour, 17)

    def test_respects_lead_time_and_taken_slots(self):
        now = datetime(2026, 1, 10, 21, 30, tzinfo=timezone.utc)  # 30 min before 17:00 EST
        first = next_slots(CFG, now, [], 1)[0]
        self.assertEqual(first.day, 11)  # lead time 60 min -> skips today's slot
        second = next_slots(CFG, now, [first], 1)[0]
        self.assertEqual(second.day, 12)

    def test_spring_forward_day(self):
        # US DST starts 2026-03-08; the 17:00 slot must stay 17:00 local
        slots = next_slots(CFG, datetime(2026, 3, 6, 12, 0, tzinfo=timezone.utc), [], 4)
        hours = [d.astimezone(ZoneInfo("America/New_York")).hour for d in slots]
        self.assertEqual(hours, [17, 17, 17, 17])
        self.assertEqual(parse_iso("2026-03-08T21:00:00Z").hour, 21)


    def test_custom_publish_time(self):
        now = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)
        quiet = lambda *_: None
        self.assertEqual(pick_slot(CFG, now, [], "2026-01-20T15:30:00Z", log=quiet), parse_iso("2026-01-20T15:30:00Z"))
        auto = next_slots(CFG, now, [], 1)[0]
        self.assertEqual(pick_slot(CFG, now, [], "2026-01-01T15:30:00Z", log=quiet), auto)  # past -> auto
        self.assertEqual(pick_slot(CFG, now, [], "garbage", log=quiet), auto)
        taken = ["2026-01-20T15:30:00Z"]
        self.assertEqual(pick_slot(CFG, now, taken, "2026-01-20T15:30:00Z", log=quiet), auto)  # clash -> auto
        # an automatic slot never lands on a time reserved by hand
        self.assertNotEqual(pick_slot(CFG, now, [auto], None, log=quiet), auto)


class PlannerTests(unittest.TestCase):
    def test_variety(self):
        items = planner.plan([], [], dict(CFG, enabled_scenes=list(SCENES)), n=30, seed=5)
        for a, b, c in zip(items, items[1:], items[2:]):
            self.assertFalse(a["scene"] == b["scene"] == c["scene"])
        for a, b in zip(items, items[1:]):
            self.assertNotEqual(a["palette"], b["palette"])
            self.assertNotEqual(a["root"], b["root"])
        self.assertGreaterEqual(len({i["scene"] for i in items}), 3)
        self.assertEqual(len({i["id"] for i in items}), 30)


class SquaredSquareTests(unittest.TestCase):
    def test_21_different_squares_tile_the_big_one(self):
        cls = SCENES["squared_square"]
        sq = cls.layout()
        self.assertEqual(len({s for _, _, s in sq}), 21)
        cells = {(x + i, y + j) for x, y, s in sq for i in range(s) for j in range(s)}
        self.assertEqual(len(cells), sum(s * s for _, _, s in sq))  # no overlap
        self.assertEqual(cells, {(x, y) for x in range(cls.SIDE) for y in range(cls.SIDE)})  # no gap


class SimTests(unittest.TestCase):
    def test_every_scene_lands_in_duration_window(self):
        self.assertEqual(len(SCENES), 30)
        self.assertLessEqual(set(CFG["enabled_scenes"]), set(SCENES))  # scenes can be switched off
        self.assertEqual(set(planner.HOOKS), set(SCENES))
        self.assertEqual(len(PALETTES), 24)
        for scene in SCENES:
            for seed in (11, 12, 13):
                spec = {"scene": scene, "seed": seed, "palette": "neon", "scale": "major", "root": "C"}
                sc = simulate_spec(spec, CFG, 30, "wide", verbose=False)
                lo, hi = CFG["target_seconds"]
                self.assertTrue(lo <= sc.duration <= hi, (scene, seed, sc.duration))
                self.assertGreater(len(sc.events), 5)
                for title in metadata.TITLES[scene]:  # every title must work with the real stats
                    self.assertLessEqual(len(title.format(**_round_stats([sc]))), 100, title)

    def test_metadata_is_valid(self):
        for scene, stats in (("grow_ball", {"bounces": 88}), ("ring_escape", {"rings": 6, "escape_seconds": 31.2}),
                             ("battle_royale", {"balls": 8, "winner": 3, "hp": 14})):
            spec = {"id": "t-" + scene, "scene": scene, "scale": "dorian", "root": "A"}
            m = metadata.build(spec, stats, CFG)
            self.assertLessEqual(len(m["title"]), 100)
            self.assertIn("#asmr", m["description"])
            self.assertNotIn("{", m["title"])

    def test_long_form_metadata_has_chapters(self):
        stats = {"rounds": 14, "minutes": 13, "bounces": 1300, "chapters": [0.0, 55.2, 110.9, 170.0]}
        m = metadata.build({"id": "t-long", "scene": "grow_ball", "scale": "major", "root": "C"}, stats, CFG)
        self.assertIn("0:00 Round 1", m["description"])
        self.assertIn("2:50 Round 4", m["description"])
        self.assertLessEqual(len(m["title"]), 100)
        self.assertNotIn("{", m["title"])


class LongFormTests(unittest.TestCase):
    def test_compilation_is_12_to_15_minutes(self):
        lo, hi = CFG["target_minutes"]
        for scene in SCENES:
            spec = {"scene": scene, "seed": 21, "palette": "neon", "scale": "major", "root": "C", "hook": "x"}
            rounds = plan_rounds(spec, CFG, 30, "wide", verbose=False)
            total = sum(r.duration for r in rounds)
            self.assertTrue(lo * 60 <= total <= hi * 60, (scene, total / 60))
            stats = _round_stats(rounds)
            for title in metadata.TITLES_LONG[scene]:
                self.assertLessEqual(len(title.format(**stats)), 100, title)
            self.assertIn(scene, metadata.LEADS)
            self.assertIn(scene, metadata.SCENE_LABEL)
            self.assertEqual(rounds[0].hook, "x")
            self.assertTrue(all(r.hook in planner.HOOKS[scene] for r in rounds[1:]))
            looks = [r.spec["palette"] for r in rounds]
            self.assertTrue(all(a != b for a, b in zip(looks, looks[1:])))  # new colours every round
            self.assertTrue(all(r.spec["scene"] == scene for r in rounds))  # default: only this scene

    def test_scene_modes(self):
        base = {"scene": "plinko", "seed": 4, "palette": "lava", "scale": "major", "root": "C", "hook": ""}
        cfg = dict(CFG, enabled_scenes=list(SCENES))  # must pass whatever is switched off in config.json
        order = cfg["enabled_scenes"]
        rounds = plan_rounds(dict(base, scene_mode="all"), cfg, 30, "wide", verbose=False)
        got = [r.spec["scene"] for r in rounds]
        start = order.index("plinko")
        self.assertEqual(got, [order[(start + i) % len(order)] for i in range(len(got))])
        rounds = plan_rounds(dict(base, scene_mode="random"), cfg, 30, "wide", verbose=False)
        got = [r.spec["scene"] for r in rounds]
        self.assertEqual(got[0], "plinko")
        self.assertTrue(all(a != b for a, b in zip(got, got[1:])))
        self.assertGreaterEqual(len(set(got)), 4)
        total = sum(r.duration for r in rounds)
        self.assertTrue(CFG["target_minutes"][0] * 60 <= total <= CFG["target_minutes"][1] * 60)

    def test_own_scene_list_limits_the_mix(self):
        only = ["lava_ice", "water_maze", "saw_obsidian"]
        base = {"scene": "water_maze", "seed": 4, "palette": "lava", "scale": "major", "root": "C", "hook": "", "scenes": only}
        got = [r.spec["scene"] for r in plan_rounds(dict(base, scene_mode="all"), CFG, 30, "wide", verbose=False)]
        self.assertEqual(got, [["water_maze", "saw_obsidian", "lava_ice"][i % 3] for i in range(len(got))])
        got = [r.spec["scene"] for r in plan_rounds(dict(base, scene_mode="random"), CFG, 30, "wide", verbose=False)]
        self.assertEqual(set(got), set(only))
        self.assertRaises(ValueError, scene_order, CFG, "plinko", ["no_such_scene"])

    def test_mixed_title(self):
        stats = {"rounds": 20, "minutes": 13, "scene_count": 7, "balls": 300, "chapters": [0, 30, 60]}
        m = metadata.build({"id": "t-mix", "scene": "plinko", "scale": "major", "root": "C"}, stats, CFG)
        self.assertNotIn("{", m["title"])
        self.assertIn("13", m["title"])


class ShortTests(unittest.TestCase):
    def check(self, scenes, reps):
        for scene in scenes:
            spec = {"scene": scene, "seed": 5, "palette": "neon", "scale": "major", "root": "C", "hook": "x",
                    "format": "short", "reps": reps}
            rounds = plan_short(spec, CFG, 30, verbose=False)
            self.assertEqual(len(rounds), reps, scene)
            self.assertLessEqual(sum(r.duration for r in rounds), SHORT_MAX + .1, scene)
            self.assertLessEqual(rounds[0].speed, 1.9, scene)
            self.assertEqual(len({r.seed_used for r in rounds}), reps)
            stats = dict(rounds[0].stats, reps=reps)
            m = metadata.build(dict(spec, id="s-" + scene), stats, CFG)
            self.assertIn("#shorts", m["description"])
            self.assertNotIn("{", m["title"])

    def test_one_rep_of_every_scene(self):
        self.check(SCENES, 1)

    def most(self, part):
        self.check([s for s in SCENES if s not in ("river_pebbles", "flytrap")][part::4], 10)

    def test_most_reps_still_fit_1(self):
        self.most(0)

    def test_most_reps_still_fit_2(self):
        self.most(1)

    def test_most_reps_still_fit_3(self):
        self.most(2)

    def test_most_reps_still_fit_4(self):
        self.most(3)

    def test_slow_scenes(self):
        self.check(["river_pebbles", "flytrap"], 4)


class NatureTests(unittest.TestCase):
    def test_every_scene_has_a_sound_and_places_loop_without_a_click(self):
        self.assertEqual(set(nature.SCENES), set(SCENES))
        for place in (*nature.PLACES, "fire"):
            loop = nature.Ambience(place, 3).loop
            step = abs(loop[1:] - loop[:-1]).max()
            self.assertLessEqual(abs(loop[0] - loop[-1]).max(), step, place)

    def test_busy_moments_do_not_get_louder_and_louder(self):
        def rms(per_second):
            ev = [{"t": k / per_second, "kind": "note", "deg": k % 9, "vel": .8, "pan": 0} for k in range(4 * per_second)]
            y = nature.render_round(ev, 4, "major", "C", "plinko")
            return float((y ** 2).mean() ** .5)
        self.assertLess(rms(60), 2.2 * rms(4))


class RunOverrideTests(unittest.TestCase):
    def test_scene_mode_override_reaches_renderer(self):
        import shutil
        import tempfile
        from unittest import mock
        from sims import pipeline
        root = Path(tempfile.mkdtemp())
        try:
            shutil.copy(Path(__file__).resolve().parent.parent / "config.json", root / "config.json")
            item = {"id": "t1", "scene": "plinko", "seed": 1, "palette": "neon", "scale": "major", "root": "C",
                    "hook": "", "scene_mode": "single", "status": "queued"}
            pipeline.save_json(root / "queue" / "queue.json", {"version": 1, "items": [item]})
            seen = []

            def fake_render(spec, cfg, out, **kw):
                seen.append(spec.get("scene_mode"))
                return {"stats": {"balls": 40, "rows": 11}, "duration": 750.0}

            with mock.patch.object(pipeline, "render_spec", fake_render):
                pipeline.run_next(root, count=1, dry_run=True, log=lambda *_: None, scene_mode="random")
                pipeline.run_next(root, count=1, dry_run=True, log=lambda *_: None)
            self.assertEqual(seen, ["random", "single"])  # override only when chosen; dry run saves nothing
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
