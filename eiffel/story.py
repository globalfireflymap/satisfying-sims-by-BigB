"""The script as numbers: tower shape, saw path, crane timing. Everything here is a pure function of time."""
from __future__ import annotations

import bisect
import math

W, H = 1920, 1080
CX, GROUND = 960, 960          # tower centre line, ground level
TOP = 790                      # tower height in px
DURATION = 165.0
STILL = 160.0                  # nothing moves from here to the end
APPEAR = 1.0
JIB_Y, MAST_X = 78, 1765
BLADE_R = 84

_OUT = [(0, 250), (88, 178), (125, 154), (150, 140), (290, 78), (380, 58), (470, 45), (560, 34), (655, 24), (700, 24)]
_IN = [(0, 146), (88, 88), (125, 64), (150, 64), (265, 26)]


def lerp_table(tab, v):
    if v <= tab[0][0]:
        return tab[0][1]
    for (a, p), (b, q) in zip(tab, tab[1:]):
        if v <= b:
            return p + (q - p) * (v - a) / (b - a)
    return tab[-1][1]


def outer(h):
    return lerp_table(_OUT, h)


def inner(h):
    return lerp_table(_IN, h)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# --- tower -----------------------------------------------------------------
# A panel is (kind, four corners); corners are (x from the centre line, height above ground).
def _quad(kind, a0, a1, b0, b1, h0, h1):
    return kind, [(a0, h0), (a1, h0), (b1, h1), (b0, h1)]


def _leg(side, h0, h1):
    """One leg between two heights, split into an outer and an inner panel."""
    o0, o1, i0, i1 = outer(h0), outer(h1), inner(h0), inner(h1)
    m0, m1 = (o0 + i0) / 2, (o1 + i1) / 2
    return [_quad("iron", side * o0, side * m0, side * o1, side * m1, h0, h1),
            _quad("iron", side * m0, side * i0, side * m1, side * i1, h0, h1)]


def _shaft(h0, h1, rows, cols):
    out = []
    for r in range(rows):
        a, b = h0 + (h1 - h0) * r / rows, h0 + (h1 - h0) * (r + 1) / rows
        for c in range(cols):
            u, v = -1 + 2 * c / cols, -1 + 2 * (c + 1) / cols
            out.append(_quad("iron", u * outer(a), v * outer(a), u * outer(b), v * outer(b), a, b))
    return out


def _deck(h0, h1, w, parts):
    return [_quad("deck", -w + 2 * w * k / parts, -w + 2 * w * (k + 1) / parts,
                  -w + 2 * w * k / parts, -w + 2 * w * (k + 1) / parts, h0, h1) for k in range(parts)]


def _arch():
    out, n = [], 6
    for k in range(n):
        p, q = (math.radians(20 + 140 * (k + j) / n) for j in (0, 1))
        pt = lambda r, a: ((100 + r) * math.cos(a), 42 + (67 + r) * math.sin(a))  # noqa: E731
        out.append(("arch", [pt(0, p), pt(14, p), pt(14, q), pt(0, q)]))
    return out


# Sections in the order the crane takes them. Each is a list of rigid parts; `split` is how
# many panels stay together in one piece when a part hits the ground (0 = does not break).
SECTIONS = [
    dict(h0=700, h1=790, split=0, parts=[[("mast", [(-9, 700), (9, 700), (3, 788), (-3, 788)])]]),
    dict(h0=655, h1=700, split=2, parts=[_deck(655, 667, 36, 2) + _shaft(667, 700, 1, 2)]),
    dict(h0=560, h1=655, split=2, parts=[_shaft(560, 655, 3, 1)]),
    dict(h0=470, h1=560, split=1, parts=[_shaft(470, 560, 3, 1)]),
    dict(h0=380, h1=470, split=2, parts=[_shaft(380, 470, 2, 2)]),
    dict(h0=290, h1=380, split=1, parts=[_shaft(290, 380, 2, 2)]),
    dict(h0=150, h1=290, split=1, parts=[
        _leg(-1, 150, 208) + _leg(-1, 208, 265) + _leg(1, 150, 208) + _leg(1, 208, 265) + _deck(265, 290, 92, 3)]),
    dict(h0=0, h1=150, split=1, parts=[
        _leg(-1, 0, 44) + _leg(-1, 44, 88), _leg(1, 0, 44) + _leg(1, 44, 88), _leg(-1, 88, 125), _leg(1, 88, 125), _deck(125, 150, 172, 5) + _arch()]),
]

# --- saw -------------------------------------------------------------------
CUTS = [(88, 21.0, 30.0), (150, 32.5, 41.5), (290, 44.5, 48.0), (380, 49.2, 51.7), (470, 52.8, 55.0),
        (560, 56.0, 58.0), (655, 59.0, 60.6), (700, 61.5, 63.0)]
SAW_IN, SAW_OUT = 8.0, 63.4
_PARK = -520


def _saw_keys():
    keys = [(SAW_IN, _PARK, 300), (13.5, 560, 300), (16.0, 560, 300)]
    for h, a, b in CUTS:
        w = outer(h) + (14 if h in (150, 290, 655) else 0)
        x0, x1 = CX - w - BLADE_R - 6, CX + w - BLADE_R + 14
        if len(keys) == 3:
            keys.append((19.0, x0 - 16, h))
        keys += [(a, x0, h), (b, x1, h), (b + 0.7 if h > 200 else b + 1.3, x0 - 14, h)]
    keys += [(64.2, 640, 640), (67.4, _PARK, 300)]
    return keys


