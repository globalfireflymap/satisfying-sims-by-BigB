"""Hibiscus: coral flowers over a deep tropical sea, growing in the shape of a pinwheel."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU, cairo
from .kit import Layer

SKY = ((4, 20, 48), (4, 40, 50), (16, 58, 74))
RING, LIGHT, HALO = (.72, .94, 1), (1, .62, .48), (.62, .88, 1)
PETAL = (1, .52, .38)
ROOT, SCALE, TUNE = "G", "pentatonic_major", (0, 3, 4, 5, 2, 4, 3, 1)

CORAL = ((0, (.50, .02, .14)), (.20, (.80, .08, .20)), (.42, (1, .40, .30)), (.8, (1, .56, .38)), (1, (1, .76, .56)))
LAYERS = (Layer("wavy", 1.0, 5, 1.12, .0, CORAL),)


def inside(p):
    """The silhouette the buds fill: five broad petals turning like a pinwheel."""
    r, a = kit.polar(p)
    k = ((a - r / 900) * 5 / TAU + .5) % 1                # 0 .. 1 across each petal, bent by the radius
    return r < 215 + 220 * np.clip(np.sin(np.pi * k ** 1.5), 0, 1) ** .6


def loose_petals(rng, n):
    return kit.scatter(inside, rng, n)


def giant(c, o, size, alpha):
    draw(c, 455 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _closed(c, R, a):
    kit.bud(c, R, a, (1, .72, .52), (1, .44, .32), (.72, .14, .18), 1.0, .90)


def draw(c, R, op, bud, veins=False, alpha=1.0):
    def column(c, R, a):                                # the long stamen with its yellow pollen
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for width, col in ((.075, (.78, .16, .22)), (.045, (1, .74, .60))):
            c.set_source_rgba(*col, a)
            c.set_line_width(R * width)
            c.move_to(0, 0)
            c.curve_to(R * .25, -R * .03, R * .45, R * .02, R * .66, R * .12)
            c.stroke()
        n = 34 if veins else 12
        for i in range(n):
            f = i / (n - 1)
            x, y = R * (.32 + .34 * f), R * (-.005 + .125 * f ** 1.6)
            side = (-1 if i % 2 else 1) * R * (.075 + .02 * math.sin(i * 2.1))
            kit.dot(c, x - side * .2, y + side, R * (.018 if veins else .028), (1, .84, .24), a)
        for y in (-.045, 0, .045):
            kit.dot(c, R * .72, R * (.14 + y), R * .024, (.86, .10, .18), a)
    kit.bloom(c, R, op, bud, alpha, LAYERS, _closed, column, (.84, .16, .20) if veins else None, spin=.9)
