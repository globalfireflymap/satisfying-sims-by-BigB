"""Two questions for the viewers. Quiz: three buds carry the numbers 1, 2 and 3, which one opens
last? Total: how many flowers open altogether? The answer is always one of the three choices."""
from __future__ import annotations

import math
import random

import numpy as np

from . import kit
from .draw import GOLD, TAU, glow, label
from .physics import smooth

COLOURS = {1: (.16, .56, .98), 2: (.98, .50, .10), 3: (.16, .70, .36)}
ASK = 6.5                                         # seconds the question stays on screen


def choose(r):
    """{number: bud}. One is the true last bud; the other two hold out long enough to be good guesses."""
    n, last = len(r.order), r.order[-1]
    picks = [last]
    for lo, hi in ((.88, .98), (.60, .88)):       # one rival until almost the end, one until later on
        pool = [i for i in r.order[int(n * lo):max(int(n * hi), int(n * lo) + 1)] if i not in picks]
        pool = pool or [i for i in r.order[n // 2:] if i not in picks]
        apart = lambda i: min(float(np.hypot(*(r.buds[i] - r.buds[j]))) for j in picks)
        far = [i for i in pool if apart(i) > 200]
        picks.append(far[-1] if far else max(pool, key=apart))
    numbers = random.Random(r.seed).sample([1, 2, 3], 3)
    return dict(sorted(zip(numbers, picks)))


def badge(c, x, y, size, number, a, out=0.0):
    """A coloured button with a number; `out` greys it and crosses it off."""
    if a <= 0:
        return
    col = tuple(v + (.36 - v) * out for v in COLOURS[number])
    kit.dot(c, x, y + size * .10, size * 1.14, (0, 0, .03), .35 * a)
    kit.dot(c, x, y, size * 1.12, (1, 1, 1), a * (1 - .45 * out))
    kit.dot(c, x, y, size, col, a)
    label(c, str(number), x, y + size * .46, size * 1.3, a * (1 - .5 * out))
    if out > 0:
        d = size * .72
        for s in (-1, 1):
            c.move_to(x - d, y - s * d)
            c.line_to(x - d + 2 * d * out, y - s * d + 2 * s * d * out)
        c.set_source_rgba(1, .30, .30, .95 * a)
        c.set_line_width(size * .20)
        c.stroke()


def total_choices(n, rng):
    """Three close numbers, smallest first, with the true number n at a random place."""
    a, b = rng.sample([2, 3, 4], 2)
    first = n - rng.choice([0, a, a + b])
    return [first, first + a, first + a + b]


class Total:
    """"How many flowers will open in total?" It comes after the other question, or opens the video."""

    def __init__(self, film, text, choices, start):
        self.f, self.r, self.text, self.choices, self.start = film, film.r, text, choices, start

    def asking(self, t):
        loop = 0 if self.f.long or self.start else smooth(self.r.total - .8, self.r.total - .1, t)
        begin = smooth(self.start, self.start + .5, t) if self.start else 1
        return begin * (1 - smooth(self.start + ASK, self.start + ASK + .6, t)) + loop

    def draw(self, c, t, x, y, size, width, lines, px, py, answer_y):
        """The question at x, y with its choices at px, py. The answer shows at answer_y at the end."""
        ask, end = self.asking(t), self.r.end
        told = smooth(end + .3, end + .7, t) * (1 - smooth(end + 2.7, end + 3.1, t))
        label(c, self.text, x, y, size, ask, width=width, lines=lines)
        self.pills(c, px, py, ask, 0)
        self.pills(c, px, answer_y, told, told)

    def pills(self, c, x, y, a, told):
        if a <= 0:
            return
        for k, n in enumerate(self.choices):
            right = n == self.f.n
            px, h = x + (k - 1) * 138, 29 * (1 + .14 * told * right)
            w, dim = 34 * h / 29, 1 - .62 * told * (not right)
            if told and right:
                glow(c, px, y, 125, GOLD, .7 * a)
            for grow, col in ((3.5, (1, 1, 1)), (0, (.93, .62, .08) if told and right else (.42, .26, .74))):
                c.new_path()
                c.arc(px - w + h, y, h + grow, math.pi / 2, math.pi * 1.5)
                c.arc(px + w - h + 22, y, h + grow, -math.pi / 2, math.pi / 2)
                c.close_path()
                c.set_source_rgba(*col, a * dim)
                c.fill()
            label(c, str(n), px + 11, y + h * .46, h * 1.28, a * dim)


class Quiz:
    def __init__(self, film):
        self.f, self.r = film, film.r
        self.picks = choose(film.r)
        self.answer = next(k for k, i in self.picks.items() if i == film.r.order[-1])

    def again(self, t):
        """Shorts loop: everything is back in place for the last moment."""
        return 0 if self.f.long else smooth(self.r.total - .8, self.r.total - .1, t)

    def asking(self, t):
        return 1 - smooth(ASK, ASK + .6, t) + self.again(t)

    def beat(self, t, per_second=1.4):
        return math.sin(TAU * round(per_second * self.r.total) * t / self.r.total)

    def tags(self, c, t):
        """Numbers on the three buds. They pulse during the question and pop when the bud opens."""
        r, again = self.r, self.again(t)
        for number, i in self.picks.items():
            x, y = self.f.buds[i].tolist()
            age = t - float(r.opened[i])
            gone = smooth(0, .35, age)
            a, size = max(1 - gone, again), 21 * (1 + .9 * gone * (1 - again))
            if a <= 0:
                continue
            ask = self.asking(t)
            size *= 1 + ask * (.32 + .12 * self.beat(t))
            glow(c, x, y, 70, COLOURS[number], (.25 + .35 * ask) * a)
            badge(c, x, y - self.f.size[i] * .95, size, number, a)

    def row(self, c, t, x, y, size):
        """The three choices under the question; wrong ones are crossed off as their buds open."""
        r, again = self.r, self.again(t)
        shown = 1 - smooth(r.end + 2.7, r.end + 3.1, t) + again
        for number, i in self.picks.items():
            wrong = 0 if number == self.answer else smooth(.1, .45, t - float(r.opened[i])) * (1 - again)
            won = smooth(r.end + .1, r.end + .5, t) * (1 - again) if number == self.answer else 0
            px = x + (number - 2) * size * 3.1
            if won > 0:
                glow(c, px, y, size * 3.2, GOLD, .8 * won * shown)
            badge(c, px, y, size * (1 + .28 * won + .05 * self.beat(t) * self.asking(t)), number, shown * (1 - .25 * wrong), wrong)

    def result(self, t):
        return f"Number {self.answer} was last!", smooth(self.r.end + .3, self.r.end + .7, t) * (1 - smooth(self.r.end + 2.7, self.r.end + 3.1, t))
