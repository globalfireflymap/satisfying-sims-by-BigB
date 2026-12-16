"""Procedural audio: every sound is synthesised from the simulation's events.

No samples, no third-party music => no copyright / Content ID trouble, and each
video gets its own melody because the motif and key come from the spec.
"""
from __future__ import annotations

import wave

import numpy as np

from .theory import degree_to_midi, midi_to_hz

SR = 44100
_PARTIALS = [(1.0, 1.00, 3.0), (2.0, 0.34, 5.5), (3.01, 0.14, 9.0), (5.43, 0.05, 16.0)]


def _bell(freq: float, dur: float = 1.7) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for ratio, amp, decay in _PARTIALS:
        f = freq * ratio
        if f < SR / 2.2:
            y += amp * np.sin(2 * np.pi * f * t) * np.exp(-t * decay)
    y *= 1.0 - np.exp(-t / 0.0025)  # soft attack, no click
    return y / 1.5


def _pop(vel: float = 1.0) -> np.ndarray:
    n = int(SR * 0.45)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)
    k = 24  # crude low-pass so it is a soft "pop", not a hiss
    noise = np.convolve(noise, np.ones(k) / k, mode="same") * 4.0
    thump = np.sin(2 * np.pi * (170 * np.exp(-t * 14) + 55) * t)
    y = (noise * np.exp(-t * 22) * 0.6 + thump * np.exp(-t * 9)) * vel
    return y * 0.9


def _reverb(mono: np.ndarray, wet: float = 0.22, rt: float = 1.4, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * rt)
    t = np.arange(n) / SR
    out = np.zeros((len(mono), 2))
    size = 1 << (len(mono) + n - 1).bit_length()
    spec = np.fft.rfft(mono, size)
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t * 4.6)
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
        y = np.fft.irfft(spec * np.fft.rfft(ir, size), size)[: len(mono)]
        out[:, ch] = y * wet
    return out


def render_audio(events, duration: float, scale: str, root: str, seed: int = 0) -> np.ndarray:
    """Return float32 stereo array (n, 2) in [-1, 1]."""
    n = int(duration * SR) + SR // 2
    dry = np.zeros((n, 2))
    cache: dict = {}

    def put(sample: np.ndarray, t: float, gain: float, pan: float):
        i0 = int(t * SR)
        if i0 >= n or i0 < 0:
            return
        seg = sample[: n - i0]
        l = np.cos((pan + 1) * np.pi / 4)
        r = np.sin((pan + 1) * np.pi / 4)
        dry[i0:i0 + len(seg), 0] += seg * gain * l
        dry[i0:i0 + len(seg), 1] += seg * gain * r

    def bell(deg: int):
        midi = degree_to_midi(deg, scale, root)
        key = round(midi, 2)
        if key not in cache:
            cache[key] = _bell(midi_to_hz(midi))
        return cache[key]

    for e in events:
        kind = e["kind"]
        t = float(e["t"])
        vel = float(e.get("vel", 0.8))
        pan = float(e.get("pan", 0.0))
        if kind == "note":
            put(bell(e["deg"]), t, 0.55 * vel, pan)
        elif kind == "chime":  # rising 3-note flourish when something breaks
            d = int(e["deg"])
            for j, off in enumerate((0, 2, 4)):
                put(bell(d + off + 2), t + 0.055 * j, 0.45 * vel, pan)
        elif kind == "pop":
            put(_pop(vel), t, 0.7, pan)
        elif kind == "chord":
            for j, d in enumerate(e["degs"]):
                put(bell(int(d) - 5), t + 0.045 * j, 0.5 * vel, pan)  # one octave lower, long ring
                put(bell(int(d)), t + 0.045 * j, 0.35 * vel, pan)

    # gentle drone under everything: root + fifth, slow swell
    tt = np.arange(n) / SR
    base = degree_to_midi(0, scale, root) - 24
    drone = (np.sin(2 * np.pi * midi_to_hz(base) * tt) + 0.6 * np.sin(2 * np.pi * midi_to_hz(base + 7) * tt))
    drone *= 0.035 * (0.75 + 0.25 * np.sin(2 * np.pi * tt / 9.0))
    drone *= np.clip(tt / 1.5, 0, 1)
    dry[:, 0] += drone
    dry[:, 1] += drone

    mono = dry.mean(axis=1)
    mix = dry + _reverb(mono, seed=seed)
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)  # soft limiter
    total = int(duration * SR)
    mix = mix[:total]
    fade = int(0.012 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    tail = int(0.5 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)[:, None]
    peak = np.max(np.abs(mix)) + 1e-9
    return (mix / peak * 0.9).astype(np.float32)


def write_wav(path: str, stereo: np.ndarray) -> None:
    pcm = np.clip(stereo, -1, 1)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
