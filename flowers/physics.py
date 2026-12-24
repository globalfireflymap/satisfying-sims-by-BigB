"""The ball-and-buds simulation. Needs numpy only, no drawing library.

Between two hits every ball moves in a straight line at constant speed, so each hit is
solved exactly instead of stepping through time. A round takes milliseconds, which makes
it possible to try many seeds and keep one with a dramatic last bud.

Speeding all balls up by some factor does not change their paths, only the timing. So a
round is chosen for its story first and then scaled to exactly the wanted length.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

TAU = 2 * math.pi
RING, BALL = 478.0, 12.0
SPLIT_AT = (.30, .58, .80)   # share of open buds at which every ball splits in two
OUTRO = 6.0              # seconds from the last bud to the end of the round
START = 440.0            # the ball starts within this distance of the middle
SIZES = {"small": .72, "medium": 1.0, "large": 1.25, "xlarge": 1.5}
DV = 1 / 480             # resolution of the slow-motion time map


def smooth(a, b, x):
    k = max(0.0, min(1.0, (x - a) / (b - a)))
    return k * k * (3 - 2 * k)


def bud_scale(n):
    """Fewer buds are drawn bigger, so the shape always looks equally full."""
    return math.sqrt(100 / n)


def flower_sizes(option, n):
    """How big each of the n flowers is, 1 = medium. "random" mixes everything from small to extra large."""
    if option == "random":
        rng = np.random.default_rng(11)
        lo, hi = SIZES["small"], SIZES["xlarge"]
        return rng.permutation(np.exp(np.linspace(math.log(lo), math.log(hi), n)))   # evenly mixed, never all alike
    return np.full(n, SIZES[option])


def touch_radius(n, sizes):
    """How close the middle of a ball gets to each closed bud before it opens."""
    return 31 * bud_scale(n) * sizes


def make_room(buds, touch):
    """Big flowers can fill the whole ring. Then pull the buds in until the ball has space to start."""
    rng = np.random.default_rng(3)
    p = rng.uniform(-START, START, (4000, 2))
    p = p[np.hypot(p[:, 0], p[:, 1]) < START]
    for _ in range(30):
        free = (np.hypot(p[:, :1] - buds[:, 0], p[:, 1:] - buds[:, 1]) - touch).min(1) > 50
        if free.mean() > .04:
            break
        buds = buds * .97
    return buds


def layout(inside, n):
    """n points spread evenly over the shape described by inside(xy) -> mask."""
    rng = np.random.default_rng(5)
    p = rng.uniform(-440, 440, (24000, 2))
    p = p[inside(p)].astype(np.float32)
    c = p[rng.choice(len(p), n, replace=False)]
    for _ in range(45):  # Lloyd relaxation
        near = np.argmin((p[:, :1] - c[:, 0]) ** 2 + (p[:, 1:] - c[:, 1]) ** 2, 1)
        count = np.maximum(np.bincount(near, minlength=n), 1)
        c = np.stack([np.bincount(near, p[:, k], n) / count for k in (0, 1)], 1).astype(np.float32)
    return c.astype(float)


@dataclass
class Round:
    """Everything the film needs. Times are video seconds, positions are relative to the ring."""
    buds: np.ndarray
    sizes: np.ndarray             # flower sizes, 1 = medium
    seed: int
    opened: np.ndarray            # when each bud opens
    order: list                   # bud indices in opening order
    walls: list                   # (time, x, y)
    splits: list                  # opened-counts at which the balls split
    paths: list                   # per ball: array of (simulation time, x, y) corners
    smap: np.ndarray              # simulation time for every DV of video time
    near: list                    # near misses of the last bud
    t99: float
    end: float
    total: float
    score: float = 0.0
    extra: dict = field(default_factory=dict)

    def path(self, ts, b):
        """Positions of ball b at the video times ts, as an array of (x, y)."""
        ts, p = np.asarray(ts, float), self.paths[b]
        s = np.interp(ts / DV, np.arange(len(self.smap)), self.smap)
        s = np.where(ts < 0, ts * self.smap[1] / DV, s)
        out = np.stack([np.interp(s, p[:, 0], p[:, 1]), np.interp(s, p[:, 0], p[:, 2])], -1)
        v = (p[1, 1:] - p[0, 1:]) / (p[1, 0] - p[0, 0])   # before 0 it arrives in a straight line,
        return np.where(s[..., None] < 0, p[0, 1:] + v * s[..., None], out)   # which closes the loop


def simulate(buds, seed, sizes=None):
    """Play one round at unit pace. Returns None when the start is unusable or it never ends."""
    n = len(buds)
    touch = touch_radius(n, np.ones(n) if sizes is None else sizes)
    rng = np.random.default_rng(seed)
    a, d = rng.uniform(0, TAU), START * math.sqrt(rng.uniform(.2, 1))
    start = np.array([d * math.cos(a), d * math.sin(a)])
    if np.min(np.hypot(*(buds - start).T) - touch) < 50:
        return None
    a = rng.uniform(0, TAU)
    pos, vel = start[None].copy(), np.array([[math.cos(a), math.sin(a)]])
    split_at = [max(1, round(n * s)) for s in SPLIT_AT]
    closed = np.ones(n, bool)
    opened, order, walls, t = np.zeros(n), [], [], 0.0
    paths = [[(0.0, *start)]]
    limit = RING - BALL

    def next_hit(b):
        """Distance to the next wall or closed bud, and which one (-1 = wall)."""
        p, v = pos[b], vel[b]
        pv = p @ v
        best, who = -pv + math.sqrt(max(0.0, pv * pv + limit * limit - p @ p)), -1
        q = buds - p
        along = q @ v
        h2 = touch * touch - ((q * q).sum(1) - along ** 2)
        ok = closed & (h2 > 0) & (along > 0)
        if ok.any():
            dist = np.where(ok, along - np.sqrt(np.maximum(h2, 0)), np.inf)
            i = int(np.argmin(dist))
            if dist[i] < best:
                best, who = max(0.0, float(dist[i])), i
        return [max(best, 1e-9), who]

    hits = [next_hit(0)]
    for _ in range(6000):
        speed = 430 + 480 * smooth(.08, .75, len(order) / n)
        b = min(range(len(pos)), key=lambda k: hits[k][0])
        step, who = hits[b]
        t += step / speed
        pos += vel * step
        for h in hits:
            h[0] -= step
        if who < 0:
            nx = pos[b] / np.hypot(*pos[b])
            walls.append((t, *(nx * RING)))
        else:
            nx = (pos[b] - buds[who]) / np.hypot(*(pos[b] - buds[who]))
            closed[who] = False
            opened[who] = t
            order.append(who)
        vn = vel[b] @ nx
        if who < 0 or vn < 0:
            vel[b] -= 2 * vn * nx
            vel[b] /= np.hypot(*vel[b])
        if who < 0:
            paths[b].append((t, *pos[b]))
            hits[b] = next_hit(b)
            continue
        for k, path in enumerate(paths):   # the speed changes here, so every path gets a corner
            path.append((t, *pos[k]))
        if len(order) == n:
            for k, path in enumerate(paths):
                path.append((t + 9, *(pos[k] + vel[k])))
            return dict(opened=opened, order=order, walls=walls, paths=[np.array(p) for p in paths],
                        split_at=split_at, touch=float(touch[order[-1]]), end=t)
        if len(order) in split_at:
            ang = np.arctan2(vel[:, 1], vel[:, 0])
            ang = np.concatenate([ang - .5, ang + .5])
            pos = np.concatenate([pos, pos])
            vel = np.stack([np.cos(ang), np.sin(ang)], 1)
            paths += [list(p) for p in paths]
            hits = [next_hit(k) for k in range(len(pos))]
        else:
            for k in range(len(pos)):
                if k == b or hits[k][1] == who:
                    hits[k] = next_hit(k)
    return None


def near_misses(sim, buds):
    """Moments when a ball just misses the last bud while it is the only one left."""
    last = buds[sim["order"][-1]]
    t99, out = sim["opened"][sim["order"][-2]], []
    for p in sim["paths"]:
        for (t0, *a), (t1, *b) in zip(p[:-1], p[1:]):
            if t1 <= t99 or t0 >= sim["end"] or t1 - t0 < 1e-6:
                continue
            a, d = np.array(a), np.array(b) - np.array(a)
            k = float(np.clip((last - a) @ d / max(d @ d, 1e-9), 0, 1))
            t = t0 + k * (t1 - t0)
            if t99 < t < sim["end"] - .12 and 0 < k < 1 and np.hypot(*(a + d * k - last)) < sim["touch"] + 42:
                out.append(t)
    keep = []
    for t in sorted(out):
        if not keep or t - keep[-1] > .3:
            keep.append(t)
    return keep


def time_map(near, end, total):
    """Slow motion at every near miss and at the final touch: simulation time per DV of video."""
    ds = 1 / 960
    s = np.arange(0, total + 1, ds)       # video never runs faster than the simulation
    rate = np.ones(len(s))
    for m, w, low in [(x, .16, .45) for x in near] + [(end - .04, .2, .25)]:
        rate = np.minimum(rate, 1 - (1 - low) * np.exp(-((s - m) / w) ** 2))
    rate[s >= end] = 1
    video = np.concatenate([[0], np.cumsum(ds / rate)[:-1]])
    return np.interp(np.arange(int(total / DV) + 16) * DV, video, s)


def fit(sim, buds, seed, total, fps, sizes=None):
    """Scale a simulated round so that it lasts `total` seconds, slow motion included."""
    total = round(total * fps) / fps
    want, near0 = total - OUTRO, near_misses(sim, buds)
    pace = sim["end"] / (want - .4 * (1 + len(near0)))
    for _ in range(6):      # slow motion adds a little time, so solve for the pace by iteration
        near, end = [x / pace for x in near0], sim["end"] / pace
        smap = time_map(near, end, total)
        got = float(np.searchsorted(smap, end) * DV)
        if abs(got - want) < 2 * DV:
            break
        pace *= 1 + (got - want) / want
    v = lambda s: float(np.searchsorted(smap, s / pace) * DV)
    opened = np.array([v(t) for t in sim["opened"]])
    paths = [np.column_stack([p[:, 0] / pace, p[:, 1:]]) for p in sim["paths"]]
    return Round(buds=buds, sizes=np.ones(len(buds)) if sizes is None else sizes, seed=seed, opened=opened, order=sim["order"], walls=[(v(t), x, y) for t, x, y in sim["walls"]],
                 splits=sim["split_at"], paths=paths, smap=smap, near=[v(t) for t in near0],
                 t99=float(opened[sim["order"][-2]]), end=float(opened[sim["order"][-1]]), total=total, extra={"pace": pace})


def rate(r):
    """0 is a perfect round; every flaw adds to the score."""
    t = np.sort(r.opened)
    miss = lambda x, lo, hi: max(0.0, lo - x, x - hi)
    return (2.0 * miss(t[0], .4, 1.2)                          # something happens right away
            + 1.5 * miss(float(np.max(np.diff(t[:-1]))), 0, 2.3)   # no long gaps
            + 1.0 * miss(r.end - r.t99, 3.0, 7.0)              # suspense, but not boring
            + 0.8 * max(0, 2 - len(r.near))                    # near misses of the last bud
            + 4.0 * miss(r.extra["pace"], .75, 1.3))           # natural ball speed


def best_round(buds, seed, total, fps, tries=400, sizes=None):
    """First seed that makes a flawless round, else the best of `tries`."""
    best = None
    for k in range(tries):
        s = seed + k
        sim = simulate(buds, s, sizes)
        if sim is None:
            continue
        # cheap test before the slower fit: an end that is far off can't win
        rough = (sim["end"] - sim["opened"][sim["order"][-2]]) / sim["end"] * (total - OUTRO)
        if best is not None and not 2.0 < rough < 8.0:
            continue
        r = fit(sim, buds, s, total, fps, sizes)
        r.score = rate(r)
        if best is None or r.score < best.score:
            best = r
        if best.score <= 0:
            break
    if best is None:
        raise RuntimeError(f"no usable round for {len(buds)} buds")
    return best
