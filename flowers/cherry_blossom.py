"""Cherry Blossom: pale pink blossoms at dusk, growing in the shape of one big blossom."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU, cairo
from .kit import Layer

SKY = ((30, 18, 52), (44, 24, 48), (58, 36, 62))
RING, LIGHT, HALO = (1, .82, .90), (1, .80, .88), (1, .74, .86)
PETAL = (1, .82, .88)
ROOT, SCALE, TUNE = "E", "pentatonic_minor", (0, 2, 3, 4, 3, 5, 4, 2)

PINK = ((0, (.88, .26, .46)), (.22, (.97, .62, .74)), (.6, (1, .82, .88)), (1, (1, .93, .95)))
LAYERS = (Layer("notch", 1.0, 5, .98, .0, PINK),)


def inside(p):
    """The silhouette the buds fill: one five-petal blossom with notched tips."""
    r, a = kit.polar(p)
    k = (a * 5 / TAU + .5) % 1 - .5                      # -0.5 .. 0.5 across each petal
    edge = 205 + 225 * np.cos(np.pi * k) ** .75 - 62 * np.exp(-(k / .075) ** 2)
    return r < edge


def loose_petals(rng, n):
    return kit.scatter(inside, rng, n)


def giant(c, o, size, alpha):
    draw(c, 460 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _closed(c, R, a):
    kit.bud(c, R, a, (1, .80, .87), (.96, .52, .67), (.76, .22, .42), .85, .95, (.56, .24, .28))


def draw(c, R, op, bud, veins=False, alpha=1.0):
    def stamens(c, R, a):
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        n = 22 if veins else 11
        for i in range(n):
            t, r = i * TAU / n + .1, R * (.34 if i % 2 else .25)
            c.set_source_rgba(.93, .42, .58, .9 * a)
            c.set_line_width(R * .014)
            c.move_to(0, 0)
            c.line_to(r * math.cos(t), r * math.sin(t))
            c.stroke()
            kit.dot(c, r * math.cos(t), r * math.sin(t), R * .030, (1, .84, .36), a)
        kit.dot(c, 0, 0, R * .055, (.72, .80, .36), a)
    kit.bloom(c, R, op, bud, alpha, LAYERS, _closed, stamens, (.90, .42, .58) if veins else None)
