"""Scenes built on ball collisions: flytrap, magnets, merging, glass core, giant, vortex, gates, pebbles, hoop.

Imported by scenes.py after BaseScene is defined; import SCENES from there, not this module directly.
Dense piles use pymunk (Chipmunk), which is deterministic for a given seed and version.
"""
from __future__ import annotations

import math

import cairocffi as cairo
import numpy as np

from . import draw as D
from .scenes import HOLD_SECONDS, TAU, BaseScene
from .theory import darken, hsv_colors, lerp_c, lighten

_SPRITES: dict = {}


def ball_sprite(color, r_px: float):
    """Shaded ball as a cached surface: painting it is far cheaper than two gradients per ball."""
    key = (color, r_px)
    if key not in _SPRITES:
        n = int(math.ceil(r_px)) + 1
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2 * n, 2 * n)
        c = cairo.Context(s)
        g = cairo.RadialGradient(n - r_px * 0.35, n - r_px * 0.4, r_px * 0.08, n, n, r_px)
        g.add_color_stop_rgb(0, *lighten(color, 0.8))
        g.add_color_stop_rgb(0.3, *lighten(color, 0.15))
        g.add_color_stop_rgb(0.6, *color)
        g.add_color_stop_rgb(1, *darken(color, 0.6))
        c.set_source(g)
        c.arc(n, n, r_px, 0, TAU)
        c.fill()
        _SPRITES[key] = (s, n)
    return _SPRITES[key]


def draw_balls(ctx, xs, ys, rs, cols, smooth=False):
    """Paint many balls. smooth=True keeps sub-pixel positions (slow movers), otherwise whole pixels (fast)."""
    m = ctx.get_matrix()
    k = m.xx
    ctx.save()
    ctx.identity_matrix()
    for x, y, r, c in zip(xs, ys, rs, cols):
        s, n = ball_sprite(c, max(1.0, round(r * k * 2) / 2))
        px, py = x * k + m.x0 - n, y * k + m.y0 - n
        if not smooth:
            px, py = round(px), round(py)
        ctx.set_source_surface(s, px, py)
        ctx.paint()
    ctx.restore()


def poly(ctx, pts):
    ctx.new_path()
    for x, y in pts:
        ctx.line_to(float(x), float(y))
    ctx.close_path()


def rainbow_ball(ctx, x, y, r, spin=0.0, n=24):
    D.glow(ctx, x, y, r * 1.7, (1, 1, 1), 0.3)
    for k, c in enumerate(hsv_colors(n, 0.75)):
        ctx.set_source_rgb(*c)
        ctx.move_to(x, y)
        ctx.arc(x, y, r, spin + k * TAU / n, spin + (k + 1.15) * TAU / n)
        ctx.fill()
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.05, x, y, r)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.85)
    g.add_color_stop_rgba(0.4, 1, 1, 1, 0.08)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.4)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, TAU)
    ctx.fill()


class ExtraScene(BaseScene):
    """Small helpers shared by the scenes in this file and scenes_matter.py."""

    def setup(self):
        self.big = min(self.W, self.H)
        self.cx, self.cy = self.W / 2, self.H * 0.5
        self.done = None

    def uni(self, a, b) -> float:
        return float(self.rng.uniform(a, b))

    def ripple(self, t, x, y, color, r=36):
        self.bursts.append({"t": t, "type": "ripple", "x": x, "y": y, "color": color, "r": r})

    def burst(self, t, x, y, colors, n=20, speed=400):
        self.bursts.append({"t": t, "type": "burst", "x": x, "y": y, "n": n, "speed": speed, "colors": list(colors)})

    def chime(self, t, deg, vel=0.8, pan=0.0):
        self.events.append({"t": t, "kind": "chime", "deg": int(min(deg, self.dmax)), "vel": vel, "pan": pan})

    def pop(self, t, vel=0.8, pan=0.0):
        self.events.append({"t": t, "kind": "pop", "vel": vel, "pan": pan})

    def climax(self, t, x=None, y=None, n=180):
        self.done = self.climax_t = t
        self.finale_audio(t)
        self.burst(t, self.cx if x is None else x, self.cy if y is None else y,
                   self.palette["balls"] + [self.palette["wall"]], n, 950)

    def over(self, t) -> bool:
        return self.done is not None and t - self.done >= HOLD_SECONDS

    def draw_hud(self, ctx, i, t):
        """A soft dark plate behind the hook and the final text: these scenes fill the area behind them."""
        W, H = self.W, self.H
        tall = H > W
        if self.climax_t is not None and t >= self.climax_t:
            self.plate(ctx, H * (0.17 if tall else 0.14), 0.066 * self.big * len(self.final_text()), 0.075 * self.big,
                       min(1.0, (t - self.climax_t) / 0.25))
        if self.hook:
            a = min(1.0, t / 0.35) * (1.0 if t < 2.6 else max(0.0, 1 - (t - 2.6) / 0.6))
            lines = 1 + len(self.hook) // 25
            self.plate(ctx, H * (0.11 if tall else 0.09), 0.038 * self.big * min(26, len(self.hook)), 0.05 * self.big * lines, a)
        super().draw_hud(ctx, i, t)

    def plate(self, ctx, y, w, h, alpha):
        w, x = w / 2 + 0.04 * self.big, self.W / 2
        if alpha > 0:
            ctx.new_path()
            ctx.arc(x + w - h, y, h, -math.pi / 2, math.pi / 2)
            ctx.arc(x - w + h, y, h, math.pi / 2, math.pi * 1.5)
            ctx.close_path()
            ctx.set_source_rgba(0.02, 0.02, 0.06, 0.62 * alpha)
            ctx.fill()


