"""Draws one frame at any time t. Particles are closed-form in t, so frames can be drawn in any order."""
from __future__ import annotations

import math

import cairocffi as cairo
import numpy as np

from sims.draw import TAU, text

from . import story as S

IRON, IRON_D, IRON_L = (0.45, 0.32, 0.24), (0.27, 0.18, 0.14), (0.62, 0.47, 0.36)
YELLOW, YELLOW_D, STEEL, DARK = (0.97, 0.72, 0.13), (0.72, 0.48, 0.05), (0.78, 0.82, 0.86), (0.16, 0.18, 0.21)


class Film:
    def __init__(self, sim, scale=1.0):
        self.sim, self.scale = sim, scale
        self.pw, self.ph = (int(round(v * scale / 2)) * 2 for v in (S.W, S.H))
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.pw, self.ph)
        self.c = cairo.Context(self.surface)
        self.c.set_line_join(cairo.LINE_JOIN_ROUND)
        self.rest = [[(k, [(x, -(h - sec["h0"])) for x, h in q]) for part in sec["parts"] for k, q in part]
                     for sec in S.SECTIONS]
        ts = np.arange(0, S.DURATION, 1 / 120)          # blade angle = integral of its speed
        self.blade = ts, np.cumsum([S.saw_speed(t) for t in ts]) / 120 * 19.0
        self._sparks(np.random.default_rng(5))
        self._dust(np.random.default_rng(6))
        self.puff = self._puff_sprite()
        self.bg = self._backdrop()

    # -- prepared particles -------------------------------------------------------
    def _sparks(self, rng):
        rows = []
        for t in np.arange(20, 64, 1 / 170):
            cut = S.cutting(t)
            if not cut:
                continue
            y = S.GROUND - S.CUTS[cut[0]][0]
            burst = 0.65 + 0.35 * math.sin(t * 7) * math.sin(t * 2.3)
            if rng.random() > burst:
                continue
            chip = rng.random() < 0.13                  # dull chips that rain to the ground
            a = rng.normal(-1.9 if rng.random() < 0.7 else 0.5, 0.55)
            v = rng.uniform(120, 260) if chip else rng.uniform(260, 820)
            rows.append((t, cut[1], y, v * math.cos(a), v * math.sin(a), 1.7 if chip else rng.uniform(.2, .75), chip))
        self.sparks = np.array(rows)

    def _dust(self, rng):
        rows = []
        for t, x, p in self.sim["dust"]:
            last = t > S.PULLS[7]["snap"]
            for _ in range(int(3 + 9 * p)):
                rows.append((t, x + rng.uniform(-40, 40), S.GROUND - rng.uniform(0, 14),
                             rng.normal(0, 190 + 260 * p), -rng.uniform(10, 60 + 120 * p),
                             rng.uniform(18, 34), rng.uniform(50, 90 + 110 * p), rng.uniform(1.8, 3.4 + last),
                             rng.uniform(.16, .34)))
        t8 = next((d[0] for d in self.sim["dust"] if d[0] > S.PULLS[7]["free"] + .3), S.PULLS[7]["free"])
        for _ in range(46):                             # the last collapse rolls across the whole picture
            rows.append((t8 + rng.uniform(0, .5), S.CX + rng.uniform(-260, 260), S.GROUND - rng.uniform(0, 40),
                         rng.normal(0, 900), -rng.uniform(20, 260), 40, rng.uniform(170, 330),
                         rng.uniform(4.5, 8.0), rng.uniform(.16, .3)))
        self.dust = np.array(rows)

    def _puff_sprite(self):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 128, 128)
        c = cairo.Context(s)
        g = cairo.RadialGradient(64, 64, 0, 64, 64, 64)
        for at, a in ((0, .95), (.45, .6), (.8, .16), (1, 0)):
            g.add_color_stop_rgba(at, .80, .74, .66, a)
        c.set_source(g)
        c.paint()
        return s

    # -- backdrop -----------------------------------------------------------------
    def _backdrop(self):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.pw, self.ph)
        c = cairo.Context(s)
        c.scale(self.pw / S.W, self.ph / S.H)
        g = cairo.LinearGradient(0, 0, 0, S.GROUND)
        g.add_color_stop_rgb(0, .55, .78, .95)
        g.add_color_stop_rgb(1, .88, .95, .99)
        c.set_source(g)
        c.paint()
        g = cairo.LinearGradient(0, S.GROUND, 0, S.H)
        g.add_color_stop_rgb(0, .55, .72, .42)
        g.add_color_stop_rgb(1, .40, .58, .31)
        c.set_source(g)
        c.rectangle(0, S.GROUND, S.W, S.H - S.GROUND)
        c.fill()
        c.set_source_rgb(.44, .61, .33)
        c.rectangle(0, S.GROUND, S.W, 5)
        c.fill()
        return s

    def _sky(self, t):
        """Slow clouds, and birds that cross now and then."""
        c = self.c
        for x, y, w in ((300, 190, 1.0), (1180, 300, .7), (1750, 150, .85)):
            c.save()
            c.translate((x + t * 3.2 * w) % 2300 - 190, y)
            c.scale(w, w)
            c.set_source_rgba(1, 1, 1, .5)
            c.new_path()
            for dx, dy, r in ((-70, 8, 30), (-28, -12, 44), (28, -6, 38), (74, 10, 27)):
                c.new_sub_path()
                c.arc(dx, dy, r, 0, TAU)
            c.rectangle(-72, 6, 146, 31)
            c.fill()
            c.restore()
        for t0, y0, way in ((2, 230, 1), (29, 330, -1), (77, 250, -1), (104, 300, 1), (136, 260, -1)):
            s = t - t0
            if not 0 < s < 17:
                continue
            for i in range(5):                          # a loose V
                x = (-60 if way > 0 else S.W + 60) + way * (s * 135 - abs(i - 2) * 38)
                y = y0 + (i - 2) * 24 + 16 * math.sin(s * .8 + i)
                flap = 8 * math.sin(s * 9 + i * 1.3)
                self._line(3, (.25, .30, .38), (x - 13, y - flap), (x, y), (x + 13, y - flap))

    # -- iron -----------------------------------------------------------------------
    def _line(self, w, col, *pts):
        c = self.c
        c.set_line_width(w)
        c.set_source_rgb(*col)
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.stroke()

    def panel(self, kind, q):
        c = self.c
        a, b, d, e = q                                  # bottom-left, bottom-right, top-right, top-left

        def at(u, v):
            lo = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            hi = (e[0] + (d[0] - e[0]) * u, e[1] + (d[1] - e[1]) * u)
            return lo[0] + (hi[0] - lo[0]) * v, lo[1] + (hi[1] - lo[1]) * v

        def fill(col, alpha=1.0):
            c.set_source_rgba(*col, alpha)
            c.move_to(*a)
            for p in (b, d, e):
                c.line_to(*p)
            c.close_path()
            c.fill()

        c.set_line_cap(cairo.LINE_CAP_ROUND)
        if kind == "scrap":
            fill(IRON_D)
            return
        if kind == "mast":
            fill(IRON)
            self._line(2, IRON_D, a, e)
            for v in (.2, .4, .6, .8):
                p, r = at(0, v), at(1, v)
                self._line(3.5, IRON_D, (p[0] - 5, p[1]), (r[0] + 5, r[1]))
            return
        if kind == "deck":
            fill(IRON)
            self._line(4, IRON_D, a, b)
            self._line(4, IRON_L, e, d)
            for k in range(1, 6):
                self._line(2, IRON_D, at(k / 6, .12), at(k / 6, .8))
            return
        if kind == "arch":
            fill(IRON)
            self._line(3, IRON_D, a, e)
            self._line(3, IRON_D, b, d)
            self._line(2, IRON_L, a, d)
            return
        fill(IRON, .30)                                 # lattice: far side showing through
        wide = math.dist(at(0, .5), at(1, .5))
        tall = math.dist(a, e)
        n = max(1, round(tall / max(wide, 14)))
        w = min(4.0, max(2.2, wide * .06))
        for k in range(n):
            v0, v1 = k / n, (k + 1) / n
            self._line(w, IRON_D, at(0, v0), at(1, v1))
            self._line(w, IRON, at(1, v0), at(0, v1))
            self._line(w, IRON, at(0, v1), at(1, v1))
        self._line(w, IRON, a, b)
        self._line(w * 1.9, IRON_D, a, e)
        self._line(w * 1.9, IRON_D, b, d)
        self._line(w * .7, IRON_L, a, e)
        self._line(w * .7, IRON_L, b, d)

    def _heat(self, t):
        """Break lines: dashed marks before the cut, a glowing then dark slit after it."""
        c = self.c
        for k, (h, t0, t1) in enumerate(S.CUTS):
            # cut 0 lies inside the lowest section, cut 1 tops it, cuts 2..7 climb from there
            owner = 7 if k < 2 else 8 - k
            if t >= S.PULLS[owner]["snap"] or t < S.APPEAR:
                continue
            y, w, dx = S.GROUND - h, S.outer(h) + 2, S.bend(t, h) + S.buzz(t)
            spans = [(-w, -S.inner(h)), (S.inner(h), w)] if k == 0 else [(-w, w)]
            front = -w - 1 if t < t0 else w if t >= t1 else S.saw_pos(t)[0] + S.BLADE_R - 4 - S.CX
            for a, b in spans:
                m = min(max(front, a), b)
                if m < b and 14 < t:                    # marked but not cut yet
                    c.set_line_cap(cairo.LINE_CAP_BUTT)
                    c.set_dash([9, 6])
                    c.set_source_rgba(1, .92, .35, .9 * S.ease(t - 14))
                    c.set_line_width(3)
                    c.move_to(S.CX + dx + m, y)
                    c.line_to(S.CX + dx + b, y)
                    c.stroke()
                    c.set_dash([])
                n = max(1, int((m - a) / 14))
                for i in range(n if m > a else 0):      # heat fades with the time since the blade passed
                    x0, x1 = a + (m - a) * i / n, a + (m - a) * (i + 1) / n
                    age = max(0, t - (t0 + (t1 - t0) * ((x0 + x1) / 2 + w) / (2 * w)))
                    hot = math.exp(-age / 4.5)
                    for lw, al in ((16, .22 * hot), (8, .45 * hot)):
                        c.set_source_rgba(1, .45, .08, al)
                        c.set_line_width(lw)
                        c.move_to(S.CX + dx + x0, y)
                        c.line_to(S.CX + dx + x1, y)
                        c.stroke()
                    c.set_source_rgb(.12 + .88 * hot, .09 + .71 * hot, .08 + .32 * hot)
                    c.set_line_width(3.5)
                    c.move_to(S.CX + dx + x0, y)
                    c.line_to(S.CX + dx + x1, y)
                    c.stroke()

    def _tower(self, t):
        c = self.c
        if t < S.APPEAR - .3:
            return
        u = S.ease((t - S.APPEAR + .3) / .9)
        if u < 1:
            c.push_group()
        c.save()
        c.translate(0, 40 * (1 - u))
        for k in range(7, -1, -1):
            if t >= S.PULLS[k]["snap"]:
                continue
            h0 = S.SECTIONS[k]["h0"]
            x, y, ang = S.standing_pose(t, h0)
            c.save()
            c.translate(x, y - h0)
            c.rotate(ang)
            for kind, q in self.rest[k]:
                self.panel(kind, q)
            c.restore()
        self._heat(t)
        c.restore()
        if u < 1:
            c.pop_group_to_source()
            c.paint_with_alpha(u)

    def _pieces(self, f):
        c = self.c
        for o in self.sim["objects"]:
            i = f - o["f0"]
            if not 0 <= i < len(o["poses"]):
                continue
            x, y, a = (float(v) for v in o["poses"][i])
            c.save()
            c.translate(x, y)
            c.rotate(a)
            for kind, q in o["panels"]:
                self.panel(kind, q)
            c.restore()

    # -- machines -------------------------------------------------------------------
    def _box(self, x, y, w, h, col, edge=None):
        c = self.c
        c.rectangle(x, y, w, h)
        c.set_source_rgb(*col)
        c.fill_preserve()
        c.set_source_rgb(*(edge or DARK))
        c.set_line_width(3)
        c.stroke()

    def _truss(self, x0, y0, x1, y1, w, col, edge, step=None):
        """Lattice beam between two points."""
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, round(L / (step or w)))
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy * w / 2, ux * w / 2
        p = [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        for i in range(n):
            s = 1 if i % 2 else -1
            self._line(3, edge, (p[i][0] + s * nx, p[i][1] + s * ny), (p[i + 1][0] - s * nx, p[i + 1][1] - s * ny))
        for s in (1, -1):
            self._line(7, edge, (x0 + s * nx, y0 + s * ny), (x1 + s * nx, y1 + s * ny))
            self._line(4, col, (x0 + s * nx, y0 + s * ny), (x1 + s * nx, y1 + s * ny))

    def _tracks(self, x, w, roll):
        c = self.c
        y, r = S.GROUND - 20, 20
        c.new_sub_path()
        c.arc(x - w / 2 + r, y, r, TAU / 4, TAU * .75)
        c.arc(x + w / 2 - r, y, r, -TAU / 4, TAU / 4)
        c.close_path()
        c.set_source_rgb(*DARK)
        c.fill()
        n = int(w // 44)
        for i in range(n):
            cx = x - w / 2 + r + (w - 2 * r) * i / (n - 1)
            c.arc(cx, y, 13, 0, TAU)
            c.set_source_rgb(.45, .48, .52)
            c.fill()
            a = roll / 13
            self._line(3, DARK, (cx - 9 * math.cos(a), y - 9 * math.sin(a)), (cx + 9 * math.cos(a), y + 9 * math.sin(a)))

    def _saw(self, t):
        p = S.saw_pos(t)
        if not p:
            return
        c = self.c
        cart = S.cart_x(t)
        x, y = p[0], S.GROUND - p[1]
        if abs(cart - 300) > 1:                         # driving: the blade rides with the cart
            x = min(x, cart + 330)
        shake = S.buzz(t) * 1.5
        y += shake
        arm = y - BLADE_UP
        self._truss(cart, S.GROUND - 70, cart, arm - 26, 44, YELLOW, YELLOW_D, 40)
        self._tracks(cart, 250, cart)
        self._box(cart - 105, S.GROUND - 92, 210, 54, YELLOW)
        self._box(cart - 92, S.GROUND - 140, 62, 50, (.62, .80, .90))
        self._truss(cart - 60, arm, x + 10, arm, 26, YELLOW, YELLOW_D, 30)
        self._box(cart - 34, arm - 28, 68, 56, YELLOW)
        self._line(20, DARK, (x, arm), (x, y))
        self._line(13, YELLOW, (x, arm), (x, y))
        # blade
        a = float(np.interp(t, *self.blade))
        v, R, n = S.saw_speed(t), S.BLADE_R, 26
        c.save()
        c.translate(x, y)
        c.save()
        c.rotate(a)
        for i in range(n):
            q = TAU * i / n
            c.line_to(R * math.cos(q), R * math.sin(q))
            c.line_to(R * .87 * math.cos(q + .05), R * .87 * math.sin(q + .05))
        c.close_path()
        g = cairo.RadialGradient(-R * .3, -R * .3, 5, 0, 0, R)
        g.add_color_stop_rgb(0, .95, .97, .99)
        g.add_color_stop_rgb(1, .56, .61, .67)
        c.set_source(g)
        c.fill_preserve()
        c.set_source_rgb(.3, .33, .37)
        c.set_line_width(2)
        c.stroke()
        for i in range(5):
            q = TAU * i / 5
            c.arc(R * .56 * math.cos(q), R * .56 * math.sin(q), 8, 0, TAU)
            c.set_source_rgba(.25, .28, .32, 1 - .75 * v)
            c.fill()
        c.restore()
        if v > .2:                                      # blur ring and glint at speed
            c.arc(0, 0, R * .95, 0, TAU)
            c.set_source_rgba(.85, .88, .92, .35 * v)
            c.set_line_width(R * .16)
            c.stroke()
            for q in (-2.2, .9):
                c.arc(0, 0, R * .7, q, q + .7)
                c.set_source_rgba(1, 1, 1, .4 * v)
                c.set_line_width(R * .3)
                c.stroke()
        for r, col in ((24, DARK), (17, YELLOW), (6, DARK)):
            c.arc(0, 0, r, 0, TAU)
            c.set_source_rgb(*col)
            c.fill()
        c.restore()

    def _crane_back(self, t):
        if t < S.CRANE_IN[0]:
            return
        c, dx, m, j = self.c, S.crane_dx(t), S.MAST_X, S.JIB_Y
        c.save()
        c.translate(dx, 0)
        self._truss(m, S.GROUND - 60, m, j - 50, 54, YELLOW, YELLOW_D, 50)
        self._tracks(m, 230, dx)
        self._box(m - 95, S.GROUND - 84, 190, 46, YELLOW)
        for x in (420, 900, 1330):
            self._line(3, DARK, (m, j - 50), (x, j - 12))
        self._line(3, DARK, (m, j - 50), (2100, j - 12))
        self._truss(330, j - 12, 2100, j - 12, 24, YELLOW, YELLOW_D, 30)
        self._box(m - 62, j + 6, 56, 58, YELLOW)
        self._box(m - 54, j + 14, 34, 28, (.62, .80, .90))
        c.restore()

    def _rig(self, t, f):
        """Trolley, cable and hook."""
        if t < S.CRANE_IN[0]:
            return
        c, dx, j = self.c, S.crane_dx(t), S.JIB_Y
        x = S.trolley(t) + dx
        hx, hy = self.sim["hooks"][f]
        hx += dx
        p = S.PULLS[min(7, int((t - 70) / 10))]
        slack = 0.0
        if p["att"] - 1.3 < t < p["taut"]:
            slack = 16 * S.ease((t - p["att"] + .3) / .4) * (1 - S.ease((t - p["taut"] + .6) / .6))
        tremble = math.sin(t * 70) * 1.4 if p["taut"] < t < p["snap"] else 0.0
        top = hy - 26
        for s in (-5, 5):
            c.move_to(x + s, j)
            c.curve_to(x + s + (hx - x) * .33 + slack * 2 + tremble, j + (top - j) * .33,
                       x + s + (hx - x) * .67 - slack + tremble, j + (top - j) * .67, hx + s * .6, top)
            c.set_source_rgb(*DARK)
            c.set_line_width(2.6)
            c.stroke()
        self._box(x - 26, j - 8, 52, 16, (.85, .28, .16))
        for s in (-16, 16):
            c.arc(x + s, j - 10, 6, 0, TAU)
            c.set_source_rgb(*DARK)
            c.fill()
        self._box(hx - 11, top - 12, 22, 22, (.85, .28, .16))
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.new_sub_path()
        c.arc(hx, hy - 4, 10, -TAU / 4, TAU * .42)
        c.set_source_rgb(*DARK)
        c.set_line_width(6)
        c.stroke()

    # -- particles ---------------------------------------------------------------------
    def _draw_sparks(self, t):
        c, P = self.c, self.sparks
        i, j = np.searchsorted(P[:, 0], [t - 1.7, t])
        for t0, x, y, vx, vy, life, chip in P[i:j]:
            s = t - t0
            if s > life:
                continue
            g = 736
            px, py = x + vx * s, y + vy * s + g * s * s / 2
            if py > S.GROUND:
                continue
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            if chip:
                c.set_source_rgba(.3, .27, .26, 1 - s / life)
                c.arc(px, py, 3, 0, TAU)
                c.fill()
                continue
            u = s / life
            back = min(s, .036)
            for lw, col in ((11, (1, .45, .05, .3 * (1 - u))), (4.5, (1, .85 - .4 * u, .45 - .4 * u, 1 - u * u))):
                c.set_source_rgba(*col)
                c.set_line_width(lw)
                c.move_to(px, py)
                c.line_to(px - vx * back, py - (vy + g * s) * back)
                c.stroke()
        cut = S.cutting(t)
        if cut:
            x, y = cut[1], S.GROUND - S.CUTS[cut[0]][0]
            r = 66 + 16 * math.sin(t * 61)
            g = cairo.RadialGradient(x, y, 0, x, y, r)
            g.add_color_stop_rgba(0, 1, .95, .75, .95)
            g.add_color_stop_rgba(.3, 1, .65, .15, .55)
            g.add_color_stop_rgba(1, 1, .45, .05, 0)
            c.set_source(g)
            c.arc(x, y, r, 0, TAU)
            c.fill()

    def _draw_dust(self, t):
        c = self.c
        for t0, x, y, vx, vy, r0, r1, life, al in self.dust:
            s = t - t0
            if not 0 < s < life:
                continue
            k = (1 - math.exp(-2.2 * s)) / 2.2
            u = s / life
            r = r0 + r1 * (1 - math.exp(-2.5 * s))
            c.save()
            c.translate(x + vx * k - r, y + vy * k - r)
            c.scale(r / 64, r / 64)
            c.set_source_surface(self.puff, 0, 0)
            c.paint_with_alpha(al * min(1, s / .12) * (1 - u) ** 1.4)
            c.restore()

    def _label(self, s, y, size, a):
        if a <= 0:
            return
        c = self.c
        c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(size)
        w = c.text_extents(s)[2] + size * 1.4
        x, h, r = S.W / 2 - w / 2, size * 1.9, size * .45
        for cx, cy, q in ((x + w - r, y - h / 2 + r, -.25), (x + w - r, y + h / 2 - r, 0),
                          (x + r, y + h / 2 - r, .25), (x + r, y - h / 2 + r, .5)):
            c.arc(cx, cy, r, q * TAU, (q + .25) * TAU)
        c.close_path()
        c.set_source_rgba(.10, .16, .24, .82 * a)
        c.fill()
        text(c, s, S.W / 2, y, size, alpha=a, shadow=False)

    def frame(self, f):
        t = f / self.sim["fps"]
        c = self.c
        c.identity_matrix()
        c.set_source_surface(self.bg, 0, 0)
        c.paint()
        c.scale(self.pw / S.W, self.ph / S.H)
        self._sky(min(t, S.STILL))
        self._crane_back(t)
        self._tower(t)
        self._pieces(f)
        self._draw_dust(t)
        self._saw(t)
        self._draw_sparks(t)
        self._rig(t, f)
        self._label("THE EIFFEL TOWER", 1022, 40, S.ease((t - 1.8) / .6) * (1 - S.ease((t - 7) / .8)))
        self._label("THE EIFFEL TOWER: 8 CRANE PULLS", 400, 62, S.ease((t - 153) / 1.0))
        for p in S.PULLS:
            a = S.ease((t - max(p["t0"], 73.5)) / .4) * (1 - S.ease((t - p["t0"] - 9.4) / .5))
            self._label(f"PULL {p['k'] + 1} / 8", 1022, 36, a)
        self.surface.flush()
        return self.surface.get_data()


BLADE_UP = S.BLADE_R + 34
