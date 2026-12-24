"""Jasmine: white stars on a midnight sky, growing in the shape of one giant jasmine."""
from __future__ import annotations

import math

import numpy as np

from .draw import TAU, cairo, petal_path
from .physics import smooth

SKY = ((7, 10, 34), (10, 26, 44), (20, 30, 62))     # top, bottom, light behind the ring
RING, LIGHT, HALO = (.72, .80, 1), (.86, .90, 1), (.62, .72, 1)
PETAL = (.98, .97, .97)
ROOT, SCALE, TUNE = "D", "pentatonic_major", (0, 2, 4, 5, 4, 2, 3, 1)


def petal_half_width(u):
    """Half width of a unit-length petal at position u along it."""
    return 0.31 * np.sin(np.pi * np.clip(u, 0, 1) ** 0.85) ** 0.8


def inside(p):
    """The silhouette the buds fill: a five-petal jasmine."""
    size = 432.0
    ok = np.hypot(p[:, 0], p[:, 1]) < 60
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        u = (p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a)) / size
        v = (-p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)) / size
        ok |= (u > 0) & (u < 1) & (np.abs(v) < petal_half_width(u))
    return ok


def loose_petals(rng, n):
    """Where the giant flower breaks into petals."""
    u = rng.uniform(.08, .98, n)
    v = rng.uniform(-1, 1, n) * petal_half_width(u)
    a = -math.pi / 2 + rng.integers(0, 5, n) * TAU / 5
    return np.stack([u * np.cos(a) - v * np.sin(a), u * np.sin(a) + v * np.cos(a)], 1) * 470


def giant(c, o, size, alpha):
    # stays aligned with the flowers it grew from
    draw(c, 474 * size, o, -math.pi / 2, veins=True, alpha=alpha, slim=.84)


def draw(c, R, op, bud, veins=False, alpha=1.0, slim=1.0):
    """Jasmine at the origin. op 0 = furled bud pointing along `bud`, 1 = fully open."""
    o = max(0.0, op)
    c.save()
    shift = -0.42 * R * max(0.0, 1 - o)
    c.translate(shift * math.cos(bud), shift * math.sin(bud))
    if o < 0.98:  # green calyx behind the bud
        c.save()
        c.rotate(bud)
        c.scale(R, R)
        c.set_source_rgba(.30, .52, .27, alpha * (1 - smooth(.6, .98, o)))
        c.move_to(-.16, 0)
        c.curve_to(-.1, -.2, .12, -.2, .34, -.13)
        c.line_to(.22, 0)
        c.line_to(.34, .13)
        c.curve_to(.12, .2, -.1, .2, -.16, 0)
        c.fill()
        c.restore()
    L, w = R * (.86 + .14 * o), R * (.27 + .37 * o) * slim
    pink = max(0.0, 1 - 1.3 * o)
    for d in (2, -2, 1, -1, 0):
        c.save()
        c.rotate(bud + d * TAU / 5 * o)
        if o > .25:  # soft shadow so overlapping petals separate
            for k in range(8):
                c.save()
                c.translate(0, R * .005 * (k + 1))
                petal_path(c, L * 1.005, w * (1.01 + .012 * k))
                c.set_source_rgba(.10, .13, .30, .048 * alpha)
                c.fill()
                c.restore()
        petal_path(c, L, w)
        g = cairo.LinearGradient(0, 0, L, 0)
        g.add_color_stop_rgba(0, .80, .84, .48, alpha)
        g.add_color_stop_rgba(.20, .97, .95, .80, alpha)
        g.add_color_stop_rgba(.5, .985, .98 - .16 * pink, .955 - .10 * pink, alpha)
        g.add_color_stop_rgba(1, .93 + .04 * pink, .93 - .25 * pink, .99 - .16 * pink, alpha)
        c.set_source(g)
        c.fill_preserve()
        g = cairo.LinearGradient(0, -w / 2, 0, w / 2)  # curved across the width
        g.add_color_stop_rgba(0, .42, .46, .72, .46 * alpha)
        g.add_color_stop_rgba(.38, 1, 1, 1, 0)
        g.add_color_stop_rgba(.62, 1, 1, 1, 0)
        g.add_color_stop_rgba(1, .42, .46, .72, .36 * alpha)
        c.set_source(g)
        c.fill()
        if veins and o > .3:
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            for v in (-.34, -.2, -.08, .05, .18, .32):
                c.move_to(.12 * L, v * w * .15)
                c.curve_to(.35 * L, v * w, .65 * L, v * w * 1.1, (.93 - abs(v) * .4) * L, v * w * .35)
                c.set_source_rgba(.55, .58, .78, .38 * alpha * smooth(.3, 1, o))
                c.set_line_width(R * .005)
                c.stroke()
        c.restore()
    if o > .35:  # throat and stamens
        k = smooth(.35, 1, o)
        g = cairo.RadialGradient(0, 0, 0, 0, 0, R * .22)
        g.add_color_stop_rgba(0, .62, .66, .22, .9 * k * alpha)
        g.add_color_stop_rgba(.5, .90, .84, .42, .5 * k * alpha)
        g.add_color_stop_rgba(1, 1, .95, .7, 0)
        c.set_source(g)
        c.arc(0, 0, R * .22, 0, TAU)
        c.fill()
        for a in (.6, 3.5):
            x, y = R * .05 * math.cos(bud + a), R * .05 * math.sin(bud + a)
            c.set_source_rgba(.98, .80, .25, k * alpha)
            c.arc(x, y, R * .042 * k, 0, TAU)
            c.fill()
            c.set_source_rgba(1, .95, .65, k * alpha)
            c.arc(x - R * .01, y - R * .012, R * .018 * k, 0, TAU)
            c.fill()
    c.restore()
