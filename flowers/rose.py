"""Rose: red roses on a dark wine sky, growing in the shape of a heart."""
from __future__ import annotations

import math

import numpy as np

from .draw import TAU, cairo
from .physics import smooth

SKY = ((26, 7, 24), (12, 14, 32), (54, 18, 40))
RING, LIGHT, HALO = (1, .74, .80), (1, .42, .50), (1, .42, .52)
PETAL = (.88, .13, .24)
ROOT, SCALE, TUNE = "F", "pentatonic_major", (0, 1, 2, 4, 5, 4, 2, 1)

# from the outside in: length, petals, width, turn, colour
LAYERS = ((1.00, 5, 1.22, .00, (.86, .10, .21)), (.82, 5, 1.20, .63, (.80, .07, .18)),
          (.64, 4, 1.30, .25, (.73, .05, .15)), (.47, 4, 1.35, .95, (.65, .035, .13)),
          (.32, 3, 1.55, .40, (.56, .02, .10)), (.19, 3, 1.60, 1.3, (.46, .01, .08)))


def inside(p):
    """The silhouette the buds fill: a heart."""
    x, y = p[:, 0] / 372, -(p[:, 1] + 30) / 372
    return (x * x + y * y - .62) ** 3 < x * x * y ** 3


def loose_petals(rng, n):
    r, a = 430 * np.sqrt(rng.uniform(0, 1, n)), rng.uniform(0, TAU, n)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def giant(c, o, size, alpha):
    draw(c, 440 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _petal(c, L, w):
    c.move_to(0, 0)
    c.curve_to(.18 * L, -.46 * w, .62 * L, -.60 * w, .90 * L, -.33 * w)
    c.curve_to(1.00 * L, -.20 * w, .97 * L, -.07 * w, L, .02 * w)   # a slightly wavy edge
    c.curve_to(1.02 * L, .14 * w, .98 * L, .25 * w, .88 * L, .35 * w)
    c.curve_to(.60 * L, .60 * w, .18 * L, .46 * w, 0, 0)
    c.close_path()


def _bud(c, R, a):
    """Closed bud seen from the side, pointing along +x."""
    c.save()
    c.scale(R, R)
    c.move_to(-.42, 0)
    c.curve_to(-.40, -.36, .10, -.44, .56, -.05)
    c.curve_to(.60, 0, .60, 0, .56, .05)
    c.curve_to(.10, .44, -.40, .36, -.42, 0)
    g = cairo.LinearGradient(0, -.34, 0, .34)
    g.add_color_stop_rgba(0, .98, .36, .46, a)
    g.add_color_stop_rgba(.45, .86, .10, .22, a)
    g.add_color_stop_rgba(1, .50, .02, .11, a)
    c.set_source(g)
    c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(.045)
    c.set_source_rgba(.42, .01, .09, .8 * a)      # wrapped petal edges
    c.move_to(.50, -.03)
    c.curve_to(.20, -.02, -.05, .10, -.20, .28)
    c.stroke()
    c.set_source_rgba(1, .66, .72, .55 * a)
    c.move_to(.46, -.08)
    c.curve_to(.20, -.24, -.05, -.26, -.22, -.20)
    c.stroke()
    for y, tip in ((-.30, .02), (.30, .02), (0, .10)):   # sepals
        c.move_to(-.50, 0)
        c.curve_to(-.42, y * 1.1 - .05, -.2, y * 1.25, tip, y * 1.05)
        c.curve_to(-.16, y * .7, -.26, y * .4 + .05, -.50, 0)
        c.set_source_rgba(.30, .56, .28, a)
        c.fill()
    c.restore()


def draw(c, R, op, bud, veins=False, alpha=1.0):
    """Rose at the origin. op 0 = closed bud pointing along `bud`, 1 = fully open."""
    o = max(0.0, op)
    c.save()
    c.rotate(bud)
    if o < .45:
        _bud(c, R, alpha * (1 - smooth(.15, .45, o)))
    show = alpha * smooth(.05, .30, o)
    if show > 0:
        for k, (size, count, width, turn, col) in enumerate(LAYERS):
            grow = smooth(0, 1, min(1, o) * 1.5 - .10 * (len(LAYERS) - 1 - k)) if o < 1 else o
            L = R * size * (.30 + .70 * grow)
            w = L * width
            spin = turn - 1.1 * (1 - min(1, o))         # the rose unwinds as it opens
            for j in range(count):
                c.save()
                c.rotate(spin + j * TAU / count)
                for q in (3, 2, 1):                     # soft shadow on the petals below
                    _petal(c, L * (1 + .018 * q), w * (1 + .02 * q))
                    c.set_source_rgba(.16, 0, .05, .13 * show)
                    c.fill()
                _petal(c, L, w)
                g = cairo.RadialGradient(0, 0, 0, 0, 0, L * 1.02)
                g.add_color_stop_rgba(0, col[0] * .30, 0, col[2] * .4, show)
                g.add_color_stop_rgba(.55, col[0] * .72, col[1] * .5, col[2] * .75, show)
                g.add_color_stop_rgba(.86, *col, show)
                g.add_color_stop_rgba(1, min(1, col[0] * 1.12 + .05), col[1] + .22, col[2] + .20, show)
                c.set_source(g)
                c.fill_preserve()
                g = cairo.LinearGradient(0, -w * .5, 0, w * .5)     # one side of each petal is in shade
                g.add_color_stop_rgba(0, 1, .55, .60, .20 * show)
                g.add_color_stop_rgba(.4, 1, .5, .55, 0)
                g.add_color_stop_rgba(1, .12, 0, .05, .42 * show)
                c.set_source(g)
                c.fill_preserve()
                c.set_source_rgba(1, .60, .66, .34 * show)
                c.set_line_width(R * (.006 if veins else .014))
                c.stroke()
                if veins:
                    c.set_line_width(R * .003)
                    for v in (-.30, -.18, -.06, .07, .19, .30):
                        c.move_to(.35 * L, v * w * .5)
                        c.curve_to(.55 * L, v * w * .9, .75 * L, v * w * 1.05, (.93 - abs(v) * .25) * L, v * w)
                        c.set_source_rgba(.35, 0, .08, .20 * show)
                        c.stroke()
                c.restore()
        c.set_line_cap(cairo.LINE_CAP_ROUND)            # the tight spiral in the middle
        c.set_line_width(R * .022)
        c.set_source_rgba(.98, .45, .52, .55 * show)
        for i in range(37):
            a, r = i * .28, R * (.012 + .0028 * i)
            c.line_to(r * math.cos(a), r * math.sin(a))
        c.stroke()
    c.restore()
