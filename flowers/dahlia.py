"""Dahlia: magenta and orange dahlias in the dark, growing in the shape of a round dahlia."""
from __future__ import annotations

import math

import numpy as np

from . import kit
from .draw import TAU
from .kit import Layer

SKY = ((18, 8, 34), (8, 10, 24), (52, 20, 56))
RING, LIGHT, HALO = (1, .72, .88), (1, .44, .70), (1, .48, .74)
PETAL = (.94, .28, .54)
ROOT, SCALE, TUNE = "F", "pentatonic_minor", (0, 1, 3, 5, 4, 2, 3, 1)

def _stops(k):
    """From deep magenta outside to a glowing orange heart."""
    a, b = (.80, .10, .46), (1, .56, .22)
    col = tuple(x + (y - x) * k for x, y in zip(a, b))
    return (0, tuple(v * .45 for v in col)), (.5, tuple(v * .85 for v in col)), (1, tuple(v + (1 - v) * .38 for v in col))


LAYERS = tuple(Layer("strap", size, count, width, turn, _stops(k / 5)) for k, (size, count, width, turn) in enumerate(
    ((1.0, 16, .38, 0), (.85, 16, .40, TAU / 32), (.69, 13, .44, .1), (.53, 11, .48, .3), (.37, 8, .56, .0), (.22, 6, .66, .4))))


def inside(p):
    """The silhouette the buds fill: a round dahlia with eight soft lobes."""
    r, a = kit.polar(p)
    return r < 375 + 48 * np.abs(np.cos(a * 4)) ** .8


def loose_petals(rng, n):
    return kit.scatter_disc(rng, n)


def giant(c, o, size, alpha):
    draw(c, 450 * size, o, -math.pi / 2, veins=True, alpha=alpha)


def _closed(c, R, a):
    kit.bud(c, R, a, (1, .50, .66), (.84, .14, .46), (.50, .04, .28), .88, 1.12)


def draw(c, R, op, bud, veins=False, alpha=1.0):
    def heart(c, R, a):
        kit.dot(c, 0, 0, R * .06, (1, .74, .34), a)
    kit.bloom(c, R, op, bud, alpha, LAYERS, _closed, heart, (.60, .05, .28) if veins else None, spin=.8)
