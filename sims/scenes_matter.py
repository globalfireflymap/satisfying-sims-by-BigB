"""Scenes about cutting, breaking, filling and fitting: saw, metal, pearl, squares, lava vs ice, water maze.

Imported by scenes.py after BaseScene is defined; import SCENES from there, not this module directly.
"""
from __future__ import annotations

import heapq
import math

import cairocffi as cairo
import numpy as np

from . import draw as D
from .scenes import TAU
from .scenes_balls import ExtraScene, poly
from .theory import darken, hsv_colors, lerp_c, lighten


def paint_grid(ctx, rgba, x, y, cell, smooth=False):
    """Paint an (h, w, 4) float array (r, g, b, a in 0..1) as a grid of square cells."""
    h, w = rgba.shape[:2]
    a = np.clip(rgba[..., 3:4], 0, 1)
    px = np.empty((h, w, 4), np.uint8)
    px[..., :3] = np.clip(rgba[..., 2::-1], 0, 1) * a * 255  # cairo wants premultiplied BGRA
    px[..., 3:] = a * 255
    s = cairo.ImageSurface.create_for_data(bytearray(px.tobytes()), cairo.FORMAT_ARGB32, w, h, w * 4)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(cell, cell)
    ctx.set_source_surface(s, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR if smooth else cairo.FILTER_NEAREST)
    ctx.rectangle(0, 0, w, h)
    ctx.fill()
    ctx.restore()


