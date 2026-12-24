"""A soft background pad: slow warm chords, made only of notes from the flower's own scale.

Everything is computed from sine waves, so there is no recording and nothing to credit.
In a Short the chords run in a circle, so the end flows into the start.
"""
from __future__ import annotations

import math

import numpy as np

from sims.audio import SR
from sims.theory import degree_to_midi, midi_to_hz

from .physics import smooth

TAU = 2 * math.pi
# Scale steps of each chord, bass note first. They share notes, so one melts into the next.
CHORDS = {
    "pentatonic_major": ((0, 2, 3, 5), (-1, 0, 2, 5), (-2, 1, 3, 4), (0, 1, 3, 5)),    # home, minor, open, home + 9th
    "pentatonic_minor": ((0, 1, 3, 5), (1, 3, 4, 6), (-1, 1, 2, 4), (0, 2, 3, 5)),     # home, major, floating, suspended
}
VOLUME = .38           # loudness compared with the melody
PARTIALS = ((1, 1.0), (2, .30), (3, .10), (4, .04))


def notes(scale, root):
    """The frequencies of every chord: one bass note and three voices each."""
    out = []
    for chord in CHORDS[scale]:
        midi = [degree_to_midi(d, scale, root) - 12 for d in chord]
        out.append([midi_to_hz(midi[0] - 12 if midi[0] >= 55 else midi[0])] + [midi_to_hz(m) for m in midi[1:]])
    return out


def pad(total, scale, root, end, loop):
    """Stereo array of round(total * SR) samples. `end` is when the last bud opens: the pad swells there."""
    n = int(total * SR)
    chords = notes(scale, root)
    count = max(4, 4 * round(total / 32))         # about 8 seconds each, always whole turns
    step, fade = n / count, int(min(3.5, total / count * .45) * SR)
    out = np.zeros((n, 2), np.float32)
    for k in range(count):
        a = int(k * step) - fade // 2
        size = int((k + 1) * step) + fade // 2 - a
        t = np.arange(size, dtype=np.float32) / SR
        env = np.ones(size, np.float32)
        ramp = np.sin(np.linspace(0, math.pi / 2, fade, dtype=np.float32))    # equal-power crossfade
        env[:fade], env[-fade:] = ramp, ramp[::-1]
        voice = np.zeros((size, 2), np.float32)
        for j, f in enumerate(chords[k % len(chords)]):
            level = .55 if j == 0 else .40
            breath = 1 + .16 * np.sin(TAU * (.09 + .021 * j) * t + j * 1.7)
            for side, cents in ((0, -4), (1, 4)):  # a little apart left and right: wide and warm
                g = f * 2 ** (cents / 1200)
                tone = sum(amp * np.sin(TAU * g * p * t + j + p) for p, amp in PARTIALS if g * p < 2400)
                voice[:, side] += level * breath * tone
        voice *= env[:, None]
        at = np.arange(a, a + size)
        if loop:                                   # what sticks out at one end continues at the other
            np.add.at(out, at % n, voice)
        else:
            ok = (at >= 0) & (at < n)
            out[at[ok]] += voice[ok]
    grid = np.linspace(0, total, 400)
    swell = [1 + .45 * smooth(end, end + 1.2, x) * (1 - smooth(end + 3, total - .3, x)) for x in grid]
    if not loop:                                   # rounds of a long video fade into each other
        swell = [s * smooth(0, 1.5, x) * (1 - smooth(total - 1.5, total, x)) for s, x in zip(swell, grid)]
    return out * np.interp(np.arange(n) / SR, grid, swell).astype(np.float32)[:, None]


def mix(melody, total, scale, root, end, loop):
    """Lay the pad under the finished melody, well below it, without clipping."""
    under = pad(total, scale, root, end, loop)[:len(melody)]
    loud = lambda x: float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) + 1e-9
    out = melody + under * (VOLUME * loud(melody) / loud(under))
    return (out * min(1, .95 / float(np.abs(out).max()))).astype(np.float32)
