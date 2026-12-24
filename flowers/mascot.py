"""The little potted flower at the bottom left that watches the ball and feels along.

It reacts like a person following a game: it looks where the action is, is pleased by each
success, grows impatient when nothing happens, tenses up when only one bud is left, holds its
breath as the ball comes close, winces at a miss, and celebrates at the end. A feeling is a set
of numbers for eyes, brows, mouth and arms, so feelings blend smoothly. Everything depends only
on the time, and the first and last moment of a Short match, so it loops.
"""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU, cairo, glow
from .physics import smooth

R = 88.0                                          # head radius
PLACE = {"short": (168.0, 1392.0), "long": (168.0, 852.0)}
FACE_UP = {"tulip": .16, "lavender": .20}         # these heads have their middle higher up

REST = dict(open=1.0, happy=0.0, shut=0.0, brow=0.0, worry=0.0, curve=.55, mouth=0.0, wide=1.0,
            blush=.45, sweat=0.0, spark=0.0, arms=.12, hands=0.0, wave=0.0, hop=0.0, shake=0.0)
FEEL = {
    "pleased": dict(open=.95, brow=.25, curve=1.0, mouth=.35, blush=.75, arms=.45),
    "amazed": dict(open=1.3, brow=1.0, curve=.2, mouth=.8, wide=.6, blush=.6, arms=.8),
    "impatient": dict(open=.72, brow=.1, worry=.7, curve=-.35, blush=.3, arms=.02),
    "nervous": dict(open=1.15, brow=.6, worry=1.0, curve=-.4, mouth=.10, blush=.5, sweat=1.0, hands=.85, shake=1.0),
    "breathless": dict(open=1.42, brow=1.2, worry=.5, curve=0.0, mouth=1.0, wide=.5, sweat=.6, hands=1.0),
    "ouch": dict(open=.9, shut=1.0, brow=-.2, worry=1.0, curve=-1.0, mouth=.18, wide=.9, sweat=.8, hands=.55),
    "joy": dict(open=1.0, happy=1.0, brow=.7, curve=1.0, mouth=.95, wide=1.1, blush=1.0, arms=1.0, hop=1.0),
    "wonder": dict(open=1.32, brow=.9, curve=.9, mouth=.55, wide=.8, blush=1.0, spark=1.0, arms=.35, hands=.6),
    "hello": dict(open=1.0, brow=.4, curve=1.0, mouth=.45, blush=.7, arms=.2, wave=1.0),
}


def pulse(age, rise, hold, fall):
    """0 -> 1 -> 0 around an event that is `age` seconds old."""
    return smooth(-rise, 0, age) * (1 - smooth(hold, hold + fall, age))


def feelings(r, t):
    """(name, strength) pairs, weakest claim first; later ones cover earlier ones."""
    E, done = r.end, np.sort(r.opened[r.opened <= t])
    before, last = [0.0, 0.0, *done.tolist()][-2:]
    bored = lambda now, since: smooth(1.1, 2.2, now - since) * smooth(1.6, 2.4, now)
    relief = bored(last, before) * (1 - smooth(0, .3, t - last))   # a long wait melts away, it doesn't snap
    out = [("impatient", max(relief, bored(t, last) if t < r.t99 else 0))]
    joy = sum(math.exp(-3.2 * (t - x)) * smooth(0, .12, t - x) for x in done if t - x < 2)
    out.append(("pleased", min(1, joy) if t < E else 0))
    by_time = np.sort(r.opened)
    for s in r.splits:                            # the balls multiply
        out.append(("amazed", pulse(t - float(by_time[s - 1]), .05, .55, .6)))
    out.append(("nervous", smooth(r.t99 + .25, r.t99 + 1.0, t) * (1 - smooth(E - .1, E, t))))
    for m in r.near:                              # so close!
        out.append(("breathless", pulse(t - m, .45, .10, .16)))
        out.append(("ouch", pulse(t - m - .26, .14, .45, .5) * (1 - smooth(E - .5, E - .2, t))))
    out.append(("breathless", pulse(t - E, .45, .22, .25)))
    out.append(("joy", smooth(E + .25, E + .5, t) * (1 - smooth(E + 1.3, E + 1.7, t))))
    out.append(("wonder", smooth(E + 1.3, E + 1.7, t) * (1 - smooth(E + 2.8, E + 3.1, t))))
    out.append(("joy", smooth(E + 2.8, E + 3.1, t) * (1 - smooth(E + 4.4, E + 4.9, t))))
    out.append(("hello", 1 - smooth(1.0, 1.7, t) + smooth(E + 4.4, E + 4.9, t)))
    return out


