"""Jasmine Short: "Can it open all 100?"  (1080x1920, 60 fps, 40 s, seamless loop)

    python flowers/jasmine.py                    full-quality render -> flowers/jasmine.mp4
    python flowers/jasmine.py --search           look for seeds with a dramatic last bud
    python flowers/jasmine.py --still 0 12 35    save single frames as PNG (seconds)

The balls are really simulated: they reflect off the ring and off closed buds, and a
touched bud opens. The seed is picked so the last bud survives several near misses.
Every frame is a pure function of time, so frames are drawn on all CPU cores.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import math
import multiprocessing as mp
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

try:
    import cairocffi as cairo
except (ImportError, OSError):  # Windows: `pip install pycairo` ships its own cairo DLL
    import cairo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sims import audio  # noqa: E402

TAU = 2 * math.pi
W, H, FPS, TOTAL = 1080, 1920, 60, 40.0
CX, CY, RING = 540.0, 900.0, 478.0
N, FR, TOUCH, BALL = 100, 37.0, 31.0, 12.0   # buds, flower radius, touch distance, ball radius
SPLITS = (30, 62)                            # opened-count at which every ball splits in two
SUB = 4                                      # physics steps per frame
SEED = 4077                                  # found with --search
GOLD, WHITE = (1.0, 0.80, 0.36), (1.0, 0.99, 0.95)


def smooth(a, b, x):
    k = max(0.0, min(1.0, (x - a) / (b - a)))
    return k * k * (3 - 2 * k)


def back(k):  # ease-out with a little overshoot
    k = max(0.0, min(1.0, k)) - 1
    return 1 + 2.3 * k ** 3 + 1.3 * k ** 2


# --------------------------------------------------------------------------- layout
def petal_half_width(u):
    """Half width of a unit-length petal at position u along it."""
    return 0.31 * np.sin(np.pi * np.clip(u, 0, 1) ** 0.85) ** 0.8


def layout():
    """100 buds spread evenly inside the silhouette of one giant five-petal jasmine."""
    rng = np.random.default_rng(5)
    L = 432.0
    p = rng.uniform(-L, L, (60000, 2))
    ok = np.hypot(p[:, 0], p[:, 1]) < 60
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        u = (p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a)) / L
        v = (-p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)) / L
        ok |= (u > 0) & (u < 1) & (np.abs(v) < petal_half_width(u))
    p = p[ok]
    c = p[rng.choice(len(p), N, replace=False)]
    for _ in range(60):  # Lloyd relaxation
        near = np.argmin(((p[:, None] - c[None]) ** 2).sum(2), 1)
        c = np.array([p[near == i].mean(0) if (near == i).any() else c[i] for i in range(N)])
    return c


# --------------------------------------------------------------------------- physics
def simulate(buds, seed):
    rng = np.random.default_rng(seed)
    a, d = rng.uniform(0, TAU), RING * math.sqrt(rng.uniform(0.2, 0.85))
    pos = np.array([[d * math.cos(a), d * math.sin(a)]])
    if np.min(np.hypot(*(buds - pos[0]).T)) < TOUCH + 60:
        return None
    a = rng.uniform(0, TAU)
    vel = np.array([[math.cos(a), math.sin(a)]])
    h = 1.0 / FPS / SUB
    opened, order, walls, track = np.full(N, np.inf), [], [], []
    splits = []
    n, t = 0, 0.0
    while n < N and t < 40:
        speed = 430 + 480 * smooth(8, 75, n)
        pos = pos + vel * speed * h
        t += h
        r = np.hypot(pos[:, 0], pos[:, 1])
        for b in np.nonzero(r > RING - BALL)[0]:
            nx = pos[b] / r[b]
            vn = vel[b] @ nx
            if vn > 0:
                vel[b] -= 2 * vn * nx
                walls.append((t, *(nx * RING)))
        diff = pos[:, None] - buds[None]
        dist = np.hypot(diff[..., 0], diff[..., 1])
        dist[:, np.isfinite(opened)] = 1e9
        for b in range(len(pos)):
            i = int(np.argmin(dist[b]))
            if dist[b, i] < TOUCH and not np.isfinite(opened[i]):
                nx = diff[b, i] / dist[b, i]
                vn = vel[b] @ nx
                if vn < 0:
                    vel[b] -= 2 * vn * nx
                opened[i] = t
                order.append(i)
                n += 1
                if n in SPLITS:
                    splits.append((t, i))
                    ang = np.arctan2(vel[:, 1], vel[:, 0])
                    ang = np.concatenate([ang - 0.5, ang + 0.5])
                    pos = np.concatenate([pos, pos])
                    vel = np.stack([np.cos(ang), np.sin(ang)], 1)
                    break
        track.append(pos.copy())
        if n == 1 and len(order) == 1 and opened[order[0]] == t and not 0.4 < t < 0.85:
            return None
    if n < N:
        return None
    # near misses of the last bud, once it is the only one left
    last, t99 = order[-1], opened[order[-2]]
    k0, near = int(t99 / h), []
    dd = np.array([np.hypot(*(p - buds[last]).T) for p in track[k0:]])
    for b in range(dd.shape[1]):
        for j in range(3, len(dd) - 30):
            if dd[j, b] < TOUCH + 42 and dd[j, b] == dd[max(0, j - 12):j + 13, b].min():
                near.append((k0 + j) * h)
    near.sort()
    keep = []
    for x in near:
        if not keep or x - keep[-1] > 0.3:
            keep.append(x)
    return dict(seed=seed, h=h, opened=opened, order=order, walls=walls, track=track,
                splits=splits, near=keep, t99=t99, end=opened[last])


def retime(sim):
    """Slow motion at every near miss and at the final touch. Returns sim time per video frame/8."""
    marks = [(x, 0.16, 0.45) for x in sim["near"]] + [(sim["end"] - 0.04, 0.2, 0.25)]
    s, out = 0.0, []
    dv = 1.0 / FPS / 8
    while len(out) < TOTAL / dv + 8:
        rate = 1.0
        if s < sim["end"]:
            for m, w, low in marks:
                rate = min(rate, 1 - (1 - low) * math.exp(-((s - m) / w) ** 2))
        out.append(s)
        s += dv * rate
    return np.array(out), dv


def check(seed):
    sim = simulate(layout_cached(), seed)
    if not sim:
        return None
    s, dv = retime(sim)
    end = np.searchsorted(s, sim["end"]) * dv
    t99 = np.searchsorted(s, sim["t99"]) * dv
    op = np.sort(sim["opened"])
    gap = float(np.max(np.diff(op)[:-1]))
    if 32.8 <= end <= 34.6 and 3.2 <= end - t99 <= 7.5 and len(sim["near"]) >= 3 and gap < 2.4:
        r = float(np.hypot(*layout_cached()[sim["order"][-1]]))
        return dict(seed=seed, end=round(end, 2), t99=round(t99, 2), near=len(sim["near"]),
                    gap=round(gap, 2), radius=round(r), opened_at_10s=int((op < 10).sum()))
    return None


_L = None


def layout_cached():
    global _L
    if _L is None:  # slow to compute, so keep it on disk, keyed by the code that made it
        key = hashlib.md5((inspect.getsource(layout) + inspect.getsource(petal_half_width)).encode()).hexdigest()[:12]
        f = Path(tempfile.gettempdir()) / f"jasmine_layout_{key}.npy"
        if f.exists():
            _L = np.load(f)
        else:
            _L = layout()
            np.save(f, _L)
    return _L


# --------------------------------------------------------------------------- flower drawing
def petal_path(c, L, w):
    c.move_to(0, 0)
    c.curve_to(.16 * L, -.16 * w, .32 * L, -.5 * w, .58 * L, -.5 * w)
    c.curve_to(.80 * L, -.5 * w, .92 * L, -.17 * w, L, 0)
    c.curve_to(.93 * L, .20 * w, .78 * L, .53 * w, .56 * L, .51 * w)
    c.curve_to(.31 * L, .49 * w, .15 * L, .15 * w, 0, 0)
    c.close_path()


def flower(c, R, op, bud, veins=False, alpha=1.0, slim=1.0):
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


def glow(c, x, y, r, col, a):
    if a <= 0 or r <= 0:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    for s in (0, .15, .3, .5, .75, 1):
        g.add_color_stop_rgba(s, *col, a * (1 - s) ** 2.2)
    c.set_source(g)
    c.arc(x, y, r, 0, TAU)
    c.fill()


def label(c, s, y, size, a, col=WHITE):
    if a <= 0:
        return
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    xb, _, tw, _, _, _ = c.text_extents(s)
    c.move_to(W / 2 - tw / 2 - xb, y)
    c.text_path(s)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgba(.01, .02, .08, .75 * a)
    c.set_line_width(size * .16)
    c.stroke_preserve()
    c.set_source_rgba(*col, a)
    c.fill()


# --------------------------------------------------------------------------- the film
class Film:
    def __init__(self, seed, scale=1.0):
        self.scale = scale
        self.buds = layout_cached()
        self.sim = simulate(self.buds, seed)
        if self.sim is None:
            raise SystemExit(f"seed {seed} is not usable; run --search")
        self.smap, self.dv = retime(self.sim)
        self.op_v = np.array([self.v(t) for t in self.sim["opened"]])
        self.sorted_v = np.sort(self.op_v)
        self.end, self.t99 = self.v(self.sim["end"]), self.v(self.sim["t99"])
        self.first, self.last = self.sim["order"][0], self.sim["order"][-1]
        rng = np.random.default_rng(1)
        self.angle = np.arctan2(self.buds[:, 1], self.buds[:, 0]) + rng.uniform(-.5, .5, N)
        self.size = FR * rng.uniform(.93, 1.1, N)
        self.phase = rng.uniform(0, TAU, N)
        self.flies = rng.uniform(0, 1, (46, 6))
        self.spark = rng.uniform(0, 1, (N, 9, 4))
        # petals the giant flower breaks into
        k = rng.integers(0, 5, 260)
        u = rng.uniform(.08, .98, 260)
        v = rng.uniform(-1, 1, 260) * petal_half_width(u)
        a = -math.pi / 2 + k * TAU / 5
        self.pet = np.stack([(u * np.cos(a) - v * np.sin(a)) * 470, (u * np.sin(a) + v * np.cos(a)) * 470,
                             rng.uniform(0, TAU, 260), rng.uniform(-3, 3, 260), rng.uniform(13, 27, 260),
                             rng.uniform(0, 1, 260), rng.uniform(.6, 1.3, 260)], 1)
        self.pw, self.ph = int(W * scale), int(H * scale)
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.pw, self.ph)
        self.bg = self.make_bg()
        self.vines = self.make_vines()
        self.sprite = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 300)
        c = cairo.Context(self.sprite)
        c.translate(150, 150)
        flower(c, 138, 1.0, 0.0)

    def v(self, s):
        return float(np.searchsorted(self.smap, s) * self.dv)

    def make_bg(self):
        y, x = np.mgrid[0:self.ph, 0:self.pw] / self.scale
        k = (y / H)[..., None]
        img = np.array([7, 10, 34]) * (1 - k) + np.array([10, 26, 44]) * k
        d = np.hypot(x - CX, y - CY)[..., None]
        img = img + np.array([20, 30, 62]) * np.exp(-(d / 520) ** 2)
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
        cost, parent, left = {0: 0.0}, {}, set(range(1, N + 1))
        while left:
            best = min(((np.hypot(*(pts[i] - pts[j])) + .35 * cost[i], i, j) for i in cost for j in left))
            _, i, j = best
            cost[j] = cost[i] + float(np.hypot(*(pts[i] - pts[j])))
            parent[j] = i
            left.remove(j)
        weight = dict.fromkeys(range(N + 1), 1)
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

    def camera(self, t):
        start = np.array(self.sim["track"][0][0])
        f1 = (self.buds[self.first] * .65 + start * .35)
        k = 1 - smooth(.95, 2.7, t) + smooth(TOTAL - 1.7, TOTAL, t)
        q = smooth(self.t99, self.t99 + 1.6, t) * (1 - smooth(self.end + .15, self.end + .9, t))
        return 1 + .75 * k + .12 * q, f1 * k + self.buds[self.last] * .25 * q

    def ball_at(self, t, b):
        """Position of ball b at video time t (interpolated between physics steps)."""
        s = np.interp(t, np.arange(len(self.smap)) * self.dv, self.smap) / self.sim["h"] - 1
        tr = self.sim["track"]
        i = int(math.floor(s))
        if i < 0:
            return tr[0][0] + (tr[1][0] - tr[0][0]) * s
        i = min(i, len(tr) - 1)
        p = tr[i]
        b %= len(p)
        n = tr[min(i + 1, len(tr) - 1)]
        return p[b] + (n[b] - p[b]) * min(1.0, s - i) if len(n) == len(p) else p[b]

    def frame(self, t):
        c = cairo.Context(self.surf)
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_surface(self.bg)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.scale(self.scale, self.scale)
        n = int(np.searchsorted(self.sorted_v, t, "right"))
        E = self.end
        t_break = E + 3.0                              # giant flower breaks into petals
        reset = smooth(t_break + .5, TOTAL - .35, t)   # closed buds return for the loop
        giant_in = smooth(E + .25, E + 1.0, t)
        lit = n / N * (1 - smooth(t_break, t_break + 1.6, t))

        for x, y, sp, ph, sz, br in self.flies:       # drifting pollen, periodic so it loops
            m = 1 + int(sp * 2)
            px = x * W + 46 * math.sin(TAU * (m * t / TOTAL + ph))
            py = ((y - t / TOTAL * m) % 1) * (H + 80) - 40
            tw = .55 + .45 * math.sin(TAU * (round(6 + 9 * sp) * t / TOTAL + ph))
            glow(c, px, py, 5 + 13 * sz, (1, .88, .6), (.15 + .4 * br) * tw)

        z, f = self.camera(t)
        c.save()
        c.translate(CX, CY)
        c.scale(z, z)
        c.translate(-f[0], -f[1])
        glow(c, 0, 0, 620, (.62, .72, 1), .05 + .24 * lit)

        # ring, flashing softly where it is hit
        for lw, a in ((16, .05), (8, .10), (2.6, .75)):
            c.set_source_rgba(.72, .80, 1, a)
            c.set_line_width(lw)
            c.arc(0, 0, RING + 2, 0, TAU)
            c.stroke()
        for ts, wx, wy in self.walls_v():
            age = t - ts
            if 0 <= age < .5 and t < E:
                a0 = math.atan2(wy, wx)
                for lw, a in ((14, .12), (4, .8)):
                    c.set_source_rgba(1, .86, .55, a * (1 - age / .5) ** 2)
                    c.set_line_width(lw)
                    c.arc(0, 0, RING + 2, a0 - .16, a0 + .16)
                    c.stroke()

        c.save()
        c.scale(.5, .5)
        c.set_source_surface(self.vines, -1000, -1000)
        c.paint_with_alpha(1 - .85 * giant_in * (1 - reset))
        c.restore()

        if t < E or t > TOTAL - .6:
            self.trails(c, t, n)
        small = 1 - smooth(E + .75, E + 1.35, t)
        order = np.argsort(self.op_v)[::-1]           # closed first, newest flowers on top
        if t > self.t99:                              # nothing may hide the last bud
            order = np.append(order[order != self.last], self.last)
        for i in order:
            x, y = self.buds[i]
            sway = .05 * math.sin(TAU * 10 * t / TOTAL + self.phase[i])
            age = t - self.op_v[i]
            if reset > 0:
                k = back((reset * 1.7 - self.phase[i] / TAU * .7))
                if k > .01:
                    c.save()
                    c.translate(x, y)
                    flower(c, self.size[i] * k, 0, self.angle[i] + sway)
                    c.restore()
            if small <= 0:
                continue
            c.save()
            c.translate(x, y)
            if age < 0:
                if i == self.last and t > self.t99:   # the last bud begs to be touched
                    p = smooth(self.t99, self.t99 + .8, t)
                    glow(c, 0, 0, 95 + 14 * math.sin(t * 7), GOLD, .55 * p)
                    c.scale(1 + .45 * p, 1 + .45 * p)
                c.save()
                flower(c, self.size[i], 0, self.angle[i] + sway)
                c.restore()
            else:
                o = back(age / .62)
                pulse = 1 + .16 * math.exp(-((t - E - .12 - np.hypot(x, y) / 1500) / .13) ** 2)
                r = self.size[i] * pulse
                glow(c, 0, 0, 78, (.86, .90, 1), (.13 + .55 * math.exp(-age * 3.2)) * small)
                if age < .9:
                    flower(c, r, o, self.angle[i] + sway, alpha=small)
                else:
                    c.rotate(self.angle[i] + sway)
                    c.scale(r / 138, r / 138)
                    c.set_source_surface(self.sprite, -150, -150)
                    c.paint_with_alpha(small)
            c.restore()

        for i in np.nonzero((self.op_v <= t) & (self.op_v > t - 1.1))[0]:   # pollen puff + ripple
            age, (x, y) = t - self.op_v[i], self.buds[i]
            if age < .5:
                c.set_source_rgba(1, .93, .72, .55 * (1 - age / .5) ** 2)
                c.set_line_width(3 * (1 - age / .5) + .4)
                c.arc(x, y, 20 + 62 * (1 - (1 - age / .5) ** 2), 0, TAU)
                c.stroke()
            for a, sp, sz, life in self.spark[i]:
                L = .5 + .6 * life
                if age < L:
                    d = (30 + 95 * sp) * (1 - math.exp(-age * 4))
                    glow(c, x + d * math.cos(a * TAU), y + d * math.sin(a * TAU) + 26 * age * age,
                         3 + 6 * sz, (1, .87, .5), .95 * (1 - age / L))
        if t < E or t > TOTAL - .6:
            self.balls(c, t, n)

        # finale: one giant jasmine, then a petal storm
        if E + .2 < t < t_break + .8:
            k = (t - E - .2) / 1.5
            o = 1 - (1 - min(1, k)) ** 3
            fade = smooth(E + .2, E + .5, t) * (1 - smooth(t_break, t_break + .55, t))
            breathe = 1 + .018 * math.sin((t - E) * 2.6)
            glow(c, 0, 0, 720, (.80, .87, 1), .50 * fade * o)
            c.save()
            # stays aligned with the flowers it grew from
            flower(c, 474 * (.35 + .65 * o) * breathe, o, -math.pi / 2, veins=True, alpha=fade, slim=.84)
            c.restore()
        if t > t_break - .05:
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
                c.set_source_rgba(.98, .97, .97, .95 * fin)
                c.fill()
                c.restore()
        flash = math.exp(-((t - E - .05) / .11) ** 2) if t > E - .02 else 0
        if flash > .01:
            glow(c, *map(float, self.buds[self.last]), 900, (1, .97, .88), .8 * flash)
        c.restore()

        self.bloom(c)

        # text, inside the area Shorts buttons leave free
        hook = (1 - smooth(4.2, 4.8, t)) + smooth(TOTAL - .8, TOTAL - .1, t)
        label(c, "Can it open all 100?", 292, 84, hook)
        label(c, "Just one left...", 262, 84, smooth(self.t99 + .2, self.t99 + .6, t) * (1 - smooth(E, E + .2, t)), GOLD)
        num = 1 - smooth(t_break + .2, t_break + .7, t)
        pop = 1 + .12 * math.exp(-9 * (t - self.sorted_v[n - 1])) if n else 1
        label(c, f"{n} / {N}", 1500, 92 * pop, num, GOLD if n == N else WHITE)
        label(c, f"0 / {N}", 1500, 92, smooth(TOTAL - .8, TOTAL - .1, t))
        self.surf.flush()
        return self.surf

    def walls_v(self):
        if not hasattr(self, "_wv"):
            self._wv = [(self.v(a), x, y) for a, x, y in self.sim["walls"]]
        return self._wv

    def alive(self, t, n):
        if t > TOTAL - .6:
            return [(0, t - TOTAL, smooth(TOTAL - .6, TOTAL - .15, t))]
        return [(b, t, 1.0) for b in range(1 if n < SPLITS[0] else 2 if n < SPLITS[1] else 4)]

    def trails(self, c, t, n):
        c.set_line_cap(cairo.LINE_CAP_BUTT)
        for b, tt, al in self.alive(t, n):
            prev = self.ball_at(tt, b)
            for k in range(1, 34):
                p = self.ball_at(tt - k / 90, b)
                f = 1 - k / 34
                c.set_source_rgba(1, .70 + .2 * f, .30 + .3 * f, .5 * f * f * al)
                c.set_line_width(BALL * 1.7 * f + .5)
                c.move_to(*prev)
                c.line_to(*p)
                c.stroke()
                prev = p

    def balls(self, c, t, n):
        for b, tt, al in self.alive(t, n):
            x, y = self.ball_at(tt, b)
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
        ev = []
        tune = [0, 2, 4, 5, 4, 2, 3, 1]
        for k, i in enumerate(self.sim["order"][:-1]):
            t, pan = self.op_v[i], float(self.buds[i][0] / RING * .6)
            ev.append(dict(t=t, kind="note", deg=tune[k % 8] + k // 13, vel=.62 + .2 * (k % 4 == 0), pan=pan))
            if k + 1 in SPLITS:
                ev.append(dict(t=t + .05, kind="chime", deg=5, vel=.8, pan=pan))
        for t, x, _ in self.walls_v():
            ev.append(dict(t=t, kind="note", deg=-5, vel=.2, pan=float(x / RING * .6)))
        for s in self.sim["near"]:
            ev.append(dict(t=self.v(s), kind="note", deg=11, vel=.2, pan=0.0))
        E = self.end
        ev += [dict(t=E, kind="pop", vel=.8, pan=0.0), dict(t=E + .02, kind="chord", degs=[0, 2, 4, 5, 7, 9], vel=1.0, pan=0.0)]
        ev += [dict(t=E + .35 + .09 * k, kind="note", deg=5 + k, vel=.5 - .025 * k, pan=(-1) ** k * .4) for k in range(9)]
        ev += [dict(t=E + 1.55, kind="chord", degs=[5, 7, 9, 10], vel=.7, pan=0.0)]
        ev += [dict(t=E + 3.0 + .13 * k, kind="note", deg=14 - k, vel=.32 - .015 * k, pan=-.5 + .1 * k) for k in range(12)]
        return audio.render_audio(sorted(ev, key=lambda e: e["t"]), TOTAL, "pentatonic_major", "D", seed=3)


_film = None


def _init(seed, scale):
    global _film
    _film = Film(seed, scale)


def _draw(i):
    return bytes(_film.frame(i / FPS).get_data())


def render(out, seed):
    film = Film(seed)
    n = int(TOTAL * FPS)
    wav = str(Path(tempfile.mkdtemp()) / "jasmine.wav")
    audio.write_wav(wav, film.sound())
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav,
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", "-g", str(FPS),
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
           "-t", str(TOTAL), "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.Pool(max(1, mp.cpu_count() - 2), _init, (seed, 1.0)) as pool:
        for i, b in enumerate(pool.imap(_draw, range(n), chunksize=4)):
            p.stdin.write(b)
            if i % 300 == 0:
                print(f"{i}/{n} frames", flush=True)
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")
    print("saved", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=str(HERE / "jasmine.mp4"))
    ap.add_argument("--search", type=int, nargs="?", const=4000)
    ap.add_argument("--still", type=float, nargs="+")
    ap.add_argument("--still-dir", default=".")
    a = ap.parse_args()
    if a.search:
        with mp.Pool() as pool:
            for r in pool.imap_unordered(check, range(1, a.search + 1), chunksize=20):
                if r:
                    print(r, flush=True)
    elif a.still:
        film = Film(a.seed)
        print(f"end={film.end:.2f} t99={film.t99:.2f} near={[round(film.v(x), 2) for x in film.sim['near']]}")
        for t in a.still:
            film.frame(t).write_to_png(str(Path(a.still_dir) / f"still_{t:05.2f}.png"))
    else:
        render(a.out, a.seed)


if __name__ == "__main__":
    main()