# ---------------------------------------------------------------------------
class SawObsidian(ExtraScene):
    """A circular saw grinds down through seven layers of rainbow obsidian, each harder than the last."""
    name = "saw_obsidian"

    def simulate(self) -> bool:
        self.setup()
        rng, big = self.rng, self.big
        n = self.n = 7
        self.bw, self.bh = 0.92 * big, 0.5 * big
        self.top = -0.14 * big
        self.saw = 0.115 * big
        lh = self.lh = self.bh / n
        self.cols = hsv_colors(n, 0.8, 1.0, self.uni(0, 1))
        pace = (1 + 0.2 * self.bias) * self.uni(0.9, 1.15)
        secs = [pace * (2.0 + 0.5 * k) for k in range(n)]
        self.fail_at = None
        if rng.random() < self.p("break_chance", 0.25):
            self.fail_at = n - 1 + self.uni(0.2, 0.7)  # the blade gives out inside the last layer
        spare = 0.0 if self.fail_at else self.uni(0.06, 0.3)
        total = self.fail_at or n
        self.facets = []
        for _ in range(230):
            fx, fy, s = self.uni(-0.5, 0.5) * self.bw, self.uni(0, 1) * self.bh, self.uni(0.03, 0.1) * big
            a = rng.uniform(0, TAU) + np.sort(rng.uniform(0, TAU, 3))
            self.facets.append(([(fx + s * math.cos(q), fy + s * math.sin(q)) for q in a], self.uni(-0.16, 0.2)))
        t, dt, depth, kick, nk, k_note, seen = 0.0, 1 / self.fps, 0.0, -9.0, 3.0, 0, 0
        self.shards = [(self.uni(0, TAU), self.uni(250, 800), self.uni(-9, 9), self.uni(0.3, 1)) for _ in range(16)]
        y0 = self.top - self.saw * 1.9
        while t < 58:
            t += dt
            lead = self.top + depth * lh  # lowest point the blade has reached
            y = lead - self.saw
            if t < 1.0:
                k = t / 1.0
                y = y0 + (y - y0) * k * k * (3 - 2 * k)
                cutting = False
            else:
                q = (t - kick) / 0.55  # kickback: the blade jumps out and drops back in
                up = math.sin(math.pi * q) * 0.055 * big if 0 <= q < 1 else 0.0
                y -= up
                cutting = up == 0 and self.done is None
            if cutting:
                layer = min(n - 1, int(depth))
                depth += dt / secs[layer]
                if len(self.frames) % 2 == 0:
                    for s in (-1, 1):
                        self.burst(t, self.cx + s * self.saw * 0.6, self.cy + y + self.saw * 0.8,
                                   [self.cols[layer], (1, 0.85, 0.4)], 4, 520)
                if len(self.frames) % 5 == 0:
                    k_note += 1
                    self.note(t, 4 * layer + k_note % 4, 0.38, 0.5 * math.sin(k_note))
                if int(depth) > seen and depth < n:
                    seen = int(depth)
                    self.chime(t, 2 * seen, 0.9)
                    self.burst(t, self.cx, self.cy + self.top + depth * lh, [self.cols[seen - 1]], 60, 700)
                if t > nk and depth < total - 0.2:
                    kick, nk = t, t + self.uni(1.6, 3.4)
                    self.pop(t, 0.6)
                if depth >= total:
                    self.climax(t, self.cx, self.cy + y)
            wear = 1 - (1 - spare) * min(1, depth / total) ** 1.3
            self.frames.append((y, depth, wear, t * 13 % TAU, cutting))
            if self.over(t):
                self.stats = {"layers": n, "cut": min(n, int(depth)), "result": "blade" if self.fail_at else "cut",
                              "seconds": round(self.done, 1)}
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        _, d, wear, _, _ = self.frames[i]
        return f"Layer {min(self.n, int(d) + 1)} / {self.n}   |   blade {100 * wear:.0f}%"

    def final_text(self):
        return "THE BLADE BROKE!" if self.fail_at else "CUT!"

    def block(self, ctx):
        bw, lh = self.bw, self.lh
        for k, c in enumerate(self.cols):
            g = cairo.LinearGradient(-bw / 2, 0, bw / 2, lh)
            g.add_color_stop_rgb(0, *darken(c, 0.55))
            g.add_color_stop_rgb(0.3, *darken(c, 0.12))
            g.add_color_stop_rgb(0.5, *darken(c, 0.5))
            g.add_color_stop_rgb(0.75, *lighten(c, 0.1))
            g.add_color_stop_rgb(1, *darken(c, 0.6))
            ctx.set_source(g)
            ctx.rectangle(-bw / 2, k * lh - 0.5, bw, lh + 1)
            ctx.fill()
        ctx.save()
        ctx.rectangle(-bw / 2, 0, bw, self.bh)
        ctx.clip()
        for pts, v in self.facets:
            ctx.set_source_rgba(*((1, 1, 1) if v > 0 else (0, 0, 0)), abs(v) * (1 if v > 0 else 2))
            poly(ctx, pts)
            ctx.fill()
        ctx.restore()
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.set_line_width(4)
        ctx.rectangle(-bw / 2, 0, bw, self.bh)
        ctx.stroke()

    def draw_scene(self, ctx, i, t):
        y, depth, wear, rot, cutting = self.frames[i]
        big, R, top, bw, bh = self.big, self.saw, self.top, self.bw, self.bh
        if not hasattr(self, "_tex"):  # the block never changes, so draw it once and reuse it
            k = ctx.get_matrix().xx
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(bw * k) + 8, int(bh * k) + 8)
            c = cairo.Context(s)
            c.scale(k, k)
            c.translate(bw / 2 + 4 / k, 4 / k)
            self.block(c)
            self._tex, self._k = s, k
        ctx.save()
        ctx.translate(self.cx, self.cy)
        D.glow(ctx, 0, top + bh / 2, 0.75 * big, self.palette["wall"], 0.12)
        apart = through = 0.0
        if self.done is not None and t > self.done and not self.fail_at:
            through = R * min(1.0, (t - self.done) / 0.3)  # the blade drops clear, then the halves lean apart
            q = min(1.0, max(0.0, t - self.done - 0.3) / 0.9)
            apart = q * q * (3 - 2 * q)
            y += through
        centre = top + depth * self.lh - R + through  # of the lowest cut so far
        slot = [(-R, top - 10)]
        if depth > 0:
            slot += [(-R * math.cos(a), max(top - 10, centre + R * math.sin(a))) for a in np.linspace(0, math.pi, 41)]
        slot.append((R, top - 10))
        for s in ((-1, 1) if apart else (0,)):
            ctx.save()
            if s:
                ctx.translate(s * (0.07 * big * apart + bw / 2), top + bh)
                ctx.rotate(s * 0.06 * apart)
                ctx.translate(-s * bw / 2, -top - bh)
                ctx.rectangle(min(0, s * bw), top - 20, bw, bh + 40)
                ctx.clip()
            ctx.save()
            poly(ctx, [(-bw, top - 10)] + slot + [(bw, top - 10), (bw, top + bh + 10), (-bw, top + bh + 10)])
            ctx.clip()
            ctx.translate(-bw / 2, top)
            ctx.scale(1 / self._k, 1 / self._k)
            ctx.set_source_surface(self._tex, -4, -4)
            ctx.paint()
            ctx.restore()
            if depth > 0:  # hot cut edge
                ctx.rectangle(-bw / 2, top, bw, bh)
                ctx.clip()
                ctx.new_path()
                for q in slot:
                    ctx.line_to(*q)
                ctx.set_source_rgba(1.0, 0.75, 0.35, 0.9 if cutting else 0.45)
                ctx.set_line_width(5)
                ctx.stroke()
            ctx.restore()
        ctx.new_path()
        ctx.save()
        ctx.translate(0, y)
        if self.fail_at and self.done is not None and t > self.done:
            q = t - self.done
            for a, v, w, s in self.shards:
                ctx.save()
                ctx.translate(math.cos(a) * v * q, math.sin(a) * v * q - 300 * q + 900 * q * q)
                ctx.rotate(a + w * q)
                poly(ctx, [(0, -R * 0.45 * s), (R * 0.4 * s, R * 0.25 * s), (-R * 0.35 * s, R * 0.3 * s)])
                ctx.set_source_rgb(0.8, 0.83, 0.88)
                ctx.fill()
                ctx.restore()
        else:
            ctx.rotate(rot)
            D.glow(ctx, 0, 0, R * 1.5, (1.0, 0.45, 0.15), 0.15 + 0.5 * (1 - wear) * cutting)
            pts = []
            for k in range(30):  # worn teeth get shorter
                a = k * TAU / 30
                pts += [(R * 0.88 * math.cos(a), R * 0.88 * math.sin(a)),
                        (R * (0.9 + 0.1 * wear) * math.cos(a + 0.05), R * (0.9 + 0.1 * wear) * math.sin(a + 0.05))]
            poly(ctx, pts)
            g = cairo.RadialGradient(-R * 0.2, -R * 0.2, R * 0.1, 0, 0, R)
            hot = (1.0, 0.5, 0.25)
            g.add_color_stop_rgb(0, 0.93, 0.95, 0.98)
            g.add_color_stop_rgb(0.7, 0.6, 0.64, 0.7)
            g.add_color_stop_rgb(1, *lerp_c((0.75, 0.78, 0.83), hot, 1 - wear))
            ctx.set_source(g)
            ctx.fill()
            ctx.set_source_rgba(0.2, 0.22, 0.27, 0.8)
            for k in range(5):
                a = k * TAU / 5
                ctx.arc(R * 0.55 * math.cos(a), R * 0.55 * math.sin(a), R * 0.09, 0, TAU)
                ctx.fill()
            ctx.arc(0, 0, R * 0.2, 0, TAU)
            ctx.fill()
        ctx.restore()
        ctx.restore()


