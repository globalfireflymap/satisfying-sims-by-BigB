"""Building blocks for flowers: petal outlines, rings of shaded petals, closed buds, silhouettes."""
from __future__ import annotations

import math
from collections import namedtuple

import numpy as np

from .draw import TAU, cairo
from .physics import smooth

# A ring of petals. size and width are relative to the flower; stops shade each petal from base to tip.
Layer = namedtuple("Layer", "shape size count width turn stops")
GREEN = (.30, .56, .28)


def outline(c, shape, L, w):
    """One petal from the origin to (L, 0); w is its width."""
    half = {
        "round": ((.18, .46, .62, .60, .90, .33), (1.0, .20, 1.0, .08, 1.0, 0)),
        "lotus": ((.20, .42, .58, .72, .84, .26), (.92, .12, .97, .04, 1.0, 0)),
        "strap": ((.15, .42, .55, .62, .84, .30), (.93, .19, .98, .08, 1.0, 0)),
        "notch": ((.14, .30, .42, .66, .84, .40), (.96, .30, 1.02, .16, .99, .09), (.96, .05, .93, .02, .90, 0)),
        "wavy": ((.16, .30, .40, .58, .66, .50), (.72, .47, .76, .56, .84, .46), (.92, .40, .90, .28, .97, .22), (1.02, .14, .96, .08, 1.0, 0)),
    }[shape]
    c.move_to(0, 0)
    for x1, y1, x2, y2, x, y in half:
        c.curve_to(x1 * L, -y1 * w, x2 * L, -y2 * w, x * L, -y * w)
    ends = [(0, 0)] + [(s[4], s[5]) for s in half]
    for (x1, y1, x2, y2, _, _), (x, y) in zip(reversed(half), reversed(ends[:-1])):   # the same way back
        c.curve_to(x2 * L, y2 * w, x1 * L, y1 * w, x * L, y * w)
    c.close_path()


def petal(c, shape, L, w, stops, a, line, shadow=(.05, .02, .08), veins=None):
    """A shaded petal along +x with a soft shadow, a lit side and a thin bright edge."""
    for q in (2, 1):
        outline(c, shape, L * (1 + .02 * q), w * (1 + .035 * q))
        c.set_source_rgba(*shadow, .15 * a)
        c.fill()
    outline(c, shape, L, w)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, L * 1.02)
    for s, col in stops:
        g.add_color_stop_rgba(s, *col, a)
    c.set_source(g)
    c.fill_preserve()
    g = cairo.LinearGradient(0, -w * .5, 0, w * .5)
    g.add_color_stop_rgba(0, 1, 1, 1, .20 * a)
    g.add_color_stop_rgba(.42, 1, 1, 1, 0)
    g.add_color_stop_rgba(1, *shadow, .34 * a)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(1, 1, 1, .30 * a)
    c.set_line_width(line)
    c.stroke()
    if veins:
        c.set_line_width(line * .8)
        c.set_source_rgba(*veins, .30 * a)
        for v in (-.32, -.19, -.07, .07, .19, .32):
            c.move_to(.14 * L, v * w * .3)
            c.curve_to(.40 * L, v * w * .9, .65 * L, v * w * 1.05, (.88 - abs(v) * .3) * L, v * w * .9)
            c.stroke()


def bud(c, R, a, light, mid, dark, length=1.0, width=1.0, sepal=GREEN):
    """Closed bud seen from the side, pointing along +x."""
    c.save()
    c.scale(R * length, R * width)
    c.move_to(-.42, 0)
    c.curve_to(-.40, -.36, .10, -.44, .56, -.05)
    c.curve_to(.60, 0, .60, 0, .56, .05)
    c.curve_to(.10, .44, -.40, .36, -.42, 0)
    g = cairo.LinearGradient(0, -.34, 0, .34)
    for s, col in ((0, light), (.45, mid), (1, dark)):
        g.add_color_stop_rgba(s, *col, a)
    c.set_source(g)
    c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(.045)
    c.set_source_rgba(*(v * .85 for v in dark), .8 * a)      # wrapped petal edges
    c.move_to(.50, -.03)
    c.curve_to(.20, -.02, -.05, .10, -.20, .28)
    c.stroke()
    c.set_source_rgba(*(v + (1 - v) * .5 for v in light), .55 * a)
    c.move_to(.46, -.08)
    c.curve_to(.20, -.24, -.05, -.26, -.22, -.20)
    c.stroke()
    for y, tip in ((-.30, .02), (.30, .02), (0, .10)):   # sepals
        c.move_to(-.50, 0)
        c.curve_to(-.42, y * 1.1 - .05, -.2, y * 1.25, tip, y * 1.05)
        c.curve_to(-.16, y * .7, -.26, y * .4 + .05, -.50, 0)
        c.set_source_rgba(*sepal, a)
        c.fill()
    c.restore()


def bloom(c, R, op, turn, alpha, layers, closed, centre=None, veins=None, spin=.5):
    """A flower seen from above. op 0 = closed bud pointing along `turn`, 1 = fully open.

    closed(c, R, alpha) draws the bud, centre(c, R, alpha) what sits in the middle."""
    o = max(0.0, op)
    c.save()
    c.rotate(turn)
    if o < .45:
        closed(c, R, alpha * (1 - smooth(.15, .45, o)))
    show = alpha * smooth(.05, .30, o)
    if show > 0:
        n = len(layers)
        for k, y in enumerate(layers):                      # outer petals open last
            grow = smooth(0, 1, min(1, o) * 1.4 - .4 * (n - 1 - k) / max(1, n - 1)) if o < 1 else o
            L = R * y.size * (.30 + .70 * grow)
            w = L * y.width * (.55 + .45 * min(1, grow))
            for j in range(y.count):
                c.save()
                c.rotate(y.turn - spin * (1 - min(1, o)) + j * TAU / y.count)
                petal(c, y.shape, L, w, y.stops, show, R * (.004 if veins else .012), veins=veins)
                c.restore()
        if centre:
            centre(c, R * (.5 + .5 * min(1, o)), show)
    c.restore()


def dot(c, x, y, r, col, a):
    c.new_sub_path()
    c.arc(x, y, r, 0, TAU)
    c.set_source_rgba(*col, a)
    c.fill()


def polar(p):
    """Radius and angle of the points p; angle 0 points up."""
    return np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 0], -p[:, 1])


def lobe(p, angle, length, width, start=(0, 0), peak=.55):
    """Mask of a pointed petal from `start`; angle 0 points up, peak is where it is widest."""
    q = p - np.array(start, float)
    u = (q[:, 0] * math.sin(angle) - q[:, 1] * math.cos(angle)) / length
    v = np.abs(q[:, 0] * math.cos(angle) + q[:, 1] * math.sin(angle))
    k = np.clip(u, 0, 1) ** (math.log(.5) / math.log(peak))
    return (u > 0) & (u < 1) & (v < width / 2 * np.sin(np.pi * k) ** .7)


def scatter(inside, rng, n):
    """n random points inside a silhouette: where the giant flower breaks into petals."""
    p = rng.uniform(-440, 440, (n * 12, 2))
    p = p[inside(p)]
    return p[np.arange(n) % len(p)]


def scatter_disc(rng, n, r=430):
    d, a = r * np.sqrt(rng.uniform(0, 1, n)), rng.uniform(0, TAU, n)
    return np.stack([d * np.cos(a), d * np.sin(a)], 1)
