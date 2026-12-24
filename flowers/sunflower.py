"""Sunflower: golden flowers on a blue evening sky, growing in the shape of the sun."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU, cairo
from .kit import Layer

SKY = ((8, 22, 52), (22, 20, 34), (52, 44, 40))
RING, LIGHT, HALO = (1, .86, .56), (1, .80, .34), (1, .78, .40)
PETAL = (1, .78, .12)
ROOT, SCALE, TUNE = "G", "pentatonic_major", (0, 2, 3, 5, 3, 4, 2, 1)

YELLOW = ((0, (.78, .36, .02)), (.45, (.96, .62, .05)), (.8, (1, .80, .12)), (1, (1, .90, .35)))
BACK = ((0, (.60, .26, .01)), (.6, (.90, .52, .03)), (1, (.98, .72, .10)))
LAYERS = (Layer("strap", 1.0, 15, .36, .0, BACK), Layer("strap", .92, 15, .36, TAU / 30, YELLOW))


def inside(p):
    """The silhouette the buds fill: a sun with eight rays."""
    r, a = kit.polar(p)
    ray = np.abs((a * 8 / TAU + .5) % 1 - .5) * 2      # 0 on a ray, 1 between two
    return r < 265 + 170 * (1 - ray)


def loose_petals(rng, n):
    return kit.scatter_disc(rng, n)


def giant(c, o, size, alpha):
    draw(c, 450 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _closed(c, R, a):
    kit.bud(c, R, a, (1, .86, .30), (.93, .62, .06), (.62, .34, .02), .95, 1.1)


def draw(c, R, op, bud, veins=False, alpha=1.0):
    def seeds(c, R, a):
        g = cairo.RadialGradient(0, 0, 0, 0, 0, R * .43)
        for s, col in ((0, (.34, .20, .06)), (.45, (.22, .10, .03)), (.85, (.38, .19, .05)), (1, (.20, .09, .02))):
            g.add_color_stop_rgba(s, *col, a)
        c.set_source(g)
        c.arc(0, 0, R * .43, 0, TAU)
        c.fill()
        n = 260 if veins else 46                       # seeds sit in a golden-angle spiral
        for i in range(n):
            f = math.sqrt((i + .5) / n)
            t = i * 2.39996
            col = (.50, .42, .12) if f < .4 else (.80, .50, .12) if f > .72 else (.46, .24, .07)
            kit.dot(c, R * .40 * f * math.cos(t), R * .40 * f * math.sin(t), R * (.30 if veins else .24) / math.sqrt(n), col, .9 * a)
    kit.bloom(c, R, op, bud, alpha, LAYERS, _closed, seeds, (.70, .36, .02) if veins else None)