# ---------------------------------------------------------------------------
class UnbreakableMetal(ExtraScene):
    """Harder and bigger balls drop on one block of metal. Who breaks first?"""
    name = "unbreakable_metal"
    TESTS = (("Wood", (0.72, 0.48, 0.27)), ("Clay", (0.85, 0.45, 0.32)), ("Ice", (0.65, 0.9, 1.0)),
             ("Glass", (0.55, 1.0, 0.85)), ("Stone", (0.6, 0.6, 0.64)), ("Ruby", (1.0, 0.2, 0.35)),
             ("Sapphire", (0.25, 0.45, 1.0)), ("Diamond", (0.85, 0.97, 1.0)))

    def simulate(self) -> bool:
        self.setup()
        big, rng = self.big, self.rng
        self.half = 0.15 * big
        self.by = 0.165 * big
        self.floor = self.by + self.half + 3
        n = max(6, min(8, 8 + min(0, self.bias)))
        self.tests = self.TESTS[-n:]
        self.broke = bool(rng.random() < self.p("break_chance", 0.25))
        g = self.g = 2.6 * big
        t = 0.6
        self.shots = []
        for k in range(n):
            r = (0.045 + 0.009 * k) * big
            drop = self.by - self.half - r + 0.62 * big
            fall = math.sqrt(2 * drop / g)
            hit = t + 0.55 + fall
            m = 16 + 2 * k
            shards = []
            for _ in range(m):
                a = self.uni(math.pi * 1.03, math.pi * 1.97)
                v = self.uni(0.35, 1.15) * big
                size = r * self.uni(0.2, 0.5)
                shape = [(size * self.uni(0.6, 1.2) * math.cos(q), size * self.uni(0.6, 1.2) * math.sin(q))
                         for q in np.sort(rng.uniform(0, TAU, int(rng.integers(3, 6))))]
                shards.append((math.cos(a) * v, math.sin(a) * v, self.uni(-10, 10), shape, self.uni(0, 0.4)))
            last = k == n - 1
            self.shots.append((t, hit, r, shards, fall))
            self.pop(hit, 0.7 + 0.04 * k)
            self.events.append({"t": hit, "kind": "chord", "degs": [k, k + 2, k + 4], "vel": 0.7, "pan": 0.0})
            for q in range(7):  # shards tinkle on the floor
                self.note(hit + 0.5 + 0.09 * q + self.uni(0, 0.05), 5 * k + q, 0.3, self.uni(-0.8, 0.8))
            c = self.tests[k][1]
            self.burst(hit, self.cx, self.cy + self.by - self.half, [c, (1, 1, 1), (1, 0.8, 0.35)], 50 + 12 * k, 600 + 60 * k)
            self.ripple(hit, self.cx, self.cy + self.by - self.half, self.palette["wall"], (0.2 + 0.03 * k) * big)
            if last:
                self.climax(hit + (0.0 if self.broke else 0.9), self.cx, self.cy + self.by)
            t = hit + 2.35
        self.dents = []
        for k in range(n):
            pts, x, y = [], self.uni(-0.3, 0.3) * self.half, -self.half
            for _ in range(3 + k // 2):
                pts.append((x, y))
                x, y = x + self.uni(-0.2, 0.2) * self.half, y + self.uni(0.08, 0.2) * self.half
            self.dents.append(pts)
        self.frames = [None] * int((self.done + 2.4) * self.fps)  # everything is a function of time
        self.stats = {"tests": n, "result": "broke" if self.broke else "survived", "last": self.tests[-1][0]}
        self.finish()
        return True

    def hud_text(self, i, t):
        k = max([0] + [j for j, s in enumerate(self.shots) if t >= s[0]])
        return f"Test {k + 1} / {len(self.shots)}: {self.tests[k][0]}"

    def final_text(self):
        return "THE METAL BROKE!" if self.broke else "UNBREAKABLE!"

    def draw_scene(self, ctx, i, t):
        big, h, wall = self.big, self.half, self.palette["wall"]
        n_hit = sum(1 for s in self.shots if t >= s[1])
        since = t - self.shots[n_hit - 1][1] if n_hit else 9.0
        split = max(0.0, t - self.done) if self.broke and self.done is not None else 0.0
        shake = 0.012 * big * math.exp(-since * 7) * math.sin(since * 70)
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.set_source_rgba(*wall, 0.9)
        ctx.set_line_width(6)
        ctx.move_to(-0.8 * big, self.floor)
        ctx.line_to(0.8 * big, self.floor)
        ctx.stroke()
        D.glow(ctx, 0, self.by, h * 2.6, wall, 0.15 + 0.35 * math.exp(-since * 3))
        for s in ((-1, 1) if split else (0,)):
            ctx.save()
            e = min(1.0, split / 0.6)
            ctx.translate(s * h * 0.5 * e, self.by + shake)
            if s:
                ctx.translate(0, h)
                ctx.rotate(s * 0.3 * e * e)
                ctx.translate(0, -h)
                poly(ctx, [(0, -h * 1.2), (s * h * 0.12, -h * 0.4), (-s * h * 0.0, 0), (s * h * 0.12, h * 0.5), (0, h * 1.3),
                           (s * 2 * h, h * 1.3), (s * 2 * h, -h * 1.2)])
                ctx.clip()
            c = h * 0.16  # block with cut corners
            shape = [(-h + c, -h), (h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c)]
            poly(ctx, shape)
            g = cairo.LinearGradient(-h, -h, h, h)
            for q, v in ((0, 0.86), (0.22, 0.5), (0.42, 0.78), (0.6, 0.42), (0.82, 0.68), (1, 0.32)):
                g.add_color_stop_rgb(q, v * 0.95, v, v * 1.08)
            ctx.set_source(g)
            ctx.fill_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.55)
            ctx.set_line_width(4)
            ctx.stroke_preserve()
            ctx.clip()
            ctx.set_source_rgba(1, 1, 1, 0.05)
            ctx.set_line_width(1.5)
            for k in range(34):  # brushed finish
                y = -h + 2 * h * k / 34
                ctx.move_to(-h, y)
                ctx.line_to(h, y + 3)
            ctx.stroke()
            for k in range(n_hit):  # scratches cool down from orange to dark
                hot = math.exp(-(t - self.shots[k][1]) * 1.1)
                ctx.set_source_rgba(*lerp_c((0.1, 0.11, 0.14), (1.0, 0.6, 0.2), hot), 0.75)
                ctx.set_line_width(3 + 5 * hot)
                for j, (x, y) in enumerate(self.dents[k]):
                    (ctx.line_to if j else ctx.move_to)(x, y)
                ctx.stroke()
            ctx.restore()
        for k, (t0, hit, r, shards, fall) in enumerate(self.shots):
            col = self.tests[k][1]
            top = self.by - h - r
            if t0 <= t < hit:
                q = max(0.0, t - (hit - fall))
                y = top - 0.62 * big + 0.5 * self.g * q * q
                D.ball(ctx, 0, y, r * min(1.0, (t - t0) / 0.25 + 0.05), col, 0.45)
            elif hit <= t < hit + 2.2:
                q = t - hit
                for vx, vy, w, shape, bounce in shards:
                    # one bounce on the floor, then slide to rest
                    a, b, c = 0.5 * self.g, vy, top + r - self.floor
                    land = (-b + math.sqrt(max(0.0, b * b - 4 * a * c))) / (2 * a)
                    if q < land:
                        x, y, spin = vx * q, top + r + vy * q + a * q * q, w * q
                    else:
                        z = q - land
                        up = bounce * (vy + self.g * land)
                        y = min(self.floor, self.floor - up * z + a * z * z)
                        x, spin = vx * (land + 0.5 * (1 - math.exp(-2 * z))), w * land
                    ctx.save()
                    ctx.translate(x, y)
                    ctx.rotate(spin)
                    poly(ctx, shape)
                    ctx.set_source_rgba(*lighten(col, 0.15), min(1.0, (2.2 - q) / 0.5))
                    ctx.fill_preserve()
                    ctx.set_source_rgba(1, 1, 1, 0.4 * min(1.0, (2.2 - q) / 0.5))
                    ctx.set_line_width(2)
                    ctx.stroke()
                    ctx.restore()
        for k in range(len(self.shots)):  # scoreboard of broken materials
            x = (k - (len(self.shots) - 1) / 2) * 0.075 * big
            ctx.set_source_rgba(*self.tests[k][1], 0.95 if k < n_hit else 0.25)
            ctx.arc(x, self.floor + 0.035 * big, 0.014 * big, 0, TAU)
            ctx.fill()
            if k < n_hit:
                ctx.set_source_rgba(1, 1, 1, 0.9)
                ctx.set_line_width(3)
                q = 0.014 * big
                ctx.move_to(x - q, self.floor + 0.035 * big - q)
                ctx.line_to(x + q, self.floor + 0.035 * big + q)
                ctx.stroke()
        ctx.restore()


