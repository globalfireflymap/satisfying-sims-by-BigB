"""Orchid: white and violet moth orchids in a dark jungle, growing in the shape of an orchid."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .physics import smooth

SKY = ((6, 26, 28), (16, 14, 38), (32, 46, 62))
RING, LIGHT, HALO = (.88, .80, 1), (.90, .72, 1), (.80, .70, 1)
PETAL = (.96, .84, .98)
ROOT, SCALE, TUNE = "D", "pentatonic_minor", (0, 2, 4, 3, 5, 3, 1, 2)

WHITE = ((0, (.78, .34, .72)), (.25, (.93, .74, .94)), (.65, (.98, .92, .99)), (1, (.95, .82, .97)))
LIP = ((0, (.98, .74, .20)), (.3, (.80, .10, .46)), (1, (.93, .22, .60)))


def inside(p):
    """The silhouette the buds fill: a moth orchid, two broad petals like wings."""
    ok = kit.lobe(p, 0, 432, 215, (0, 25), .6)
    for side in (-1, 1):
        ok |= kit.lobe(p, 1.32 * side, 436, 400, (0, 25), .60)
        ok |= kit.lobe(p, 2.42 * side, 425, 200, (0, -10), .6)
    return ok | (np.hypot(p[:, 0], (p[:, 1] - 120) / 1.3) < 85)


def loose_petals(rng, n):
    return kit.scatter(inside, rng, n)


def giant(c, o, size, alpha):
    draw(c, 450 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def draw(c, R, op, bud, veins=False, alpha=1.0):
    """Two broad petals over three narrow sepals, with a dark lip. `bud` is the direction of its top."""
    o = max(0.0, op)
    c.save()
    c.rotate(bud)
    if o < .45:
        kit.bud(c, R, alpha * (1 - smooth(.15, .45, o)), (.98, .86, .99), (.86, .62, .90), (.56, .28, .64), .85, 1.05, (.46, .60, .36))
    a = alpha * smooth(.05, .30, o)
    if a > 0:
        line, vein = R * (.004 if veins else .012), (.72, .24, .66) if veins else None
        for turn, length, width in ((2.42, .95, .50), (-2.42, .95, .50), (0, .97, .52), (1.32, .99, .98), (-1.32, .99, .98)):
            g = .3 + .7 * min(1.1, o)
            c.save()
            c.rotate(turn * (.35 + .65 * min(1, o)))
            kit.petal(c, "round" if width > .6 else "lotus", R * length * g, R * width * g, WHITE, a, line, (.22, .06, .26), vein)
            c.restore()
        g = smooth(.3, 1, o)
        for turn, length, width in ((2.55, .30, .24), (-2.55, .30, .24), (math.pi, .50, .34)):       # the lip
            c.save()
            c.rotate(turn)
            kit.petal(c, "notch" if turn == math.pi else "round", R * length * g, R * width * g, LIP, a, line, (.22, .02, .14))
            c.restore()
        kit.dot(c, 0, 0, R * .085 * g, (.98, .90, .98), a)
        kit.dot(c, -R * .05 * g, 0, R * .045 * g, (1, .80, .24), a)
    c.restore()
