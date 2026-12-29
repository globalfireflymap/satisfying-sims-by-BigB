"""Rigid-body simulation (pymunk). Records the pose of every loose piece for every frame."""
from __future__ import annotations

import math

import numpy as np

from . import story as S

STEPS = 5
METRE = 75.0                       # px per metre, so 9.81 m/s2 looks weighty but not slow
GRAVITY = 9.81 * METRE
BIG, SMALL, SOLID = 1, 2, 4        # collision categories
MAX_DEBRIS = 60


def area(q):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1]))) / 2


def screen(corners):
    return [(S.CX + x, S.GROUND - h) for x, h in corners]


class World:
    def __init__(self, fps=60, seed=11):
        import pymunk
        self.pm, self.fps = pymunk, fps
        self.rng = np.random.default_rng(seed)
        self.sp = sp = pymunk.Space(threaded=False)
        sp.gravity = (0, GRAVITY)
        sp.damping = 0.95
        sp.iterations = 25
        sp.collision_slop = 0.3
        for a, b in (((-400, S.GROUND + 40), (2300, S.GROUND + 40)),):
            self._static(pymunk.Segment(sp.static_body, a, b, 40))
        for x in (-10, 1655):      # keeps every piece inside the picture and off the crane
            self._static(pymunk.Segment(sp.static_body, (x, -500), (x, 1100), 20))
        self.objects, self.live = [], {}     # everything recorded / bodies now moving
        self.sounds, self.dust = [], []
        self.t, self.frame = 0.0, 0
        self.to_break, self.debris = {}, 0
        self.rope, self.hook_body = None, None
        self.hooks, self.legs = [], []
        self.standing = {}
        for k, sec in enumerate(S.SECTIONS):  # standing sections are fixed until their pull
            shapes = []
            for part in sec["parts"]:
                for _, c in part:
                    s = pymunk.Poly(sp.static_body, screen(c), radius=-0.0)
                    self._static(s)
                    shapes.append(s)
            self.standing[k] = shapes
        sp.on_collision(1, None, post_solve=self._hit)

    def _static(self, s):
        s.friction, s.elasticity = 0.7, 0.5
        s.filter = self.pm.ShapeFilter(categories=SOLID)
        self.sp.add(s)

    # -- making and breaking pieces --------------------------------------------
    def add(self, panels, pose=(0, 0, 0), vel=(0, 0), spin=0.0, small=False, split=0, level=0):
        """panels: [(kind, screen corners at rest)]. pose moves that rest shape: x, y shift and turn."""
        pm = self.pm
        areas = [area(q) for _, q in panels]
        cx = sum(a * sum(p[0] for p in q) / 4 for a, (_, q) in zip(areas, panels)) / sum(areas)
        cy = sum(a * sum(p[1] for p in q) / 4 for a, (_, q) in zip(areas, panels)) / sum(areas)
        local = [(kind, [(x - cx, y - cy) for x, y in q]) for kind, q in panels]
        body = pm.Body()
        shapes = []
        for (_, q), a in zip(local, areas):
            mx, my = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            s = pm.Poly(body, [(mx + (x - mx) * 0.96, my + (y - my) * 0.96) for x, y in q], radius=0.8)
            s.mass = max(a, 40) * 0.01
            s.friction, s.elasticity = 0.6, 0.5       # x ground 0.5 -> 0.25 restitution
            s.collision_type = 1
            s.filter = pm.ShapeFilter(categories=SMALL, mask=SOLID | BIG) if small else \
                pm.ShapeFilter(categories=BIG, mask=SOLID | BIG | SMALL)
            shapes.append(s)
        body.position = (cx + pose[0], cy + pose[1])
        body.angle = pose[2]
        body.velocity, body.angular_velocity = vel, spin
        self.sp.add(body, *shapes)
        o = dict(panels=local, f0=self.frame, poses=[], small=small)
        self.objects.append(o)
        self.live[body] = dict(o=o, split=split, level=level, last=-9.0, born=self.t, small=small, mass=body.mass, speed=math.hypot(*vel))
        return body

    def scrap(self, x, y, vx, vy, n=1):
        """Small loose bits: bars, plates, bolts."""
        for _ in range(n):
            if self.debris >= MAX_DEBRIS:
                return
            self.debris += 1
            r = self.rng
            w, h = [(r.uniform(16, 34), 5), (r.uniform(9, 14), r.uniform(8, 12)), (7, 7)][int(r.integers(0, 3))]
            q = [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]
            self.add([("scrap", q)], (0, 0, 0), (vx + r.uniform(-90, 90), vy + r.uniform(-120, 30)),
                     r.uniform(-9, 9), small=True)

    def shatter(self, body, info):
        """Swap a landed part for its panels, keeping each one's own velocity."""
        o, n = info["o"], info["split"]
        self.remove(body)
        for i in range(0, len(o["panels"]), n):
            group = o["panels"][i:i + n]
            mx = sum(p[0] for _, q in group for p in q) / (4 * len(group))
            my = sum(p[1] for _, q in group for p in q) / (4 * len(group))
            c, s = math.cos(body.angle), math.sin(body.angle)
            at = (body.position.x + mx * c - my * s, body.position.y + mx * s + my * c)
            v = body.velocity_at_local_point((mx, my))
            near = [(kind, [(x - mx, y - my) for x, y in q]) for kind, q in group]
            b = self.add(near, (0, 0, 0), (v.x + self.rng.uniform(-70, 70), v.y * 0.8 - self.rng.uniform(10, 90)),
                         body.angular_velocity + self.rng.uniform(-1.6, 1.6), level=info["level"] + 1)
            # near is centred on (mx, my) but add() recentres by area: move by the rotated difference
            dx, dy = b.position
            b.angle = body.angle
            b.position = (at[0] + dx * c - dy * s, at[1] + dx * s + dy * c)

    def remove(self, body):
        self.live.pop(body)
        self.sp.remove(body, *body.shapes)

    # -- contacts --------------------------------------------------------------
    def _hit(self, arb, space, data):
        j = arb.total_impulse.length
        for s in arb.shapes:
            info = self.live.get(s.body)
            if info is None:
                continue
            dv = j / info["mass"]
            if info["speed"] < 60 or dv < 60 or self.t - info["last"] < 0.12 or self.t - info["born"] < 0.12:
                continue
            info["last"] = self.t
            pts = arb.contact_point_set.points
            x, y = pts[0].point_a if pts else s.body.position
            size = info["mass"]
            self.sounds.append(dict(kind="clink" if info["small"] else "hit", t=self.t, x=float(x),
                                    power=float(min(dv / 500, 1.3)), mass=float(size)))
            # lands on the ground or on the pile, not while it is still scraping the tower
            floor = y > S.GROUND - 170 and not self.rope and self.t - info["born"] > 0.5 or y > S.GROUND - 25
            if not info["small"] and dv > 110 and floor:
                self.dust.append((self.t, float(x), float(min(1.0, dv / 600) * min(1.0, math.sqrt(size / 90)))))
            if info["split"] and dv > 110 and floor:
                self.to_break[s.body] = (float(x), float(y))

    # -- the crane ----------------------------------------------------------------
    def free_section(self, p):
        """The metal gives: this section stops being part of the tower."""
        k, t = p["k"], self.t
        sec = S.SECTIONS[k]
        self.sp.remove(*self.standing.pop(k))
        px, py, ang = S.standing_pose(t, sec["h0"])
        hooked = None
        for i, part in enumerate(sec["parts"]):
            body = self.add([(kind, screen(c)) for kind, c in part], split=sec["split"])
            c, s = math.cos(ang), math.sin(ang)
            rx, ry = body.position.x - S.CX, body.position.y - (S.GROUND - sec["h0"])
            body.position = (px + rx * c - ry * s, S.GROUND - sec["h0"] + rx * s + ry * c)
            body.angle = ang
            hooked = body
            if k == 7 and i < 4:   # the legs buckle as the deck is torn off them
                side = p["side"]
                body.angular_velocity = side * (2.6 if i < 2 else 1.7) + self.rng.uniform(-.3, .3)
                body.velocity = (side * (90 if i < 2 else 130), -60)
                self.legs.append((t + 0.35 + 0.22 * i, body))
        self.hook_body = hooked
        hx, hy = S.CX, S.GROUND - sec["h1"] + 6
        rx, ry = hx - S.CX, hy - (S.GROUND - sec["h0"])
        c, s = math.cos(ang), math.sin(ang)
        self.anchor = hooked.world_to_local((px + rx * c - ry * s, S.GROUND - sec["h0"] + rx * s + ry * c))
        tx = S.trolley(t)
        at = hooked.local_to_world(self.anchor)
        self.len0 = math.hypot(at.x - tx, at.y - S.JIB_Y)
        self.car = self.pm.Body(body_type=self.pm.Body.KINEMATIC)
        self.car.position = (tx, S.JIB_Y)
        self.rope = self.pm.SlideJoint(self.car, hooked, (0, 0), self.anchor, 0, self.len0)
        self.sp.add(self.car, self.rope)
        self.scrap(px, S.GROUND - sec["h0"], 0, 0, 2 if k < 6 else 5)

    def hook_at(self, p):
        """Hook position when it is not holding a loose section."""
        t, k = self.t, p["k"]
        sec = S.SECTIONS[k]
        tx = S.trolley(t)
        px, _, ang = S.standing_pose(t, sec["h0"])
        height = sec["h1"] - 6 - sec["h0"]
        ax, ay = px + height * math.sin(ang), S.GROUND - sec["h0"] - height * math.cos(ang)
        if t >= p["att"] and t < p["snap"]:
            return ax, ay
        park = S.JIB_Y + 62
        if t < p["att"]:
            u = S.ease((t - (p["att"] - 1.3)) / 1.3)
            return tx + (ax - tx) * u, park + (ay - park) * u
        u = S.ease((t - p["free"]) / 1.6)
        x, y = self.let_go
        s = t - p["free"]
        return tx + (x - tx) * math.exp(-1.6 * s) * math.cos(3.2 * s), y + (park - y) * u

    def run(self, log=print):
        dt = 1 / (self.fps * STEPS)
        n = round(S.DURATION * self.fps)
        stops = [(p["snap"], "snap", p) for p in S.PULLS] + [(p["free"], "free", p) for p in S.PULLS]
        stops.sort(key=lambda e: e[0])
        next_scrap = 0.0
        for f in range(n):
            self.frame, moving = f, f / self.fps < S.STILL
            if moving:
                for i in range(STEPS):
                    self.t = f / self.fps + i * dt
                    while stops and stops[0][0] <= self.t:
                        _, what, p = stops.pop(0)
                        if what == "snap":
                            self.free_section(p)
                        else:
                            at = self.hook_body.local_to_world(self.anchor)
                            self.let_go = (at.x, at.y)
                            self.sp.remove(self.rope, self.car)
                            self.rope = None
                    if self.rope:
                        p = next(q for q in S.PULLS if q["snap"] <= self.t < q["free"] + dt)
                        tx = S.trolley(self.t + dt)
                        self.car.velocity = ((tx - self.car.position.x) / dt, 0)
                        self.rope.max = self.len0 - p["lift"] * S.ease((self.t - p["snap"]) / 0.8)
                    self.sp.step(dt)
                    while self.legs and self.legs[0][0] <= self.t:      # nothing may stay standing
                        body = self.legs.pop(0)[1]
                        if body in self.live:
                            body.velocity += (self.rng.uniform(-130, 130), -170)
                            body.angular_velocity += self.rng.choice([-1, 1]) * 2.5
                            self.dust.append((self.t, float(body.position.x), 0.7))
                            self.shatter(body, self.live[body])
                    if self.to_break:
                        for body, (x, y) in self.to_break.items():
                            info = self.live.get(body)
                            if info:
                                self.shatter(body, info)
                                self.scrap(x, min(y, S.GROUND - 12), 0, -230, 3)
                        self.to_break = {}
                t = self.t
                cut = S.cutting(t)
                if cut and t > next_scrap:
                    self.scrap(cut[1], S.GROUND - S.CUTS[cut[0]][0] + 8, -40, 0)
                    next_scrap = t + 2.4
                calm = S.ease((t - 152) / 6)        # everything comes to rest for the last hold
                for b in self.live:
                    b.angular_velocity *= 1 - (0.1 + 25 * calm) / self.fps
                    if calm:
                        b.velocity *= 1 - 25 * calm / self.fps
            for b, info in self.live.items():
                info["speed"] = b.velocity.length
                info["o"]["poses"].append((b.position.x, b.position.y, b.angle))
            if self.t < 70:
                self.hooks.append((0, 0))
            else:
                p = S.PULLS[min(7, int((self.t - 70) / 10))]
                if self.rope:
                    at = self.hook_body.local_to_world(self.anchor)
                    self.hooks.append((at.x, at.y))
                else:
                    self.hooks.append(self.hook_at(p))
        for o in self.objects:
            o["poses"] = np.array(o["poses"], np.float32).reshape(-1, 3)
        log(f"  simulated {n} frames: {len(self.objects)} pieces, {self.debris} small, {len(self.sounds)} contacts")
        return dict(fps=self.fps, frames=n, objects=self.objects, hooks=self.hooks,
                    sounds=self.sounds, dust=self.dust)
