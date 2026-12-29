import unittest

import numpy as np

from eiffel import story as S
from eiffel.physics import MAX_DEBRIS, World


class EiffelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = World(30).run(log=lambda *_: None)

    def last(self):
        n = self.sim["frames"]
        return [o for o in self.sim["objects"] if o["f0"] + len(o["poses"]) == n]

    def test_length_and_eight_pulls(self):
        self.assertEqual(self.sim["frames"], round(S.DURATION * 30))
        self.assertEqual(len(S.PULLS), 8)
        self.assertEqual(len(S.SECTIONS), 8)

    def test_nothing_is_left_standing_and_all_in_frame(self):
        for o in self.last():
            x, y, a = o["poses"][-1]
            for _, q in o["panels"]:
                for px, py in q:
                    sx = x + px * np.cos(a) - py * np.sin(a)
                    sy = y + px * np.sin(a) + py * np.cos(a)
                    self.assertTrue(-20 < sx < S.W, sx)
                    self.assertTrue(S.GROUND - 230 < sy < S.GROUND + 25, sy)

    def test_last_five_seconds_are_still(self):
        for o in self.last():
            p = o["poses"][-5 * 30:]
            self.assertLess(np.abs(p - p[-1]).max(), .01)

    def test_debris_and_an_impact_after_every_pull(self):
        small = sum(o["small"] for o in self.sim["objects"])
        self.assertTrue(30 <= small <= MAX_DEBRIS, small)
        for p in S.PULLS:
            hits = [e for e in self.sim["sounds"] if e["kind"] == "hit" and p["free"] - 1.3 < e["t"] < p["t0"] + 10]
            self.assertTrue(hits, p["k"])


if __name__ == "__main__":
    unittest.main()
