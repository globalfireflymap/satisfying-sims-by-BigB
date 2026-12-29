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
        self.speed = 1.0  # playback speed; above 1 only when a Short has to fit into 3 minutes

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
        return self.n_drawn / self.fps

    @property
    def n_drawn(self) -> int:
        """Frames in the video (fewer than simulated when playback is faster)."""
        return int(len(self.frames) / self.speed)

    # -- frame drawing -----------------------------------------------------
    def draw(self, stage: D.Stage, i: int):
        t = i / self.fps
        stage.begin()
        ctx = stage.ctx
        ctx.save()
        if self.climax_t is not None and 0 <= t - self.climax_t < 1.0:  # a small push-in when it all comes together
            k = 1 + 0.045 * math.sin(math.pi * min(1.0, (t - self.climax_t) / 0.09) / 2) * math.exp(-5 * (t - self.climax_t))
            ctx.translate(self.W / 2, self.H / 2)
            ctx.scale(k, k)
            ctx.translate(-self.W / 2, -self.H / 2)
        self.draw_scene(ctx, i, t)
        while self._bp < len(self.bursts) and self.bursts[self._bp]["t"] <= t:
            b = self.bursts[self._bp]
            self._bp += 1
            if b["type"] == "ripple":
                self.particles.ripple(b["x"], b["y"], b["color"], b["r"])
            else:
                self.particles.burst(b["x"], b["y"], b["colors"], b["n"], b["speed"], self.rng)
        self.particles.update(self.speed / self.fps)
        self.particles.draw(ctx)
        ctx.restore()
        self.draw_hud(ctx, i, t)
        self.draw_progress(ctx, t)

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

    def draw_progress(self, ctx, t):
        """A thin line that is full at the finale, so there is always something coming."""
        end = self.climax_t or max(1e-6, len(self.frames) / self.fps)
        h, x, y, w = 0.009 * min(self.W, self.H), 0, 0, self.W
        y = self.H - h
        if self.H > self.W:  # in a Short the app covers the bottom edge: a short bar under the round number instead
            x, y, w = self.W * 0.34, self.H * 0.063, self.W * 0.32
        ctx.set_source_rgba(1, 1, 1, 0.14)
        ctx.rectangle(x, y, w, h)
        ctx.fill()
        ctx.set_source_rgba(*self.palette["wall"], 0.9)
        ctx.rectangle(x, y, w * min(1.0, t / end), h)
        ctx.fill()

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


# ---------------------------------------------------------------------------
class BallMultiply(BaseScene):
    """A leader ball bounces in a circle; every bounce releases one more ball."""
    name = "ball_multiply"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.40 * min(W, H)
        target = int(self.p("balls", int(self.rng.integers(45, 96))) * (1.0 + 0.18 * self.bias))
        target = self.target = max(target, 20)
        r = self.r = R * 0.045
        rs = self.rs = R * 0.03
        g = self.p("gravity", 1000.0)
        ang = float(self.rng.uniform(0, TAU))
        x, y = 0.0, -0.25 * R
        vx, vy = 950 * math.cos(ang), 950 * math.sin(ang) * 0.6
        pos = np.zeros((0, 2))
        vel = np.zeros((0, 2))
        sub = 8
        h = 1.0 / fps / sub
        t, done = 0.0, None
        self.hits = []
        while t < 70:
            for _ in range(sub):
                t += h
                vy += g * h
                x += vx * h
                y += vy * h
                d = math.hypot(x, y)
                if d + r >= R and done is None:
                    nx, ny = x / d, y / d
                    vn = vx * nx + vy * ny
                    if vn > 0:
                        vx -= 2 * vn * nx
                        vy -= 2 * vn * ny
                        sp = math.hypot(vx, vy)
                        if sp < 520:
                            vx, vy = vx * 520 / sp, vy * 520 / sp
                        if vn > 60:
                            k = len(pos)
                            self.note(t, k, 0.5 + vn / 2200.0, x / R * 0.6)
                            self.hits.append((t, math.atan2(ny, nx)))
                            a2 = math.atan2(vy, vx) + float(self.rng.uniform(-0.6, 0.6))
                            s2 = float(self.rng.uniform(500, 900))
                            pos = np.vstack([pos, [[x - nx * 2 * r, y - ny * 2 * r]]])
                            vel = np.vstack([vel, [[s2 * math.cos(a2), s2 * math.sin(a2)]]])
                            self.bursts.append({"t": t, "type": "ripple", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                                "color": self.palette["wall"], "r": 40})
                            if len(pos) >= target:
                                done = t
                    x, y = nx * (R - r), ny * (R - r)
                if len(pos):
                    vel[:, 1] += g * h
                    pos += vel * h
                    dd = np.hypot(pos[:, 0], pos[:, 1])
                    m = dd + rs >= R
                    if m.any():
                        n_ = pos[m] / dd[m, None]
                        vn_ = np.sum(vel[m] * n_, axis=1)
                        out = vn_ > 0
                        vel[m] -= (2 * np.where(out, vn_, 0.0))[:, None] * n_
                        pos[m] = n_ * (R - rs)
                        sp = np.hypot(vel[:, 0], vel[:, 1])
                        slow = sp < 450
                        vel[slow] *= (450 / (sp[slow] + 1e-9))[:, None]
            self.frames.append((x, y, pos.astype(np.float32).copy()))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + x, "y": self.cy + y, "n": 170, "speed": 900,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        self.stats = {"balls": len(pos), "seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{len(self.frames[i][2]) + 1} balls"

    def final_text(self):
        return f"{self.target + 1} BALLS!"

    def draw_scene(self, ctx, i, t):
        x, y, pos = self.frames[i]
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, R * 1.35, wall, 0.10)
        D.arc_glow(ctx, cx, cy, R + 6, 0, TAU, 8, wall, 0.9)
        for ht, ang in self.hits[-40:]:
            age = t - ht
            if 0 <= age < 0.4:
                D.arc_glow(ctx, cx, cy, R + 6, ang - 0.2, ang + 0.2, 11, lighten(wall, 0.6), 1 - age / 0.4)
        cols = self.palette["balls"]
        for k, (px, py) in enumerate(pos):
            c = cols[k % len(cols)]
            ctx.set_source_rgba(c[0], c[1], c[2], 1.0)
            ctx.arc(cx + float(px), cy + float(py), self.rs, 0, TAU)
            ctx.fill()
        D.ball(ctx, cx + x, cy + y, self.r, lighten(wall, 0.5))


