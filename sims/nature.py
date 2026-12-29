"""Natural sound: wood, water, stone, glass and kalimba hits over a quiet outdoor background.

Still fully synthesised (no recordings, nothing to license). Three rules keep it pleasant for a long watch:
hits are thinned out and turned down when many come at once, nothing rings above the middle register,
and the background is one continuous soft place, never a drone.
"""
from __future__ import annotations

import bisect

import numpy as np

from .audio import SR, _reverb
from .theory import degree_to_midi, midi_to_hz

TOP_MIDI = 81        # notes above this drop an octave
MIN_GAP = 0.06       # seconds between two hits
LOOP = 96            # seconds before the background repeats; it is seamless
AMBIENCE_LEVEL = 0.021

# scene -> (what the hits are made of, where it takes place; None = picked by seed)
SCENES = {
    "grow_ball": ("wood", None), "ring_escape": ("kalimba", None), "battle_royale": ("wood", None),
    "ball_multiply": ("drop", "brook"), "brick_break": ("stone", None), "pendulum_wave": ("kalimba", "ocean"),
    "plinko": ("wood", "forest"), "string_art": ("kalimba", None), "polyrhythm": ("wood", None),
    "polygon_countdown": ("kalimba", None), "dot_eater": ("drop", None), "laser_star": ("glass", None),
    "lissajous": ("kalimba", "ocean"), "paint_fill": ("drop", "rain"), "escape_split": ("drop", None),
    "flytrap": ("wood", "forest"), "magnets": ("stone", None), "merge_rainbow": ("drop", None),
    "glass_core": ("glass", "rain"), "giant_vs_tiny": ("wood", None), "vortex_lights": ("glass", "ocean"),
    "three_gates": ("kalimba", None), "river_pebbles": ("stone", "brook"), "shrinking_hoop": ("wood", "forest"),
    "saw_obsidian": ("stone", "forest"), "unbreakable_metal": ("kalimba", None), "pearl_peel": ("glass", "ocean"),
    "squared_square": ("wood", "forest"), "lava_ice": ("drop", "fire"), "water_maze": ("drop", "brook"),
}
PLACES = ("forest", "brook", "rain", "ocean")


def place_for(scene: str, seed: int) -> str:
    return SCENES.get(scene, ("wood", None))[1] or PLACES[seed % len(PLACES)]


# --- hits --------------------------------------------------------------------
_MODES = {           # (frequency ratio, level, decay per second)
    "wood": ((1, 1, 7), (3.93, .22, 20), (9.4, .05, 45)),
    "kalimba": ((1, 1, 3.4), (2, .16, 6), (5.4, .07, 22)),
    "stone": ((1, .8, 26), (1.72, .5, 34), (2.9, .3, 48)),
    "glass": ((1, 1, 4.2), (2.32, .22, 8), (4.25, .06, 16)),
}


def hit(kind: str, freq: float, rng) -> np.ndarray:
    freq *= 2 ** (rng.uniform(-7, 7) / 1200)          # never exactly the same twice
    n = int(SR * (.5 if kind in ("stone", "drop") else 1.5))
    t = np.arange(n) / SR
    if kind == "drop":                                # a bubble closing: the pitch rises as it shrinks
        f = freq * (1 + .55 * (1 - np.exp(-t * 26)))
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 13)
        y += .3 * np.sin(2 * np.pi * freq * .5 * t) * np.exp(-t * 17)
        soft = .004
    else:
        bright = rng.uniform(.7, 1.1)
        y = sum(a * (bright if r > 1 else 1) * np.sin(2 * np.pi * freq * r * t) * np.exp(-t * d)
                for r, a, d in _MODES[kind] if freq * r < 7000)
        tap = np.convolve(rng.standard_normal(n), np.ones(18) / 18, mode="same")
        y += tap * np.exp(-t * 90) * (.9 if kind == "stone" else .35)
        soft = .0025
    return y * (1 - np.exp(-t / soft))


def thump(kind: str, vel: float, rng) -> np.ndarray:
    """The big moments: a splash for water, a deep hollow knock for everything else."""
    n = int(SR * .9)
    t = np.arange(n) / SR
    low = np.sin(2 * np.pi * (78 * t + 5 * (1 - np.exp(-t * 20)))) * np.exp(-t * 7)
    noise = np.convolve(rng.standard_normal(n), np.ones(30) / 30, mode="same") * 4
    y = low * .9 + noise * np.exp(-t * (6 if kind == "drop" else 24)) * (.28 if kind == "drop" else .35)
    return y * vel * (1 - np.exp(-t / .003))


