"""Soundtrack, synthesised from the same timeline and contacts as the picture. No samples."""
from __future__ import annotations

import numpy as np

from sims.audio import SR, _reverb

from . import story as S


def band(n, lo, hi, rng, soft=.25):
    """Noise between lo and hi Hz, unit RMS."""
    size = 1 << (n - 1).bit_length()
    sp = np.fft.rfft(rng.standard_normal(size))
    f = np.maximum(np.fft.rfftfreq(size, 1 / SR), 1e-3)
    sp *= 1 / (1 + (lo / f) ** (2 / soft)) / (1 + (f / hi) ** (2 / soft))
    y = np.fft.irfft(sp, size)[:n]
    return y / (np.std(y) + 1e-9)


def metal(freqs, decays, dur, rng):
    t = np.arange(int(dur * SR)) / SR
    y = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * d) * a
            for f, d, a in zip(freqs, decays, np.linspace(1, .35, len(freqs))))
    return y * (1 - np.exp(-t / .0008)) / len(freqs) ** .5


def crash(size, rng):
    """size 0..1: how heavy. Heavy things are lower, longer and rougher."""
    dur = 1.0 + 1.6 * size
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = 95 - 45 * size
    boom = np.sin(2 * np.pi * (f0 * t + 60 * (1 - np.exp(-t * 18)) / 18)) * np.exp(-t * (7 - 4 * size))
    thud = band(n, 30, 420 - 180 * size, rng) * np.exp(-t * (11 - 6 * size)) * .5
    rattle = band(n, 900, 5200, rng) * np.exp(-t * (13 - 7 * size)) * .16
    base = 260 - 130 * size
    ring = metal(base * np.array([1, 1.51, 2.27, 2.93, 4.11, 5.43]) * rng.uniform(.93, 1.07, 6),
                 np.array([3, 3.6, 4.5, 6, 8, 10]), dur, rng) * .42
    return (boom * (.5 + .8 * size) + thud + rattle + ring) * (1 - np.exp(-t / .001))


def creak(dur, f0, f1, rng):
    """Stick-slip: a stream of little ticks ringing a few metal resonances."""
    n = int(dur * SR)
    u = np.arange(n) / n
    rate = f0 + (f1 - f0) * u + 9 * np.sin(2 * np.pi * u * 3.3)
    ticks = np.diff(np.floor(np.cumsum(rate) / SR), prepend=0) * rng.uniform(.4, 1, n)
    kernel = metal(np.array([310, 470, 742, 1130, 1720]) * rng.uniform(.9, 1.1), np.array([28, 30, 36, 45, 60]), .2, rng)
    size = 1 << (n + len(kernel)).bit_length()
    y = np.fft.irfft(np.fft.rfft(ticks, size) * np.fft.rfft(kernel, size), size)[:n]
    y *= np.sin(np.pi * u) ** .6
    return y / (np.max(np.abs(y)) + 1e-9)