# ---------------------------------------------------------------------------
class BrickBreak(BaseScene):
    """A ball bounces in a box and smashes every brick; no paddle, just physics."""
    name = "brick_break"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        hw = self.hw = 0.385 * big
        r = self.r = 0.017 * big
        cols = int(self.p("cols", int(self.rng.integers(7, 11))))
        rows = int(self.p("rows", int(self.rng.integers(3, 6))) + self.bias)
        rows = max(2, min(9, rows))
        bw = (2 * hw * 0.86) / cols
        bh = bw * 0.42
        top = -hw * 0.78
        self.bw, self.bh = bw, bh
        bricks = []
        for rr in range(rows):
            for cc in range(cols):
                bx = -hw * 0.86 + cc * bw
                bricks.append((bx + 3, top + rr * (bh + 4) + 3, bw - 6, bh - 6, rr))
        self.bricks = bricks
        self.rows = rows
        alive = [True] * len(bricks)
        self.break_t = [None] * len(bricks)
        speed = self.p("speed", 900.0)
        ang = -math.pi / 2 + float(self.rng.uniform(-0.5, 0.5))
        x, y = float(self.rng.uniform(-0.2, 0.2)) * hw, hw * 0.7
        vx, vy = speed * math.cos(ang), speed * math.sin(ang)
        sub = 8
        h = 1.0 / fps / sub
        t, done, left, nb = 0.0, None, len(bricks), 0
        while t < 70:
            for _ in range(sub):
                t += h
                x += vx * h
                y += vy * h
                if done is not None:
                    continue
                hit_wall = False
                if x - r < -hw and vx < 0:
                    vx, hit_wall = -vx, True
                if x + r > hw and vx > 0:
                    vx, hit_wall = -vx, True
                if y - r < -hw and vy < 0:
                    vy, hit_wall = -vy, True
                if y + r > hw and vy > 0:
                    vy, hit_wall = -vy, True
                if hit_wall:  # tiny random spin so the ball never locks into a loop
                    a = math.atan2(vy, vx) + float(self.rng.uniform(-0.09, 0.09))
                    sp = math.hypot(vx, vy)
                    vx, vy = sp * math.cos(a), sp * math.sin(a)
                    if abs(vy) < 0.25 * sp:
                        vy = math.copysign(0.25 * sp, vy if vy else 1.0)
                for k, (bx, by, w_, h_, rr) in enumerate(bricks):
                    if not alive[k]:
                        continue
                    qx, qy = min(max(x, bx), bx + w_), min(max(y, by), by + h_)
                    dx, dy = x - qx, y - qy
                    if dx * dx + dy * dy < r * r:
                        if abs(dx) > abs(dy):
                            vx = abs(vx) * (1 if dx > 0 else -1)
                        else:
                            vy = abs(vy) * (1 if dy > 0 else -1)
                        alive[k] = False
                        self.break_t[k] = t
                        left -= 1
                        self.note(t, nb, 0.75, (bx + w_ / 2) / hw * 0.6)
                        nb += 1
                        vx, vy = vx * 1.006, vy * 1.006
                        self.bursts.append({"t": t, "type": "burst", "x": self.cx + bx + w_ / 2, "y": self.cy + by + h_ / 2,
                                            "n": 18, "speed": 320, "colors": [self._row_color(rr)]})
                        if left == 0:
                            done = t
                        break
            self.frames.append((x, y, left))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + x, "y": self.cy + y, "n": 170, "speed": 900,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        self.stats = {"bricks": len(bricks), "seconds": round(done, 1)}
        self.finish()
        return True

    def _row_color(self, rr):
        b = self.palette["balls"]
        return lerp_c(b[0], b[1], rr / max(self.rows - 1, 1))

    def hud_text(self, i, t):
        left = self.frames[i][2]
        return f"{left} brick{'s' if left != 1 else ''} left" if left else "CLEARED"

    def final_text(self):
        return "CLEARED!"

    def draw_scene(self, ctx, i, t):
        x, y, _ = self.frames[i]
        cx, cy, hw = self.cx, self.cy, self.hw
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, hw * 1.5, wall, 0.08)
        for w, a in ((22, 0.07), (13, 0.13), (6, 1.0)):
            ctx.set_source_rgba(wall[0], wall[1], wall[2], a)
            ctx.set_line_width(w)
            ctx.rectangle(cx - hw - 3, cy - hw - 3, 2 * hw + 6, 2 * hw + 6)
            ctx.stroke()
        for k, (bx, by, w_, h_, rr) in enumerate(self.bricks):
            bt = self.break_t[k]
            a = 1.0
            if bt is not None and t >= bt:
                a = max(0.0, 1 - (t - bt) / 0.15)
                if a <= 0:
                    continue
            c = self._row_color(rr)
            ctx.set_source_rgba(c[0], c[1], c[2], a)
            ctx.rectangle(cx + bx, cy + by, w_, h_)
            ctx.fill()
            hi = lighten(c, 0.5)
            ctx.set_source_rgba(hi[0], hi[1], hi[2], 0.8 * a)
            ctx.rectangle(cx + bx, cy + by, w_, h_ * 0.22)
            ctx.fill()
        bc = self.palette["balls"][2 % len(self.palette["balls"])]
        for kk in range(1, 10):
            j = max(0, i - kk * 2)
            ctx.set_source_rgba(bc[0], bc[1], bc[2], 0.16 * (1 - kk / 10))
            ctx.arc(cx + self.frames[j][0], cy + self.frames[j][1], max(self.r * (1 - kk / 14), 1), 0, TAU)
            ctx.fill()
        D.ball(ctx, cx + x, cy + y, self.r, bc)


# ---------------------------------------------------------------------------
class PendulumWave(BaseScene):
    """Pendulums on one pivot, each a little faster; they drift into waves and meet again."""
    name = "pendulum_wave"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        n = self.n = int(self.p("pendulums", int(self.rng.integers(12, 19))))
        T = self.T = float(self.p("cycle", float(self.rng.uniform(26, 44)))) * (1.0 + 0.15 * self.bias)
        K = int(self.rng.integers(14, 22))
        self.freqs = [(K + k) / T for k in range(n)]
        self.px, self.py = W / 2, H * 0.5 - 0.42 * big
        self.lengths = [big * (0.30 + 0.52 * k / max(n - 1, 1)) for k in range(n)]
        self.amp = 0.62
        self.colors = hsv_colors(n, 0.6, 1.0, float(self.rng.uniform(0, 1)))
        for k, f in enumerate(self.freqs):  # a note each time a bob reaches its right-hand turning point
            m = 1
            while m / f <= T - 0.05:
                tt = m / f
                self.events.append({"t": tt, "kind": "note", "deg": min(k, self.dmax), "vel": 0.32, "pan": 0.5})
                if m % 2 == 0:
                    bx, by = self.bob(k, tt)
                    self.bursts.append({"t": tt, "type": "ripple", "x": bx, "y": by, "color": self.colors[k], "r": 26})
                m += 1
        self.climax_t = T
        self.finale_audio(T)
        self.bursts.append({"t": T, "type": "burst", "x": self.px, "y": self.py + self.lengths[-1], "n": 170, "speed": 900,
                            "colors": self.colors})
        nfr = int((T + HOLD_SECONDS) * fps)
        if not (8 <= T <= 90):
            return False
        self.frames = list(range(nfr))
        self.stats = {"pendulums": n, "seconds": round(T, 1)}
        self.finish()
        return True

    def bob(self, k, t):
        th = self.amp * math.cos(TAU * self.freqs[k] * min(t, self.T))
        L = self.lengths[k]
        return self.px + L * math.sin(th), self.py + L * math.cos(th)

    def hud_text(self, i, t):
        left = max(0.0, self.T - t)
        return f"in sync in {left:.0f}s" if left > 0 else "IN SYNC"

    def final_text(self):
        return "IN SYNC!"

    def draw_scene(self, ctx, i, t):
        wall = self.palette["wall"]
        D.glow(ctx, self.px, self.py, 60, wall, 0.5)
        pts = [self.bob(k, t) for k in range(self.n)]
        ctx.set_line_width(2)
        for k, (bx, by) in enumerate(pts):
            c = self.colors[k]
            ctx.set_source_rgba(c[0], c[1], c[2], 0.35)
            ctx.move_to(self.px, self.py)
            ctx.line_to(bx, by)
            ctx.stroke()
        ctx.set_source_rgba(wall[0], wall[1], wall[2], 0.25)
        ctx.set_line_width(3)
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.stroke()
        rb = min(self.W, self.H) * 0.018
        for k, (bx, by) in enumerate(pts):
            D.ball(ctx, bx, by, rb, self.colors[k], glow_alpha=0.3)
        D.ball(ctx, self.px, self.py, rb * 0.7, wall)