def render_round(events, duration: float, scale: str, root: str, scene: str, seed: int = 0,
                 kind: str | None = None) -> np.ndarray:
    """Float stereo array (n, 2) of one round's hits, without the background. `kind` overrides the scene's material."""
    n = int(duration * SR)
    dry = np.zeros((n + SR, 2))
    rng = np.random.default_rng(seed)
    kind = kind or SCENES.get(scene, ("wood", None))[0]
    events = sorted(events, key=lambda e: e["t"])
    times = [e["t"] for e in events]

    def put(y, t, gain, pan):
        i = int(t * SR)
        if 0 <= i < n:
            y = y[:len(dry) - i] * gain
            a = (float(np.clip(pan, -1, 1)) * .8 + 1) * np.pi / 4
            dry[i:i + len(y), 0] += y * np.cos(a)
            dry[i:i + len(y), 1] += y * np.sin(a)

    def tone(deg, k=kind):
        m = degree_to_midi(int(deg), scale, root)
        while m > TOP_MIDI:
            m -= 12
        return hit(k, midi_to_hz(m), rng)

    warm = "kalimba" if kind != "glass" else "glass"  # flourishes are always sung, not knocked
    last = -1.0
    for e in events:
        t, vel, pan = float(e["t"]), float(e.get("vel", .8)), float(e.get("pan", 0))
        if e["kind"] == "note":
            if t - last < MIN_GAP:
                continue
            last = t
            crowd = bisect.bisect(times, t + .5) - bisect.bisect(times, t - .5)
            put(tone(e["deg"]), t, (.25 + .4 * vel) / (1 + crowd / 7) ** .5 * rng.uniform(.85, 1), pan)
        elif e["kind"] == "chime":
            for j, off in enumerate((0, 2, 4)):
                put(tone(e["deg"] + off, warm), t + .075 * j, .3 * vel, pan + .2 * (j - 1))
        elif e["kind"] == "pop":
            put(thump(kind, vel, rng), t, .5, pan)
        elif e["kind"] == "chord":
            for j, d in enumerate(e["degs"]):
                put(tone(d - 5, warm), t + .06 * j, .36 * vel, .3 * (j % 2 * 2 - 1))
    out = (dry + _reverb(dry.mean(axis=1), wet=.16, rt=1.1, seed=seed))[:n]
    fade = min(n, int(.35 * SR))
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return np.tanh(out).astype(np.float32)