SAW_KEYS = _saw_keys()
_KT = [k[0] for k in SAW_KEYS]


def saw_pos(t):
    """Blade centre (x, height), or None while it is off screen."""
    if t <= _KT[0] or t >= _KT[-1]:
        return None
    i = bisect.bisect_right(_KT, t) - 1
    (a, x0, h0), (b, x1, h1) = SAW_KEYS[i], SAW_KEYS[i + 1]
    u = (t - a) / (b - a)
    if not any(a == c[1] for c in CUTS):     # cuts advance at constant speed
        u = ease(u)
    return x0 + (x1 - x0) * u, h0 + (h1 - h0) * u


def cart_x(t):
    p = 0.0 if 13.5 <= t <= 64.2 else 1 - ease((t - SAW_IN) / 5.5) if t < 13.5 else ease((t - 64.2) / 3.2)
    return 300 - 860 * p


def saw_speed(t):
    """Blade speed, 0..1."""
    return ease((t - 10.0) / 8.5) ** 1.5 * (1 - ease((t - 64.0) / 3.4))


def cutting(t):
    """(cut index, x of the contact point) while the blade is in metal."""
    for k, (h, a, b) in enumerate(CUTS):
        if a <= t < b:
            x = saw_pos(t)[0] + BLADE_R - 4
            w = outer(h)
            if h < 100 and abs(x - CX) < inner(h):
                return None                  # the gap between the legs
            return (k, x) if abs(x - CX) <= w else None
    return None


# --- crane -----------------------------------------------------------------
CRANE_IN = (70.0, 73.4)


def _pull(k, side, att, taut, snap, free, lead, run, lift, sway):
    t = 70.0 + 10 * k
    return dict(k=k, t0=t, side=side, att=t + att, taut=t + taut, snap=t + snap, free=t + free,
                lead=lead, run=run, lift=lift, sway=sway)


# lead: trolley offset when the metal gives; run: how far it travels on before the hook opens
PULLS = [
    _pull(0, 1, 5.0, 6.0, 7.0, 7.7, 60, 210, 20, 9),
    _pull(1, -1, 2.6, 3.6, 5.0, 5.8, 80, 260, 40, 11),
    _pull(2, 1, 2.6, 3.6, 5.0, 5.9, 90, 330, 50, 12),
    _pull(3, -1, 2.5, 3.5, 4.8, 5.7, 110, 360, 60, 13),
    _pull(4, 1, 2.5, 3.5, 5.1, 6.0, 120, 330, 70, 13),
    _pull(5, -1, 2.4, 3.4, 4.3, 4.95, 90, 400, 90, 12),
    _pull(6, 1, 2.2, 3.2, 6.0, 7.1, 230, 330, 110, 12),
    _pull(7, -1, 2.2, 3.2, 5.0, 6.3, 210, 260, 120, 5),
]


def crane_dx(t):
    return 1500 * (1 - ease((t - CRANE_IN[0]) / (CRANE_IN[1] - CRANE_IN[0])))


def trolley(t):
    """Trolley x position on the jib."""
    prev = 1250.0
    for p in PULLS:
        x0, x1 = CX + p["side"] * p["lead"], CX + p["side"] * (p["lead"] + p["run"])
        start = max(p["t0"], CRANE_IN[1] - 0.6)
        if t < p["taut"]:
            return prev + (CX - prev) * ease((t - start) / (p["att"] - start - 0.9))
        if t < p["snap"]:
            return CX + (x0 - CX) * ease((t - p["taut"]) / (0.6 * (p["snap"] - p["taut"])))
        if t < p["t0"] + 10:
            return x0 + (x1 - x0) * ease((t - p["snap"]) / (p["free"] - p["snap"] + 0.5))
        prev = x1
    return prev


# --- bending of the standing tower --------------------------------------------
def bend(t, h):
    """Sideways offset of the standing tower at height h."""
    k = 1.6
    lean = 13 * ease((t - 58.5) / 8.0)
    wob = 0.0
    for i, (_, a, b) in enumerate(CUTS):
        s = 1.2 if i == 0 else 3.6 if i == 1 else 2.6
        on = ease((t - a) / 0.6) if t < b else math.exp(-1.6 * (t - b))
        if t > a:
            wob += on * s * math.sin(t * 9.5 + i)
    y = (lean + wob) * (h / TOP) ** k
    for p in PULLS:
        if t <= p["taut"]:
            break
        ref = SECTIONS[p["k"]]["h1"]
        amp = p["sway"] * p["side"]
        if t < p["snap"]:
            u = (t - p["taut"]) / (p["snap"] - p["taut"])
            a = amp * (ease(u) + (0.35 * math.sin(u * 15) * (1 - u) if p["k"] in (1, 6) else 0))
        else:
            s = t - p["snap"]
            a = amp * math.exp(-1.1 * s) * math.cos(9.0 * s)
        y += a * (h / ref) ** k
    return y


def buzz(t):
    """Whole-tower shiver while the blade is in metal."""
    return 0.9 * math.sin(t * 83) if cutting(t) else 0.0


def standing_pose(t, h0):
    """Pivot (x, y) at the foot of a standing section, and its angle."""
    slope = (bend(t, h0 + 4) - bend(t, h0)) / 4 if h0 else 0.0
    return CX + bend(t, h0) + buzz(t), GROUND, math.atan(slope)