# ---------------------------------------------------------------------------
class Flytrap(ExtraScene):
    """A flytrap in a ring eats the balls in its mouth and spits out several for each one, until the ring is full."""
    name = "flytrap"
    R, HY, L, OPEN, MID, SHUT = 383, 298, 335, 25, 42, 83  # units: the ring centre is (0, 0), 960 units = short side

    def jaw(self):  # one jaw along +x from the hinge, bulging to +y
        n = 14
        return [(0, 0), (self.L, 0)] + [(self.L * (1 - i / n), 50 * math.sin(math.pi * (1 - i / n)) ** 0.85)
                                        for i in range(1, n)]

    def simulate(self) -> bool:
        import pymunk
        self.setup()
        self.u = self.big / 960
        self.cy = self.H * 0.458
        rng, R, HY, L = self.rng, self.R, self.HY, self.L
        cap = self.cap = int(self.p("balls", 1200) * (1 + 0.1 * self.bias))
        mult = self.mult = int(self.p("multiplier", int(rng.integers(4, 7)) - self.bias))
        mult = self.mult = max(3, mult)
        self.cols = hsv_colors(9, 0.62, 1.0, self.uni(0, 1))
        sub, dt = 3, 1 / self.fps / 3
        sp = pymunk.Space()
        sp.gravity, sp.iterations = (0, 900), 6
        for i in range(96):
            a, b = i * TAU / 96, (i + 1) * TAU / 96
            s = pymunk.Segment(sp.static_body, ((R + 16) * math.cos(a), (R + 16) * math.sin(a)),
                               ((R + 16) * math.cos(b), (R + 16) * math.sin(b)), 17)
            s.elasticity, s.friction, s.collision_type = 0.72, 0.2, 2
            s.filter = pymunk.ShapeFilter(categories=2)
            sp.add(s)
        jaws = []
        for side in (-1, 1):
            b = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            b.position = (0, HY)
            s = pymunk.Poly(b, [(x * side, y) for x, y in self.jaw()], radius=1)
            s.elasticity, s.friction, s.collision_type = 0.45, 0.15, 2
            s.filter = pymunk.ShapeFilter(categories=4)
            sp.add(b, s)
            jaws.append((side, b))
        now, last, hits = [0.0], [-1.0], [0]
        free, rising = pymunk.ShapeFilter(categories=1), pymunk.ShapeFilter(categories=1, mask=3)

        def hit(arb, space, data):
            b = arb.shapes[0].body
            v = b.velocity.length
            if v > 170 and now[0] - last[0] > 0.07:
                last[0] = now[0]
                hits[0] += 1
                self.note(now[0], hits[0], 0.25 + v / 1500, b.position.x / R * 0.8)

        sp.on_collision(1, 2, begin=hit)
        self.rad, self.col = [], []
        balls = []  # [body, shape, id, still_rising]

        def add(x, y, vx, vy, r, up):
            b = pymunk.Body(r * r * 0.01, r ** 4 * 0.005)
            b.position, b.velocity = (x, y), (vx, vy)
            s = pymunk.Circle(b, r)
            s.elasticity, s.friction, s.collision_type, s.filter = 0.55, 0.15, 1, rising if up else free
            sp.add(b, s)
            balls.append([b, s, len(self.rad), up])
            self.rad.append(r)
            self.col.append(int(rng.integers(0, 9)))

        for _ in range(3):
            add(self.uni(-230, 230), self.uni(-300, -120), self.uni(-90, 90), self.uni(-60, 0), self.uni(10, 15), False)
        ang, phase, t0 = self.OPEN, "open", 0.0
        eaten: list = []
        queue = bites = total = 0
        rate, acc, dur = 0.0, 0.0, 1.0
        while now[0] < 58:
            t = now[0]
            if phase == "open" and t - t0 > 1.5 and len(balls) < cap:
                mouth = []
                for q in balls:
                    p = q[0].position
                    dy = HY - p.y
                    if dy > 0 and math.hypot(p.x, dy) < L and math.degrees(math.atan2(dy, abs(p.x))) > ang:
                        mouth.append(q)
                if (len(mouth) >= 2 and len(mouth) >= min(len(balls) * 0.55, 110)) or (t - t0 > 3.0 and mouth):
                    gone = {q[2] for q in mouth}
                    eaten = [(q[0].position.x, q[0].position.y, q[2]) for q in mouth]
                    for q in mouth:
                        sp.remove(q[0], q[1])
                    balls = [q for q in balls if q[2] not in gone]
                    phase, t0 = "snap", t
                    bites += 1
                    total += len(eaten)
            for _ in range(sub):
                t = now[0]
                e, target = t - t0, ang
                if phase == "open":
                    target = self.OPEN + 1.2 * math.sin(t * 3) * min(1, e)
                elif phase == "snap":
                    k = min(1, e / 0.2)
                    target = self.OPEN + (self.SHUT + 4 - self.OPEN) * k * k
                    if k >= 1:
                        self.pop(t, 0.9)
                        phase, t0 = "chew", t
                elif phase == "chew":
                    target = self.SHUT + 4 - 5 * abs(math.sin(e * 13)) * math.exp(-e * 2)
                    if e > 0.62:
                        queue = min(cap - len(balls), len(eaten) * mult)
                        rate = max(26, min(330, queue / 1.3))
                        acc, dur = 0.0, max(queue, 1) / rate
                        phase, t0, eaten = "spit", t, []
                        self.chime(t, 2 * bites - 2, 0.7)
                elif phase == "spit":
                    k = min(1, e / max(dur * 0.45, 0.35))
                    k = k * k * (3 - 2 * k)
                    k2 = min(1, max(0, (e - dur * 0.45) / max(dur * 0.6, 0.4)))
                    target = (self.SHUT - 6 - (self.SHUT - 6 - self.MID) * k - (self.MID - self.OPEN) * k2 * k2
                              + 1.2 * math.sin(t * 40) * (queue > 0))
                    acc += rate * dt
                    while acc >= 1 and queue > 0:
                        acc -= 1
                        queue -= 1
                        a, v = float(rng.normal(0, 0.13)), self.uni(720, 1090)
                        r = min(13.0, max(5.2, float(rng.lognormal(math.log(8.2), 0.24))))
                        add(self.uni(-16, 16), HY - self.uni(16, 46), v * math.sin(a), -v * math.cos(a), r, True)
                        if queue % 7 == 0:
                            self.note(t, int(e / dur * 24), 0.3, self.uni(-0.4, 0.4))
                    if queue <= 0 and k2 >= 1:
                        phase, t0 = "open", t
                for s, b in jaws:
                    b.angular_velocity = -s * math.radians(target - ang) / dt
                sp.step(dt)
                ang = target
                now[0] += dt
                for s, b in jaws:
                    b.angle = -s * math.radians(ang)
            xy = np.empty((len(balls), 2), np.float32)
            for i, q in enumerate(balls):
                b = q[0]
                x, y = b.position
                if q[3] and (b.velocity.y > -60 or y < HY - L - 10):
                    q[3] = False
                    q[1].filter = free
                d = math.hypot(x, y)
                if d > R + 2:  # squeezed past the wall: put it back
                    x, y = x / d * (R - 12), y / d * (R - 12)
                    b.position, b.velocity = (x, y), (0, 0)
                xy[i] = x, y
            gulp = None
            if eaten:
                k = min(1, (now[0] - t0 + (0.2 if phase == "chew" else 0)) / 0.36)
                if k < 1:
                    gulp = [(x * (1 - k) ** 2, y + (HY - 6 - y) * k * k, i) for x, y, i in eaten]
            self.frames.append((ang, phase == "spit" and queue > 0, xy, np.array([q[2] for q in balls], np.int16), gulp))
            t = now[0]
            if self.done is None and len(balls) >= cap and phase == "open":
                self.climax(t, self.cx, self.cy)
            if self.over(t):
                self.stats = {"balls": len(balls), "bites": bites, "eaten": total, "multiplier": mult}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        return f"{len(self.frames[i][3])} balls"

    def final_text(self):
        return "FULL!"

    def draw_hud(self, ctx, i, t):  # the plant stands where the counter normally goes
        tall = self.H > self.W
        x, y = (self.W * 0.24, self.H * 0.84) if tall else (self.W * 0.87, self.H * 0.5)
        text, self.hud_text = self.hud_text(i, t), lambda *_: ""
        super().draw_hud(ctx, i, t)
        del self.hud_text
        D.text(ctx, text, x, y, self.big * 0.05, alpha=0.9)
        D.text(ctx, f"1 in, {self.mult} out", x, y + 0.06 * self.big, self.big * 0.03, alpha=0.6)

    def draw_scene(self, ctx, i, t):
        ang, spitting, xy, ids, gulp = self.frames[i]
        dark, green, lime = (0.01, 0.06, 0.09), (0.09, 0.71, 0.51), (0.65, 0.95, 0.42)
        R, HY, L = self.R, self.HY, self.L
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.scale(self.u, self.u)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.arc(0, 0, R, 0, TAU)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.2)
        ctx.set_line_width(2)
        for k in range(72):
            a, o = k * TAU / 72, 18 if k % 9 == 0 else 13
            ctx.move_to((R + 7) * math.cos(a), (R + 7) * math.sin(a))
            ctx.line_to((R + o) * math.cos(a), (R + o) * math.sin(a))
        ctx.stroke()
        D.arc_glow(ctx, 0, 0, R + 2, 0, TAU, 4, lighten(self.palette["wall"], 0.6), 1.0)
        draw_balls(ctx, xy[:, 0].tolist(), xy[:, 1].tolist(), [self.rad[k] for k in ids],
                   [self.cols[self.col[k]] for k in ids], smooth=len(ids) < 300)
        if gulp:
            draw_balls(ctx, [g[0] for g in gulp], [g[1] for g in gulp], [self.rad[g[2]] * 0.85 for g in gulp],
                       [self.cols[self.col[g[2]]] for g in gulp])
        if spitting:
            D.glow(ctx, 0, HY - 30, 95, (1.0, 0.75, 0.3), 0.6)
        for side in (-1, 1):
            ctx.save()
            ctx.translate(0, HY)
            ctx.scale(side, 1)
            ctx.rotate(-math.radians(ang))
            ctx.set_source_rgb(1.0, 0.95, 0.79)
            step = (L - 34) / 13
            for k in range(13):
                x = 24 + k * step
                poly(ctx, [(x, 1), (x + step * 0.62, -19 + 6 * k / 13), (x + step, 1)])
                ctx.fill()
            poly(ctx, self.jaw())
            ctx.set_source_rgb(*dark)
            ctx.set_line_width(8)
            ctx.stroke_preserve()
            g = cairo.LinearGradient(0, 0, 0, 52)
            g.add_color_stop_rgb(0, *lighten(green, 0.08))
            g.add_color_stop_rgb(1, *darken(green, 0.35))
            ctx.set_source(g)
            ctx.fill()
            ctx.set_source_rgba(0.75, 0.85, 0.45, 0.7)
            ctx.set_line_width(2)
            for k in range(1, 11):
                x = L * k / 11.5 + 12
                ctx.move_to(x, 5)
                ctx.line_to(x - 10, 40 * math.sin(math.pi * min(1, x / L)) ** 0.85)
            ctx.stroke()
            ctx.set_source_rgb(0.85, 0.2, 0.43)
            ctx.set_line_width(4)
            ctx.move_to(2, 1)
            ctx.line_to(L - 1, 1)
            ctx.stroke()
            ctx.restore()
        foot = (self.H - self.cy) / self.u + 10  # stem runs off the bottom of the frame
        g = cairo.LinearGradient(-18, 0, 18, 0)
        g.add_color_stop_rgb(0, *darken(green, 0.35))
        g.add_color_stop_rgb(0.65, *lime)
        g.add_color_stop_rgb(1, *darken(green, 0.2))
        poly(ctx, [(-17, HY), (-11, HY + 118), (-19, foot), (19, foot), (11, HY + 118), (17, HY)])
        ctx.set_source_rgb(*dark)
        ctx.set_line_width(5)
        ctx.stroke_preserve()
        ctx.set_source(g)
        ctx.fill()
        for s, tx, ty in ((-1, 145, -36), (1, 174, -50)):
            ctx.save()
            ctx.translate(0, HY + 120)
            ctx.scale(s, 1)
            ctx.move_to(5, 0)
            ctx.curve_to(45, -95, 120, -90, tx, ty)
            ctx.curve_to(120, 40, 45, 45, 5, 0)
            ctx.close_path()
            ctx.set_source_rgb(*dark)
            ctx.set_line_width(7)
            ctx.stroke_preserve()
            g = cairo.LinearGradient(0, -80, 0, 32)
            g.add_color_stop_rgb(0, *lime)
            g.add_color_stop_rgb(0.6, *green)
            g.add_color_stop_rgb(1, *darken(green, 0.7))
            ctx.set_source(g)
            ctx.fill()
            ctx.set_source_rgba(0.04, 0.3, 0.24, 0.9)
            ctx.set_line_width(2.5)
            ctx.move_to(12, -3)
            ctx.line_to(tx * 0.92, ty * 0.92)
            for k in (0.3, 0.47, 0.64, 0.8):
                ctx.move_to(tx * k, ty * k)
                ctx.line_to(tx * k + 12, ty * k - 34 * math.sin(math.pi * k))
            ctx.stroke()
            ctx.restore()
        for r, c in ((18, dark), (10, (1.0, 0.76, 0.37)), (4, (1.0, 0.95, 0.82))):
            ctx.set_source_rgb(*c)
            ctx.arc(0, HY + 8, r, 0, TAU)
            ctx.fill()
        ctx.restore()