# ---------------------------------------------------------------------------
class PearlPeel(ExtraScene):
    """A blade peels a giant pearl layer by layer to reveal what is hidden inside."""
    name = "pearl_peel"
    SECRETS = ("star", "heart", "diamond", "planet", "coin")

    def simulate(self) -> bool:
        self.setup()
        big = self.big
        n = self.n = max(5, int(self.p("layers", int(self.rng.integers(6, 9)))) + self.bias)
        self.radii = [(0.37 - 0.235 * k / n) * big for k in range(n + 1)]
        hue = self.uni(0, 1)
        self.cols = [lighten(c, 0.35) for c in hsv_colors(n + 1, 0.45, 1.0, hue)]
        self.secret = self.SECRETS[int(self.rng.integers(0, len(self.SECRETS)))]
        self.turns = []
        t = 0.9
        for k in range(n):
            d = self.uni(3.0, 3.9) * (1 - 0.045 * k)
            self.turns.append((t, t + d, self.uni(0, TAU), 1 if k % 2 == 0 else -1))
            t += d + 0.25
        self.flakes = []
        for k, (a, b, th, s) in enumerate(self.turns):
            m = 26
            for j in range(m):
                tm = a + (b - a) * (j + 0.5) / m
                self.flakes.append((tm, k, th + s * TAU * j / m, th + s * TAU * (j + 1) / m, self.uni(-160, 160), self.uni(-7, 7)))
                if j % 2 == 0:
                    self.note(tm, 3 * k + j // 2, 0.4, 0.7 * math.cos(self.flakes[-1][2]))
            self.chime(b, 2 * k, 0.8)
            self.ripple(b, self.cx, self.cy, self.cols[k + 1], self.radii[k] * 1.2)
        self.climax(t + 0.5, n=240)
        self.frames = [None] * int((self.done + 3.2) * self.fps)
        self.stats = {"layers": n, "secret": self.secret}
        self.finish()
        return True

    def hud_text(self, i, t):
        k = sum(1 for q in self.turns if t >= q[1])
        return f"Layer {min(k + 1, self.n)} / {self.n}" if t < self.turns[-1][1] else "Something is inside..." if t < self.done else ""

    def final_text(self):
        return {"star": "A STAR!", "heart": "A HEART!", "diamond": "A DIAMOND!", "planet": "A TINY PLANET!",
                "coin": "A GOLD COIN!"}[self.secret]

    def shell(self, ctx, k, a0=None, a1=None):
        r, c = self.radii[k], self.cols[k]
        g = cairo.RadialGradient(-r * 0.4, -r * 0.45, r * 0.05, 0, 0, r)
        g.add_color_stop_rgb(0, 1, 1, 1)
        g.add_color_stop_rgb(0.35, *lighten(c, 0.35))
        g.add_color_stop_rgb(0.7, *c)
        g.add_color_stop_rgb(0.88, *lerp_c(c, self.cols[(k + 2) % len(self.cols)], 0.6))
        g.add_color_stop_rgb(1, *darken(c, 0.4))
        ctx.new_path()
        if a0 is None:
            ctx.arc(0, 0, r, 0, TAU)
        else:
            ctx.move_to(0, 0)
            ctx.arc(0, 0, r, a0, a1)
            ctx.close_path()
        ctx.set_source(g)
        ctx.fill()

    def draw_secret(self, ctx, r, t):
        s = self.secret
        D.glow(ctx, 0, 0, r * 3.4, (1.0, 0.9, 0.6), 0.6)
        ctx.save()
        if s == "star":
            ctx.rotate(0.5 * t)
            poly(ctx, [((r if k % 2 == 0 else r * 0.45) * math.sin(k * TAU / 10), -(r if k % 2 == 0 else r * 0.45) * math.cos(k * TAU / 10))
                       for k in range(10)])
            a, b = (1.0, 0.95, 0.55), (1.0, 0.65, 0.15)
        elif s == "heart":
            q = r * (1 + 0.06 * math.sin(7 * t))
            ctx.new_path()
            for k in range(60):
                u = k * TAU / 60
                ctx.line_to(q / 17 * 16 * math.sin(u) ** 3,
                            -q / 17 * (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u) - math.cos(4 * u)))
            ctx.close_path()
            a, b = (1.0, 0.55, 0.65), (0.85, 0.05, 0.25)
        elif s == "diamond":
            poly(ctx, [(-r * 0.6, -r * 0.7), (r * 0.6, -r * 0.7), (r, -r * 0.25), (0, r), (-r, -r * 0.25)])
            a, b = (0.95, 1.0, 1.0), (0.3, 0.7, 1.0)
        else:
            ctx.new_path()
            ctx.arc(0, 0, r * 0.85, 0, TAU)
            a, b = ((0.6, 0.9, 1.0), (0.1, 0.3, 0.75)) if s == "planet" else ((1.0, 0.93, 0.6), (0.85, 0.55, 0.1))
        g = cairo.LinearGradient(-r, -r, r, r)
        g.add_color_stop_rgb(0, *a)
        g.add_color_stop_rgb(1, *b)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.8)
        ctx.set_line_width(4)
        ctx.stroke()
        if s == "diamond":
            for x in (-0.6, -0.2, 0.2, 0.6):
                ctx.move_to(x * r, -0.7 * r)
                ctx.line_to(x * 1.3 * r, -0.25 * r)
                ctx.line_to(0, r)
            ctx.move_to(-r, -0.25 * r)
            ctx.line_to(r, -0.25 * r)
            ctx.set_source_rgba(1, 1, 1, 0.55)
            ctx.set_line_width(2.5)
            ctx.stroke()
        elif s == "planet":
            ctx.rotate(-0.35)
            ctx.scale(1, 0.28)
            ctx.set_source_rgba(1.0, 0.85, 0.6, 0.95)
            ctx.set_line_width(r * 0.16)
            ctx.new_sub_path()
            ctx.arc(0, 0, r * 1.35, -0.45, math.pi + 0.45)
            ctx.stroke()
        elif s == "coin":
            ctx.set_source_rgba(0.6, 0.35, 0.05, 0.8)
            ctx.set_line_width(5)
            ctx.arc(0, 0, r * 0.66, 0, TAU)
            ctx.stroke()
            D.text(ctx, "1", 0, 0, r * 0.9, color=(0.6, 0.35, 0.05), shadow=False)
        ctx.restore()

    def draw_scene(self, ctx, i, t):
        ctx.save()
        ctx.translate(self.cx, self.cy)
        D.glow(ctx, 0, 0, 0.52 * self.big, self.palette["wall"], 0.18)
        k = sum(1 for q in self.turns if t >= q[1])
        r_in = self.radii[-1]
        if t < self.done:
            wob = 1 + (0.03 * math.sin(40 * t) if k == self.n else 0)
            ctx.save()
            ctx.scale(wob, wob)
            self.shell(ctx, min(k + 1, self.n))
            ctx.restore()
        else:
            q = min(1.0, (t - self.done) / 0.35)
            self.draw_secret(ctx, r_in * (1.2 * q + 0.25 * math.sin(math.pi * q)), t)
        if k < self.n:
            a, b, th, s = self.turns[k]
            u = min(1.0, max(0.0, (t - a) / (b - a)))
            e = th + s * TAU * u
            if u <= 0:
                self.shell(ctx, k)
            elif s > 0:
                self.shell(ctx, k, e, th + TAU)
            else:
                self.shell(ctx, k, th - TAU, e)
            r = self.radii[k]
            ctx.save()  # the blade
            ctx.rotate(e)
            if u > 0:
                D.glow(ctx, r, 0, 0.05 * self.big, (1, 0.95, 0.7), 0.8)
            poly(ctx, [(self.radii[k + 1], 0), (r * 1.02, -s * 9), (r + 0.1 * self.big, -s * 26), (r + 0.1 * self.big, -s * 2)])
            ctx.set_source_rgb(0.9, 0.93, 0.98)
            ctx.fill()
            ctx.set_source_rgb(0.55, 0.33, 0.2)
            ctx.rectangle(r + 0.1 * self.big, -14 - s * 14, 0.075 * self.big, 28)
            ctx.fill()
            ctx.restore()
        for tm, j, a0, a1, vx, w in self.flakes:
            q = t - tm
            if 0 <= q < 1.5:
                r, m = self.radii[j] * 0.94, (a0 + a1) / 2
                x = r * math.cos(m) + (vx + 220 * math.cos(m)) * q
                y = r * math.sin(m) + (220 * math.sin(m) - 160) * q + 900 * q * q
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(m + w * q)
                ctx.set_source_rgba(*lighten(self.cols[j], 0.2), min(1.0, (1.5 - q) * 2))
                ctx.set_line_width(max(6, (self.radii[j] - self.radii[j + 1]) * 0.7))
                ctx.new_sub_path()
                ctx.arc(-r, 0, r, -abs(a1 - a0) / 2, abs(a1 - a0) / 2)
                ctx.stroke()
                ctx.restore()
        ctx.restore()


