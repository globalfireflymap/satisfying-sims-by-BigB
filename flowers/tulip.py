"""Tulip: orange tulips over a dark spring garden, growing in the shape of a tulip."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import cairo

SKY = ((8, 28, 30), (14, 22, 18), (34, 52, 34))
RING, LIGHT, HALO = (.90, .94, .68), (1, .62, .30), (.86, .84, .50)
PETAL = (1, .44, .16)
ROOT, SCALE, TUNE = "Bb", "pentatonic_major", (0, 2, 1, 3, 5, 4, 3, 2)

FRONT = ((0, (.98, .78, .22)), (.28, (1, .55, .14)), (.7, (.98, .34, .13)), (1, (1, .58, .28)))
SIDE = ((0, (.86, .52, .12)), (.4, (.90, .30, .09)), (1, (.96, .42, .18)))
BACK = ((0, (.62, .20, .05)), (.6, (.74, .18, .06)), (1, (.86, .30, .12)))


def inside(p):
    """The silhouette the buds fill: a tulip with its stem and two leaves."""
    x, y = p[:, 0], p[:, 1]
    top = -250 - 175 * np.abs(np.cos(np.pi * x / 235)) ** 1.4      # three points along the rim
    half = np.where(y < -60, 258 - 18 * ((y + 60) / 200) ** 2, 258 * np.sqrt(np.clip(1 - ((y + 60) / 215) ** 2, 0, 1)))
    cup = (y > top) & (np.abs(x) < half)
    stem = (np.abs(x) < 34) & (y > 100) & (y < 432)
    leaves = kit.lobe(p, .72, 410, 120, (0, 425)) | kit.lobe(p, -.72, 410, 120, (0, 425))
    return (cup | stem | leaves) & (np.hypot(x, y) < 436)


def loose_petals(rng, n):
    return kit.scatter(inside, rng, n)


def giant(c, o, size, alpha):
    c.save()
    c.translate(0, 20)
    draw(c, 440 * size, o, -math.pi / 2, veins=True, alpha=alpha)
    c.restore()


def draw(c, R, op, bud, veins=False, alpha=1.0):
    """A tulip seen from the side, pointing along `bud`; the petals lean out as it opens."""
    o = max(0.0, op)
    c.save()
    c.rotate(bud)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(.36, .62, .30, alpha)
    c.set_line_width(R * .085)
    c.move_to(-R * .98, 0)
    c.line_to(-R * .55, 0)
    c.stroke()
    for side in (-1, 1):                                # two small leaves
        c.save()
        c.translate(-R * .95, 0)
        c.rotate(side * .62)
        kit.petal(c, "lotus", R * .62, R * .20, ((0, (.20, .44, .20)), (1, (.42, .68, .34))), alpha, R * .006)
        c.restore()
    c.translate(-R * .60, 0)
    L, w = R * (.98 + .54 * o), R * (.36 + .46 * o)
    vein = (.62, .14, .03) if veins else None
    line = R * (.004 if veins else .012)
    for shape, lean, length, width, stops in (("lotus", .17, .97, .95, BACK), ("lotus", -.17, .97, .95, BACK),
                                              ("lotus", .36, .98, .82, SIDE), ("lotus", -.36, .98, .82, SIDE), ("lotus", 0, .93, 1.12, FRONT)):
        c.save()
        c.rotate(lean * (.25 + .75 * o))
        kit.petal(c, shape, L * length, w * width, stops, alpha, line, (.20, .03, .02), vein)
        if o < .6:                                      # closed tulips are still green
            g = cairo.LinearGradient(0, 0, L, 0)
            g.add_color_stop_rgba(0, .36, .60, .24, alpha * (1 - o / .6))
            g.add_color_stop_rgba(.9, .62, .66, .22, .25 * alpha * (1 - o / .6))
            kit.outline(c, shape, L * length, w * width)
            c.set_source(g)
            c.fill()
        c.restore()
    c.restore()
