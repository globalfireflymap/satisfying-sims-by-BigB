"""Draws one round. Every frame is a pure function of time, so frames can be drawn in any order."""
from __future__ import annotations

import importlib
import math

import numpy as np

from .draw import GOLD, TAU, WHITE, cairo, glow, label, petal_path
from .mascot import Mascot
from .physics import BALL, RING, bud_scale, smooth
from .quiz import ASK, Quiz, Total

SIZES = {"short": (1080, 1920), "long": (1920, 1080)}
CENTRE = {"short": (540.0, 900.0), "long": (1230.0, 540.0)}
PETALS = 260


def back(k):  # ease-out with a little overshoot
    k = max(0.0, min(1.0, k)) - 1
    return 1 + 2.3 * k ** 3 + 1.3 * k ** 2


class Film:
    def __init__(self, rnd, info, scale=1.0):
        """info: mode, flower, name, hook, counter, drifting, mascot, guess (the question, or empty),
        total (question and three choices, or None), and for long videos number / rounds."""
        self.r, self.info, self.scale = rnd, info, scale
        self.kind = importlib.import_module("flowers." + info["flower"])
        self.long = info["mode"] == "long"
        self.W, self.H = SIZES[info["mode"]]
        self.CX, self.CY = CENTRE[info["mode"]]
        self.buds, n = rnd.buds, len(rnd.buds)
        self.n = n
        self.sorted = np.sort(rnd.opened)
        self.first, self.last = rnd.order[0], rnd.order[-1]
        self.fs = bud_scale(n)
        rng = np.random.default_rng(1)
        self.angle = np.arctan2(self.buds[:, 1], self.buds[:, 0]) + rng.uniform(-.5, .5, n)
        self.size = 37 * self.fs * rnd.sizes * rng.uniform(.93, 1.1, n)
        self.phase = rng.uniform(0, TAU, n)
        self.flies = rng.uniform(0, 1, (46, 6))
        self.spark = rng.uniform(0, 1, (n, 9, 4))
        self.pet = np.column_stack([self.kind.loose_petals(rng, PETALS), rng.uniform(0, TAU, PETALS),
                                    rng.uniform(-3, 3, PETALS), rng.uniform(13, 27, PETALS),
                                    rng.uniform(0, 1, PETALS), rng.uniform(.6, 1.3, PETALS)])
        self.pw, self.ph = round(self.W * scale / 2) * 2, round(self.H * scale / 2) * 2
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.pw, self.ph)
        self.bg = self.make_bg()
        self.vines = self.make_vines()
        self.sprites = {}
        self.quiz = Quiz(self) if info.get("guess") else None
        self.total = None
        if info.get("total"):                          # one question at a time
            before = (4.4 if self.long and info["hook"] else 0) + (ASK + .7 if self.quiz else 0)
            self.total = Total(self, *info["total"], before)
        self.mascot = Mascot(self) if info.get("mascot", True) else None

    def make_bg(self):
        y, x = np.mgrid[0:self.ph, 0:self.pw] / self.scale
        top, bottom, light = (np.array(v) for v in self.kind.SKY)
        k = (y / self.H)[..., None]
        d = np.hypot(x - self.CX, y - self.CY)[..., None]
        img = top * (1 - k) + bottom * k + light * np.exp(-(d / 520) ** 2)
        img *= 1 - .45 * np.clip((d - 500) / 700, 0, 1)
        img += np.random.default_rng(2).uniform(-.9, .9, img.shape[:2] + (1,))  # dither: no banding
        out = np.full((self.ph, self.pw, 4), 255, np.uint8)
        out[..., :3] = np.clip(img[..., ::-1] + .5, 0, 255)
        self._bgbuf = bytearray(out.tobytes())
        return cairo.ImageSurface.create_for_data(self._bgbuf, cairo.FORMAT_ARGB32, self.pw, self.ph, self.pw * 4)

    def make_vines(self):
        """Stems: a tree from the centre that reaches every bud, plus small leaves. 2x size for zooms."""
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2000, 2000)
        c = cairo.Context(s)
        c.translate(1000, 1000)
        c.scale(2, 2)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        pts = np.vstack([[0, 0], self.buds])
        cost, parent, left = {0: 0.0}, {}, set(range(1, len(self.buds) + 1))
        while left:
            best = min(((np.hypot(*(pts[i] - pts[j])) + .35 * cost[i], i, j) for i in cost for j in left))
            _, i, j = best
            cost[j] = cost[i] + float(np.hypot(*(pts[i] - pts[j])))
            parent[j] = i
            left.remove(j)
        weight = dict.fromkeys(range(len(self.buds) + 1), 1)
        for j in sorted(parent, key=lambda q: -cost[q]):
            weight[parent[j]] += weight[j]
        rng = np.random.default_rng(4)
        for col, extra in (((.03, .08, .09), 2.6), ((.17, .36, .23), 0), ((.34, .56, .33), -99)):
            rng = np.random.default_rng(4)
            for j, i in parent.items():
                a, b = pts[i], pts[j]
                m = (a + b) / 2 + np.array([-(b - a)[1], (b - a)[0]]) * rng.uniform(-.22, .22)
                lw = 1.6 + .55 * math.sqrt(weight[j])
                c.set_source_rgba(*col, .95 if extra >= 0 else .5)
                c.set_line_width(lw + extra if extra >= 0 else lw * .3)
                c.move_to(*a)
                c.curve_to(*(a + (m - a) * .7), *(b + (m - b) * .7), *b)
                c.stroke()
        for j, i in parent.items():
            for side in (-1, 1):
                if rng.uniform() < .62:
                    q = pts[i] + (pts[j] - pts[i]) * rng.uniform(.3, .75)
                    d = pts[j] - pts[i]
                    c.save()
                    c.translate(*q)
                    c.rotate(math.atan2(d[1], d[0]) + side * rng.uniform(.7, 1.2))
                    L = rng.uniform(17, 27)
                    petal_path(c, L, L * .5)
                    g = cairo.LinearGradient(0, 0, L, 0)
                    g.add_color_stop_rgb(0, .10, .25, .17)
                    g.add_color_stop_rgb(1, .22, .45, .27)
                    c.set_source(g)
                    c.fill()
                    c.move_to(1, 0)
                    c.line_to(L * .85, 0)
                    c.set_source_rgba(.5, .72, .45, .5)
                    c.set_line_width(.7)
                    c.stroke()
                    c.restore()
        return s

    def stamp(self, c, kind, r, zoom, alpha=1.0):
        """Paint a ready-made flower (kind 1) or closed bud (kind 0) of radius r at the origin."""
        need = r * zoom * self.scale
        px = next((p for p in (8, 12, 18, 26, 38, 56, 84, 126, 190) if p >= need), 280)
        if (kind, px) not in self.sprites:
            m = math.ceil(px * 1.45)
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2 * m, 2 * m)
            g = cairo.Context(s)
            g.translate(m, m)
            self.kind.draw(g, px, float(kind), 0.0)
            self.sprites[kind, px] = s, m
        s, m = self.sprites[kind, px]
        c.save()
        c.scale(r / px, r / px)
        c.set_source_surface(s, -m, -m)
        c.get_source().set_filter(cairo.FILTER_BILINEAR)   # never shrinks by more than about 1.5x
        c.paint_with_alpha(alpha)
        c.restore()

    def camera(self, t):
        r = self.r
        f1 = self.buds[self.first] * .65 + r.paths[0][0, 1:] * .35
        k = 1 - smooth(.95, 2.7, t) + (0 if self.long else smooth(r.total - 1.7, r.total, t))
        q = smooth(r.t99, r.t99 + 1.6, t) * (1 - smooth(r.end + .15, r.end + .9, t))
        return 1 + (.12 if self.long else .75) * k + (.06 if self.long else .12) * q, f1 * k * (.2 if self.long else 1) + self.buds[self.last] * .25 * q

    def frame(self, t):
        r, N, total, E = self.r, self.n, self.r.total, self.r.end
        c = cairo.Context(self.surf)
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_surface(self.bg)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.scale(self.scale, self.scale)
        n = int(np.searchsorted(self.sorted, t, "right"))
        t_break = E + 3.0                              # the giant flower breaks into petals
        # Shorts loop, so the closed buds return at the end; long rounds fade to the next one
        reset = 0 if self.long else smooth(t_break + .5, total - .35, t)
        looping = not self.long and t > total - .6
        giant_in = smooth(E + .25, E + 1.0, t)
        lit = n / N * (1 - smooth(t_break, t_break + 1.6, t))

        z, f = self.camera(t)
        if self.info.get("drifting", True):
            self.drifting(c, t, self.CX - z * f[0], self.CY - z * f[1], z * RING)
        c.save()
        c.translate(self.CX, self.CY)
        c.scale(z, z)
        c.translate(-f[0], -f[1])
        glow(c, 0, 0, 620, self.kind.HALO, .05 + .24 * lit)
        self.ring(c, t)

        c.save()
        c.scale(.5, .5)
        c.set_source_surface(self.vines, -1000, -1000)
        c.paint_with_alpha(1 - .85 * giant_in * (1 - reset))
        c.restore()

        alive = [(0, t - total, smooth(total - .6, total - .15, t))] if looping else \
            [(b, t, 1.0) for b in range(2 ** sum(n >= s for s in r.splits))] if t < E else []
        self.trails(c, alive)
        self.flowers(c, t, z, reset)
        self.puffs(c, t)
        self.balls(c, alive)
        if self.quiz:
            self.quiz.tags(c, t)
        self.finale(c, t, t_break)
        flash = math.exp(-((t - E - .05) / .11) ** 2) if t > E - .02 else 0
        if flash > .01:
            glow(c, *map(float, self.buds[self.last]), 900, (1, .97, .88), .8 * flash)
        c.restore()

        self.bloom(c)
        if self.mascot:
            self.mascot.draw(c, t, z, f)
        (self.text_long if self.long else self.text_short)(c, t, n, t_break)
        if self.long:                                  # rounds fade into each other
            dark = max(1 - smooth(0, .5, t), smooth(total - .7, total - .05, t))
            if dark > 0:
                c.set_source_rgba(0, 0, 0, dark)
                c.paint()
        self.surf.flush()
        return self.surf

    def drifting(self, c, t, cx, cy, radius):
        """Little flowers and buds floating up in the background. Every motion is periodic, so it loops."""
        total = self.r.total
        for k, (x, y, sp, ph, sz, br) in enumerate(self.flies):
            m = 1 + int(sp * 2)
            px = x * self.W + 46 * math.sin(TAU * (m * t / total + ph))
            py = ((y - t / total * m) % 1) * (self.H + 80) - 40
            # faint behind the ring, so they are never mistaken for buds that still have to open
            outside = smooth(-30, 50, math.hypot(px - cx, py - cy) - radius)
            c.save()
            c.translate(px, py)
            c.rotate(TAU * (ph + (1 if k % 4 < 2 else -1) * m * t / total))
            self.stamp(c, k % 2, (9 + 13 * sz) * (1 if k % 2 else 1.5), 1, (.35 + .40 * br) * (.14 + .86 * outside))
            c.restore()

    def ring(self, c, t):
        for lw, a in ((16, .05), (8, .10), (2.6, .75)):
            c.set_source_rgba(*self.kind.RING, a)
            c.set_line_width(lw)
            c.arc(0, 0, RING + 2, 0, TAU)
            c.stroke()
        for ts, wx, wy in self.r.walls:                # flashes softly where it is hit
            age = t - ts
            if 0 <= age < .5 and t < self.r.end:
                a0 = math.atan2(wy, wx)
                for lw, a in ((14, .12), (4, .8)):
                    c.set_source_rgba(1, .86, .55, a * (1 - age / .5) ** 2)
                    c.set_line_width(lw)
                    c.arc(0, 0, RING + 2, a0 - .16, a0 + .16)
                    c.stroke()

    def flowers(self, c, t, zoom, reset):
        r, E, op = self.r, self.r.end, self.r.opened
        small = 1 - smooth(E + .75, E + 1.35, t)
        order = np.argsort(op)[::-1]                  # closed first, newest flowers on top
        if t > r.t99:                                 # nothing may hide the last bud
            order = np.append(order[order != self.last], self.last)
        for i in order:
            x, y = self.buds[i]
            turn = self.angle[i] + .05 * math.sin(TAU * round(r.total / 4) * t / r.total + self.phase[i])
            age = t - op[i]
            c.save()
            c.translate(x, y)
            if reset > 0:
                k = back(reset * 1.7 - self.phase[i] / TAU * .7)
                if k > .01:
                    c.save()
                    c.rotate(turn)
                    self.stamp(c, 0, self.size[i] * k, zoom)
                    c.restore()
            if small > 0 and age < 0:
                big = 1.0
                if i == self.last and t > r.t99:      # the last bud begs to be touched
                    p = smooth(r.t99, r.t99 + .8, t)
                    glow(c, 0, 0, 95 + 14 * math.sin(t * 7), GOLD, .55 * p)
                    big += .45 * p
                c.rotate(turn)
                self.stamp(c, 0, self.size[i] * big, zoom)
            elif small > 0:
                pulse = 1 + .16 * math.exp(-((t - E - .12 - np.hypot(x, y) / 1500) / .13) ** 2)
                glow(c, 0, 0, 78 * self.fs * r.sizes[i], self.kind.LIGHT, (.13 + .55 * math.exp(-age * 3.2)) * small)
                if age < .7:
                    self.kind.draw(c, self.size[i] * pulse, back(age / .62), turn, alpha=small)
                else:
                    c.rotate(turn)
                    self.stamp(c, 1, self.size[i] * pulse, zoom, small)
            c.restore()

    def puffs(self, c, t):
        op = self.r.opened
        for i in np.nonzero((op <= t) & (op > t - 1.1))[0]:   # pollen puff + ripple
            age, (x, y) = t - op[i], self.buds[i]
            if age < .5:
                c.set_source_rgba(1, .93, .72, .55 * (1 - age / .5) ** 2)
                c.set_line_width(3 * (1 - age / .5) + .4)
                c.new_sub_path()
                c.arc(x, y, 20 + 62 * (1 - (1 - age / .5) ** 2), 0, TAU)
                c.stroke()
            for a, sp, sz, life in self.spark[i]:
                L = .5 + .6 * life
                if age < L:
                    d = (30 + 95 * sp) * (1 - math.exp(-age * 4))
                    glow(c, x + d * math.cos(a * TAU), y + d * math.sin(a * TAU) + 26 * age * age,
                         3 + 6 * sz, (1, .87, .5), .95 * (1 - age / L))

    def finale(self, c, t, t_break):
        E = self.r.end
        if E + .2 < t < t_break + .8:                 # one giant flower ...
            o = 1 - (1 - min(1, (t - E - .2) / 1.5)) ** 3
            fade = smooth(E + .2, E + .5, t) * (1 - smooth(t_break, t_break + .55, t))
            glow(c, 0, 0, 720, self.kind.HALO, .50 * fade * o)
            self.kind.giant(c, o, (.35 + .65 * o) * (1 + .018 * math.sin((t - E) * 2.6)), fade)
        if t > t_break - .05:                         # ... then a petal storm
            for x, y, a, spin, sz, ph, sp in self.pet:
                age = t - t_break - .35 * ph
                fin = smooth(-.3, .05, age) * (1 - smooth(1.0, 1.75, age))
                if fin <= 0:
                    continue
                g = max(0.0, age)
                c.save()
                c.translate(x * (1 + .25 * g) + 330 * sp * g * g + 26 * math.sin(4 * g + a),
                            y * (1 + .25 * g) - 210 * sp * g * g + 20 * math.cos(3 * g + a))
                c.rotate(a + spin * g)
                c.scale(1, .35 + .65 * abs(math.cos(2.2 * g + a)))
                petal_path(c, sz * 1.5, sz * .95)
                c.set_source_rgba(*self.kind.PETAL, .95 * fin)
                c.fill()
                c.restore()

    def counter(self, c, x, y, size, t, n, t_break):
        if self.info["counter"]:
            pop = 1 + .12 * math.exp(-9 * (t - self.sorted[n - 1])) if n else 1
            label(c, self.count(n), x, y, size * pop, 1 - smooth(t_break + .2, t_break + .7, t),
                  GOLD if n == self.n else WHITE)

    def count(self, n):
        """The number to guess stays hidden until every bud is open."""
        return f"{n}" if self.total and n < self.n else f"{n} / {self.n}"

    def text_short(self, c, t, n, t_break):            # inside the area Shorts buttons leave free
        r, end = self.r, self.r.total
        again = smooth(end - .8, end - .1, t)
        if self.quiz:
            label(c, self.info["guess"], 540, 176, 72, self.quiz.asking(t), lines=2)
            label(c, "Just one left...", 540, 250, 80, self.one_left(t), GOLD)
            text, a = self.quiz.result(t)
            label(c, text, 540, 250, 80, a, GOLD)
            self.quiz.row(c, t, 540, 340, 36)
        else:
            if not self.total:
                label(c, self.info["hook"], 540, 292, 84, 1 - smooth(4.2, 4.8, t) + again)
            label(c, "Just one left...", 540, 262, 84, self.one_left(t), GOLD)
        if self.total:
            self.total.draw(c, t, 540, 172 if self.quiz else 236, 72, 1000, 1, 529, 248 if self.quiz else 326, 126 if self.quiz else 300)
        self.counter(c, 540, 1500, 92, t, n, t_break)
        if self.info["counter"]:
            label(c, self.count(0), 540, 1500, 92, again)

    def text_long(self, c, t, n, t_break):             # left of the ring
        x, w = 372, 620
        label(c, self.info["name"], x, 262, 88, 1, width=540)
        if self.info["rounds"] > 1:
            label(c, f"Round {self.info['number']} of {self.info['rounds']}", x, 324, 38, .75, self.kind.RING, width=w)
        self.counter(c, x, 500, 118, t, n, t_break)
        y, start = 640, 0.0
        if self.quiz:
            y, start = 676, 4.4 if self.info["hook"] else 0.0       # the opening text first, then the question
            self.quiz.row(c, t, x, 580, 32)
            label(c, self.info["guess"], x, y, 52, smooth(start + .3, start + .8, t) * (1 - smooth(start + 6, start + 6.6, t)), width=w, lines=2)
            text, a = self.quiz.result(t)
            label(c, text, x, y, 58, a, GOLD, width=w)
        end = 3.9 if start else 6
        label(c, self.info["hook"], x, y, 52, smooth(.3, .8, t) * (1 - smooth(end, end + .5, t)), width=w, lines=2)
        label(c, "Just one left...", x, y, 60, self.one_left(t), GOLD, width=w)
        if self.total:                                 # the choices sit right of the flower character
            self.total.draw(c, t, x, y, 50, w, 2, 462, 806, 770)

    def one_left(self, t):
        r = self.r
        return smooth(r.t99 + .2, r.t99 + .6, t) * (1 - smooth(r.end, r.end + .2, t))

    def trails(self, c, alive):
        c.set_line_cap(cairo.LINE_CAP_BUTT)
        for b, tt, al in alive:
            pts = self.r.path(tt - np.arange(34) / 90, b).tolist()
            for k in range(1, 34):
                f = 1 - k / 34
                c.set_source_rgba(1, .70 + .2 * f, .30 + .3 * f, .5 * f * f * al)
                c.set_line_width(BALL * 1.7 * f + .5)
                c.move_to(*pts[k - 1])
                c.line_to(*pts[k])
                c.stroke()

    def balls(self, c, alive):
        for b, tt, al in alive:
            x, y = self.r.path(tt, b).tolist()
            glow(c, x, y, 92, GOLD, .75 * al)
            g = cairo.RadialGradient(x - 3, y - 4, 1, x, y, BALL)
            g.add_color_stop_rgba(0, 1, 1, .94, al)
            g.add_color_stop_rgba(.6, 1, .90, .58, al)
            g.add_color_stop_rgba(1, 1, .74, .28, al)
            c.set_source(g)
            c.arc(x, y, BALL, 0, TAU)
            c.fill()

    def bloom(self, c):
        """Light bleeding out of the bright areas."""
        self.surf.flush()
        q = 8
        a = np.frombuffer(self.surf.get_data(), np.uint8).reshape(self.ph, self.pw, 4)[..., :3]
        hh, ww = self.ph // q, self.pw // q
        a = a[:hh * q:2, :ww * q:2].astype(np.float32).reshape(hh, q // 2, ww, q // 2, 3).mean((1, 3))
        keep = 1 - .9 * np.clip((a.mean(2, keepdims=True) - 60) / 130, 0, 1)   # spare the petals themselves
        a = np.clip(a - 105, 0, None)
        for r in (2, 3, 5):
            for ax in (0, 1):
                pad = [(0, 0)] * 3
                pad[ax] = (r + 1, r)
                s = np.cumsum(np.pad(a, pad, mode="edge"), ax)
                m = 2 * r + 1
                a = (s[m:] - s[:-m] if ax == 0 else s[:, m:] - s[:, :-m]) / m
        out = np.full((hh, ww, 4), 0, np.uint8)
        out[..., :3] = np.clip(a * .40 * keep, 0, 255)
        out[..., 3] = out[..., :3].max(2)
        buf = bytearray(out.tobytes())
        s = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, ww, hh, ww * 4)
        c.save()
        c.identity_matrix()
        c.scale(q, q)
        c.set_operator(cairo.OPERATOR_ADD)
        c.set_source_surface(s)
        c.get_source().set_extend(cairo.EXTEND_PAD)
        c.paint()
        c.restore()

    def sound(self):
        """Events for sims.nature: every opened bud plays the next note of the flower's tune."""
        r, ev, tune, E = self.r, [], self.kind.TUNE, self.r.end
        for k, i in enumerate(r.order[:-1]):
            t, pan = float(r.opened[i]), float(self.buds[i][0] / RING * .6)
            ev.append(dict(t=t, kind="note", deg=tune[k % 8] + round(k * 7.5 / self.n), vel=.62 + .2 * (k % 4 == 0), pan=pan))
            if k + 1 in r.splits:
                ev.append(dict(t=t + .05, kind="chime", deg=5, vel=.8, pan=pan))
        ev += [dict(t=t, kind="note", deg=-5, vel=.2, pan=float(x / RING * .6)) for t, x, _ in r.walls]
        ev += [dict(t=t, kind="note", deg=11, vel=.2, pan=0.0) for t in r.near]
        ev += [dict(t=E, kind="pop", vel=.8, pan=0.0), dict(t=E + .02, kind="chord", degs=[0, 2, 4, 5, 7, 9], vel=1.0, pan=0.0)]
        ev += [dict(t=E + .35 + .09 * k, kind="note", deg=5 + k, vel=.5 - .025 * k, pan=(-1) ** k * .4) for k in range(9)]
        ev += [dict(t=E + 1.55, kind="chord", degs=[5, 7, 9, 10], vel=.7, pan=0.0)]
        ev += [dict(t=E + 3.0 + .13 * k, kind="note", deg=14 - k, vel=.32 - .015 * k, pan=-.5 + .1 * k) for k in range(12)]
        return sorted(ev, key=lambda e: e["t"])
