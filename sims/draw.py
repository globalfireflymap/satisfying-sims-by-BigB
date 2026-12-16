"""Cairo drawing helpers: stage (cached background), glow, balls, text, particles."""
from __future__ import annotations

import math

import cairocffi as cairo
import numpy as np

from .theory import darken, lighten

TAU = 2 * math.pi


class Stage:
    def __init__(self, W: int, H: int, pw: int, ph: int, palette: dict, seed: int = 0):
        self.W, self.H, self.pw, self.ph = W, H, pw, ph
        self.palette = palette
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw, ph)
        self.ctx = cairo.Context(self.surface)
        self.ctx.scale(pw / W, ph / H)
        self.ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        self._bg = self._make_bg(seed)

    def _make_bg(self, seed: int):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.pw, self.ph)
        c = cairo.Context(s)
        c.scale(self.pw / self.W, self.ph / self.H)
        top, bot = self.palette["bg"]
        g = cairo.LinearGradient(0, 0, 0, self.H)
        g.add_color_stop_rgb(0, *top)
        g.add_color_stop_rgb(1, *bot)
        c.set_source(g)
        c.paint()
        rng = np.random.default_rng(seed)
        for _ in range(80):  # faint dust for depth
            c.set_source_rgba(1, 1, 1, float(rng.uniform(0.04, 0.2)))
            c.arc(float(rng.uniform(0, self.W)), float(rng.uniform(0, self.H)), float(rng.uniform(1, 3.4)), 0, TAU)
            c.fill()
        v = cairo.RadialGradient(self.W / 2, self.H / 2, min(self.W, self.H) * 0.34,
                                 self.W / 2, self.H / 2, max(self.W, self.H) * 0.78)
        v.add_color_stop_rgba(0, 0, 0, 0, 0)
        v.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        c.set_source(v)
        c.paint()
        return s

    def begin(self):
        c = self.ctx
        c.save()
        c.identity_matrix()
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_surface(self._bg, 0, 0)
        c.paint()
        c.restore()

    def frame_bytes(self):
        self.surface.flush()
        return self.surface.get_data()


def glow(ctx, x, y, r, color, alpha=0.35):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, color[0], color[1], color[2], alpha)
    g.add_color_stop_rgba(1, color[0], color[1], color[2], 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, TAU)
    ctx.fill()


def ball(ctx, x, y, r, color, glow_alpha=0.4):
    glow(ctx, x, y, min(r * 2.4, r + 110), color, glow_alpha * (1.0 if r < 80 else 0.6))
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r)
    hi = lighten(color, 0.55)
    g.add_color_stop_rgb(0, *hi)
    g.add_color_stop_rgb(0.55, *color)
    g.add_color_stop_rgb(1, *darken(color, 0.28))
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, TAU)
    ctx.fill()


def arc_glow(ctx, cx, cy, R, a0, a1, width, color, alpha=1.0):
    """Stroke an arc with a soft neon halo."""
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, a in ((width * 3.2, 0.07), (width * 1.9, 0.13), (width, 1.0)):
        ctx.set_source_rgba(color[0], color[1], color[2], a * alpha)
        ctx.set_line_width(w)
        ctx.new_sub_path()
        ctx.arc(cx, cy, R, a0, a1)
        ctx.stroke()


def text(ctx, s, x, y, size, color=(1, 1, 1), alpha=1.0, bold=True, shadow=True):
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    xb, yb, tw, th, _, _ = ctx.text_extents(s)
    px = x - tw / 2 - xb
    py = y - th / 2 - yb
    if shadow:
        ctx.set_source_rgba(0, 0, 0, 0.5 * alpha)
        ctx.move_to(px + size * 0.04, py + size * 0.05)
        ctx.show_text(s)
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    ctx.move_to(px, py)
    ctx.show_text(s)


def text_wrapped(ctx, s, x, y, size, max_chars, **kw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    y0 = y - (len(lines) - 1) * size * 0.6
    for i, ln in enumerate(lines):
        text(ctx, ln, x, y0 + i * size * 1.2, size, **kw)


class Particles:
    """Cheap particle system: sparks (with gravity) and expanding ripples."""

    def __init__(self):
        self.sparks = []   # [x, y, vx, vy, life, max_life, size, color, gravity]
        self.ripples = []  # [x, y, r, max_r, life, max_life, color, width]

    def burst(self, x, y, colors, n, speed, rng, life=(0.7, 1.5), size=(3, 8), gravity=700.0):
        for _ in range(n):
            a = rng.uniform(0, TAU)
            v = speed * rng.uniform(0.25, 1.0)
            L = rng.uniform(*life)
            self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v, L, L,
                                rng.uniform(*size), colors[int(rng.integers(0, len(colors)))], gravity])

    def ripple(self, x, y, color, max_r, life=0.45, width=5):
        self.ripples.append([x, y, 0.0, max_r, life, life, color, width])

    def update(self, dt):
        for p in self.sparks:
            p[3] += p[8] * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.sparks = [p for p in self.sparks if p[4] > 0]
        for r in self.ripples:
            r[4] -= dt
            r[2] = r[3] * (1 - r[4] / r[5])
        self.ripples = [r for r in self.ripples if r[4] > 0]

    def draw(self, ctx):
        for r in self.ripples:
            a = max(0.0, r[4] / r[5])
            ctx.set_source_rgba(r[6][0], r[6][1], r[6][2], 0.55 * a)
            ctx.set_line_width(r[7] * a + 1)
            ctx.arc(r[0], r[1], max(r[2], 1), 0, TAU)
            ctx.stroke()
        for p in self.sparks:
            a = max(0.0, p[4] / p[5])
            ctx.set_source_rgba(p[7][0], p[7][1], p[7][2], a)
            ctx.arc(p[0], p[1], p[6] * (0.4 + 0.6 * a), 0, TAU)
            ctx.fill()
