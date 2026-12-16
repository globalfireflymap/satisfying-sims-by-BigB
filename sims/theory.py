"""Palettes, musical scales and small helpers shared by scenes and audio."""
from __future__ import annotations

import colorsys
import math


def _c(r: int, g: int, b: int):
    return (r / 255.0, g / 255.0, b / 255.0)


PALETTES = {
    "neon": {
        "bg": (_c(6, 8, 26), _c(34, 6, 60)),
        "wall": _c(0, 235, 255),
        "balls": [_c(255, 64, 170), _c(255, 214, 64), _c(90, 255, 170), _c(120, 140, 255)],
    },
    "sunset": {
        "bg": (_c(22, 8, 36), _c(104, 24, 62)),
        "wall": _c(255, 176, 96),
        "balls": [_c(255, 112, 80), _c(255, 214, 120), _c(255, 90, 160), _c(190, 120, 255)],
    },
    "mint": {
        "bg": (_c(6, 28, 30), _c(10, 58, 62)),
        "wall": _c(150, 255, 214),
        "balls": [_c(255, 224, 130), _c(120, 230, 255), _c(255, 150, 170), _c(190, 255, 130)],
    },
    "candy": {
        "bg": (_c(30, 12, 52), _c(60, 22, 92)),
        "wall": _c(255, 190, 240),
        "balls": [_c(255, 150, 210), _c(150, 220, 255), _c(255, 236, 150), _c(180, 255, 190)],
    },
    "ocean": {
        "bg": (_c(4, 14, 40), _c(8, 52, 96)),
        "wall": _c(120, 210, 255),
        "balls": [_c(80, 255, 220), _c(255, 255, 255), _c(255, 190, 90), _c(130, 150, 255)],
    },
    "mono": {
        "bg": (_c(10, 10, 12), _c(26, 26, 32)),
        "wall": _c(235, 235, 240),
        "balls": [_c(255, 80, 80), _c(255, 255, 255), _c(255, 160, 80), _c(200, 200, 210)],
    },
    "forest": {
        "bg": (_c(6, 20, 12), _c(18, 48, 28)),
        "wall": _c(170, 255, 140),
        "balls": [_c(255, 220, 110), _c(120, 230, 160), _c(255, 140, 90), _c(200, 255, 220)],
    },
    "lava": {
        "bg": (_c(20, 4, 4), _c(70, 12, 6)),
        "wall": _c(255, 120, 40),
        "balls": [_c(255, 230, 90), _c(255, 80, 40), _c(255, 160, 60), _c(255, 255, 200)],
    },
    "aurora": {
        "bg": (_c(4, 10, 30), _c(10, 40, 50)),
        "wall": _c(120, 255, 200),
        "balls": [_c(160, 120, 255), _c(90, 255, 200), _c(255, 120, 220), _c(140, 220, 255)],
    },
    "pastel": {
        "bg": (_c(40, 34, 60), _c(70, 56, 90)),
        "wall": _c(255, 230, 245),
        "balls": [_c(255, 190, 200), _c(190, 230, 255), _c(255, 240, 180), _c(200, 255, 210)],
    },
    "cyber": {
        "bg": (_c(8, 2, 24), _c(2, 30, 40)),
        "wall": _c(255, 40, 200),
        "balls": [_c(0, 255, 240), _c(255, 255, 60), _c(255, 40, 200), _c(120, 80, 255)],
    },
    "gold": {
        "bg": (_c(14, 10, 6), _c(40, 28, 12)),
        "wall": _c(255, 210, 120),
        "balls": [_c(255, 200, 80), _c(255, 245, 210), _c(220, 150, 60), _c(255, 225, 150)],
    },
    "midnight": {
        "bg": (_c(2, 4, 16), _c(12, 16, 44)),
        "wall": _c(150, 170, 255),
        "balls": [_c(255, 255, 255), _c(130, 160, 255), _c(255, 210, 120), _c(190, 140, 255)],
    },
    "coral": {
        "bg": (_c(30, 10, 20), _c(72, 26, 40)),
        "wall": _c(255, 150, 130),
        "balls": [_c(255, 120, 110), _c(120, 230, 220), _c(255, 210, 150), _c(255, 170, 200)],
    },
    "lime": {
        "bg": (_c(8, 16, 6), _c(24, 40, 12)),
        "wall": _c(200, 255, 60),
        "balls": [_c(200, 255, 60), _c(80, 255, 160), _c(255, 255, 140), _c(60, 220, 255)],
    },
    "berry": {
        "bg": (_c(26, 4, 26), _c(64, 10, 54)),
        "wall": _c(255, 90, 170),
        "balls": [_c(200, 60, 255), _c(255, 90, 150), _c(120, 100, 255), _c(255, 170, 230)],
    },
    "ice": {
        "bg": (_c(10, 22, 36), _c(30, 60, 84)),
        "wall": _c(210, 245, 255),
        "balls": [_c(180, 235, 255), _c(255, 255, 255), _c(130, 200, 255), _c(200, 210, 255)],
    },
    "retro": {
        "bg": (_c(24, 18, 14), _c(52, 36, 26)),
        "wall": _c(255, 200, 90),
        "balls": [_c(240, 90, 70), _c(60, 180, 170), _c(255, 200, 90), _c(240, 140, 60)],
    },
}

SCALES = {
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "major": [0, 2, 4, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}

# MIDI note numbers for the root (octave 4)
ROOTS = {"C": 60, "D": 62, "E": 64, "F": 65, "G": 67, "A": 69, "Bb": 70}


def degree_to_midi(deg: int, scale_name: str, root_name: str) -> float:
    scale = SCALES[scale_name]
    octave, idx = divmod(int(deg), len(scale))
    return ROOTS[root_name] + 12 * octave + scale[idx]


def midi_to_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12.0)


def hsv_colors(n: int, s: float = 0.62, v: float = 1.0, offset: float = 0.0):
    return [colorsys.hsv_to_rgb((offset + i / max(n, 1)) % 1.0, s, v) for i in range(n)]


def lerp_c(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def lighten(c, amt: float):
    return tuple(min(1.0, x + (1 - x) * amt) for x in c)


def darken(c, amt: float):
    return tuple(x * (1 - amt) for x in c)


def wrap_angle(a: float) -> float:
    """Wrap to (-pi, pi]."""
    a = (a + math.pi) % (2 * math.pi) - math.pi
    return a
