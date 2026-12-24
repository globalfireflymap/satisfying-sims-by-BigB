"""Lavender: purple sprigs on a summer night, growing in the shape of a tied bunch."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import cairo

SKY = ((14, 12, 40), (10, 26, 32), (40, 32, 76))
RING, LIGHT, HALO = (.82, .76, 1), (.70, .56, 1), (.68, .58, 1)
PETAL = (.66, .50, .95)
ROOT, SCALE, TUNE = "A", "pentatonic_minor", (0, 3, 2, 4, 1, 3, 5, 4)

FLORET = (((.58, .38, .94), (.80, .64, 1.0)), ((.50, .30, .88), (.70, .52, 1.0)), ((.68, .48, .98), (.90, .78, 1.0)))


def inside(p):
    """The silhouette the buds fill: a bunch of three lavender sprigs, tied near the bottom."""
    base = (0, 418)
    ok = kit.lobe(p, 0, 840, 235, base, .62)
    for side in (-1, 1):
        ok |= kit.lobe(p, .42 * side, 760, 215, base, .64)
    return ok & (np.hypot(p[:, 0], p[:, 1]) < 432)


def loose_petals(rng, n):
    return kit.scatter(inside, rng, n)


def giant(c, o, size, alpha):
    c.save()                                            # three sprigs, like the bunch it grew from
    c.translate(0, 400)
    for a in (-.42, .42, 0):
        c.save()
        c.rotate(a)
        c.translate(0, -400)
        draw(c, 415 * size, o, -math.pi / 2, veins=True, alpha=alpha)
        c.restore()
    c.restore()


def draw(c, R, op, bud, veins=False, alpha=1.0):
    """A sprig along `bud`; its florets open from the bottom to the top."""
    o = max(0.0, op)
    c.save()
    c.rotate(bud)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(.36, .56, .34, alpha)
    c.set_line_width(R * (.022 if veins else .05))
    c.move_to(-R * .95, 0)
    c.line_to(R * .70, 0)
    c.stroke()
    rows = 19 if veins else 8
    columns = (-1, 1, -.5, .5, 0) if veins else (-1, 1, 0)
    for k in range(rows):
        f = k / (rows - 1)
        grow = max(0.0, min(1.12, o * 1.8 - .8 * f))
        taper = 1 - .62 * f ** 2.2                      # a slim spike, pointed at the top
        size = R * (.135 if veins else .30) * (.55 + .45 * taper) * (.50 + .50 * grow)
        spread = R * (.17 if veins else .20) * taper * (.45 + .55 * grow)
        for y in columns:
            pick = (k * 2 + round(y * 2)) % 3
            ripe = min(1, grow)                         # closed florets are still green
            dark, light = (tuple(g + (v - g) * ripe for g, v in zip(green, col))
                           for green, col in zip(((.20, .36, .26), (.36, .54, .38)), FLORET[pick]))
            c.save()
            c.translate(R * (-.45 + 1.22 * f - abs(y) * .07), y * spread)
            c.rotate(y * .85)
            kit.petal(c, "round", size, size * .95, ((0, dark), (.5, dark), (1, light)), alpha, R * .006, (.08, .03, .18))
            if grow > .5 and (pick == 0 or not veins):  # an open floret shows a pale throat
                kit.dot(c, size * .60, 0, size * .15, (.94, .88, 1), alpha * (grow - .5) * 1.6)
            c.restore()
    c.restore()
