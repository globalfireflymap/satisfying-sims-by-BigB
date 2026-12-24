"""Small drawing helpers shared by every flower."""
from __future__ import annotations

import math
import sys

try:
    import cairocffi as cairo
except (ImportError, OSError):  # Windows: `pip install pycairo` ships its own cairo DLL
    import cairo

TAU = 2 * math.pi
FONT = "Segoe UI" if sys.platform == "win32" else "Open Sans"   # apt: fonts-open-sans
GOLD, WHITE = (1.0, 0.80, 0.36), (1.0, 0.99, 0.95)


def petal_path(c, L, w):
    c.move_to(0, 0)
    c.curve_to(.16 * L, -.16 * w, .32 * L, -.5 * w, .58 * L, -.5 * w)
    c.curve_to(.80 * L, -.5 * w, .92 * L, -.17 * w, L, 0)
    c.curve_to(.93 * L, .20 * w, .78 * L, .53 * w, .56 * L, .51 * w)
    c.curve_to(.31 * L, .49 * w, .15 * L, .15 * w, 0, 0)
    c.close_path()


def _glow_gradient(x, y, r, col, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    for s in (0, .15, .3, .5, .75, 1):
        g.add_color_stop_rgba(s, *col, a * (1 - s) ** 2.2)
    return g


_glows = {}


def glow(c, x, y, r, col, a):
    if a <= 0 or r <= 0:
        return
    if not 50 <= r <= 130:
        c.set_source(_glow_gradient(x, y, r, col, a))
        c.arc(x, y, r, 0, TAU)
        c.fill()
        return
    if col not in _glows:   # the common sizes are drawn once and stamped: much faster
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 160, 160)
        g = cairo.Context(s)
        g.set_source(_glow_gradient(80, 80, 80, col, 1))
        g.paint()
        _glows[col] = s
    c.save()
    c.translate(x, y)
    c.scale(r / 80, r / 80)
    c.set_source_surface(_glows[col], -80, -80)
    c.paint_with_alpha(min(1, a))
    c.restore()


def label(c, s, x, y, size, a, col=WHITE, width=1000, lines=1):
    """Centred, outlined text. Wraps to at most `lines` lines, then shrinks to fit `width`."""
    if a <= 0 or not s:
        return
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    rows, words = [], s.split()
    for w in words:
        if rows and (len(rows) == lines or c.text_extents(rows[-1] + " " + w)[2] <= width):
            rows[-1] += " " + w
        else:
            rows.append(w)
    widest = max((c.text_extents(r)[2] for r in rows), default=1)
    size *= min(1, width / max(widest, 1))
    c.set_font_size(size)
    for k, row in enumerate(rows):
        xb, _, tw = c.text_extents(row)[:3]
        c.new_path()
        c.move_to(x - tw / 2 - xb, y + k * size * 1.2)
        c.text_path(row)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(.01, .02, .08, .75 * a)
        c.set_line_width(size * .16)
        c.stroke_preserve()
        c.set_source_rgba(*col, a)
        c.fill()