def render(sim, seed=4):
    rng = np.random.default_rng(seed)
    N = int(S.DURATION * SR)
    out = np.zeros((N, 2), np.float64)
    tt = np.arange(N) / SR
    slow = np.arange(0, S.DURATION, 1 / 200)

    def curve(fn):
        return np.interp(tt, slow, [fn(t) for t in slow])

    def put(y, t, gain=1.0, x=S.CX):
        i = int(t * SR)
        y = y[:max(0, N - i)] * gain
        a = (np.clip((x - S.CX) / 1100, -.8, .8) + 1) * np.pi / 4
        out[i:i + len(y), 0] += y * np.cos(a) * 1.3
        out[i:i + len(y), 1] += y * np.sin(a) * 1.3

    def seg(t0, t1, y, gain, x=S.CX, a=.1, r=.2):
        n = len(y)
        env = np.minimum(1, np.arange(n) / (a * SR)) * np.minimum(1, np.arange(n)[::-1] / (r * SR))
        put(y * env, t0, gain, x)

    # outdoor air: there at the start and the end, silent for the last seconds
    air = curve(lambda t: S.ease(t / 2) * (1 - .97 * S.ease((t - 67.3) / .5) * (1 - S.ease((t - 70) / 1)))
                * (1 - S.ease((t - 159) / 3)))
    swell = 1 + .35 * np.sin(2 * np.pi * tt / 7.3) + .2 * np.sin(2 * np.pi * tt / 3.1)
    for ch in range(2):
        out[:, ch] += band(N, 120, 900, rng, .6) * air * swell * .012

    # the tower appears
    n = int(1.7 * SR)
    u = np.arange(n) / n
    seg(.35, 0, band(n, 250, 2600, rng, .5) * np.exp(-((u - .45) / .2) ** 2), .13)
    n = int(6 * SR)
    t = np.arange(n) / SR
    seg(1.2, 0, (np.sin(2 * np.pi * 55 * t) + .5 * np.sin(2 * np.pi * 82.7 * t) + .25 * np.sin(2 * np.pi * 138 * t))
        * np.exp(-t * .5), .10, a=.4, r=1)

    # saw motor and grinding
    speed = curve(S.saw_speed)
    cut = curve(lambda t: 1.0 if S.cutting(t) else 0.0)
    k = int(.06 * SR)
    cs = np.cumsum(np.concatenate([np.zeros(k), cut]))
    load = (cs[k:] - cs[:-k]) / k
    which = curve(lambda t: sum(.05 * np.sin(t * 2.1 + i) for i, c in enumerate(S.CUTS) if c[1] <= t < c[2]))
    f = 28 + 172 * speed * (1 - .14 * load + which)
    ph = 2 * np.pi * np.cumsum(f) / SR
    motor = sum(np.sin(ph * h + h) / h ** .9 for h in (1, 2, 3, 4, 6, 9))
    whine = np.sin(ph * 13) * .5 + np.sin(ph * 13.07) * .4
    on = curve(lambda t: S.ease((t - 9.6) / .8) * (1 - S.ease((t - 66.6) / .9)))
    pos = curve(lambda t: (S.saw_pos(t) or (0,))[0])
    pan = np.clip((pos - S.CX) / 1100, -.8, .8)
    rough = band(N, 3, 14, rng, .5)
    grind = band(N, 1700, 6800, rng, .4) * (1 + .4 * np.clip(rough, -1.5, 2)) * .10
    grind += sum(np.sin(ph * r + 2 * np.sin(ph * .5)) for r in (7.3, 10.9, 16.7)) * .06
    grind += band(N, 45, 110, rng) * .10                # low structural vibration
    crackle = band(N, 4000, 11000, rng) * (rng.random(N // 400 + 1).repeat(400)[:N] > .8) * .07
    saw = motor * on * (.022 + .055 * speed) + whine * on * speed ** 3 * .035 + (grind + crackle) * load * .85
    out[:, 0] += saw * np.sqrt((1 - pan) / 2) * 1.2
    out[:, 1] += saw * np.sqrt((1 + pan) / 2) * 1.2
    del motor, whine, grind, crackle, saw, rough
    for t0, g in ((34.5, .10), (37.5, .13), (40.2, .15), (47, .12), (54, .13)):
        seg(t0, 0, creak(1.3, 26, 40, rng), g)
    for t0, d, g in ((58.5, 2.6, .16), (61, 2.8, .22), (63.6, 3.7, .32)):   # builds until everything stops
        seg(t0, 0, creak(d, 20, 62, rng), g)

    # crane: motor follows the trolley and the winch
    def effort(t):
        if t < S.CRANE_IN[0]:
            return 0.0
        if t < S.CRANE_IN[1]:
            return .9
        p = S.PULLS[min(7, int((t - 70) / 10))]
        v = min(1, abs(S.trolley(t + .02) - S.trolley(t - .02)) / .04 / 330)
        winch = .55 if p["att"] - 1.3 < t < p["att"] or p["free"] < t < p["free"] + 1.6 else 0
        pull = .35 + .75 * (t - p["taut"]) / (p["snap"] - p["taut"]) if p["taut"] < t < p["snap"] else 0
        if p["k"] == 6 and p["taut"] + 1 < t < p["snap"] - .5:
            pull *= .25                                 # the held breath before pull 7
        return max(v, winch, pull)

    e = curve(effort)
    k = int(.12 * SR)
    cs = np.cumsum(np.concatenate([np.zeros(k), e]))
    e = (cs[k:] - cs[:-k]) / k
    ph = 2 * np.pi * np.cumsum(46 + 52 * e) / SR
    crane = sum(np.sin(ph * h + h * h) / h for h in (1, 2, 3, 5, 8)) + band(N, 200, 900, rng) * .25
    crane *= e * .085
    out[:, 0] += crane * .75
    out[:, 1] += crane * 1.0
    del crane

    for p in S.PULLS:
        k, x = p["k"], S.CX
        weight = (k + 1) / 8
        put(metal(np.array([900, 1420, 2350, 3300]), np.array([9, 11, 15, 20]), .6, rng), p["att"], .22, x)
        d = p["snap"] - p["taut"]                       # cable tension rises to the snap
        n = int(d * SR)
        u = np.arange(n) / n
        ph = 2 * np.pi * np.cumsum(85 + (150 + 60 * weight) * u ** 1.5) / SR
        y = (np.sin(ph) + .6 * np.sin(2.01 * ph) + .3 * np.sin(3.02 * ph)) * (.25 + .75 * u) + \
            band(n, 700, 2400, rng) * .15 * u
        seg(p["taut"], 0, y, .07 + .05 * weight, a=.2, r=.01)
        for j in range(2 + (k == 6)):
            q = d / (2 + (k == 6))
            seg(p["taut"] + j * q, 0, creak(q, 14 + 6 * j, 34 + 14 * j, rng), .12 + .14 * weight)
        n = int(.5 * SR)                                # snap
        t = np.arange(n) / SR
        put(band(n, 1200, 9000, rng) * np.exp(-t * 45) * .45, p["snap"], .8, x)
        put(metal(np.array([640, 1010, 1730, 2790, 4100]) * (1.25 - .4 * weight), np.array([7, 8, 10, 14, 18]), .9, rng),
            p["snap"], .5 + .25 * weight, x)
        n = int(.9 * SR)                                # air as it falls
        u = np.arange(n) / n
        seg(p["free"], 0, band(n, 200, 1300, rng, .5) * u ** 1.5, .05 + .05 * weight, x + p["side"] * 250, r=.06)

    # every contact in the simulation
    for ev in sim["sounds"]:
        if ev["kind"] == "clink":
            b = rng.uniform(1500, 3600)
            y = metal(b * np.array([1, 1.52, 2.31, 3.17]), np.array([14, 18, 24, 32]), .35, rng)
            put(y, ev["t"], .05 + .16 * min(1, ev["power"]), ev["x"])
        else:
            size = float(np.clip(np.sqrt(ev["mass"] / 330), .08, 1))
            put(crash(size, rng), ev["t"], (.12 + .75 * size) * ev["power"] ** 1.1, ev["x"])
    # the last collapse is many medium landings: a full-weight crash under them makes it the biggest
    last = S.PULLS[7]
    t8 = next((d[0] for d in sim["dust"] if d[0] > last["free"] + .3), last["free"] + .6)
    put(crash(1.0, rng), t8, 1.5)
    put(crash(.8, rng), t8 + .28, .8, 700)
    for t0, x, p in sim["dust"]:                        # dust hiss after a heavy landing
        if p > .45:
            n = int(1.8 * SR)
            u = np.arange(n) / n
            seg(t0 + .05, 0, band(n, 1500, 7000, rng, .6) * np.exp(-u * 4), .018 * p, x)
    for t0, x in ((153.2, 800), (154.6, 1130), (156.3, 930), (157.9, 1040)):   # the pile settling
        b = rng.uniform(1300, 2600)
        put(metal(b * np.array([1, 1.5, 2.3]), np.array([10, 14, 20]), .5, rng), t0, .07, x)

    out += _reverb(out.mean(axis=1), wet=.16, rt=1.3, seed=seed)
    out *= curve(lambda t: 1 - S.ease((t - 160) / 2))[:, None]
    return np.tanh(out * .9).astype(np.float32)