# ---------------------------------------------------------------------------
class Plinko(BaseScene):
    """Balls drop through a triangle of pegs and stack up in bins (a live bell curve)."""
    name = "plinko"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        rows = self.rows = int(self.p("rows", 11))
        dx = self.dx = 0.064 * big
        dy = self.dy = 0.044 * big
        y0 = self.y0 = -0.42 * big
        self.pr = pr = 0.0075 * big
        r = self.r = 0.0105 * big
        self.pegs = []  # (x, y)
        self.row_start = []
        for i in range(rows):
            self.row_start.append(len(self.pegs))
            cnt = i + 3
            for j in range(cnt):
                self.pegs.append(((j - (cnt - 1) / 2) * dx, y0 + i * dy))
        last_y = y0 + (rows - 1) * dy
        nb = self.nbins = rows + 1
        self.bin_x0 = -nb / 2 * dx
        self.floor = 0.37 * big
        self.bin_top = last_y + dy * 0.6
        M = int(self.p("balls", int(self.rng.integers(40, 70))) * (1.0 + 0.2 * self.bias))
        M = self.M = max(15, M)
        interval = self.p("interval", 0.42)
        g, e = 1500.0, 0.3
        balls = []  # [x, y, vx, vy, bin or -1, idx]
        counts = [0] * nb
        self.settled = []  # (t, bin, slot, idx)
        self.peg_hits = []
        sub = 8
        h = 1.0 / fps / sub
        t, spawned, landed, done, last_note = 0.0, 0, 0, None, -1.0
        while t < 80:
            for _ in range(sub):
                t += h
                if spawned < M and t >= spawned * interval:
                    balls.append([float(self.rng.uniform(-2, 2)), y0 - dy * 1.4, 0.0, 0.0, -1, spawned])
                    spawned += 1
                keep = []
                for b in balls:
                    b[3] += g * h
                    b[0] += b[2] * h
                    b[1] += b[3] * h
                    if b[4] < 0:
                        row = int(round((b[1] - y0) / dy))
                        for ri in (row - 1, row, row + 1):
                            if 0 <= ri < rows:
                                s0 = self.row_start[ri]
                                cnt = ri + 3
                                j = int(round(b[0] / dx + (cnt - 1) / 2))
                                for jj in (j - 1, j, j + 1):
                                    if 0 <= jj < cnt:
                                        px_, py_ = self.pegs[s0 + jj]
                                        ddx, ddy = b[0] - px_, b[1] - py_
                                        d = math.hypot(ddx, ddy)
                                        if 1e-6 < d < r + pr:
                                            nx, ny = ddx / d, ddy / d
                                            vn = b[2] * nx + b[3] * ny
                                            if vn < 0:
                                                b[2] -= (1 + e) * vn * nx
                                                b[3] -= (1 + e) * vn * ny
                                                b[2] *= 0.6  # keep each hit to roughly one column left or right
                                                if abs(b[2]) < 40:
                                                    b[2] += float(self.rng.choice([-1, 1])) * float(self.rng.uniform(40, 90))
                                                self.peg_hits.append((t, s0 + jj))
                                                if t - last_note > 0.07 and -vn > 120:
                                                    self.note(t, ri, 0.25 + min(0.4, -vn / 2500), px_ / (dx * rows) )
                                                    last_note = t
                                            b[0], b[1] = px_ + nx * (r + pr), py_ + ny * (r + pr)
                        ri = max(0, min(rows - 1, row))
                        lim = (ri + 2) / 2 * dx + dx * 0.5 - r  # stay inside the triangle
                        if abs(b[0]) > lim:
                            b[0] = math.copysign(lim, b[0])
                            b[2] = -0.5 * b[2]
                        if b[1] > self.bin_top:
                            b[4] = max(0, min(nb - 1, int((b[0] - self.bin_x0) // dx)))
                    if b[4] >= 0:
                        bi = b[4]
                        lo_x, hi_x = self.bin_x0 + bi * dx + r, self.bin_x0 + (bi + 1) * dx - r
                        b[0] = min(max(b[0], lo_x), hi_x)
                        b[2] *= 0.9
                        slot = counts[bi]
                        per = max(1, int(dx // (2 * r)))
                        ty = self.floor - r - (slot // per) * 2 * r
                        if b[1] >= ty:
                            counts[bi] += 1
                            landed += 1
                            self.settled.append((t, bi, slot, b[5]))
                            self.events.append({"t": t, "kind": "note", "deg": min(bi, self.dmax), "vel": 0.45,
                                                "pan": (bi / (nb - 1) - 0.5)})
                            self.bursts.append({"t": t, "type": "ripple", "x": self.cx + b[0], "y": self.cy + ty,
                                                "color": self.palette["wall"], "r": 22})
                            if landed == M:
                                done = t
                            continue
                    keep.append(b)
                balls = keep
            self.frames.append((tuple((b[0], b[1], b[5]) for b in balls), landed))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        best = max(range(nb), key=lambda k: counts[k])
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + self.bin_x0 + (best + 0.5) * dx,
                            "y": self.cy + self.floor - 60, "n": 150, "speed": 800,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        self.per = max(1, int(dx // (2 * r)))
        self.stats = {"balls": M, "rows": rows}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{self.frames[i][1]} / {self.M} landed"

    def final_text(self):
        return "ALL IN!"

    def draw_scene(self, ctx, i, t):
        falling, landed = self.frames[i]
        cx, cy, dx, r = self.cx, self.cy, self.dx, self.r
        wall = self.palette["wall"]
        cols = self.palette["balls"]
        lit = {}
        import bisect
        k0 = bisect.bisect_left(self.peg_hits, (t - 0.25, -1))
        for ht, pk in self.peg_hits[k0:]:
            if ht > t:
                break
            lit[pk] = max(lit.get(pk, 0.0), 1 - (t - ht) / 0.25)
        for k, (px_, py_) in enumerate(self.pegs):
            f = lit.get(k, 0.0)
            c = lighten(wall, 0.6 * f)
            ctx.set_source_rgba(c[0], c[1], c[2], 0.75 + 0.25 * f)
            ctx.arc(cx + px_, cy + py_, self.pr * (1 + 0.5 * f), 0, TAU)
            ctx.fill()
        ctx.set_source_rgba(wall[0], wall[1], wall[2], 0.55)
        ctx.set_line_width(3)
        for b in range(self.nbins + 1):
            bx = cx + self.bin_x0 + b * dx
            ctx.move_to(bx, cy + self.bin_top)
            ctx.line_to(bx, cy + self.floor)
        ctx.move_to(cx + self.bin_x0, cy + self.floor)
        ctx.line_to(cx + self.bin_x0 + self.nbins * dx, cy + self.floor)
        ctx.stroke()
        for st, bi, slot, idx in self.settled[:landed]:
            c = cols[idx % len(cols)]
            x = cx + self.bin_x0 + bi * dx + r + (slot % self.per) * 2 * r + (dx - self.per * 2 * r) / 2
            y = cy + self.floor - r - (slot // self.per) * 2 * r
            ctx.set_source_rgba(c[0], c[1], c[2], 1.0)
            ctx.arc(x, y, r * 0.92, 0, TAU)
            ctx.fill()
        for x, y, idx in falling:
            D.ball(ctx, cx + x, cy + y, r, cols[idx % len(cols)], glow_alpha=0.3)


# ---------------------------------------------------------------------------
class StringArt(BaseScene):
    """Every bounce ties a new string from the wall to the ball: string art draws itself."""
    name = "string_art"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.40 * min(W, H)
        target = self.target = max(25, int(self.p("strings", int(self.rng.integers(45, 90))) * (1.0 + 0.18 * self.bias)))
        r = self.r = R * 0.04
        g = self.p("gravity", 1000.0)
        ang = float(self.rng.uniform(0, TAU))
        x, y = float(self.rng.uniform(-0.2, 0.2)) * R, -0.25 * R
        vx, vy = 950 * math.cos(ang), 950 * math.sin(ang) * 0.6
        self.anchors = []  # (t, x, y)
        self.colors = hsv_colors(target, 0.55, 1.0, float(self.rng.uniform(0, 1)))
        sub, t, done = 8, 0.0, None
        h = 1.0 / fps / sub
        while t < 70:
            for _ in range(sub):
                t += h
                vy += g * h
                x += vx * h
                y += vy * h
                d = math.hypot(x, y)
                if d + r >= R and done is None:
                    nx, ny = x / d, y / d
                    vn = vx * nx + vy * ny
                    if vn > 0:
                        vx -= 2 * vn * nx
                        vy -= 2 * vn * ny
                        sp = math.hypot(vx, vy)
                        if sp < 520:
                            vx, vy = vx * 520 / sp, vy * 520 / sp
                        if vn > 60:
                            self.note(t, len(self.anchors), 0.5 + vn / 2200.0, x / R * 0.6)
                            self.anchors.append((t, nx * R, ny * R))
                            self.bursts.append({"t": t, "type": "ripple", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                                "color": self.colors[len(self.anchors) - 1], "r": 34})
                            if len(self.anchors) >= target:
                                done = t
                    x, y = nx * (R - r), ny * (R - r)
            self.frames.append((x, y))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + x, "y": self.cy + y, "n": 170, "speed": 900,
                            "colors": self.colors[::7] + [self.palette["wall"]]})
        self.stats = {"strings": target, "seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{sum(1 for a in self.anchors if a[0] <= t)} strings"

    def final_text(self):
        return "COMPLETE!"

    def draw_scene(self, ctx, i, t):
        x, y = self.frames[min(i, int((self.climax_t or 1e9) * self.fps))]  # stays put once the art is complete
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, R * 1.35, wall, 0.08)
        D.arc_glow(ctx, cx, cy, R + 6, 0, TAU, 6, wall, 0.8)
        ctx.set_line_width(2.2)
        for k, (at, ax, ay) in enumerate(self.anchors):
            if at > t:
                break
            c = self.colors[k]
            ctx.set_source_rgba(c[0], c[1], c[2], 0.55)
            ctx.move_to(cx + ax, cy + ay)
            ctx.line_to(cx + x, cy + y)
            ctx.stroke()
        D.ball(ctx, cx + x, cy + y, self.r, lighten(wall, 0.4))


# ---------------------------------------------------------------------------
class Polyrhythm(BaseScene):
    """Balls bounce in lanes, each a little faster; their rhythms drift apart and land together again."""
    name = "polyrhythm"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        n = self.n = int(self.p("lanes", int(self.rng.integers(8, 15))))
        T = self.T = float(self.p("cycle", float(self.rng.uniform(24, 42)))) * (1.0 + 0.15 * self.bias)
        if not (8 <= T <= 90):
            return False
        K = int(self.rng.integers(10, 17))
        self.periods = [T / (K + k) for k in range(n)]
        self.floor = H * 0.5 + 0.36 * big
        width = min(W * 0.86, big * 1.5)
        self.xs = [W / 2 - width / 2 + width * (k + 0.5) / n for k in range(n)]
        hmax = 0.62 * big
        self.heights = [hmax * (P / self.periods[0]) ** 2 for P in self.periods]
        self.colors = hsv_colors(n, 0.6, 1.0, float(self.rng.uniform(0, 1)))
        self.rb = min(0.022 * big, width / n * 0.3)
        for k, P in enumerate(self.periods):
            m = 1
            while m * P < T - 0.05:
                tt = m * P
                self.events.append({"t": tt, "kind": "note", "deg": min(k, self.dmax), "vel": 0.42,
                                    "pan": (k / max(n - 1, 1) - 0.5) * 0.8})
                self.bursts.append({"t": tt, "type": "ripple", "x": self.xs[k], "y": self.floor, "color": self.colors[k], "r": 30})
                m += 1
        self.climax_t = T
        self.finale_audio(T)
        self.bursts.append({"t": T, "type": "burst", "x": W / 2, "y": self.floor - 40, "n": 170, "speed": 900, "colors": self.colors})
        self.frames = list(range(int((T + HOLD_SECONDS) * fps)))
        self.stats = {"lanes": n, "seconds": round(T, 1)}
        self.finish()
        return True

    def height(self, k, t):
        t = min(t, self.T)
        ph = (t / self.periods[k]) % 1.0
        return self.heights[k] * 4 * ph * (1 - ph)

    def hud_text(self, i, t):
        left = max(0.0, self.T - t)
        return f"in sync in {left:.0f}s" if left > 0 else "IN SYNC"

    def final_text(self):
        return "IN SYNC!"

    def draw_scene(self, ctx, i, t):
        wall = self.palette["wall"]
        x0, x1 = self.xs[0] - self.rb * 3, self.xs[-1] + self.rb * 3
        for w, a in ((14, 0.08), (8, 0.15), (4, 1.0)):
            ctx.set_source_rgba(wall[0], wall[1], wall[2], a)
            ctx.set_line_width(w)
            ctx.move_to(x0, self.floor + self.rb)
            ctx.line_to(x1, self.floor + self.rb)
            ctx.stroke()
        for k in range(self.n):
            c = self.colors[k]
            ph = (min(t, self.T) / self.periods[k]) % 1.0
            near = min(ph, 1 - ph) * self.periods[k]
            flash = max(0.0, 1 - near / 0.12) if t > 0.1 else 0.0
            ctx.set_source_rgba(c[0], c[1], c[2], 0.10 + 0.25 * flash)
            ctx.set_line_width(2)
            ctx.move_to(self.xs[k], self.floor)
            ctx.line_to(self.xs[k], self.floor - self.heights[k])
            ctx.stroke()
            D.ball(ctx, self.xs[k], self.floor - self.height(k, t), self.rb * (1 + 0.25 * flash), lighten(c, 0.4 * flash), glow_alpha=0.3)


# ---------------------------------------------------------------------------
class PolygonCountdown(BaseScene):
    """A ball in a spinning polygon; every few bounces it loses a side until the triangle shatters."""
    name = "polygon_countdown"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.39 * big
        S0 = self.S0 = int(self.p("sides", int(self.rng.integers(6, 10))))
        B = max(3, int(self.p("bounces_per_side", int(self.rng.integers(9, 15))) * (1.0 + 0.2 * self.bias)))
        self.B = B
        r = self.r = 0.03 * big
        g = self.p("gravity", 900.0)
        om = float(self.rng.choice([-1, 1])) * float(self.rng.uniform(0.25, 0.55))
        rot = float(self.rng.uniform(0, TAU))
        x, y = 0.0, -0.1 * R
        ang = float(self.rng.uniform(0, TAU))
        vx, vy = 800 * math.cos(ang), 800 * math.sin(ang)
        S, hits, t, done = S0, 0, 0.0, None
        self.edge_hits = []  # (t, side index, sides at the time)
        self.side_t = []      # times a side was lost
        sub = 8
        h = 1.0 / fps / sub
        while t < 70:
            for _ in range(sub):
                t += h
                rot += om * h
                if done is not None:
                    continue
                vy += g * h
                x += vx * h
                y += vy * h
                A = R * math.cos(math.pi / S)
                for e in range(S):
                    a = rot + TAU * (e + 0.5) / S
                    nx, ny = math.cos(a), math.sin(a)
                    dp = x * nx + y * ny
                    if dp + r >= A:
                        x -= (dp + r - A) * nx
                        y -= (dp + r - A) * ny
                        vn = vx * nx + vy * ny
                        if vn > 0:
                            vx -= 2 * vn * nx
                            vy -= 2 * vn * ny
                            sp = math.hypot(vx, vy)
                            if sp < 560:
                                vx, vy = vx * 560 / sp, vy * 560 / sp
                            if vn > 60:
                                hits += 1
                                self.edge_hits.append((t, e, S))
                                self.note(t, hits - 1, 0.5 + vn / 2200.0, nx * 0.6)
                                self.bursts.append({"t": t, "type": "ripple", "x": self.cx + x + nx * r, "y": self.cy + y + ny * r,
                                                    "color": self.palette["wall"], "r": 40})
                                if hits % B == 0:
                                    if S == 3:
                                        done = t
                                    else:
                                        S -= 1
                                        self.side_t.append(t)
                                        self.events.append({"t": t, "kind": "chime", "deg": 2 * (S0 - S), "vel": 0.9, "pan": 0.0})
                                        self.bursts.append({"t": t, "type": "burst", "x": self.cx + x, "y": self.cy + y,
                                                            "n": 50, "speed": 450, "colors": self.palette["balls"]})
                        break
            self.frames.append((x, y, rot, S if done is None else 0))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx, "y": self.cy, "n": 220, "speed": 1000,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        self.stats = {"sides": S0, "bounces": hits}
        self.finish()
        return True

    def hud_text(self, i, t):
        S = self.frames[i][3]
        return f"{S} sides" if S else "SHATTERED"

    def final_text(self):
        return "SHATTERED!"

    def draw_scene(self, ctx, i, t):
        x, y, rot, S = self.frames[i]
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        cols = self.palette["balls"]
        if S:
            col = lerp_c(cols[0], cols[1], (self.S0 - S) / max(self.S0 - 3, 1))
            last = [h0 for h0 in self.side_t if 0 <= t - h0 < 0.3]
            if last:
                col = lighten(col, 0.6 * (1 - (t - last[-1]) / 0.3))
            D.glow(ctx, cx, cy, R * 1.3, col, 0.08)
            pts = [(cx + R * math.cos(rot + TAU * v / S), cy + R * math.sin(rot + TAU * v / S)) for v in range(S)]
            for w, a in ((24, 0.07), (14, 0.13), (7, 1.0)):
                ctx.set_source_rgba(col[0], col[1], col[2], a)
                ctx.set_line_width(w)
                ctx.move_to(*pts[0])
                for q in pts[1:]:
                    ctx.line_to(*q)
                ctx.close_path()
                ctx.stroke()
            for ht, e, s_ in self.edge_hits[-6:]:
                age = t - ht
                if 0 <= age < 0.35 and s_ == S:
                    p0, p1 = pts[e], pts[(e + 1) % S]
                    c2 = lighten(col, 0.7)
                    ctx.set_source_rgba(c2[0], c2[1], c2[2], 1 - age / 0.35)
                    ctx.set_line_width(12)
                    ctx.move_to(*p0)
                    ctx.line_to(*p1)
                    ctx.stroke()
        bc = cols[2 % len(cols)]
        for kk in range(1, 10):
            j = max(0, i - kk * 2)
            ctx.set_source_rgba(bc[0], bc[1], bc[2], 0.16 * (1 - kk / 10))
            ctx.arc(cx + self.frames[j][0], cy + self.frames[j][1], max(self.r * (1 - kk / 14), 1), 0, TAU)
            ctx.fill()
        D.ball(ctx, cx + x, cy + y, self.r, bc)


# ---------------------------------------------------------------------------
class DotEater(BaseScene):
    """A hungry ball hunts dots in a circle and grows with every one it eats."""
    name = "dot_eater"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.40 * big
        N = self.N = max(15, int(self.p("dots", int(self.rng.integers(70, 110))) * (1.0 + 0.18 * self.bias)))
        self.dr = dr = 0.011 * big
        self.r0 = r = 0.025 * big
        self.growth = (0.085 * big - r) / N
        dots = []
        while len(dots) < N:
            q = self.rng.uniform(-1, 1, 2) * R * 0.9
            if 0.12 * R < math.hypot(*q) < 0.9 * R:
                dots.append((float(q[0]), float(q[1])))
        self.dots = dots
        self.eaten_t = [None] * N
        cols = self.palette["balls"]
        self.dot_col = [cols[k % len(cols)] for k in range(N)]
        speed = self.p("speed", 300.0)
        turn = self.p("turn", 1.6)
        x, y = 0.0, 0.0
        a = float(self.rng.uniform(0, TAU))
        sub, t, done, eaten, last_eat = 8, 0.0, None, 0, 0.0
        h = 1.0 / fps / sub
        while t < 70:
            for _ in range(sub):
                t += h
                if done is not None:
                    continue
                best, bd = None, 1e18
                for k, (qx, qy) in enumerate(dots):
                    if self.eaten_t[k] is None:
                        dd = (qx - x) ** 2 + (qy - y) ** 2
                        if dd < bd:
                            best, bd = k, dd
                if best is not None:
                    want = math.atan2(dots[best][1] - y, dots[best][0] - x)
                    diff = wrap_angle(want - a)
                    tr = turn * (1 + 2.0 * (t - last_eat))  # hungrier = sharper turns, so it never orbits a dot forever
                    a += max(-tr * h, min(tr * h, diff))
                x += speed * math.cos(a) * h
                y += speed * math.sin(a) * h
                d = math.hypot(x, y)
                if d + r >= R:
                    nx, ny = x / d, y / d
                    vx, vy = math.cos(a), math.sin(a)
                    vn = vx * nx + vy * ny
                    if vn > 0:
                        a = math.atan2(vy - 2 * vn * ny, vx - 2 * vn * nx)
                        self.bursts.append({"t": t, "type": "ripple", "x": self.cx + nx * R, "y": self.cy + ny * R,
                                            "color": self.palette["wall"], "r": 30})
                    x, y = nx * (R - r), ny * (R - r)
                if best is not None and bd < (r + dr) ** 2:
                    self.eaten_t[best] = t
                    last_eat = t
                    eaten += 1
                    r += self.growth
                    self.note(t, eaten - 1, 0.7, x / R * 0.6)
                    self.bursts.append({"t": t, "type": "burst", "x": self.cx + dots[best][0], "y": self.cy + dots[best][1],
                                        "n": 14, "speed": 260, "colors": [self.dot_col[best]]})
                    if eaten == N:
                        done = t
            self.frames.append((x, y, r, eaten))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx + x, "y": self.cy + y, "n": 170, "speed": 900,
                            "colors": cols + [self.palette["wall"]]})
        self.stats = {"dots": N, "seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        left = self.N - self.frames[i][3]
        return f"{left} dot{'s' if left != 1 else ''} left" if left else "ALL EATEN"

    def final_text(self):
        return "ALL EATEN!"

    def draw_scene(self, ctx, i, t):
        x, y, r, _ = self.frames[i]
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        D.glow(ctx, cx, cy, R * 1.35, wall, 0.08)
        D.arc_glow(ctx, cx, cy, R + 6, 0, TAU, 7, wall, 0.85)
        pulse = 1 + 0.15 * math.sin(t * 5)
        for k, (qx, qy) in enumerate(self.dots):
            et = self.eaten_t[k]
            if et is not None and et <= t:
                continue
            c = self.dot_col[k]
            ctx.set_source_rgba(c[0], c[1], c[2], 1.0)
            ctx.arc(cx + qx, cy + qy, self.dr * pulse, 0, TAU)
            ctx.fill()
        D.ball(ctx, cx + x, cy + y, r, lighten(wall, 0.35))


# ---------------------------------------------------------------------------
class LaserStar(BaseScene):
    """A laser reflects around a circle; its path closes into a glowing star."""
    name = "laser_star"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.40 * min(W, H)
        q = max(15, int(self.p("points", int(self.rng.integers(55, 95))) * (1.0 + 0.18 * self.bias)))
        ps = [k for k in range(int(q * 0.30), int(q * 0.48) + 1) if math.gcd(k, q) == 1]
        if not ps:
            return False
        pstep = int(self.rng.choice(ps))
        self.q = q
        self.step = TAU * pstep / q
        self.theta0 = float(self.rng.uniform(0, TAU))
        self.dt = float(self.p("hop", 0.42))
        self.colors = hsv_colors(q, 0.6, 1.0, float(self.rng.uniform(0, 1)))
        for k in range(1, q + 1):
            t = k * self.dt
            px, py = self.pt(k)
            if k < q:
                self.note(t, k - 1, 0.6, (px - self.cx) / R * 0.6)
                self.bursts.append({"t": t, "type": "ripple", "x": px, "y": py, "color": self.colors[k % q], "r": 30})
        T = q * self.dt
        self.climax_t = T
        self.finale_audio(T)
        self.bursts.append({"t": T, "type": "burst", "x": self.cx, "y": self.cy, "n": 200, "speed": 950, "colors": self.colors[::6]})
        self.frames = list(range(int((T + HOLD_SECONDS) * fps)))
        self.stats = {"points": q, "seconds": round(T, 1)}
        self.finish()
        return True

    def pt(self, k):
        a = self.theta0 + k * self.step
        return self.cx + self.R * math.cos(a), self.cy + self.R * math.sin(a)

    def hud_text(self, i, t):
        k = min(self.q, int(t / self.dt))
        return f"{k} / {self.q} reflections"

    def final_text(self):
        return "STAR!"

    def draw_scene(self, ctx, i, t):
        wall = self.palette["wall"]
        D.glow(ctx, self.cx, self.cy, self.R * 1.3, wall, 0.07)
        D.arc_glow(ctx, self.cx, self.cy, self.R + 6, 0, TAU, 5, wall, 0.7)
        k_done = min(self.q, int(t / self.dt))
        ctx.set_line_width(2.4)
        for k in range(k_done):
            c = self.colors[k]
            ctx.set_source_rgba(c[0], c[1], c[2], 0.6)
            ctx.move_to(*self.pt(k))
            ctx.line_to(*self.pt(k + 1))
            ctx.stroke()
        if k_done < self.q:
            f = (t - k_done * self.dt) / self.dt
            (x0, y0), (x1, y1) = self.pt(k_done), self.pt(k_done + 1)
            hx, hy = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
            c = self.colors[k_done]
            for w, a in ((14, 0.12), (7, 0.3), (3, 1.0)):
                ctx.set_source_rgba(c[0], c[1], c[2], a)
                ctx.set_line_width(w)
                ctx.move_to(x0, y0)
                ctx.line_to(hx, hy)
                ctx.stroke()
            D.ball(ctx, hx, hy, 9, lighten(c, 0.6), glow_alpha=0.6)


# ---------------------------------------------------------------------------
class Lissajous(BaseScene):
    """A glowing pen traces a Lissajous figure; it closes the loop exactly on the final chord."""
    name = "lissajous"
    RATIOS = [(3, 2), (5, 4), (3, 4), (5, 6), (7, 6), (4, 5), (5, 3), (7, 4), (2, 5), (7, 5)]

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        self.A = 0.42 * big * (1.25 if W > H else 1.0)
        self.B = 0.38 * big
        a, b = self.RATIOS[int(self.rng.integers(0, len(self.RATIOS)))]
        self.a, self.b = a, b
        self.delta = math.pi / (2 * b)
        T = self.T = float(self.p("cycle", float(self.rng.uniform(26, 42)))) * (1.0 + 0.15 * self.bias)
        if not (8 <= T <= 90):
            return False
        self.colors = hsv_colors(64, 0.6, 1.0, float(self.rng.uniform(0, 1)))
        times = []
        for freq, ph, kind in ((a, self.delta, "x"), (b, 0.0, "y")):
            for m in range(0, 4 * freq + 2):  # zero crossings and extremes: phase = m * pi/2
                tau = (m * math.pi / 2 - ph) / freq
                if 0 < tau < TAU - 1e-6:
                    times.append((tau / TAU * T, kind))
        times.sort()
        for n_, (tt, kind) in enumerate(times):
            x, y = self.pos(tt)
            self.note(tt, n_, 0.5, (x - self.cx) / self.A * 0.7)
            self.bursts.append({"t": tt, "type": "ripple", "x": x, "y": y, "color": self.col(tt), "r": 26})
        self.climax_t = T
        self.finale_audio(T)
        self.bursts.append({"t": T, "type": "burst", "x": self.pos(T)[0], "y": self.pos(T)[1], "n": 180, "speed": 900,
                            "colors": self.colors[::8]})
        self.frames = list(range(int((T + HOLD_SECONDS) * fps)))
        self.stats = {"ratio": f"{a}:{b}", "seconds": round(T, 1)}
        self.finish()
        return True

    def pos(self, t):
        tau = TAU * min(t, self.T) / self.T
        return self.cx + self.A * math.sin(self.a * tau + self.delta), self.cy + self.B * math.sin(self.b * tau)

    def col(self, t):
        return self.colors[int(min(t, self.T) / self.T * 63)]

    def hud_text(self, i, t):
        return f"{self.a}:{self.b}  -  {min(100, int(100 * t / self.T))}%"

    def final_text(self):
        return "CLOSED!"

    def draw_scene(self, ctx, i, t):
        steps = max(2, int(min(t, self.T) / self.T * 900))
        ctx.set_line_width(4)
        prev = self.pos(0)
        seg = 30
        for s0 in range(0, steps, seg):
            tt0 = s0 / 900 * self.T
            c = self.col(tt0)
            ctx.set_source_rgba(c[0], c[1], c[2], 0.85)
            ctx.move_to(*prev)
            for s_ in range(s0 + 1, min(steps, s0 + seg) + 1):
                prev = self.pos(s_ / 900 * self.T)
                ctx.line_to(*prev)
            ctx.stroke()
        x, y = self.pos(t)
        D.ball(ctx, x, y, 13, lighten(self.col(t), 0.5), glow_alpha=0.6)


# ---------------------------------------------------------------------------
class PaintFill(BaseScene):
    """Coloured balls bounce in a grid and paint every cell they touch until the canvas is full."""
    name = "paint_fill"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        hw = self.hw = 0.38 * big
        n = self.n = max(8, min(30, int(self.p("grid", int(self.rng.integers(18, 25))) + 2 * self.bias)))
        cs = self.cs = 2 * hw / n
        k = int(self.rng.integers(2, 4))
        cols = self.palette["balls"]
        self.ball_cols = [cols[j % len(cols)] for j in range(k)]
        r = self.r = cs * 0.45
        speed = self.p("speed", 600.0)
        balls = []
        for j in range(k):
            a = float(self.rng.uniform(0, TAU))
            balls.append([float(self.rng.uniform(-0.5, 0.5)) * hw, float(self.rng.uniform(-0.5, 0.5)) * hw,
                          speed * math.cos(a), speed * math.sin(a)])
        owner = [-1] * (n * n)
        self.paints = []  # (t, cell, ball)
        painted, total = 0, n * n
        sub, t, done, last_note = 8, 0.0, None, -1.0
        h = 1.0 / fps / sub
        while t < 70:
            for _ in range(sub):
                t += h
                if done is not None:
                    continue
                for j, b in enumerate(balls):
                    if painted > total * 0.85:  # endgame: steer gently toward the nearest bare cell
                        best, bd = None, 1e18
                        for c_ in range(total):
                            if owner[c_] < 0:
                                qx = -hw + (c_ % n + 0.5) * cs
                                qy = -hw + (c_ // n + 0.5) * cs
                                dd = (qx - b[0]) ** 2 + (qy - b[1]) ** 2
                                if dd < bd:
                                    best, bd = (qx, qy), dd
                        if best:
                            a0 = math.atan2(b[3], b[2])
                            want = math.atan2(best[1] - b[1], best[0] - b[0])
                            a0 += max(-4 * h, min(4 * h, wrap_angle(want - a0)))
                            b[2], b[3] = speed * math.cos(a0), speed * math.sin(a0)
                    b[0] += b[2] * h
                    b[1] += b[3] * h
                    hit = False
                    if b[0] - r < -hw and b[2] < 0:
                        b[2], hit = -b[2], True
                    if b[0] + r > hw and b[2] > 0:
                        b[2], hit = -b[2], True
                    if b[1] - r < -hw and b[3] < 0:
                        b[3], hit = -b[3], True
                    if b[1] + r > hw and b[3] > 0:
                        b[3], hit = -b[3], True
                    if hit:
                        a0 = math.atan2(b[3], b[2]) + float(self.rng.uniform(-0.12, 0.12))
                        b[2], b[3] = speed * math.cos(a0), speed * math.sin(a0)
                    ci = min(n - 1, max(0, int((b[0] + hw) // cs)))
                    cj = min(n - 1, max(0, int((b[1] + hw) // cs)))
                    c_ = cj * n + ci
                    if owner[c_] != j:
                        if owner[c_] < 0:
                            painted += 1
                            if t - last_note > 0.06:
                                self.note(t, painted, 0.4, b[0] / hw * 0.6)
                                last_note = t
                            if painted == total:
                                done = t
                        owner[c_] = j
                        self.paints.append((t, c_, j))
            self.frames.append((tuple((b[0], b[1]) for b in balls), len(self.paints), painted))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx, "y": self.cy, "n": 200, "speed": 950,
                            "colors": self.ball_cols + [self.palette["wall"]]})
        self.total = total
        self.stats = {"cells": total, "seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{int(100 * self.frames[i][2] / self.total)}% painted"

    def final_text(self):
        return "PAINTED!"

    def draw_scene(self, ctx, i, t):
        balls, npaint, _ = self.frames[i]
        cx, cy, hw, cs, n = self.cx, self.cy, self.hw, self.cs, self.n
        wall = self.palette["wall"]
        if not hasattr(self, "_own") or self._pi > npaint:
            self._own, self._pi = [-1] * (n * n), 0
        for tt, c_, j in self.paints[self._pi:npaint]:
            self._own[c_] = j
        self._pi = npaint
        for c_, j in enumerate(self._own):
            if j >= 0:
                c = self.ball_cols[j]
                ctx.set_source_rgba(c[0], c[1], c[2], 0.55)
                ctx.rectangle(cx - hw + (c_ % n) * cs + 1, cy - hw + (c_ // n) * cs + 1, cs - 2, cs - 2)
                ctx.fill()
        for w, a in ((20, 0.07), (11, 0.13), (5, 1.0)):
            ctx.set_source_rgba(wall[0], wall[1], wall[2], a)
            ctx.set_line_width(w)
            ctx.rectangle(cx - hw - 3, cy - hw - 3, 2 * hw + 6, 2 * hw + 6)
            ctx.stroke()
        for j, (x, y) in enumerate(balls):
            D.ball(ctx, cx + x, cy + y, self.r, lighten(self.ball_cols[j], 0.25))


# ---------------------------------------------------------------------------
class EscapeSplit(BaseScene):
    """Balls bounce inside a ring with a spinning gap; every ball that escapes releases two more."""
    name = "escape_split"

    def simulate(self) -> bool:
        W, H, fps = self.W, self.H, self.fps
        big = min(W, H)
        self.cx, self.cy = W / 2, H * 0.5
        R = self.R = 0.36 * big
        target = self.target = max(15, int(self.p("escapes", int(self.rng.integers(35, 70))) * (1.0 + 0.2 * self.bias)))
        gap = self.gap = float(self.p("gap", 0.6))
        om = float(self.rng.choice([-1, 1])) * float(self.rng.uniform(0.6, 1.1))
        rot = float(self.rng.uniform(0, TAU))
        rb = self.rb = 0.014 * big
        g = 500.0
        pos = np.zeros((1, 2))
        a = float(self.rng.uniform(0, TAU))
        vel = np.array([[520 * math.cos(a), 520 * math.sin(a)]])
        out_p = np.zeros((0, 2))
        out_v = np.zeros((0, 2))
        out_c = []
        cid = [0]
        nid = 1
        escaped, t, done = 0, 0.0, None
        sub = 6
        h = 1.0 / fps / sub
        far = max(W, H)
        while t < 70:
            for _ in range(sub):
                t += h
                rot += om * h
                if len(out_p):
                    out_v[:, 1] += g * h
                    out_p += out_v * h
                if done is not None or not len(pos):
                    continue
                vel[:, 1] += g * h
                pos += vel * h
                d = np.hypot(pos[:, 0], pos[:, 1])
                m = np.nonzero(d + rb >= R)[0]
                if len(m):
                    esc = []
                    for i in m:
                        nx, ny = pos[i] / d[i]
                        if vel[i, 0] * nx + vel[i, 1] * ny <= 0:
                            continue
                        ang = wrap_angle(math.atan2(ny, nx) - rot)
                        if abs(ang) < gap / 2:
                            esc.append(i)
                        else:
                            vn = vel[i, 0] * nx + vel[i, 1] * ny
                            vel[i] -= 2 * vn * np.array([nx, ny])
                            pos[i] = np.array([nx, ny]) * (R - rb)
                            sp = math.hypot(*vel[i])
                            if sp < 420:
                                vel[i] *= 420 / sp
                    if esc:
                        for i in esc:
                            escaped += 1
                            self.note(t, escaped - 1, 0.55, pos[i, 0] / R * 0.6)
                            self.bursts.append({"t": t, "type": "ripple", "x": self.cx + pos[i, 0], "y": self.cy + pos[i, 1],
                                                "color": self.palette["wall"], "r": 36})
                            if escaped >= target and done is None:
                                done = t
                        out_p = np.vstack([out_p, pos[esc]])
                        out_v = np.vstack([out_v, vel[esc]])
                        out_c += [cid[i] for i in esc]
                        keep = [i for i in range(len(pos)) if i not in set(esc)]
                        pos, vel = pos[keep], vel[keep]
                        cid = [cid[i] for i in keep]
                        if done is None:
                            for _e in range(2 * len(esc)):
                                a = float(self.rng.uniform(0, TAU))
                                sp = float(self.rng.uniform(420, 620))
                                pos = np.vstack([pos, [[float(self.rng.uniform(-8, 8)), float(self.rng.uniform(-8, 8))]]])
                                vel = np.vstack([vel, [[sp * math.cos(a), sp * math.sin(a)]]])
                                cid.append(nid)
                                nid += 1
            if len(out_p):
                vis = (np.abs(out_p[:, 0]) < far) & (np.abs(out_p[:, 1]) < far)
                out_p, out_v = out_p[vis], out_v[vis]
                out_c = [c for c, v in zip(out_c, vis) if v]
            self.frames.append((rot, pos.astype(np.float32).copy(), tuple(cid), out_p.astype(np.float32).copy(),
                                tuple(out_c), escaped))
            if done is not None and t - done >= HOLD_SECONDS:
                break
        if done is None:
            return False
        self.climax_t = done
        self.finale_audio(done)
        self.bursts.append({"t": done, "type": "burst", "x": self.cx, "y": self.cy, "n": 200, "speed": 950,
                            "colors": self.palette["balls"] + [self.palette["wall"]]})
        self.stats = {"escapes": target, "seconds": round(done, 1)}
        self.finish()
        return True

    def hud_text(self, i, t):
        return f"{min(self.frames[i][5], self.target)} / {self.target} escaped"

    def final_text(self):
        return "ESCAPED!"

    def draw_scene(self, ctx, i, t):
        rot, pos, cid, opos, oc, _ = self.frames[i]
        cx, cy, R = self.cx, self.cy, self.R
        wall = self.palette["wall"]
        cols = self.palette["balls"]
        D.glow(ctx, cx, cy, R * 1.3, wall, 0.08)
        D.arc_glow(ctx, cx, cy, R + 6, rot + self.gap / 2, rot + TAU - self.gap / 2, 8, wall, 0.95)
        for k, (x, y) in enumerate(opos):
            c = cols[oc[k] % len(cols)]
            ctx.set_source_rgba(c[0], c[1], c[2], 0.5)
            ctx.arc(cx + float(x), cy + float(y), self.rb, 0, TAU)
            ctx.fill()
        for k, (x, y) in enumerate(pos):
            c = cols[cid[k] % len(cols)]
            ctx.set_source_rgba(c[0], c[1], c[2], 1.0)
            ctx.arc(cx + float(x), cy + float(y), self.rb, 0, TAU)
            ctx.fill()


from .scenes_balls import BALL_SCENES  # noqa: E402  (these modules need BaseScene, so they load last)
from .scenes_matter import MATTER_SCENES  # noqa: E402

SCENES = {c.name: c for c in (GrowBall, RingEscape, BattleRoyale, BallMultiply, BrickBreak, PendulumWave, Plinko,
                                      StringArt, Polyrhythm, PolygonCountdown, DotEater,
                                      LaserStar, Lissajous, PaintFill, EscapeSplit, *BALL_SCENES, *MATTER_SCENES)}
