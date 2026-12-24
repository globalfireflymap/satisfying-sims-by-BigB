"""Lotus: pink water lilies over a dark teal pond, growing in the shape of a floating lotus."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU
from .kit import Layer

SKY = ((4, 24, 34), (4, 34, 40), (14, 54, 58))
RING, LIGHT, HALO = (.66, .94, .90), (1, .66, .80), (.60, .92, .88)
PETAL = (.98, .62, .76)
ROOT, SCALE, TUNE = "C", "pentatonic_major", (0, 1, 3, 2, 4, 3, 5, 2)

OUTER = ((0, (.99, .93, .86)), (.4, (.98, .78, .84)), (.8, (.95, .46, .66)), (1, (.90, .26, .54)))
INNER = ((0, (1, .97, .86)), (.5, (1, .88, .91)), (1, (.96, .54, .72)))
LAYERS = (Layer("lotus", 1.0, 8, .50, .0, OUTER), Layer("lotus", .84, 8, .50, TAU / 16, OUTER),
          Layer("lotus", .62, 7, .56, .2, INNER), Layer("lotus", .42, 6, .62, .6, INNER))


def inside(p):
    """The silhouette the buds fill: a lotus seen from the side, floating on its leaf."""
    base = (0, 225)
    ok = np.hypot(p[:, 0] / 330, (p[:, 1] - 262) / 62) < 1
    for a, length, width in ((0, 620, 250), (.52, 560, 235), (-.52, 560, 235), (1.02, 470, 200), (-1.02, 470, 200)):
        ok |= kit.lobe(p, a, length, width, base)
    return ok & (np.hypot(p[:, 0], p[:, 1]) < 432)


def loose_petals(rng, n):
    return kit.scatter_disc(rng, n)


def giant(c, o, size, alpha):
    draw(c, 450 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _closed(c, R, a):
    kit.bud(c, R, a, (1, .84, .90), (.96, .50, .68), (.76, .20, .46), 1.05, 1.05, (.36, .58, .40))


def draw(c, R, op, bud, veins=False, alpha=1.0):
    def pod(c, R, a):
        for i in range(26 if veins else 14):            # golden stamens around the seed pod
            t = i * TAU / (26 if veins else 14)
            c.set_source_rgba(1, .80, .24, .95 * a)
            c.set_line_width(R * .018)
            c.move_to(R * .12 * math.cos(t), R * .12 * math.sin(t))
            c.line_to(R * .24 * math.cos(t), R * .24 * math.sin(t))
            c.stroke()
            kit.dot(c, R * .24 * math.cos(t), R * .24 * math.sin(t), R * .022, (1, .90, .45), a)
        kit.dot(c, 0, 0, R * .15, (.62, .70, .22), a)
        kit.dot(c, 0, 0, R * .125, (.80, .84, .36), a)
        for i in range(7):
            f, t = (0, 0) if i == 0 else (.08, i * TAU / 6)
            kit.dot(c, R * f * math.cos(t), R * f * math.sin(t), R * .018, (.42, .48, .12), a)
    kit.bloom(c, R, op, bud, alpha, LAYERS, _closed, pod, (.80, .24, .48) if veins else None)
