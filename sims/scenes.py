"""Scenes: each one simulates first (cheap, deterministic), then draws frames.

Two-pass design: `simulate()` runs the physics for the whole video and records
per-frame state + audio events. That lets the renderer reject a seed whose video
would be too short/long BEFORE spending minutes encoding it.
"""
from __future__ import annotations

import math

import numpy as np

from . import draw as D
from .theory import PALETTES, SCALES, hsv_colors, lerp_c, lighten, wrap_angle

TAU = 2 * math.pi
HOLD_SECONDS = 2.4  # finale hold after the climax


class BaseScene:
    name = "base"

    def __init__(self, spec: dict, cfg: dict, W: int, H: int, fps: int, seed: int, bias: int = 0):
        self.spec, self.cfg, self.W, self.H, self.fps, self.seed, self.bias = spec, cfg, W, H, fps, seed, bias
        self.rng = np.random.default_rng(seed)
        self.palette = PALETTES[spec.get("palette", "neon")]
        self.scale = SCALES[spec.get("scale", "pentatonic_major")]
        self.params = spec.get("params") or {}
        self.events: list = []
        self.bursts: list = []
        self.frames: list = []
        self.stats: dict = {}
        self.hook = (spec.get("hook") or "").strip()
        self.motif = [int(v) for v in self.rng.integers(0, 8, size=8)]
        self.dmax = 3 * len(self.scale)
        self.particles = D.Particles()
        self._bp = 0
        self.climax_t = None
        self.round_label = ""

    # -- helpers -----------------------------------------------------------
    def p(self, key, default):
        return self.params.get(key, default)

    def deg(self, i: int) -> int:
        return min(self.motif[i % len(self.motif)] + 2 * (i // 24), self.dmax)

    def note(self, t, i, vel, pan):
        self.events.append({"t": t, "kind": "note", "deg": self.deg(i), "vel": float(min(1.0, vel)), "pan": float(max(-1, min(1, pan)))})

    def finale_audio(self, t):
        self.events.append({"t": t, "kind": "pop", "vel": 1.0, "pan": 0.0})
        self.events.append({"t": t + 0.02, "kind": "chord", "degs": [5, 7, 9, 12], "vel": 1.0, "pan": 0.0})

    @property
    def duration(self) -> float:
        return len(self.frames) / self.fps

    # -- frame drawing -----------------------------------------------------
    def draw(self, stage: D.Stage, i: int):
        t = i / self.fps
        stage.begin()
        ctx = stage.ctx
        self.draw_scene(ctx, i, t)
        while self._bp < len(self.bursts) and self.bursts[self._bp]["t"] <= t:
            b = self.bursts[self._bp]
            self._bp += 1
            if b["type"] == "ripple":
                self.particles.ripple(b["x"], b["y"], b["color"], b["r"])
            else:
                self.particles.burst(b["x"], b["y"], b["colors"], b["n"], b["speed"], self.rng)
        self.particles.update(1.0 / self.fps)
        self.particles.draw(ctx)
        self.draw_hud(ctx, i, t)

    def draw_hud(self, ctx, i, t):
        W, H = self.W, self.H
        big = min(W, H)
        if self.hook:
            a = min(1.0, t / 0.35) * (1.0 if t < 2.6 else max(0.0, 1 - (t - 2.6) / 0.6))
            if a > 0:
                D.text_wrapped(ctx, self.hook, W / 2, H * 0.11 if H > W else H * 0.09, big * 0.062, 24, alpha=a)
        if self.round_label:
            if H > W:
                D.text(ctx, self.round_label, W / 2, H * 0.045, big * 0.04, alpha=0.75)
            else:
                D.text(ctx, self.round_label, W * 0.13, H * 0.06, big * 0.036, alpha=0.75)
        D.text(ctx, self.hud_text(i, t), W / 2, H * 0.90 if H > W else H * 0.93, big * 0.05, color=(1, 1, 1), alpha=0.9)
        if self.climax_t is not None and t >= self.climax_t:
            k = min(1.0, (t - self.climax_t) / 0.25)
            D.text(ctx, self.final_text(), W / 2, H * 0.17 if H > W else H * 0.14, big * 0.1, color=lighten(self.palette["wall"], 0.3), alpha=k)

    def hud_text(self, i, t) -> str:
        return ""

    def final_text(self) -> str:
        return ""

    def finish(self, extra_hold: float = HOLD_SECONDS):
        self.bursts.sort(key=lambda b: b["t"])
        self.events.sort(key=lambda e: e["t"])


# ---------------------------------------------------------------------------
class GrowBall(BaseScene):
    """One ball in a circle grows a little on every bounce until it fills the circle."""
    name = "grow_ball"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.40 * min(W, H)
        n_target = int(self.p("bounces", int(self.rng.integers(70, 131))) * (1.0 + 0.18 * self.bias))
        n_target = max(n_target, 25)
        r0 = self.r0 = R * 0.05
        r_end = self.r_end = R - 14
        growth = (r_end - r0) / n_target
        g = self.p("gravity", 1000.0)
        speed = self.p("speed", 950.0)
        ang = float(self.rng.uniform(0, TAU))
        x, y = float(self.rng.uniform(-0.2, 0.2) * R), -0.25 * R
        vx, vy = speed * math.cos(ang), speed * math.sin(ang) * 0.6
        r, bounces, t = r0, 0, 0.0
        sub = 8
        h = 1.0 / fps / sub
        self.hits = []
        done = None
        while done is None and t < 80:
            for _ in range(sub):
                vy += g * h
                x += vx * h
                y += vy * h
                t += h
                d = math.hypot(x, y)
                if d + r >= R:
                    nx, ny = x / d, y / d
                    vn = vx * nx + vy * ny
                    if vn > 0:
                        vx -= 2 * vn * nx
                        vy -= 2 * vn * ny
                        sp = math.hypot(vx, vy)
                        if sp < 520:
                            vx, vy = vx * 520 / sp, vy * 520 / sp
                        if vn > 60:
                            bounces += 1
                            self.note(t, bounces - 1, 0.5 + vn / 2200.0, x / R * 0.6)
                            self.hits.append((t, math.atan2(ny, nx)))
                            self.bursts.append({"t": t, "type": "ripple", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                                "color": self.palette["wall"], "r": 38 + 40 * (r / R)})
                            r += growth
                            if r >= r_end:
                                done = t
                    d2 = R - r
                    x, y = nx * d2, ny * d2
                    if done is not None:
                        break
            self.frames.append((x, y, r, bounces, done is not None))
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + x, "y": self.cy + y, "n": 170, "speed": 900,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        for _ in range(int(HOLD_SECONDS * fps)):
            self.frames.append((x, y, 0.0, bounces, True))
        self.stats = {"bounces": bounces, "fill_seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{self.frames[i][3]} bounces"

    def final_text(self):
        return "FILLED!"

    def draw_scene(self, ctx, i, t):
        x, y, r, b, finished = self.frames[i]
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, R * 1.35, wall, 0.10)
        D.arc_glow(ctx, cx, cy, R + 6, 0, TAU, 8, wall, 0.9)
        for ht, ang in self.hits:  # wall lights up where it was hit
            age = t - ht
            if 0 <= age < 0.4:
                a = 1 - age / 0.4
                D.arc_glow(ctx, cx, cy, R + 6, ang - 0.22, ang + 0.22, 11, lighten(wall, 0.6), a)
        if r > 0:
            prog = (r - self.r0) / (self.r_end - self.r0)
            col = lerp_c(self.palette["balls"][0], self.palette["balls"][1], prog)
            for k in range(1, 15):  # motion trail
                j = max(0, i - k * 2)
                tx, ty, tr, _, _ = self.frames[j]
                ctx.set_source_rgba(col[0], col[1], col[2], 0.16 * (1 - k / 15))
                ctx.arc(cx + tx, cy + ty, max(tr * (1 - k / 22), 1), 0, TAU)
                ctx.fill()
            D.ball(ctx, cx + x, cy + y, r, col)


# ---------------------------------------------------------------------------
class RingEscape(BaseScene):
    """A ball bounces inside concentric rotating rings and escapes through the gaps."""
    name = "ring_escape"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        n = self.n = int(self.p("rings", int(self.rng.integers(5, 9))))
        Rin, Rout = 0.16 * min(W, H), 0.45 * min(W, H)
        step = (Rout - Rin) / max(n - 1, 1)
        self.radii = [Rin + k * step for k in range(n)]
        r = self.r = max(13.0, 0.34 * step)
        gap_extra = self.p("gap", 0.62) * (1.0 - 0.14 * self.bias)
        self.widths = [2 * math.asin(min(1, r / R)) + gap_extra * (1 + 0.05 * k) for k, R in enumerate(self.radii)]
        sign = float(self.rng.choice([-1, 1]))
        om = [sign * (-1) ** k * float(self.rng.uniform(0.45, 1.35)) for k in range(n)]
        th = [float(self.rng.uniform(0, TAU)) for _ in range(n)]
        g = self.p("gravity", 380.0)
        speed = self.p("speed", 620.0)
        ang = float(self.rng.uniform(0, TAU))
        x, y = 0.0, 0.0
        vx, vy = speed * math.cos(ang), speed * math.sin(ang)
        a, t, sub = 0, 0.0, 8
        h = 1.0 / fps / sub
        self.break_t = [None] * n
        self.ring_hits = [[] for _ in range(n)]
        nhit = 0
        tail = None
        while t < 90:
            for _ in range(sub):
                for k in range(a, n):
                    th[k] += om[k] * h
                if a >= n:
                    g_eff = 0.0
                else:
                    g_eff = g
                vy += g_eff * h
                x += vx * h
                y += vy * h
                t += h
                if a < n:
                    R = self.radii[a]
                    d = math.hypot(x, y)
                    if d + r >= R and d > 1e-6:
                        nx, ny = x / d, y / d
                        vn = vx * nx + vy * ny
                        if vn > 0:
                            delta = wrap_angle(math.atan2(y, x) - th[a])
                            passable = abs(delta) <= self.widths[a] / 2 - math.asin(min(1, r / R))
                            if passable:
                                if d >= R:  # centre crossed the ring: it shatters
                                    self.break_t[a] = t
                                    self.events.append({"t": t, "kind": "chime", "deg": 2 * a, "vel": 0.9, "pan": nx * 0.5})
                                    self.bursts.append({"t": t, "type": "burst", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                                        "n": 40, "speed": 420, "colors": [self._ring_color(a)]})
                                    vx, vy = vx * 1.03, vy * 1.03
                                    a += 1
                                    if a == n:
                                        tail = t
                                        self.climax_t = t
                                        self.finale_audio(t)
                                        self.bursts.append({"t": t, "type": "burst", "x": self.cx + x, "y": self.cy + y,
                                                            "n": 170, "speed": 900, "colors": self.palette["balls"] + [self.palette["wall"]]})
                            else:
                                vx -= 2 * vn * nx
                                vy -= 2 * vn * ny
                                sp = math.hypot(vx, vy)
                                if sp < 420:
                                    vx, vy = vx * 420 / sp, vy * 420 / sp
                                x, y = nx * (R - r), ny * (R - r)
                                if vn > 70:
                                    self.note(t, nhit, 0.45 + vn / 1600.0, nx * 0.6)
                                    nhit += 1
                                    self.ring_hits[a].append(t)
                                    self.bursts.append({"t": t, "type": "ripple", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                                        "color": self._ring_color(a), "r": 40})
            self.frames.append((x, y, a, tuple(th)))
            if tail is not None and t - tail >= HOLD_SECONDS:
                break
        if tail is None:
            return False
        self.stats = {"rings": n, "escape_seconds": round(tail, 1)}
        self.finish()
        return True

    def _ring_color(self, k):
        b = self.palette["balls"]
        return lerp_c(b[0], b[1], k / max(self.n - 1, 1))

    def hud_text(self, i, t):
        a = self.frames[i][2]
        left = self.n - a
        return (f"{left} ring{'s' if left != 1 else ''} left") if a < self.n else "FREE"

    def final_text(self):
        return "ESCAPED!"

    def draw_scene(self, ctx, i, t):
        x, y, a, th = self.frames[i]
        cx, cy = self.cx, self.cy
        D.glow(ctx, cx, cy, self.radii[-1] * 1.3, self.palette["wall"], 0.08)
        for k in range(self.n):
            bt = self.break_t[k]
            alpha = 1.0
            if bt is not None and t >= bt:
                alpha = max(0.0, 1 - (t - bt) / 0.25)
                if alpha <= 0:
                    continue
            col = self._ring_color(k)
            flash = max([0.0] + [1 - (t - h0) / 0.35 for h0 in self.ring_hits[k] if 0 <= t - h0 < 0.35])
            col = lighten(col, 0.55 * flash)
            w = self.widths[k]
            D.arc_glow(ctx, cx, cy, self.radii[k], th[k] + w / 2, th[k] + TAU - w / 2, 8 + 4 * flash, col, alpha)
        bc = self.palette["balls"][2 % len(self.palette["balls"])]
        for kk in range(1, 12):
            j = max(0, i - kk * 2)
            ctx.set_source_rgba(bc[0], bc[1], bc[2], 0.16 * (1 - kk / 12))
            ctx.arc(cx + self.frames[j][0], cy + self.frames[j][1], max(self.r * (1 - kk / 18), 1), 0, TAU)
            ctx.fill()
        D.ball(ctx, cx + x, cy + y, self.r, bc)


# ---------------------------------------------------------------------------
class BattleRoyale(BaseScene):
    """N numbered balls collide inside a shrinking arena; every hit costs HP; last ball wins."""
    name = "battle_royale"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        n = self.n = int(self.p("balls", int(self.rng.integers(6, 11))))
        hp0 = self.hp0 = max(6, int(self.p("hp", int(self.rng.integers(13, 18))) + 2 * self.bias))
        R0 = self.R0 = 0.42 * min(W, H)
        r = self.r = 0.052 * min(W, H)
        self.colors = hsv_colors(n, 0.62, 1.0, float(self.rng.uniform(0, 1)))
        pos, vel = [], []
        while len(pos) < n:
            p = self.rng.uniform(-0.7, 0.7, 2) * R0
            if math.hypot(*p) < 0.7 * R0 and all(math.hypot(p[0] - q[0], p[1] - q[1]) > 2.4 * r for q in pos):
                pos.append([float(p[0]), float(p[1])])
        speed = self.p("speed", 480.0)
        for _ in range(n):
            a = float(self.rng.uniform(0, TAU))
            vel.append([speed * math.cos(a), speed * math.sin(a)])
        hp = [hp0] * n
        alive = [True] * n
        Rcur = R0
        cooldown = {}
        self.hit_t = [[] for _ in range(n)]
        self.elim_t = [None] * n
        t, sub = 0.0, 8
        h = 1.0 / fps / sub
        nhit = 0
        winner = None
        end_t = None
        while t < 90:
            for _ in range(sub):
                t += h
                na = sum(alive)
                target = R0 * (0.52 + 0.48 * (na - 1) / max(n - 1, 1))
                Rcur += (target - Rcur) * min(1.0, h * 3.0)
                for i in range(n):
                    if not alive[i]:
                        continue
                    pos[i][0] += vel[i][0] * h
                    pos[i][1] += vel[i][1] * h
                    d = math.hypot(*pos[i])
                    if d + r >= Rcur:
                        nx, ny = pos[i][0] / d, pos[i][1] / d
                        vn = vel[i][0] * nx + vel[i][1] * ny
                        if vn > 0:
                            vel[i][0] -= 2 * vn * nx
                            vel[i][1] -= 2 * vn * ny
                        pos[i][0], pos[i][1] = nx * (Rcur - r), ny * (Rcur - r)
                if winner is None:
                    for i in range(n):
                        if not alive[i]:
                            continue
                        for j in range(i + 1, n):
                            if not alive[j]:
                                continue
                            dx, dy = pos[j][0] - pos[i][0], pos[j][1] - pos[i][1]
                            d = math.hypot(dx, dy)
                            if d < 2 * r and d > 1e-6:
                                nx, ny = dx / d, dy / d
                                rv = (vel[i][0] - vel[j][0]) * nx + (vel[i][1] - vel[j][1]) * ny
                                if rv > 0:
                                    vel[i][0] -= rv * nx; vel[i][1] -= rv * ny
                                    vel[j][0] += rv * nx; vel[j][1] += rv * ny
                                    ov = (2 * r - d) / 2
                                    pos[i][0] -= nx * ov; pos[i][1] -= ny * ov
                                    pos[j][0] += nx * ov; pos[j][1] += ny * ov
                                    key = (i, j)
                                    if rv > 80 and t - cooldown.get(key, -9) > 0.18:
                                        cooldown[key] = t
                                        victim = i if self.rng.random() < 0.5 else j
                                        dmg = 2 if sum(alive) <= 3 else 1
                                        hp[victim] -= dmg
                                        self.hit_t[victim].append(t)
                                        mx, my = (pos[i][0] + pos[j][0]) / 2, (pos[i][1] + pos[j][1]) / 2
                                        self.note(t, nhit, 0.5 + rv / 1800.0, mx / R0 * 0.6)
                                        nhit += 1
                                        self.bursts.append({"t": t, "type": "ripple", "x": self.cx + mx, "y": self.cy + my,
                                                            "color": self.colors[victim], "r": 46})
                                        if hp[victim] <= 0:
                                            alive[victim] = False
                                            self.elim_t[victim] = t
                                            self.events.append({"t": t, "kind": "pop", "vel": 0.8, "pan": mx / R0 * 0.6})
                                            self.bursts.append({"t": t, "type": "burst", "x": self.cx + pos[victim][0],
                                                                "y": self.cy + pos[victim][1], "n": 46, "speed": 520,
                                                                "colors": [self.colors[victim], (1, 1, 1)]})
                                            if sum(alive) == 1:
                                                winner = alive.index(True)
                                                end_t = t
                                                self.climax_t = t
                                                self.finale_audio(t + 0.05)
                                                self.bursts.append({"t": t + 0.05, "type": "burst", "x": self.cx + pos[winner][0],
                                                                    "y": self.cy + pos[winner][1], "n": 150, "speed": 800,
                                                                    "colors": [self.colors[winner], (1, 1, 1)]})
                # keep speeds in a lively band
                for i in range(n):
                    if alive[i]:
                        sp = math.hypot(*vel[i])
                        if sp < 430 or sp > 900:
                            k = max(430, min(900, sp)) / (sp + 1e-9)
                            vel[i][0] *= k; vel[i][1] *= k
            self.frames.append((tuple((p[0], p[1]) for p in pos), tuple(hp), tuple(alive), Rcur))
            if end_t is not None and t - end_t >= HOLD_SECONDS:
                break
        if winner is None:
            return False
        self.winner = winner
        self.stats = {"balls": n, "winner": winner + 1, "hp": hp0}
        self.finish()
        return True

    def hud_text(self, i, t):
        a = sum(self.frames[i][2])
        return f"{a} left" if a > 1 else f"Ball #{self.winner + 1} wins"

    def final_text(self):
        return "WINNER!"

    def draw_scene(self, ctx, i, t):
        pos, hp, alive, Rc = self.frames[i]
        cx, cy = self.cx, self.cy
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, Rc * 1.3, wall, 0.09)
        D.arc_glow(ctx, cx, cy, Rc + 6, 0, TAU, 8, wall, 0.9)
        for k in range(self.n):
            if not alive[k]:
                continue
            x, y = cx + pos[k][0], cy + pos[k][1]
            col = self.colors[k]
            flash = max([0.0] + [1 - (t - h0) / 0.25 for h0 in self.hit_t[k] if 0 <= t - h0 < 0.25])
            D.ball(ctx, x, y, self.r * (1 + 0.12 * flash), lighten(col, 0.5 * flash))
            D.text(ctx, str(hp[k]), x, y, self.r * 0.95, color=(0.05, 0.05, 0.1), alpha=0.85, shadow=False)
            if self.climax_t is not None and t >= self.climax_t and k == self.winner:
                D.glow(ctx, x, y, self.r * 4.5, col, 0.5)


SCENES = {c.name: c for c in (GrowBall, RingEscape, BattleRoyale)}