# ---------------------------------------------------------------------------
class SquaredSquare(ExtraScene):
    """21 squares, no two the same size, fit together into one perfect square (Duijvestijn, 1978)."""
    name = "squared_square"
    SIDE = 112
    ROWS = ((50, 35, 27), (8, 19), (15, 17, 11), (6, 24), (29, 25, 9, 2), (7, 18), (16,), (42,), (4, 37), (33,))

    @classmethod
    def layout(cls):
        """Bouwkamp code -> [(x, y, size)]: each group goes on the highest, then leftmost, free ledge."""
        sky, out = [0] * cls.SIDE, []
        for row in cls.ROWS:
            y = min(sky)
            x = sky.index(y)
            for s in row:
                out.append((x, y, s))
                for k in range(x, x + s):
                    sky[k] = y + s
                x += s
        return out

    def simulate(self) -> bool:
        self.setup()
        rng, S = self.rng, self.SIDE
        sq = self.layout()
        flip, turn = bool(rng.integers(0, 2)), int(rng.integers(0, 4))
        for _ in range(turn):
            sq = [(S - y - s, x, s) for x, y, s in sq]
        if flip:
            sq = [(S - x - s, y, s) for x, y, s in sq]
        order = self.p("order", ["big", "small", "bottom"][int(rng.integers(0, 3))])
        sq.sort(key={"big": lambda q: -q[2], "small": lambda q: q[2], "bottom": lambda q: (-(q[1] + q[2]), q[0])}[order])
        self.k = 0.74 * self.big / S
        self.items = []
        gap = self.uni(1.1, 1.5) * (1 + 0.15 * self.bias)
        cols = hsv_colors(21, 0.6, 1.0, self.uni(0, 1))
        t = 1.4
        for j, (x, y, s) in enumerate(sq):
            a = self.uni(0, TAU)
            self.items.append((x, y, s, t, a, self.uni(-2.5, 2.5), cols[j]))
            px, py = self.cx + (x + s / 2 - S / 2) * self.k, self.cy + (y + s / 2 - S / 2) * self.k
            self.note(t, j, 0.5 + s / 110, (x + s / 2 - S / 2) / S)
            if s > 23:
                self.pop(t, 0.35 + s / 120)
            self.ripple(t, px, py, cols[j], s * self.k * 0.8)
            t += gap * (0.75 + 0.01 * s)
        self.climax(t, n=220)
        self.frames = [None] * int((t + 3.4) * self.fps)
        self.stats = {"squares": len(sq), "smallest": 2, "largest": 50}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{sum(1 for q in self.items if t >= q[3])} / 21 squares"

    def final_text(self):
        return "PERFECT FIT!"

    def draw_scene(self, ctx, i, t):
        k, S = self.k, self.SIDE
        ctx.save()
        ctx.translate(self.cx, self.cy)
        h = S * k / 2
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.rectangle(-h, -h, 2 * h, 2 * h)
        ctx.fill()
        for w, a in ((22, 0.1), (6, 1.0)):
            ctx.set_source_rgba(*self.palette["wall"], a)
            ctx.set_line_width(w)
            ctx.rectangle(-h - 4, -h - 4, 2 * h + 8, 2 * h + 8)
            ctx.stroke()
        for x, y, s, tm, a, spin, col in sorted(self.items, key=lambda q: -q[3]):
            u = (t - tm + 0.9) / 0.9
            if u <= 0:
                continue
            far = (1 - min(1.0, u)) ** 2.2
            px, py = (x + s / 2 - S / 2) * k, (y + s / 2 - S / 2) * k
            age = t - tm
            size = s * k * (1 + 0.5 * far + (0.10 * math.exp(-7 * age) * math.cos(22 * age) if age > 0 else 0))
            flash = max(0.0, 1 - age / 0.35) if age > 0 else 0.0
            if self.done and t > self.done:  # a wave of light crosses the finished square
                z = (t - self.done) * 1.3 - (px + py + 2 * h) / (4 * h)
                flash = max(flash, 1 - abs(z) * 5)
            ctx.save()
            ctx.translate(px + math.cos(a) * far * self.big * 1.2, py + math.sin(a) * far * self.big * 1.2)
            ctx.rotate(spin * far)
            g = cairo.LinearGradient(-size / 2, -size / 2, size / 2, size / 2)
            c = lighten(col, 0.7 * max(0.0, flash))
            g.add_color_stop_rgb(0, *lighten(c, 0.2))
            g.add_color_stop_rgb(1, *darken(c, 0.3))
            ctx.set_source(g)
            ctx.rectangle(-size / 2 + 1.5, -size / 2 + 1.5, size - 3, size - 3)
            ctx.fill()
            if s >= 4:
                D.text(ctx, str(s), 0, 0, size * (0.42 if s > 9 else 0.6), color=(0.05, 0.05, 0.1), alpha=0.8, shadow=False)
            ctx.restore()
        ctx.restore()