def mood(r, t):
    """The face at time t. A face needs a moment to change, so this averages about 1/6 second."""
    near = [_mood(r, min(r.total, max(0.0, t + d / 60))) for d in range(-5, 6, 2)]
    return {k: sum(m[k] for m in near) / len(near) for k in REST}


def _mood(r, t):
    m = dict(REST)
    for name, k in feelings(r, t):
        if k > 0:
            goal = {**REST, **FEEL[name]}
            for key in m:
                m[key] += (goal[key] - m[key]) * min(1, k)
    return m


class Mascot:
    def __init__(self, film):
        self.f, self.r = film, film.r
        self.x, self.y = PLACE[film.info["mode"]]
        self.up = FACE_UP.get(film.info["flower"], 0) * R
        px = math.ceil(R * 1.3 * film.scale)       # the head is drawn once and then stamped
        self.head, self.px = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2 * px, 2 * px), px
        c = cairo.Context(self.head)
        c.translate(px, px)
        c.scale(film.scale * R / 450, film.scale * R / 450)
        film.kind.giant(c, 1.0, 1.0, 1.0)
        rng = np.random.default_rng(8)
        self.blinks, b = [], 2.2
        while b < self.r.total - 1.5:
            self.blinks.append(b)
            b += rng.uniform(2.0, 4.6)

    def gaze(self, t, zoom, focus):
        """Direction of the eyes, up to 1 long: at the ball, and at the end up at the giant flower."""
        r, n = self.r, int(np.sum(self.r.opened <= t))
        balls = np.array([r.path(t, b) for b in range(2 ** sum(n >= s for s in r.splits))]) if t < r.end else np.zeros((1, 2))
        at = balls[0]
        k = smooth(r.t99, r.t99 + .4, t)
        if k > 0 and t < r.end:                   # everybody watches the ball that is closest to the last bud
            d = np.hypot(*(balls - r.buds[r.order[-1]]).T)
            w = np.exp(-(d - d.min()) / 45)
            at = at * (1 - k) + (balls * w[:, None]).sum(0) / w.sum() * k
        if t >= r.end:
            at = r.path(r.end, 0) * (1 - smooth(r.end, r.end + .4, t))
            if not self.f.long:
                k = smooth(r.total - 1.0, r.total - .1, t)
                at = at * (1 - k) + r.path(t - r.total, 0) * k
        d = np.array([self.f.CX, self.f.CY]) + zoom * (at - focus) - (self.x, self.y)
        return d / (np.hypot(*d) + 160)

    def draw(self, c, t, zoom, focus):
        m, r = mood(self.r, t), self.r
        gx, gy = self.gaze(t, zoom, focus)
        beat = lambda per_second, phase=0.0: math.sin(TAU * (round(per_second * r.total) * t / r.total + phase))
        hop = m["hop"] * abs(beat(1.15))
        sway = .05 * beat(.35) + .07 * gx * (1 - m["hop"]) + .09 * m["hop"] * beat(.575)
        breath = 1 + .018 * beat(.5) + .05 * m["hop"] * (hop - .5)
        shake = 1.6 * m["shake"] * beat(9)
        c.save()
        c.translate(self.x, self.y)
        glow(c, 0, 0, 175, self.f.kind.HALO, .20)
        foot = 1.62 * R
        self.stem(c, foot, sway, hop, shake)
        self.pot(c, foot)
        c.translate(R * 1.1 * sway + shake, -.30 * R * hop)
        c.rotate(sway)
        c.save()
        c.scale(1 / breath, breath)
        k = R * 1.3 / self.px
        c.scale(k, k)
        c.set_source_surface(self.head, -self.px, -self.px)
        c.paint()
        c.restore()
        c.save()
        c.translate(0, -self.up)
        self.face(c, m, t, gx, gy)
        c.restore()
        self.arms(c, m, beat)
        c.restore()

    def stem(self, c, foot, sway, hop, shake):
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for width, col in ((.17, (.16, .36, .18)), (.11, (.36, .64, .32))):
            c.set_source_rgba(*col, 1)
            c.set_line_width(R * width)
            c.move_to(0, foot + .1 * R)
            c.curve_to(0, foot - .4 * R, R * sway + shake, .9 * R, R * 1.1 * sway + shake, .5 * R - .3 * R * hop)
            c.stroke()

    def pot(self, c, foot):
        for w0, w1, y0, y1, light in ((.44, .33, foot, foot + .50 * R, 0), (.51, .49, foot - .10 * R, foot + .09 * R, .10)):
            c.move_to(-w0 * R, y0)
            c.line_to(w0 * R, y0)
            c.line_to(w1 * R, y1)
            c.line_to(-w1 * R, y1)
            c.close_path()
            g = cairo.LinearGradient(-w0 * R, 0, w0 * R, 0)
            for s, col in ((0, (.90, .52, .36)), (.35, (.84, .42, .28)), (1, (.54, .22, .16))):
                g.add_color_stop_rgb(s, *(min(1, v + light) for v in col))
            c.set_source(g)
            c.fill_preserve()
            c.set_source(g)                       # rounded corners
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.set_line_width(R * .07)
            c.stroke()

    def arms(self, c, m, beat):
        """Two leaves: down at rest, up in joy, at the cheeks when nervous."""
        for side in (-1, 1):
            lift = m["arms"] + (.10 * beat(2.3) * m["hop"])
            a = .55 - 1.35 * lift                 # angle below the horizontal
            x, y, size = (.10 + .42 * lift) * R, (1.12 - .10 * lift) * R, .74 * R
            if side < 0 and m["wave"] > 0:        # hello!
                k = m["wave"]
                a += (-.85 + .38 * beat(1.7) - a) * k
                x, y = x + (.62 * R - x) * k, y + (.92 * R - y) * k
            h = m["hands"]
            a += (-1.02 - a) * h
            x += (.42 * R - x) * h
            y += (.98 * R - y) * h
            size *= 1 - .22 * h
            c.save()
            c.scale(side, 1)
            c.translate(x, y)
            c.rotate(a)
            kit.petal(c, "lotus", size, size * .46, ((0, (.24, .50, .24)), (.6, (.40, .70, .34)), (1, (.60, .86, .46))), 1, R * .012, (.02, .10, .06))
            c.restore()

    def face(self, c, m, t, gx, gy):
        rim = self.f.kind.PETAL
        g = cairo.RadialGradient(-.12 * R, -.16 * R, 0, 0, 0, .56 * R)
        g.add_color_stop_rgb(0, 1, .98, .90)
        g.add_color_stop_rgb(.7, 1, .92, .78)
        g.add_color_stop_rgb(1, *(.96 * .7 + .3 * rim[0], .82 * .7 + .3 * rim[1], .64 * .7 + .3 * rim[2]))
        c.new_sub_path()
        c.arc(0, .03 * R, .57 * R, 0, TAU)
        c.set_source_rgba(.10, .03, .08, .22)
        c.fill()
        c.arc(0, 0, .54 * R, 0, TAU)
        c.set_source(g)
        c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.translate(.05 * R * gx, .045 * R * gy)   # the whole face turns a little with the eyes
        ink = (.20, .10, .14)
        blink = max([1 - abs(t - b) / .09 for b in self.blinks if abs(t - b) < .09], default=0)
        blink *= 1 - smooth(1.05, 1.2, m["open"])   # nobody blinks in the middle of a surprise
        for s in (-1, 1):
            kit.dot(c, s * .345 * R, .14 * R, .10 * R, (1, .42, .46), .55 * m["blush"])
            c.save()
            c.translate(s * .195 * R, -.06 * R)
            if m["happy"] > .5 or m["shut"] > .5:
                c.set_source_rgb(*ink)
                c.set_line_width(.052 * R)
                if m["happy"] > .5:                # ^ ^
                    c.arc(0, .06 * R, .095 * R, math.pi * 1.12, math.pi * 1.88)
                else:                              # > <
                    c.move_to(s * .085 * R, -.075 * R)
                    c.line_to(-s * .065 * R, 0)
                    c.line_to(s * .085 * R, .075 * R)
                c.stroke()
            else:
                lid = m["open"] * (1 - .92 * blink) * (1 - .85 * smooth(.2, .5, max(m["happy"], m["shut"])))
                w, h = .112 * R * (.9 + .1 * m["open"]), max(.018 * R, .150 * R * lid)
                c.save()
                c.scale(w, h)
                c.arc(0, 0, 1, 0, TAU)
                c.restore()
                c.set_source_rgb(1, 1, 1)
                c.fill_preserve()
                c.set_source_rgba(*ink, .55)
                c.set_line_width(.016 * R)
                c.stroke_preserve()
                c.clip()
                q = .092 * R * (1 + .16 * m["spark"])
                x, y = .040 * R * gx, .050 * R * gy
                kit.dot(c, x, y, q, ink, 1)
                kit.dot(c, x - .030 * R, y - .038 * R, .036 * R * (1 + .4 * m["spark"]), (1, 1, 1), 1)
                kit.dot(c, x + .034 * R, y + .034 * R, .018 * R * (1 + .9 * m["spark"]), (1, 1, 1), .9)
            c.restore()
            c.save()                               # brows: up when surprised, inner ends up when worried
            c.translate(s * .20 * R, (-.265 - .060 * m["brow"]) * R)
            c.rotate(s * .42 * m["worry"])
            c.move_to(-.075 * R, .012 * R)
            c.curve_to(-.03 * R, -.022 * R, .03 * R, -.022 * R, .075 * R, .012 * R)
            c.set_source_rgba(*ink, .85)
            c.set_line_width(.036 * R)
            c.stroke()
            c.restore()
        self.mouth(c, m, ink)
        if m["sweat"] > .05:
            y = -.34 * R + .16 * R * ((t * .9) % 1)
            c.save()
            c.translate(.47 * R, y)
            c.scale(1.45, 1.45)
            c.move_to(0, -.11 * R)
            c.curve_to(.02 * R, -.04 * R, .06 * R, 0, .06 * R, .035 * R)
            c.curve_to(.06 * R, .11 * R, -.06 * R, .11 * R, -.06 * R, .035 * R)
            c.curve_to(-.06 * R, 0, -.02 * R, -.04 * R, 0, -.11 * R)
            a = m["sweat"] * min(1, 2.2 * math.sin(math.pi * ((t * .9) % 1)))
            c.set_source_rgba(.42, .78, 1, a)
            c.fill_preserve()
            c.set_source_rgba(1, 1, 1, .85 * a)
            c.set_line_width(.018 * R)
            c.stroke()
            c.restore()

    def mouth(self, c, m, ink):
        y, w = .185 * R, .135 * R * m["wide"]
        curve, gap = .085 * R * m["curve"], .20 * R * m["mouth"]
        c.new_path()
        c.move_to(-w, y - curve * .5)
        if gap < .022 * R:
            c.curve_to(-w * .5, y + curve, w * .5, y + curve, w, y - curve * .5)
        else:
            round_ = max(0.0, min(1.0, (.95 - m["wide"]) / .4))
            top = -gap * .55 * round_ + curve * .35 * (1 - round_)
            c.curve_to(-w * .6, y + top, w * .6, y + top, w, y - curve * .5)
            c.curve_to(w * 1.05, y + gap + curve * .4, -w * 1.05, y + gap + curve * .4, -w, y - curve * .5)
            c.close_path()
            c.set_source_rgb(.48, .08, .14)
            c.fill_preserve()
            c.save()
            c.clip_preserve()
            kit.dot(c, 0, y + gap * 1.12 + curve * .5, w * .56, (1, .48, .50), 1)
            c.restore()
            c.new_path()
            return
        c.set_source_rgb(*ink)
        c.set_line_width(.040 * R)
        c.stroke()