# ---------------------------------------------------------------------------
class Magnets(ExtraScene):
    """Two magnets race to collect 1,000 loose steel balls."""
    name = "magnets"
    COL = ((1.0, 0.27, 0.3), (0.27, 0.55, 1.0))

    def simulate(self) -> bool:
        self.setup()
        rng, big = self.rng, self.big
        n = self.n = int(self.p("balls", 1000))
        rb = self.rb = 0.0075 * big
        wide = self.W >= self.H
        hw, hh = self.hw, self.hh = (0.46 * self.W, 0.37 * self.H) if wide else (0.46 * self.W, 0.36 * self.H)
        rm = self.rm = 0.05 * big
        c = 1.12 * rb
        k0 = (rm * 1.15 / c) ** 2
        pos = np.column_stack([rng.uniform(-hw + rb, hw - rb, n), rng.uniform(-hh + rb, hh - rb, n)])
        a = rng.uniform(0, TAU, n)
        vel = np.column_stack([np.cos(a), np.sin(a)]) * rng.uniform(60, 190, n)[:, None]
        owner = np.full(n, -1)
        slot, tcap, pcap = np.zeros(n), np.zeros(n), np.zeros((n, 2))
        ph = rng.uniform(0, TAU, 6)
        power = np.array([1.0, self.uni(0.9, 1.1)])
        count, t, dt, notes = [0, 0], 0.0, 1 / self.fps, 0
        strength = 1.0 - 0.15 * self.bias
        shown = 0
        while t < 58:
            t += dt
            m = np.empty((2, 2))
            for j, s in enumerate((-1, 1)):
                along = s * (0.24 if wide else 0.19) + 0.035 * math.sin(0.7 * t + ph[j])
                across = 0.13 * math.sin((0.9 + 0.13 * j) * t + ph[2 + j])
                m[j] = (along * self.W, across * self.H) if wide else (across * self.W, along * self.H)
            fr = owner < 0
            for j in (0, 1):
                d = m[j] - pos[fr]
                q = np.hypot(d[:, 0], d[:, 1])
                pull = strength * power[j] * (1 + 0.45 * math.sin(1.3 * t + ph[4 + j])) * (1 + (t / 16) ** 2) * 5.2e6
                vel[fr] += d / q[:, None] * (pull / (q ** 2 + 150 ** 2))[:, None] * dt
            v = np.hypot(vel[:, 0], vel[:, 1])
            vel *= np.minimum(1, 900 / np.maximum(v, 1))[:, None] * (1 - 0.12 * dt)
            pos[fr] += vel[fr] * dt
            for ax, lim in ((0, hw - rb), (1, hh - rb)):
                out = np.abs(pos[:, ax]) > lim
                vel[out, ax] = -np.sign(pos[out, ax]) * np.abs(vel[out, ax])
                pos[:, ax] = np.clip(pos[:, ax], -lim, lim)
            for i in np.nonzero(fr)[0]:
                for j in (0, 1):
                    if math.hypot(pos[i, 0] - m[j, 0], pos[i, 1] - m[j, 1]) < c * math.sqrt(count[j] + k0) + 1.5 * rb:
                        owner[i], slot[i], tcap[i], pcap[i] = j, count[j], t, pos[i] - m[j]
                        count[j] += 1
                        break
            if sum(count) // 9 > shown:
                shown = sum(count) // 9
                notes += 1
                self.note(t, notes // 3 + notes % 3, 0.45, 0.6 if count[1] > count[0] else -0.6)
            for j, s in enumerate((-1, 1)):  # caught balls glide to a sunflower-packed slot around their magnet
                w = np.nonzero(owner == j)[0]
                th = slot[w] * 2.399963 + 0.35 * s * t
                rr = c * np.sqrt(slot[w] + k0)
                k = np.clip((t - tcap[w]) / 0.3, 0, 1)[:, None]
                goal = np.column_stack([np.cos(th), np.sin(th)]) * rr[:, None]
                pos[w] = m[j] + pcap[w] * (1 - k) + goal * k
            self.frames.append((m.copy(), pos.astype(np.float32), owner.astype(np.int8), tuple(count)))
            if self.done is None and sum(count) == n:
                win = int(count[1] > count[0])
                self.winner = "TIE" if count[0] == count[1] else ("RED", "BLUE")[win]
                self.climax(t, self.cx + m[win, 0], self.cy + m[win, 1])
            if self.over(t):
                self.stats = {"balls": n, "winner": self.winner.title(), "red": count[0], "blue": count[1]}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        a, b = self.frames[i][3]
        return f"Red {a}   :   {b} Blue"

    def final_text(self):
        return "IT'S A TIE!" if self.winner == "TIE" else f"{self.winner} WINS!"

    def draw_scene(self, ctx, i, t):
        m, pos, owner, _ = self.frames[i]
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.set_source_rgba(*self.palette["wall"], 0.8)
        ctx.set_line_width(5)
        ctx.rectangle(-self.hw - 3, -self.hh - 3, 2 * self.hw + 6, 2 * self.hh + 6)
        ctx.stroke()
        for j in (0, 1):
            x, y = m[j]
            D.glow(ctx, x, y, 0.33 * self.big, self.COL[j], 0.3)
            ctx.set_line_width(2)
            for k in range(3):  # field rings pulled inwards
                q = 1 - (t * 0.7 + k / 3) % 1
                ctx.set_source_rgba(*self.COL[j], 0.3 * (1 - q))
                ctx.arc(x, y, self.rm + q * 0.3 * self.big, 0, TAU)
                ctx.stroke()
        steel = (0.72, 0.76, 0.82)
        cols = [steel if o < 0 else self.COL[o] for o in owner]
        draw_balls(ctx, pos[:, 0].tolist(), pos[:, 1].tolist(), [self.rb] * self.n, cols, smooth=True)
        for j in (0, 1):
            x, y = m[j]
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(0.35 * (2 * j - 1) * t)
            r = self.rm * 0.62
            for w, c in ((r * 0.95, (0.03, 0.03, 0.06)), (r * 0.7, self.COL[j])):
                ctx.set_line_width(w)
                ctx.set_source_rgb(*c)
                ctx.move_to(-r, -r)
                ctx.line_to(-r, 0)
                ctx.arc_negative(0, 0, r, math.pi, 0)
                ctx.line_to(r, -r)
                ctx.stroke()
            ctx.set_source_rgb(0.93, 0.94, 0.97)
            ctx.set_line_width(r * 0.7)
            for s in (-r, r):
                ctx.move_to(s, -r)
                ctx.line_to(s, -r * 0.5)
            ctx.stroke()
            ctx.restore()
        ctx.restore()


# ---------------------------------------------------------------------------
class MergeRainbow(ExtraScene):
    """Equal balls merge into the next size up; the last merge makes the rainbow ball."""
    name = "merge_rainbow"

    def simulate(self) -> bool:
        import pymunk
        self.setup()
        rng, big = self.rng, self.big
        top = self.top = int(self.p("levels", 8))
        self.cols = hsv_colors(top, 0.68, 1.0, self.uni(0, 1))
        self.radii = [0.02 * big * 1.27 ** k for k in range(top + 1)]
        hw, hh = self.hw, self.hh = 0.36 * big, 0.36 * big
        gap = self.uni(0.22, 0.28) * (1 + 0.15 * self.bias)
        sp = pymunk.Space()
        sp.gravity, sp.iterations = (0, 1500), 10
        for a, b in (((-hw, -3 * hh), (-hw, hh)), ((-hw, hh), (hw, hh)), ((hw, hh), (hw, -3 * hh))):
            s = pymunk.Segment(sp.static_body, a, b, 12)
            s.elasticity, s.friction = 0.35, 0.3
            sp.add(s)
        live: dict = {}  # id -> [body, shape, level, birth]
        pairs = []

        def touch(arb, space, data):
            pairs.append((arb.shapes[0].tag, arb.shapes[1].tag))

        sp.on_collision(1, 1, begin=touch)
        ids = [0]

        def add(x, y, lv, t, v=(0, 0)):
            r = self.radii[lv]
            b = pymunk.Body(r * r, r ** 4 * 0.5)
            b.position, b.velocity = (x, y), v
            s = pymunk.Circle(b, r)
            s.elasticity, s.friction, s.collision_type, s.tag = 0.3, 0.3, 1, ids[0]
            sp.add(b, s)
            live[ids[0]] = [b, s, lv, t]
            ids[0] += 1

        t, nxt, merges, dt, best = 0.0, 0.2, 0, 1 / self.fps / 4, 0
        while t < 58:
            if self.done is None and t >= nxt and len(live) < 75:
                lv = int(rng.choice(4, p=[0.34, 0.3, 0.22, 0.14]))
                add(self.uni(-0.8, 0.8) * hw, -hh - 0.12 * big, lv, t, (self.uni(-120, 120), 300))
                nxt = t + gap
            groups: dict = {}
            for q in live.values():
                groups.setdefault(q[2], []).append(q[0])
            for g in groups.values():  # equal balls lean towards each other, so nothing gets stuck
                for b in g:
                    near = min((o for o in g if o is not b), key=lambda o: (o.position - b.position).length, default=None)
                    if near is not None:
                        d = near.position - b.position
                        b.velocity += d / max(d.length, 1) * 2200 / self.fps
            for _ in range(4):
                sp.step(dt)
                t += dt
                for a, b in pairs:
                    if a not in live or b not in live or live[a][2] != live[b][2] or live[a][2] >= top:
                        continue
                    pa, pb = live.pop(a), live.pop(b)
                    sp.remove(pa[0], pa[1], pb[0], pb[1])
                    p, v, lv = (pa[0].position + pb[0].position) / 2, (pa[0].velocity + pb[0].velocity) / 2, pa[2] + 1
                    add(p.x, p.y, lv, t, v)
                    merges += 1
                    pan = p.x / hw * 0.6
                    self.note(t, merges, 0.4 + 0.05 * lv, pan)
                    col = self.cols[min(lv, top - 1)]
                    self.ripple(t, self.cx + p.x, self.cy + p.y, col, self.radii[lv] * 1.7)
                    if lv > best and lv >= 4:
                        self.chime(t, 2 * lv - 4, 0.7, pan)
                    best = max(best, lv)
                    if lv == top:
                        self.rainbow_id = ids[0] - 1
                        self.climax(t, self.cx + p.x, self.cy + p.y)
                pairs.clear()
            if self.done is not None and len(live) > 1:  # clear the leftovers one by one
                k = next(k for k in live if k != self.rainbow_id)
                b, s, lv, _ = live.pop(k)
                sp.remove(b, s)
                self.ripple(t, self.cx + b.position.x, self.cy + b.position.y, self.cols[lv], self.radii[lv] * 1.6)
            self.frames.append(([(q[0].position.x, q[0].position.y, q[0].angle, q[2], q[3]) for q in live.values()],
                                merges, best))
            if self.over(t):
                self.stats = {"merges": merges, "levels": top}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        _, merges, best = self.frames[i]
        return f"{merges} merges   |   size {best + 1} / {self.top + 1}"

    def final_text(self):
        return "RAINBOW!"

    def draw_scene(self, ctx, i, t):
        hw, hh = self.hw, self.hh
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.set_source_rgba(1, 1, 1, 0.04)
        ctx.rectangle(-hw, -hh, 2 * hw, 2 * hh)
        ctx.fill()
        for w, a in ((38, 0.08), (22, 1.0)):
            ctx.set_source_rgba(*self.palette["wall"], a)
            ctx.set_line_width(w)
            ctx.move_to(-hw, -hh)
            ctx.line_to(-hw, hh)
            ctx.line_to(hw, hh)
            ctx.line_to(hw, -hh)
            ctx.stroke()
        for x, y, a, lv, born in self.frames[i][0]:
            k = min(1.0, 0.65 + (t - born) * 2.2)
            r = self.radii[lv] * k
            if lv >= self.top:
                rainbow_ball(ctx, x, y, r, a)
                continue
            draw_balls(ctx, [x], [y], [r], [self.cols[lv]], smooth=True)
            if r > 18:
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(a)
                D.text(ctx, str(lv + 1), 0, 0, r * 0.9, alpha=0.9)
                ctx.restore()
        ctx.restore()


# ---------------------------------------------------------------------------
class GlassCore(ExtraScene):
    """Balls smash spinning shells of rainbow glass to reach the hard core in the middle."""
    name = "glass_core"

    def simulate(self) -> bool:
        self.setup()
        rng, big = self.rng, self.big
        n = self.n = int(self.p("shells", 7))
        wall = self.wall_r = 0.405 * big
        self.th = 0.024 * big
        self.radii = [(0.13 + 0.029 * k) * big for k in range(n)]
        self.core = 0.08 * big
        self.cols = hsv_colors(n, 0.7, 1.0, self.uni(0, 1))
        segs = [10 + 3 * k for k in range(n)]
        self.gone = [[None] * s for s in segs]
        self.crack = [[None] * s for s in segs]  # the first hit cracks a tile, the second breaks it
        om = [(-1) ** k * self.uni(0.15, 0.5) for k in range(n)]
        self.hp0 = hp = max(8, int(self.p("core_hp", int(rng.integers(14, 23))) * (1 + 0.25 * self.bias)))
        r = self.r = 0.014 * big
        speed = 0.52 * big
        balls = []
        for k in range(int(self.p("balls", 6))):
            a = self.uni(0, TAU)
            b = a + math.pi + self.uni(-0.7, 0.7)
            balls.append([0.38 * big * math.cos(a), 0.38 * big * math.sin(a), speed * math.cos(b), speed * math.sin(b)])
        t, sub, broken, hits = 0.0, 6, 0, 0
        h = 1 / self.fps / sub
        self.core_hits = []
        while t < 58:
            for _ in range(sub):
                t += h
                for b in balls:
                    b[0] += b[2] * h
                    b[1] += b[3] * h
                    d = math.hypot(b[0], b[1]) or 1e-6
                    nx, ny = b[0] / d, b[1] / d
                    vn = b[2] * nx + b[3] * ny
                    if d + r > wall and vn > 0:
                        a = math.atan2(-ny, -nx) + self.uni(-0.55, 0.55)  # off the wall, roughly back at the core
                        b[0], b[1], b[2], b[3] = nx * (wall - r), ny * (wall - r), speed * math.cos(a), speed * math.sin(a)
                        continue
                    if self.done is None and d - r < self.core and vn < 0:
                        b[2] -= 2 * vn * nx
                        b[3] -= 2 * vn * ny
                        hp -= 1
                        self.core_hits.append((t, math.atan2(ny, nx)))
                        self.pop(t, 0.5, nx * 0.5)
                        self.note(t, hits, 0.8, nx * 0.6)
                        hits += 1
                        if hp <= 0:
                            self.climax(t)
                        continue
                    for k, R in enumerate(self.radii):
                        side = 1 if d > R else -1
                        if abs(d - R) < self.th / 2 + r and vn * side < 0:
                            a = (math.atan2(b[1], b[0]) - om[k] * t) % TAU
                            j = int(a / TAU * segs[k]) % segs[k]
                            if self.gone[k][j] is None:
                                b[2] -= 2 * vn * nx
                                b[3] -= 2 * vn * ny
                                hits += 1
                                if self.crack[k][j] is None:
                                    self.crack[k][j] = t
                                    self.note(t, hits, 0.35, nx * 0.6)
                                    break
                                self.gone[k][j] = t
                                broken += 1
                                self.note(t, hits, 0.55, nx * 0.6)
                                self.burst(t, self.cx + nx * R, self.cy + ny * R, [self.cols[k], (1, 1, 1)], 14, 330)
                                break
            self.frames.append(([(b[0], b[1]) for b in balls], hp, broken))
            if self.over(t):
                self.stats = {"tiles": broken, "core_hits": self.hp0, "shells": n, "seconds": round(self.done, 1)}
                self.om = om
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        _, hp, broken = self.frames[i]
        return f"Core {max(hp, 0)} / {self.hp0}   |   {broken} glass broken"

    def final_text(self):
        return "CORE BROKEN!"

    def draw_scene(self, ctx, i, t):
        balls, hp, _ = self.frames[i]
        ctx.save()
        ctx.translate(self.cx, self.cy)
        D.arc_glow(ctx, 0, 0, self.wall_r + 5, 0, TAU, 7, self.palette["wall"], 0.9)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        for k, R in enumerate(self.radii):
            s = len(self.gone[k])
            for w, c, hurt in ((self.th, (*self.cols[k], 0.75), False), (self.th * 0.3, (*lighten(self.cols[k], 0.6), 0.8), False),
                               (self.th, (*self.cols[k], 0.3), True)):
                ctx.set_source_rgba(*c)
                ctx.set_line_width(w)
                for j in range(s):
                    g, q = self.gone[k][j], self.crack[k][j]
                    if (g is None or t < g) and (q is not None and t >= q) == hurt:
                        a = self.om[k] * t + j * TAU / s
                        ctx.new_sub_path()
                        ctx.arc(0, 0, R, a + 5 / R, a + TAU / s - 5 / R)
                ctx.stroke()
        if hp > 0:
            r = self.core
            hit = max([0.0] + [1 - (t - q[0]) / 0.25 for q in self.core_hits if 0 <= t - q[0] < 0.25])
            D.glow(ctx, 0, 0, r * 1.8, self.palette["wall"], 0.2 + 0.4 * hit)
            draw_balls(ctx, [0], [0], [r], [lighten((0.36, 0.39, 0.46), 0.6 * round(hit, 1))], smooth=True)
            ctx.set_source_rgba(0.8, 0.85, 0.95, 0.8)
            ctx.set_line_width(4)
            ctx.arc(0, 0, r, 0, TAU)
            ctx.stroke()
            ctx.set_source_rgba(1.0, 0.75, 0.35, 0.9)
            ctx.set_line_width(3)
            for tm, a in self.core_hits:  # every hit leaves a crack
                if tm <= t:
                    ctx.move_to(r * 0.95 * math.cos(a), r * 0.95 * math.sin(a))
                    ctx.line_to(r * 0.72 * math.cos(a + 0.16), r * 0.72 * math.sin(a + 0.16))
                    ctx.line_to(r * 0.4 * math.cos(a - 0.12), r * 0.4 * math.sin(a - 0.12))
            ctx.stroke()
        for x, y in balls:
            D.ball(ctx, x, y, self.r, (0.95, 0.97, 1.0), 0.5)
        ctx.restore()


# ---------------------------------------------------------------------------
class GiantVsTiny(ExtraScene):
    """One giant ball against 3,000 tiny ones: every hit chips the giant, every shockwave clears a crowd."""
    name = "giant_vs_tiny"

    def simulate(self) -> bool:
        self.setup()
        rng, big = self.rng, self.big
        n = self.n = int(self.p("tiny", 3000))
        R = self.R = 0.405 * big
        rt = self.rt = 0.0042 * big
        a, q = rng.uniform(0, TAU, n), R * np.sqrt(rng.uniform(0.4, 0.97, n))
        pos = np.column_stack([q * np.cos(a), q * np.sin(a)])
        a = rng.uniform(0, TAU, n)
        speed = rng.uniform(0.2, 0.36, n) * big
        vel = np.column_stack([np.cos(a), np.sin(a)]) * speed[:, None]
        self.kind = rng.integers(0, 4, n)
        alive = np.ones(n, bool)
        hp0 = self.hp0 = hp = float(self.p("giant_hp", self.uni(9500, 15500) * (1 + 0.2 * self.bias)))
        g0 = self.g0 = 0.155 * big
        gp = np.zeros(2)
        a = self.uni(0, TAU)
        gv = np.array([math.cos(a), math.sin(a)]) * 0.2 * big
        t, dt, sub, waves, wt, chips = 0.0, 1 / self.fps / 2, 2, [], 3.0, 0.0
        self.winner = ""
        while t < 57:
            for _ in range(sub):
                t += dt
                gr = g0 * (0.42 + 0.58 * math.sqrt(max(hp, 0) / hp0))
                gp += gv * dt
                d = math.hypot(*gp)
                if d + gr > R:
                    nrm = gp / d
                    if gv @ nrm > 0:
                        gv -= 2 * (gv @ nrm) * nrm
                        self.pop(t, 0.5, float(nrm[0]) * 0.5)
                    gp = nrm * (R - gr)
                pos += vel * dt
                q = np.hypot(pos[:, 0], pos[:, 1])
                m = q + rt > R
                if m.any():
                    nr = pos[m] / q[m, None]
                    vn = (vel[m] * nr).sum(1)
                    vel[m] -= 2 * np.maximum(vn, 0)[:, None] * nr
                    pos[m] = nr * (R - rt)
                if self.done is not None and self.winner == "TINY":
                    continue
                dl = pos - gp
                q = np.maximum(np.hypot(dl[:, 0], dl[:, 1]), 1e-6)
                vel -= dl / q[:, None] * 0.12 * big * dt  # the swarm hunts the giant
                vel *= (speed / np.maximum(np.hypot(vel[:, 0], vel[:, 1]), 1e-6))[:, None]
                m = alive & (q < gr + rt)
                k = int(m.sum())
                if k:
                    nr = dl[m] / q[m, None]
                    vn = ((vel[m] - gv) * nr).sum(1)
                    vel[m] -= 2 * np.minimum(vn, 0)[:, None] * nr
                    pos[m] = gp + nr * (gr + rt)
                    hp -= k
                    chips += k
                for w in waves:  # expanding shockwave
                    w[1] += 0.75 * big * dt
                    hit = alive & (np.abs(np.hypot(*(pos - w[0]).T) - w[1]) < 0.012 * big) & (w[1] < w[2])
                    if hit.any():
                        alive[hit & (rng.random(n) < w[3])] = False
                waves = [w for w in waves if w[1] < w[2]]
                if self.done is None and t >= wt:
                    last = alive.sum() < 0.13 * n
                    waves.append([gp.copy(), gr, (2 * R if last else gr + 0.17 * big), (1.0 if last else 0.2)])
                    self.chime(t, int(rng.integers(0, 6)), 0.8, float(gp[0] / R) * 0.6)
                    wt = t + self.uni(1.7, 2.4)
            if chips >= 24:
                self.note(t, len(self.frames) // 5, 0.4, self.uni(-0.6, 0.6))
                chips = 0
            left = int(alive.sum())
            if self.done is None:
                if hp <= 0:
                    self.winner = "TINY"
                    self.climax(t, self.cx + gp[0], self.cy + gp[1], 260)
                elif left == 0:
                    self.winner = "GIANT"
                    self.climax(t, self.cx + gp[0], self.cy + gp[1])
            self.frames.append((tuple(gp), gr if hp > 0 else 0.0, max(0, int(hp)), pos[alive].astype(np.float32),
                                np.nonzero(alive)[0].astype(np.int16), [(w[0][0], w[0][1], w[1], w[2]) for w in waves]))
            if self.over(t):
                self.stats = {"tiny": n, "tiny_left": left, "winner": self.winner.title(), "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        f = self.frames[i]
        return f"Giant {math.ceil(100 * f[2] / self.hp0)}%   vs   {len(f[4])} tiny"

    def final_text(self):
        return "THE GIANT WINS!" if self.winner == "GIANT" else "THE TINY WIN!"

    def draw_scene(self, ctx, i, t):
        gp, gr, hp, pos, ids, waves = self.frames[i]
        cols = [lighten(c, 0.1) for c in self.palette["balls"]]
        ctx.save()
        ctx.translate(self.cx, self.cy)
        D.arc_glow(ctx, 0, 0, self.R + 6, 0, TAU, 7, self.palette["wall"], 0.9)
        for x, y, r, rmax in waves:
            ctx.set_source_rgba(1, 1, 1, 0.75 * max(0.0, 1 - r / rmax) + 0.1)
            ctx.set_line_width(0.012 * self.big)
            ctx.save()
            ctx.arc(0, 0, self.R, 0, TAU)
            ctx.clip()
            ctx.arc(x, y, r, 0, TAU)
            ctx.stroke()
            ctx.restore()
        if gr > 0:
            k = hp / self.hp0
            D.ball(ctx, gp[0], gp[1], gr, lerp_c((1.0, 0.25, 0.2), self.palette["wall"], k), 0.6)
        draw_balls(ctx, pos[:, 0].tolist(), pos[:, 1].tolist(), [self.rt] * len(ids), [cols[k] for k in self.kind[ids]])
        ctx.restore()


# ---------------------------------------------------------------------------
class VortexLights(ExtraScene):
    """A comet rides a vortex and has to catch nine drifting lights."""
    name = "vortex_lights"

    def simulate(self) -> bool:
        self.setup()
        big, n = self.big, 9
        R = self.R = 0.44 * big
        self.cols = hsv_colors(n, 0.6, 1.0, self.uni(0, 1))
        orb = [[self.uni(0.17, 0.40) * big, self.uni(0, TAU), self.uni(0.25, 0.6)] for _ in range(n)]
        self.streaks = self.rng.uniform(0, 1, (230, 4))
        self.caught = [None] * n
        self.from_xy = [None] * n
        x, y, vx, vy = 0.36 * big, 0.0, 0.0, 0.3 * big
        t, dt, rest, count = 0.0, 1 / self.fps / 2, 1.2, 0
        lazy = self.uni(1.6, 2.3) * (1 + 0.35 * self.bias)
        beat = 0
        while t < 58:
            for _ in range(2):
                t += dt
                rest -= dt
                L = [(q[0] * math.cos(q[1] + q[2] * t), q[0] * math.sin(q[1] + q[2] * t)) for q in orb]
                d = math.hypot(x, y) + 1e-6
                sw = 0.5 * big * (0.35 + 0.65 * (1 - d / R))  # the swirl is faster near the eye
                ax, ay = (-y / d * sw - vx) * 1.1, (x / d * sw - vy) * 1.1
                want = 0.29 * big + 0.09 * big * math.sin(0.9 * t)  # idle orbit breathes in and out
                ax += -x / d * (d - want) * 3.2
                ay += -y / d * (d - want) * 3.2
                left = [k for k in range(n) if self.caught[k] is None]
                if left and rest <= 0:
                    k = min(left, key=lambda k: math.hypot(L[k][0] - x, L[k][1] - y))
                    ex, ey = L[k][0] - x, L[k][1] - y
                    e = math.hypot(ex, ey) + 1e-6
                    f = 2.6 * big * min(1.6, 0.35 - rest * 0.5)
                    ax += ex / e * f
                    ay += ey / e * f
                    ax -= 1.5 * vx * min(1, -rest)
                    ay -= 1.5 * vy * min(1, -rest)
                    if e < 0.034 * big:
                        self.caught[k], self.from_xy[k] = (t, count), L[k]
                        count += 1
                        self.chime(t, count, 0.85, L[k][0] / R)
                        self.burst(t, self.cx + L[k][0], self.cy + L[k][1], [self.cols[k], (1, 1, 1)], 34, 420)
                        rest = lazy
                        if count == n:
                            self.climax(t + 0.7)
                vx += ax * dt
                vy += ay * dt
                v = math.hypot(vx, vy)
                if v > 0.85 * big:
                    vx, vy = vx * 0.85 * big / v, vy * 0.85 * big / v
                x += vx * dt
                y += vy * dt
                if math.hypot(x, y) > R:
                    d = math.hypot(x, y)
                    x, y = x / d * R, y / d * R
            if t >= beat * 0.3:
                self.note(t, beat, 0.22 + 0.02 * count, x / R * 0.7)
                beat += 1
            self.frames.append((x, y, count, L))
            if self.over(t):
                self.stats = {"lights": n, "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        return f"{self.frames[i][2]} / 9 lights"

    def final_text(self):
        return "ALL 9!"

    def draw_scene(self, ctx, i, t):
        x, y, count, L = self.frames[i]
        big, R = self.big, self.R
        wall = self.palette["wall"]
        ctx.save()
        ctx.translate(self.cx, self.cy)
        D.glow(ctx, 0, 0, R * 1.2, wall, 0.14)
        for a0, u0, sp, w in self.streaks:  # spiral streaks falling into the eye
            u = (u0 - t * (0.05 + 0.06 * sp)) % 1.0
            r = R * (0.12 + 0.95 * u)
            a = a0 * TAU + 3.2 * math.log(1.12 - u * 0.9 + 0.2) * -1.6 + t * 0.35
            c = lerp_c(self.palette["balls"][3], wall, u)
            ctx.set_source_rgba(*c, 0.42 * math.sin(math.pi * u) ** 0.7)
            ctx.set_line_width(1.5 + 3 * w)
            ctx.new_sub_path()
            ctx.arc(0, 0, r, a, a + 0.16 + 0.2 * (1 - u))
            ctx.stroke()
        eye = 0.075 * big
        ctx.set_source_rgba(0, 0, 0, 0.75)
        ctx.arc(0, 0, eye * 1.35, 0, TAU)
        ctx.fill()
        for k in range(9):  # empty sockets round the eye
            a = k * TAU / 9 - math.pi / 2 + 0.3 * t
            ctx.set_source_rgba(1, 1, 1, 0.25)
            ctx.set_line_width(2)
            ctx.arc(eye * math.cos(a), eye * math.sin(a), 0.013 * big, 0, TAU)
            ctx.stroke()
        for k in range(9):
            q = self.caught[k]
            if q is None or t < q[0]:
                px, py, r = *L[k], 0.017 * big * (1 + 0.12 * math.sin(5 * t + k))
            else:
                e = min(1.0, (t - q[0]) / 0.7)
                e = e * e * (3 - 2 * e)
                a = q[1] * TAU / 9 - math.pi / 2 + 0.3 * t
                fx, fy = self.from_xy[k]
                px, py = fx + (eye * math.cos(a) - fx) * e, fy + (eye * math.sin(a) - fy) * e
                r = 0.013 * big
            D.ball(ctx, px, py, r, self.cols[k], 0.8)
        for k in range(26, 0, -1):
            q = self.frames[max(0, i - k)]
            ctx.set_source_rgba(1, 1, 1, 0.3 * (1 - k / 27))
            ctx.arc(q[0], q[1], 0.017 * big * (1 - k / 32), 0, TAU)
            ctx.fill()
        D.ball(ctx, x, y, 0.018 * big, (1.0, 1.0, 1.0), 0.8)
        ctx.restore()


# ---------------------------------------------------------------------------
class ThreeGates(ExtraScene):
    """A ball lights every key in a room to open its gate; three gates lead to the portal."""
    name = "three_gates"

    def simulate(self) -> bool:
        self.setup()
        big = self.big
        self.wide = self.W >= self.H
        ln, sh = self.ln, self.sh = 0.92 * max(self.W, self.H) * (1 if self.wide else 0.8), 0.68 * big
        room = self.room = ln / 4
        r = self.r = 0.02 * big
        self.kr = 0.024 * big
        self.door = 0.2 * big
        speed = 0.78 * big * (1 - 0.12 * self.bias)
        keys = self.keys = []
        for g in range(3):
            pts = []
            while len(pts) < 3 + g:
                u = -ln / 2 + room * (g + self.uni(0.18, 0.82))
                v = self.uni(-0.4, 0.4) * sh
                if all(math.hypot(u - a, v - b) > 0.12 * big for a, b in pts):
                    pts.append((u, v))
            keys += [[u, v, g, None] for u, v in pts]
        self.gates = [self.uni(-0.28, 0.28) * sh for _ in range(3)]
        self.opened = [None] * 3
        self.portal = (ln / 2 - room * 0.45, 0.0)
        x, y, a = -ln / 2 + room * 0.5, 0.0, self.uni(0.5, 1.1) * float(self.rng.choice([-1, 1]))
        vx, vy = speed * math.cos(a), speed * math.sin(a)
        t, sub, inside, bounces, idle, scale = 0.0, 6, 0, 0, 0.0, 1.0
        h = 1 / self.fps / sub
        while t < 58:
            for _ in range(sub):
                t += h
                if self.done is not None:
                    scale = max(0.0, scale - h / 0.5)
                    x += (self.portal[0] - x) * 9 * h
                    y += (self.portal[1] - y) * 9 * h
                    continue
                idle += h
                left = [k for k in keys if k[2] == inside and k[3] is None]
                goal = None  # after a while without progress the ball curves towards its goal
                if inside == 3:
                    goal = self.portal
                elif not left:
                    hi = -ln / 2 + room * (inside + 1)
                    near = abs(y - self.gates[inside]) < self.door * 0.3
                    goal = (hi + 3 * r if near else hi - 0.12 * big, self.gates[inside])  # line up first, then go through
                elif idle > 1.6:
                    k = min(left, key=lambda k: math.hypot(k[0] - x, k[1] - y))
                    goal = (k[0], k[1])
                if goal:
                    turn = min(40.0, 0.6 + 2.2 * idle)  # tight enough that it cannot orbit a key
                    d = math.hypot(goal[0] - x, goal[1] - y) + 1e-6
                    vx += ((goal[0] - x) / d * speed - vx) * turn * h
                    vy += ((goal[1] - y) / d * speed - vy) * turn * h
                    v = math.hypot(vx, vy) + 1e-6
                    vx, vy = vx / v * speed, vy / v * speed
                x += vx * h
                y += vy * h
                hit = False
                if abs(y) > sh / 2 - r and y * vy > 0:
                    vy, hit = -vy, True
                lo, hi = -ln / 2 + room * inside, -ln / 2 + room * (inside + 1)
                if x < lo + r and vx < 0:
                    vx, hit = -vx, True
                if x > hi - r and vx > 0:
                    if inside < 3 and self.opened[inside] is not None and abs(y - self.gates[inside]) < self.door / 2 - r * 0.4:
                        if x > hi + r:
                            inside += 1
                            idle = 0.0
                            self.chime(t, 3 * inside, 0.9)
                            self.burst(t, *self.xy(hi, y), [self.palette["wall"], (1, 1, 1)], 40, 420)
                    else:
                        vx, hit = -vx, True
                if hit:
                    bounces += 1
                    self.note(t, bounces, 0.5, x / ln)
                    self.ripple(t, *self.xy(x, y), self.palette["wall"], 34)
                for k in left:
                    if math.hypot(k[0] - x, k[1] - y) < r + self.kr:
                        k[3] = t
                        idle = 0.0
                        self.chime(t, 2 * sum(q[3] is not None for q in keys), 0.7, x / ln)
                        self.burst(t, *self.xy(k[0], k[1]), [self.key_color(k[2])], 24, 330)
                        if len(left) == 1:
                            self.opened[inside] = t
                            self.pop(t, 0.9)
                if inside == 3 and math.hypot(x - self.portal[0], y - self.portal[1]) < 0.045 * big:
                    self.climax(t, *self.xy(*self.portal))
            self.frames.append((x, y, scale, inside))
            if self.over(t):
                self.stats = {"gates": 3, "keys": len(keys), "bounces": bounces, "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def key_color(self, g):
        return self.palette["balls"][g % 4]

    def xy(self, u, v):
        return (self.cx + u, self.cy + v) if self.wide else (self.cx + v, self.cy + u)

    def hud_text(self, i, t):
        g = self.frames[i][3]
        if g == 3:
            return "Into the portal"
        left = sum(1 for k in self.keys if k[2] == g and (k[3] is None or t < k[3]))
        return f"Gate {g + 1} / 3   |   {left} key{'s' if left != 1 else ''} left" if left else f"Gate {g + 1} is open"

    def final_text(self):
        return "PORTAL!"

    def draw_scene(self, ctx, i, t):
        x, y, scale, inside = self.frames[i]
        big, ln, sh, wall = self.big, self.ln, self.sh, self.palette["wall"]
        ctx.save()
        ctx.translate(self.cx, self.cy)
        if not self.wide:
            ctx.transform(cairo.Matrix(0, 1, 1, 0, 0, 0))  # swap the axes: rooms run top to bottom
        for g in range(3):
            ctx.set_source_rgba(*self.key_color(g), 0.07 if inside != g else 0.14)
            ctx.rectangle(-ln / 2 + self.room * g, -sh / 2, self.room, sh)
            ctx.fill()
        for w, a in ((18, 0.12), (7, 1.0)):
            ctx.set_source_rgba(*wall, a)
            ctx.set_line_width(w)
            ctx.rectangle(-ln / 2 - 4, -sh / 2 - 4, ln + 8, sh + 8)
            for g in range(3):
                u, v = -ln / 2 + self.room * (g + 1), self.gates[g]
                ctx.move_to(u, -sh / 2)
                ctx.line_to(u, v - self.door / 2)
                ctx.move_to(u, v + self.door / 2)
                ctx.line_to(u, sh / 2)
            ctx.stroke()
        for g in range(3):
            u, v, o = -ln / 2 + self.room * (g + 1), self.gates[g], self.opened[g]
            k = 0.0 if o is None or t < o else min(1.0, (t - o) / 0.4)
            half = self.door / 2 * (1 - k)
            if half > 1:
                ctx.set_source_rgb(*self.key_color(g))
                ctx.set_line_width(14)
                for s in (-1, 1):
                    ctx.move_to(u, v + s * self.door / 2)
                    ctx.line_to(u, v + s * (self.door / 2 - half))
                ctx.stroke()
        for u, v, g, got in self.keys:
            lit = got is not None and t >= got
            c = self.key_color(g)
            if lit:
                D.glow(ctx, u, v, self.kr * 3, c, 0.6)
            ctx.set_source_rgba(*c, 0.95 if lit else 0.22)
            ctx.arc(u, v, self.kr * (1 if lit else 0.85 + 0.1 * math.sin(4 * t + u)), 0, TAU)
            ctx.fill_preserve()
            ctx.set_source_rgba(*lighten(c, 0.4), 1)
            ctx.set_line_width(3)
            ctx.stroke()
        px, py = self.portal
        D.glow(ctx, px, py, 0.2 * big, self.palette["balls"][3], 0.5)
        for k in range(9):
            q = k / 9
            ctx.set_source_rgba(*hsv_colors(9, 0.6)[k], 0.9)
            ctx.set_line_width(5)
            a = (3.4 - 2.2 * q) * t + k * 0.7
            ctx.new_sub_path()
            ctx.arc(px, py, (0.025 + 0.085 * q) * big, a, a + 3.6)
            ctx.stroke()
        for k in range(12, 0, -1):
            q = self.frames[max(0, i - k)]
            ctx.set_source_rgba(1, 1, 1, 0.16 * (1 - k / 13))
            ctx.arc(q[0], q[1], max(0.5, self.r * q[2] * (1 - k / 18)), 0, TAU)
            ctx.fill()
        if scale > 0.02:
            D.ball(ctx, x, y, self.r * scale, (1.0, 1.0, 1.0), 0.6)
        ctx.restore()


# ---------------------------------------------------------------------------
class RiverPebbles(ExtraScene):
    """Sharp rocks tumble along a river bed; corners wear away first, so they all end up round."""
    name = "river_pebbles"
    M = 40  # outline points per rock

    @staticmethod
    def roundness(p):
        q = np.roll(p, -1, 0)
        area = 0.5 * abs(float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1])))
        per = float(np.hypot(*(q - p).T).sum())
        return 4 * math.pi * area / per ** 2, area

    def resample(self, p):
        q = np.vstack([p, p[:1]])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        u = np.linspace(0, s[-1], self.M, endpoint=False)
        return np.column_stack([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])])

    def bed(self, x):
        return self.H * 0.27 + self.amp * (math.sin(x * TAU / self.span * 5 + self.ph) + 0.5 * math.sin(x * TAU / self.span * 9))

    def simulate(self) -> bool:
        import pymunk
        self.setup()
        rng, big = self.rng, self.big
        n = self.n = int(self.p("rocks", 13))
        self.span, self.amp, self.ph = self.W + 0.3 * big, 0.022 * big, self.uni(0, TAU)
        sp = pymunk.Space()
        sp.gravity, sp.iterations = (0, 1100), 10
        xs = np.linspace(-0.8 * self.span, 0.8 * self.span, 130)
        for a, b in zip(xs, xs[1:]):
            s = pymunk.Segment(sp.static_body, (a, self.bed(a) + 20), (b, self.bed(b) + 20), 20)
            s.elasticity, s.friction, s.collision_type = 0.4, 0.8, 2
            sp.add(s)
        rocks = []
        greys = [(0.62, 0.6, 0.58), (0.5, 0.55, 0.62), (0.7, 0.58, 0.48), (0.46, 0.5, 0.48), (0.66, 0.66, 0.7)]
        self.look = []
        now, last, hits = [0.0], [-1.0], [0]
        for i in range(n):
            size = self.uni(0.048, 0.078) * big
            k = int(rng.integers(3, 6))
            a = np.sort(np.arange(k) * TAU / k + rng.uniform(-0.3, 0.3, k))
            p = self.resample(np.column_stack([np.cos(a), np.sin(a)]) * (size * rng.uniform(0.9, 1.2, k))[:, None])
            p -= p.mean(0)
            b = pymunk.Body(size * size * 0.01, size ** 4 * 0.006)
            b.position = (-self.W / 2 + self.W * (i + 0.5) / n, self.uni(-0.25, 0.05) * self.H)
            b.angle = self.uni(0, TAU)
            s = pymunk.Poly(b, p[::2].tolist())
            s.elasticity, s.friction, s.collision_type = 0.35, 0.7, 1
            sp.add(b, s)
            area = self.roundness(p)[1]
            rocks.append([b, s, p, area, 0.0])
            self.look.append((lerp_c(greys[i % 5], self.palette["balls"][i % 4], 0.3), rng.uniform(-0.6, 0.6, 3)))
        owner = {q[1]: q for q in rocks}

        def hit(arb, space, data):
            q = arb.shapes[0]
            v = q.body.velocity.length
            for z in arb.shapes:
                if z in owner:
                    owner[z][4] += min(v, 700) / 700
            if v > 230 and now[0] - last[0] > 0.1:
                last[0] = now[0]
                hits[0] += 1
                self.note(now[0], hits[0], 0.25 + v / 1600, q.body.position.x / self.W)

        sp.on_collision(1, 1, begin=hit)
        sp.on_collision(1, 2, begin=hit)
        wear = self.uni(0.85, 1.15) * (1 - 0.2 * self.bias)
        t, start = 0.0, None
        while t < 58:
            for b, s, p, _, _ in rocks:
                x, y = b.position
                depth = y - self.bed(x)
                push = 520 + 260 * math.sin(1.7 * t + x * 0.004)
                b.velocity += ((push - b.velocity.x) * 1.6 / self.fps, 0)
                if depth > -0.11 * big and rng.random() < 0.055:  # an eddy lifts it off the bed
                    b.velocity += (self.uni(-60, 200), -self.uni(260, 520))
                    b.angular_velocity += self.uni(-7, 9)
                if x > self.span / 2:
                    b.position = (x - self.span, min(y, self.bed(x - self.span) - 0.1 * big))
            for _ in range(4):
                sp.step(1 / self.fps / 4)
                now[0] += 1 / self.fps / 4
            t = now[0]
            fr, rs = [], []
            for q in rocks:
                b, s, p, a0, hitsum = q
                if self.done is None:
                    k = 0.022 * wear * (0.55 + min(1.6, hitsum))
                    p = p + k * (0.5 * (np.roll(p, 1, 0) + np.roll(p, -1, 0)) - p)  # wear is fastest where it is sharpest
                    p = self.resample(p)
                    p -= p.mean(0)
                    area = self.roundness(p)[1]
                    if area < 0.6 * a0:
                        p *= math.sqrt(0.6 * a0 / area)
                    q[2], q[4] = p, hitsum * 0.8
                    if len(self.frames) % 5 == 0:
                        s.unsafe_set_vertices(p[::2].tolist())
                rs.append(self.roundness(q[2])[0])
                fr.append((b.position.x, b.position.y, b.angle, q[2].astype(np.float32)))
            m = float(np.mean(rs))
            start = m if start is None else start
            self.frames.append((fr, m))
            if self.done is None and min(rs) > 0.988:
                self.climax(t)
            if self.over(t):
                self.stats = {"rocks": n, "start_round": int(round(100 * start)), "end_round": int(round(100 * m)),
                              "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        return f"Roundness {100 * self.frames[i][1]:.1f}%"

    def final_text(self):
        return "ALL ROUND!"

    def draw_scene(self, ctx, i, t):
        W, H = self.W, self.H
        ctx.save()
        ctx.translate(self.cx, self.cy)
        g = cairo.LinearGradient(0, -0.3 * H, 0, 0.35 * H)
        g.add_color_stop_rgba(0, 0.2, 0.65, 0.85, 0.5)
        g.add_color_stop_rgba(1, 0.03, 0.2, 0.42, 0.75)
        ctx.set_source(g)
        ctx.move_to(-W / 2 - 40, H / 2)
        for x in range(int(-W / 2) - 40, int(W / 2) + 41, 40):
            ctx.line_to(x, -0.29 * H + 9 * math.sin(x * 0.012 - 3 * t) + 5 * math.sin(x * 0.027 - 4.3 * t))
        ctx.line_to(W / 2 + 40, H / 2)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgba(0.85, 0.97, 1, 0.8)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.set_line_width(3)
        for k in range(26):  # current lines
            y = -0.25 * H + 0.5 * H * ((k * 0.618) % 1)
            x = ((k * 397 + t * (330 + 60 * (k % 5))) % (W + 300)) - W / 2 - 150
            ctx.set_source_rgba(1, 1, 1, 0.10 + 0.05 * (k % 3))
            ctx.move_to(x, y)
            ctx.curve_to(x + 40, y - 8, x + 80, y + 8, x + 130, y)
            ctx.stroke()
        for (x, y, a, p), (col, veins) in zip(self.frames[i][0], self.look):
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(a)
            poly(ctx, p)
            r = float(np.abs(p).max())
            lx, ly = -math.sin(a) * -0.4 * r, -math.cos(a) * 0.4 * r
            g = cairo.RadialGradient(lx, ly, r * 0.1, 0, 0, r * 1.15)
            g.add_color_stop_rgb(0, *lighten(col, 0.4))
            g.add_color_stop_rgb(1, *darken(col, 0.45))
            ctx.set_source(g)
            ctx.fill_preserve()
            ctx.save()
            ctx.clip()
            ctx.set_source_rgba(1, 1, 1, 0.2)
            ctx.set_line_width(r * 0.07)
            for v in veins:
                ctx.move_to(-r * 1.3, v * r)
                ctx.line_to(r * 1.3, v * r * 0.4)
            ctx.stroke()
            ctx.restore()
            ctx.restore()
        ctx.move_to(-W / 2, H / 2)
        for x in range(int(-W / 2), int(W / 2) + 31, 30):
            ctx.line_to(x, self.bed(x))
        ctx.line_to(W / 2 + 30, H / 2)
        ctx.close_path()
        g = cairo.LinearGradient(0, 0.24 * H, 0, 0.5 * H)
        g.add_color_stop_rgb(0, 0.62, 0.5, 0.34)
        g.add_color_stop_rgb(0.35, 0.33, 0.25, 0.18)
        g.add_color_stop_rgb(1, 0.1, 0.08, 0.07)
        ctx.set_source(g)
        ctx.fill()
        ctx.restore()
        if 3.4 < t < 9 and self.done:
            D.text(ctx, "Sharp corners wear away first", W / 2, H * 0.12, self.big * 0.042, alpha=min(1, t - 3.4, 9 - t))


# ---------------------------------------------------------------------------
class ShrinkingHoop(ExtraScene):
    """Every basket shrinks the hoop, until the ball only just fits."""
    name = "shrinking_hoop"

    def simulate(self) -> bool:
        self.setup()
        big, W, H = self.big, self.W, self.H
        r = self.r = 0.03 * big
        half = self.half = min(0.44 * W, 0.7 * big)
        floor = self.floor = 0.36 * H
        g = 1.75 * big
        w, shrink = 0.3 * big, self.uni(0.87, 0.9)
        rim = self.rim = 0.007 * big

        def spot():
            return self.uni(-0.62, 0.62) * half, floor - self.uni(0.34, 0.5) * big

        hx, hy = spot()
        ox, oy, ow, tm = hx, hy, w, -9.0
        x, y = self.uni(-0.6, 0.6) * half, -0.3 * big
        vx, vy = 0.0, 0.0
        t, sub, scores, shots, missed, hits = 0.0, 8, 0, 0, 0, 0
        h = 1 / self.fps / sub
        self.made = []
        goal_w = 2 * r * 1.16
        while t < 58:
            for _ in range(sub):
                t += h
                vy += g * h
                py = y
                x += vx * h
                y += vy * h
                if abs(x) > half - r and x * vx > 0:
                    vx = -vx
                    hits += 1
                    self.note(t, hits, 0.5, x / half)
                if y > floor - r and vy > 0:
                    y = floor - r
                    hits += 1
                    self.note(t, hits, 0.6, x / half * 0.7)
                    self.ripple(t, self.cx + x, self.cy + floor, self.palette["wall"], 44)
                    if self.done is not None:
                        vy, vx = -0.55 * abs(vy), vx * 0.7
                        continue
                    shots += 1
                    apex = hy - self.uni(0.10, 0.2) * big  # aim the bounce so it drops through the hoop, with some error
                    vy = -math.sqrt(2 * g * (y - apex))
                    tc = -vy / g + math.sqrt(2 * (hy - apex) / g)
                    spread = (0.6 * (w / 2 - r) + 0.12 * r) * (1 + 0.2 * self.bias)
                    err = float(self.rng.normal(0, 1)) * spread * (1.0 if missed == 0 else 0.35)
                    vx = (hx + err - x) / tc
                    missed += 1
                    continue
                e = min(1.0, (t - tm) / 0.45)
                e = e * e * (3 - 2 * e)
                cx, cy, cw = ox + (hx - ox) * e, oy + (hy - oy) * e, ow + (w - ow) * e
                if t - tm > 0.45 and self.done is None:
                    for s in (-1, 1):  # the rim is two small pegs seen from the side
                        dx, dy = x - (cx + s * cw / 2), y - cy
                        d = math.hypot(dx, dy)
                        if d < r + rim and vx * dx + vy * dy < 0:
                            k = 1.7 * (vx * dx + vy * dy) / d / d
                            vx, vy = vx - k * dx, vy - k * dy
                            hits += 1
                            self.note(t, hits, 0.7, x / half)
                    if py < cy <= y and abs(x - cx) < cw / 2:
                        scores += 1
                        missed = 0
                        self.made.append((t, cx, cy, cw))
                        self.chime(t, min(12, scores), 0.85, x / half)
                        self.burst(t, self.cx + cx, self.cy + cy, self.palette["balls"], 26, 380)
                        if w <= goal_w + 1e-6:
                            self.climax(t, self.cx + cx, self.cy + cy)
                            continue
                        ox, oy, ow, tm = hx, hy, w, t + 0.25
                        w = max(goal_w, w * shrink)
                        hx, hy = spot()
            e = min(1.0, max(0.0, (t - tm) / 0.45))
            e = e * e * (3 - 2 * e)
            self.frames.append((x, y, ox + (hx - ox) * e, oy + (hy - oy) * e, ow + (w - ow) * e, scores, shots))
            if self.over(t):
                self.stats = {"scores": scores, "shots": shots, "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        f = self.frames[i]
        return f"{f[5]} in   |   hoop {100 * f[4] / self.frames[0][4]:.0f}%"

    def final_text(self):
        return "PERFECT FIT!"

    def draw_scene(self, ctx, i, t):
        x, y, hx, hy, w, _, _ = self.frames[i]
        big, wall, half = self.big, self.palette["wall"], self.half
        ctx.save()
        ctx.translate(self.cx, self.cy)
        for lw, a in ((20, 0.12), (7, 1.0)):
            ctx.set_source_rgba(*wall, a)
            ctx.set_line_width(lw)
            ctx.move_to(-half - 4, -0.4 * self.H)
            ctx.line_to(-half - 4, self.floor + 4)
            ctx.line_to(half + 4, self.floor + 4)
            ctx.line_to(half + 4, -0.4 * self.H)
            ctx.stroke()
        col = self.palette["balls"][0]
        ry = max(5, w * 0.13)
        swing = max([0.0] + [1 - (t - m[0]) / 0.5 for m in self.made if 0 <= t - m[0] < 0.5])

        def half_rim(a0, a1):
            ctx.save()
            ctx.translate(hx, hy)
            ctx.scale(w / 2, ry)
            ctx.new_sub_path()
            ctx.arc(0, 0, 1, a0, a1)
            ctx.restore()
            ctx.set_source_rgb(*col)
            ctx.set_line_width(self.rim * 1.7)
            ctx.stroke()

        D.glow(ctx, hx, hy, w * 0.9, col, 0.2)
        half_rim(math.pi, TAU)
        for k in range(16, 0, -1):
            q = self.frames[max(0, i - k)]
            ctx.set_source_rgba(1, 0.65, 0.3, 0.12 * (1 - k / 17))
            ctx.arc(q[0], q[1], self.r * (1 - k / 24), 0, TAU)
            ctx.fill()
        D.ball(ctx, x, y, self.r, (1.0, 0.55, 0.2), 0.35)
        ctx.set_source_rgba(1, 1, 1, 0.6)  # net
        ctx.set_line_width(2.5)
        depth = 0.4 * w * (1 + 0.35 * swing * math.sin(18 * t)) + 0.03 * big
        for k in range(7):
            u = -1 + k / 3
            for s in (-1, 1):
                ctx.move_to(hx + u * w / 2, hy + ry * math.sqrt(max(0, 1 - u * u)))
                ctx.line_to(hx + min(1, max(-1, u + s / 3)) * w * 0.37, hy + depth * 0.55 + ry)
                ctx.line_to(hx + u * w * 0.27, hy + depth + ry * 0.6)
        ctx.stroke()
        half_rim(0, math.pi)
        ctx.restore()


BALL_SCENES = (Flytrap, Magnets, MergeRainbow, GlassCore, GiantVsTiny, VortexLights, ThreeGates, RiverPebbles, ShrinkingHoop)