# ---------------------------------------------------------------------------
class LavaIce(ExtraScene):
    """Lava balls melt ice cells, ice balls freeze lava cells. Most ground at the buzzer wins."""
    name = "lava_ice"

    def simulate(self) -> bool:
        self.setup()
        rng = self.rng
        cell = self.cell = self.big / 32
        self.nx, self.ny = int(0.92 * self.W / cell) // 2 * 2, int(0.76 * self.H / cell) // 2 * 2
        nx, ny = self.nx, self.ny
        limit = self.limit = self.p("seconds", self.uni(30, 40)) + 4 * self.bias
        grid = np.zeros((ny, nx), np.int8)  # 0 lava, 1 ice
        wide = nx >= ny
        if wide:
            grid[:, nx // 2:] = 1
        else:
            grid[ny // 2:] = 1
        self.start = grid.copy()
        self.flips = []  # (t, row, col, new owner)
        r = self.r = 0.45
        balls = []
        speeds = [self.uni(25, 29), self.uni(25, 29)]
        for side in (0, 1):
            for k in range(int(self.p("balls", 5))):
                u, v = (0.25 if side == 0 else 0.75), (k + 0.5) / 5
                a = self.uni(0, TAU)
                a = a if abs(math.sin(2 * a)) > 0.4 else a + 0.6
                balls.append([(u if wide else v) * nx, (v if wide else u) * ny, math.cos(a), math.sin(a), side])
        t, sub, last = 0.0, 4, -1.0
        h = 1 / self.fps / sub
        count = [int((grid == 0).sum()), int((grid == 1).sum())]
        surge = [self.uni(0, TAU), self.uni(0, TAU)]
        while t < 58:
            for _ in range(sub):
                t += h
                if self.done is not None:
                    continue
                rush = 1 + 0.5 * max(0.0, (t - limit * 0.7) / (limit * 0.3))
                for b in balls:
                    sp = speeds[b[4]] * rush * (1 + 0.3 * math.sin(0.5 * t + surge[b[4]]))
                    for ax in (0, 1):
                        old = b[ax]
                        b[ax] += b[2 + ax] * sp * h
                        lim = (nx, ny)[ax]
                        s = 1 if b[2 + ax] > 0 else -1
                        edge = b[ax] + s * r
                        if edge < 0 or edge >= lim:
                            b[2 + ax] = -b[2 + ax]
                            b[ax] = old
                            continue
                        c, w = (int(edge), int(b[1])) if ax == 0 else (int(b[0]), int(edge))
                        if grid[w, c] != b[4]:  # hit enemy ground: take it and bounce
                            for dy, dx in ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)):  # the splash takes the neighbours too
                                q = (w + dy, c + dx)
                                if 0 <= q[0] < ny and 0 <= q[1] < nx and grid[q] != b[4]:
                                    grid[q] = b[4]
                                    count[b[4]] += 1
                                    count[1 - b[4]] -= 1
                                    self.flips.append((t, *q, b[4]))
                            b[2 + ax] = -b[2 + ax]
                            b[ax] = old
                            a = math.atan2(b[3], b[2]) + self.uni(-0.12, 0.12)
                            if abs(math.sin(2 * a)) < 0.25:
                                a += 0.2
                            b[2], b[3] = math.cos(a), math.sin(a)
                            if t - last > 0.075:
                                last = t
                                self.note(t, len(self.flips) // 3 + 5 * b[4], 0.42, 2 * c / nx - 1)
            self.frames.append(([(b[0], b[1], b[4]) for b in balls], tuple(count), len(self.flips)))
            if self.done is None and t >= limit:
                self.climax(t)
            if self.over(t):
                p = 100 * count[0] / (nx * ny)
                self.winner = "TIE" if count[0] == count[1] else "LAVA" if p > 50 else "ICE"
                self.stats = {"winner": self.winner.title(), "cells": nx * ny, "flips": len(self.flips),
                              "seconds": round(self.done, 1)}
                f = np.array([(q[1] * nx + q[2], q[3]) for q in self.flips], np.int32).reshape(-1, 2)
                self.f_t, self.f_cell, self.f_own = np.array([q[0] for q in self.flips]), f[:, 0], f[:, 1]
                self.noise = rng.uniform(0, TAU, (ny, nx))
                self.finish()
                return True
        return False

    def hud_text(self, i, t):
        a, b = self.frames[i][1]
        return f"Lava {a}   |   {max(0, math.ceil(self.limit - t))}s   |   Ice {b}"

    def final_text(self):
        return "IT'S A TIE!" if self.winner == "TIE" else f"{self.winner} WINS!"

    def draw_scene(self, ctx, i, t):
        balls, _, k = self.frames[i]
        nx, ny, cell = self.nx, self.ny, self.cell
        own = self.start.ravel().copy()
        born = np.full(nx * ny, -9.0)
        own[self.f_cell[:k]] = self.f_own[:k]  # later flips overwrite earlier ones
        born[self.f_cell[:k]] = self.f_t[:k]
        own, born = own.reshape(ny, nx), born.reshape(ny, nx)
        glow = 0.5 + 0.5 * np.sin(self.noise + t * 2.2)
        lava = np.stack([0.85 + 0.15 * glow, 0.2 + 0.32 * glow ** 2, 0.04 + 0.06 * glow], -1)
        ice = np.stack([0.42 + 0.25 * glow, 0.74 + 0.14 * glow, np.full_like(glow, 0.97)], -1)
        col = np.where(own[..., None] == 0, lava, ice)
        flash = np.clip(1 - (t - born) / 0.4, 0, 1)[..., None]
        col = col + (1 - col) * flash * 0.75
        ctx.save()
        ctx.translate(self.cx - nx * cell / 2, self.cy - ny * cell / 2)
        paint_grid(ctx, np.dstack([col, np.ones((ny, nx))]), 0, 0, cell)
        ctx.set_source_rgba(0, 0, 0, 0.13)
        ctx.set_line_width(2)
        for x in range(1, nx):
            ctx.move_to(x * cell, 0)
            ctx.line_to(x * cell, ny * cell)
        for y in range(1, ny):
            ctx.move_to(0, y * cell)
            ctx.line_to(nx * cell, y * cell)
        ctx.stroke()
        ctx.set_source_rgba(*self.palette["wall"], 0.9)
        ctx.set_line_width(6)
        ctx.rectangle(-3, -3, nx * cell + 6, ny * cell + 6)
        ctx.stroke()
        for x, y, s in balls:
            c = ((1.0, 0.95, 0.35), (0.12, 0.3, 0.85))[s]
            ctx.set_source_rgba(0, 0, 0, 0.5)
            ctx.arc(x * cell, y * cell, self.r * cell * 1.45, 0, TAU)
            ctx.fill()
            D.ball(ctx, x * cell, y * cell, self.r * cell * 1.25, c, 0.6)
        ctx.restore()


# ---------------------------------------------------------------------------
class WaterMaze(ExtraScene):
    """Rainbow water floods a maze, explores every dead end and finds the way out."""
    name = "water_maze"
    F = 6  # fine cells per maze cell

    def simulate(self) -> bool:
        self.setup()
        rng, big, F = self.rng, self.big, self.F
        c = self.c = big / int(self.p("size", int(rng.integers(13, 17))))
        nx, ny = self.nx, self.ny = int(0.92 * self.W / c), int(0.76 * self.H / c)
        right, down = np.ones((ny, nx), bool), np.ones((ny, nx), bool)  # walls on each cell's right and lower side
        seen = np.zeros((ny, nx), bool)
        sx = int(rng.integers(0, nx))
        stack = [(sx, 0)]
        seen[0, sx] = True
        while stack:  # depth-first carving: long winding corridors, exactly one route between any two cells
            x, y = stack[-1]
            opts = [(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if 0 <= x + a < nx and 0 <= y + b < ny and not seen[y + b, x + a]]
            if not opts:
                stack.pop()
                continue
            u, v = opts[int(rng.integers(0, len(opts)))]
            if v == y:
                right[y, min(x, u)] = False
            else:
                down[min(y, v), x] = False
            seen[v, u] = True
            stack.append((u, v))
        for _ in range(nx * ny // 14):  # a few loops so the streams meet again
            x, y = int(rng.integers(0, nx - 1)), int(rng.integers(0, ny - 1))
            (right if rng.random() < 0.5 else down)[y, x] = False
        self.right, self.down = right, down
        gw, gh = nx * F + 1, ny * F + 1
        solid = np.zeros((gh, gw), bool)
        solid[0] = solid[-1] = solid[:, 0] = solid[:, -1] = True
        for y in range(ny):
            for x in range(nx):
                if right[y, x]:
                    solid[y * F:(y + 1) * F + 1, (x + 1) * F] = True
                if down[y, x]:
                    solid[(y + 1) * F, x * F:(x + 1) * F + 1] = True
        dist = np.full((gh, gw), np.inf)
        prev: dict = {}
        s = (F // 2, sx * F + F // 2)
        dist[s] = 0
        heap = [(0.0, s)]
        step = ((1, 0, 0.8), (-1, 0, 1.35), (0, 1, 1.0), (0, -1, 1.0))  # water runs downhill faster than it climbs
        while heap:
            d, (y, x) = heapq.heappop(heap)
            if d > dist[y, x]:
                continue
            for a, b, w in step:
                q = (y + a, x + b)
                if not solid[q] and d + w < dist[q]:
                    dist[q] = d + w
                    prev[q] = (y, x)
                    heapq.heappush(heap, (d + w, q))
        mid = [(dist[y * F + F // 2, x * F + F // 2], x, y) for y in range(ny) for x in range(nx)]
        far, gx, gy = max(mid)
        self.exit, self.enter = (gx, gy), (sx, 0)
        span = self.p("seconds", self.uni(26, 38)) + 5 * self.bias
        self.when = np.where(np.isfinite(dist), 0.8 + dist / far * span, 1e9)
        self.solid = solid
        path, q = [], (gy * F + F // 2, gx * F + F // 2)
        while q != s:
            path.append(q)
            q = prev[q]
        self.path = [s] + path[::-1]
        last, k = -1.0, 0
        for d, x, y in sorted(mid):
            t = 0.8 + d / far * span
            if t - last > 0.085:
                last = t
                self.note(t, k, 0.4, 2 * x / nx - 1)
                k += 1
        self.climax(0.8 + span, *self.at(gx * F + F // 2, gy * F + F // 2))
        self.reached = np.sort([0.8 + m[0] / far * span for m in mid])
        self.frames = [None] * int((self.done + 3.4) * self.fps)
        yy, xx = np.mgrid[0:gh, 0:gw]
        self.hue = np.where(np.isfinite(dist), dist, 0) / (far * 0.28)
        self.wob = xx * 0.5 + yy * 0.7
        self.lut = np.array(hsv_colors(256, 0.75))
        self.stats = {"maze_cells": nx * ny, "route": int(round(len(self.path) / F)), "seconds": round(self.done, 1)}
        self.finish()
        return True

    def at(self, fx, fy):
        f = self.c / self.F
        return self.cx + (fx + 0.5) * f - self.nx * self.c / 2 - f / 2, self.cy + (fy + 0.5) * f - self.ny * self.c / 2 - f / 2

    def hud_text(self, i, t):
        return f"{100 * int(np.searchsorted(self.reached, t, 'right')) // len(self.reached)}% full"

    def final_text(self):
        return "EXIT FOUND!"

    def draw_scene(self, ctx, i, t):
        F, c = self.F, self.c
        f = c / F
        w, h = self.nx * c, self.ny * c
        age = t - self.when
        a = np.clip(age * 9, 0, 1)
        idx = ((self.hue - t * 0.12) * 256).astype(int) % 256
        rgb = self.lut[idx] * (0.86 + 0.14 * np.sin(self.wob - 5 * t))[..., None]
        foam = np.clip(1 - age / 0.45, 0, 1)[..., None]  # bright front edge
        rgb = rgb + (1 - rgb) * foam * 0.75
        ctx.save()
        ctx.translate(self.cx - w / 2, self.cy - h / 2)
        ctx.set_source_rgba(0, 0, 0, 0.4)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()
        ctx.save()
        ctx.rectangle(0, 0, w, h)
        ctx.clip()
        paint_grid(ctx, np.dstack([rgb, a]), -f / 2, -f / 2, f, smooth=True)
        ctx.restore()
        if self.done and t > self.done:  # trace the winning route
            n = int(len(self.path) * min(1.0, (t - self.done) / 1.6))
            for lw, al in ((0.42 * c, 0.35), (0.16 * c, 1.0)):
                ctx.set_source_rgba(1, 1, 1, al)
                ctx.set_line_width(lw)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.new_path()
                for y, x in self.path[:n]:
                    ctx.line_to(x * f, y * f)
                ctx.stroke()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.rectangle(0, 0, w, h)
        for y in range(self.ny):
            for x in range(self.nx):
                if self.right[y, x] and x < self.nx - 1:
                    ctx.move_to((x + 1) * c, y * c)
                    ctx.line_to((x + 1) * c, (y + 1) * c)
                if self.down[y, x] and y < self.ny - 1:
                    ctx.move_to(x * c, (y + 1) * c)
                    ctx.line_to((x + 1) * c, (y + 1) * c)
        ctx.set_source_rgb(*lighten(self.palette["wall"], 0.15))
        ctx.set_line_width(f * 1.15)
        ctx.stroke()
        gx, gy = (self.exit[0] + 0.5) * c, (self.exit[1] + 0.5) * c
        D.glow(ctx, gx, gy, c * (0.9 + 0.15 * math.sin(4 * t)), (1, 1, 1), 0.7)
        ctx.set_source_rgb(1, 1, 1)
        poly(ctx, [((0.32 if k % 2 == 0 else 0.14) * c * math.sin(k * TAU / 10) + gx,
                    -(0.32 if k % 2 == 0 else 0.14) * c * math.cos(k * TAU / 10) + gy) for k in range(10)])
        ctx.fill()
        ctx.restore()


MATTER_SCENES = (SawObsidian, UnbreakableMetal, PearlPeel, SquaredSquare, LavaIce, WaterMaze)