# --- background --------------------------------------------------------------
class Ambience:
    """A seamless stereo loop of one place. `part(start, n)` continues it across rounds."""

    def __init__(self, place: str, seed: int = 0, level: float = AMBIENCE_LEVEL):
        self.n, self.rng = LOOP * SR, np.random.default_rng(seed)
        self.t = np.arange(self.n) / SR
        self.freqs = np.maximum(np.fft.rfftfreq(self.n, 1 / SR), 1e-3)
        y = getattr(self, "_" + place)()
        self.loop = (y / np.sqrt(np.mean(y ** 2)) * level).astype(np.float32)

    def part(self, start: int, n: int) -> np.ndarray:
        return self.loop[np.arange(start, start + n) % self.n]

    def circle(self, n: int) -> np.ndarray:
        """n samples whose end flows into their own start, for a Short that plays in a loop."""
        x = min(n // 2, 2 * SR)
        y = self.part(0, n + x)
        up = np.sin(np.linspace(0, np.pi / 2, x, dtype=np.float32))[:, None]
        y[:x] = y[:x] * up + y[n:] * up[::-1]
        return y[:n]

    def _noise(self, lo, hi, tilt=.5):
        """Noise that loops: it is built from whole turns only. Steep, soft edges and a downward tilt."""
        f = self.freqs
        mag = f ** -tilt / (1 + (lo / f) ** 4) / (1 + (f / hi) ** 4)
        y = np.fft.irfft(mag * np.exp(2j * np.pi * self.rng.random(len(f))), self.n)
        return y / np.std(y)

    def _swell(self, depth, turns):
        """Slow uneven rise and fall around 1; every wave fits the loop a whole number of times."""
        y = sum(np.sin(2 * np.pi * (k * self.t / LOOP + self.rng.random())) for k in turns)
        return 1 + depth * y / len(turns)

    def _wide(self, lo, hi, tilt, swell):
        return np.stack([self._noise(lo, hi, tilt) * swell for _ in range(2)], axis=1)

    def _scatter(self, out, y, at, gain, pan):
        i = (int(at * SR) + np.arange(len(y))) % self.n
        out[i, 0] += y * gain * np.cos((pan + 1) * np.pi / 4)
        out[i, 1] += y * gain * np.sin((pan + 1) * np.pi / 4)

    def _birds(self, out, gain, every):
        """Short soft phrases from three far-away birds, with real pauses between them."""
        rng = self.rng
        birds = [(rng.uniform(1900, 3300), rng.uniform(-.8, .8), int(rng.integers(2, 6))) for _ in range(3)]
        at = rng.uniform(1, 4)
        song = np.zeros_like(out)
        while at < LOOP - 3:
            base, pan, count = birds[int(rng.integers(0, 3))]
            loud, t0 = rng.uniform(.4, 1), at
            for _ in range(count):
                d = rng.uniform(.07, .17)
                n = int(d * SR)
                u = np.arange(n) / n
                f = base * (1 + rng.uniform(-.16, .2) * u + rng.uniform(.03, .12) * np.sin(np.pi * u))
                y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * u) ** 1.6
                self._scatter(song, y, t0, loud, pan)
                t0 += d + rng.uniform(.04, .13)
            at = t0 + rng.uniform(.5, 1.5) * every
        far = _reverb(song.mean(axis=1), wet=.5, rt=1.6, seed=1)
        out += (song * .55 + far) * gain

    def _forest(self):
        gust = self._swell(.55, (5, 8, 13))
        out = self._wide(110, 650, .6, gust) + .22 * self._wide(1500, 4200, .5, gust ** 2)
        self._birds(out, 1.5, 4.5)
        return out

    def _brook(self):
        rng = self.rng
        out = self._wide(250, 1100, .5, self._swell(.15, (7, 11, 17)))
        for _ in range(LOOP * 26):
            f, d = rng.uniform(380, 1500), rng.uniform(.03, .1)
            n = int(d * 3 * SR)
            t = np.arange(n) / SR
            y = np.sin(2 * np.pi * f * (t + rng.uniform(1, 4) * t * t)) * np.exp(-t / d * 2.2) * np.minimum(1, t / .004)
            self._scatter(out, y, rng.uniform(0, LOOP), rng.uniform(.2, 1) ** 2 * 1.6, rng.uniform(-.9, .9))
        self._birds(out, .7, 9)
        return out

    def _rain(self):
        rng = self.rng
        out = self._wide(500, 3600, .6, self._swell(.18, (3, 5, 8)))
        for _ in range(LOOP * 45):
            n = int(.03 * SR)
            t = np.arange(n) / SR
            y = np.sin(2 * np.pi * rng.uniform(900, 2800) * t) * np.exp(-t * 220) * np.minimum(1, t / .001)
            self._scatter(out, y, rng.uniform(0, LOOP), rng.uniform(.2, 1) ** 3 * 2.2, rng.uniform(-1, 1))
        return out

    def _ocean(self):
        u = self.t / LOOP * 9 + .12 * np.sin(2 * np.pi * self.t / LOOP * 2)   # nine waves, unevenly spaced
        u = u % 1
        wave = np.where(u < .38, np.sin(np.pi / 2 * u / .38) ** 2, np.cos(np.pi / 2 * (u - .38) / .62) ** 2)
        return self._wide(70, 500, .6, .45 + .8 * wave) + .5 * self._wide(700, 3000, .5, .08 + wave ** 2)

    def _fire(self):
        rng = self.rng
        out = self._wide(60, 380, .7, self._swell(.35, (9, 14, 23)))
        for _ in range(LOOP * 7):
            n = int(rng.uniform(.006, .03) * SR)
            y = np.convolve(rng.standard_normal(n), np.ones(6) / 6, mode="same") * np.exp(-np.arange(n) / n * 5)
            self._scatter(out, y, rng.uniform(0, LOOP), rng.uniform(.3, 1) ** 2 * 5, rng.uniform(-.7, .7))
        return out
