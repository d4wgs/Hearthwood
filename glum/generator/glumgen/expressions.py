"""Expressions as data: what the body, face, arms and flame do on each of the 12 keyframes.

`body(i)` values are sampled every `every` frames and interpolated; `flame` values change on
every frame. Angles are degrees, lengths are fractions of the stage height.
"""
import math

from . import config as C

N = C.BUILD["frames"]


def wave(i, cycles=1, phase=0.0):
    return math.sin(2 * math.pi * (i * cycles / N + phase))


def _body(**over):
    base = dict(breath=0.0, roll=0.0, pitch=0.0, yaw=0.0, lift=0.0, squat=0.0,
                eye_l=("neutral", 1.0), eye_r=("neutral", 1.0),
                cheek=0.0, mouth=("frown", 1.0),
                arm_l=(24.0, 0.0), arm_r=(24.0, 0.0),
                sway=0.0, droop=0.0, punch=0.0)       # punch: 1 = both arms driven straight ahead
    base.update(over)
    return base


def _flame(**over):
    base = dict(h=1.0, w=1.0, roll=0.0, pitch=0.0, amp=1.0)
    base.update(over)
    return base


def _idle(i):
    return _body(breath=wave(i), sway=7 * wave(i, 1, 0.2),
                 arm_l=(24 + 4 * wave(i, 1, 0.1), 0), arm_r=(24 + 4 * wave(i, 1, 0.1), 0))


def _content(i):
    return _body(breath=wave(i), lift=0.010 * max(0, wave(i, 2)), sway=9 * wave(i, 1, 0.2),
                 eye_l=("content", 1.0), eye_r=("content", 1.0),
                 arm_l=(34 + 8 * wave(i, 1), 8), arm_r=(34 + 8 * wave(i, 1), 8))


def _hungry(i):
    return _body(breath=0.5 * wave(i), pitch=14.0, squat=0.25, roll=2.5 * wave(i, 1, 0.3),
                 eye_l=("sad", 1.0), eye_r=("sad", 1.0), mouth=("pout", 1.1),
                 arm_l=(8, 22 + 4 * wave(i)), arm_r=(8, 22 + 4 * wave(i)),
                 sway=3 * wave(i), droop=38.0)


def _curious(i):
    return _body(breath=wave(i), roll=15.0 + 2.0 * wave(i), pitch=5.0, yaw=0.0,
                 eye_l=("neutral", 0.86), eye_r=("wide", 1.0), mouth=("frown", 0.8),
                 arm_l=(18, 0), arm_r=(58, 30), sway=10 * wave(i, 1, 0.1))


def _happy(i):
    up = 1.0 if (i // 3) % 2 else 0.0
    return _body(breath=0.9 if up else -0.8, lift=0.055 * up,
                 eye_l=("happy", 1.12), eye_r=("happy", 1.12), mouth=("frown", 0.85),
                 arm_l=(112 + 14 * up, 10), arm_r=(112 + 14 * up, 10), sway=14 * wave(i, 2))


def _joy(i):
    up = 1.0 if (i // 3) % 2 else 0.0
    return _body(breath=1.5 if up else -1.4, lift=0.13 * up, roll=7 * wave(i, 2),
                 eye_l=("happy", 1.25), eye_r=("happy", 1.25), mouth=("smile", 1.15),
                 arm_l=(140 + 20 * up, 0), arm_r=(140 + 20 * up, 0), sway=18 * wave(i, 2))


def _bite(i):
    """0..1: bites land on frames 1, 5 and 9"""
    return (0.55, 1.0, 0.75, 0.45)[i % 4]


def _eating(i):
    b = _bite(i)
    chew = 1.0 if i % 4 == 1 else 0.0
    return _body(breath=0.6 * chew, pitch=7.0 + 6.0 * chew,
                 eye_l=("happy", 1.05), eye_r=("happy", 1.05), cheek=b,
                 mouth=("open", 1.15) if i % 4 == 0 else ("flat", 0.8),
                 arm_l=(-14, 78 + 8 * chew), arm_r=(-14, 78 + 8 * chew), sway=6 * wave(i, 3))


def _sleeping(i):
    return _body(breath=1.3 * wave(i), squat=0.8, pitch=7.0, roll=4.0,
                 eye_l=("closed", 1.05), eye_r=("closed", 1.05), mouth=("flat", 0.7),
                 arm_l=(10, 8), arm_r=(10, 8), sway=2.5 * wave(i), droop=22.0)


def _yuck(i):
    k = min(1.0, i / 5)
    return _body(pitch=-3.0 - 8.0 * k, yaw=11.0 * math.sin(i * math.pi / 1.5) * (1 if i < 8 else 0),
                 eye_l=("yuck", 1.1), eye_r=("yuck", 1.1), cheek=0.35 + 0.8 * k,
                 mouth=("pout", 0.8), arm_l=(52, 24), arm_r=(52, 24), breath=0.8 * k, sway=10 * wave(i, 3))


def _cough(i):
    # 0-1 wind up, 2-3 lurch forward and spit, then recover
    pitch = (-8, -13, 3, 19, 15, 8, 8, 4, 2, 0, 0, 0)[i]
    breath = (1.2, 1.7, -0.4, -1.8, -0.9, 0, -0.6, 0, 0, 0, 0, 0)[i]
    shut = i < 7
    return _body(pitch=pitch, breath=breath, lift=0.045 if i == 2 else 0.0,
                 eye_l=("yuck" if shut else "sad", 1.1), eye_r=("yuck" if shut else "sad", 1.1),
                 cheek=(1.1, 1.2, 0.0)[min(i, 2)],
                 mouth=("open", 1.35) if 2 <= i < 6 else ("pout", 0.8),
                 arm_l=(40, -20 if i < 2 else 30), arm_r=(40, -20 if i < 2 else 30),
                 sway=(0, -8, 22, -14, 9, -5, 3, -2, 0, 0, 0, 0)[i])


def _stretch(i):
    up = (0.0, 0.2, 0.65, 1.0, 1.0, 0.85, 0.5, 0.2, 0.0, 0.0, 0.0, 0.0)[i]
    eyes = "closed" if i < 5 else ("wide" if i < 8 else "neutral")
    return _body(breath=3.2 * up, pitch=-9 * up, squat=0.8 * max(0, 1 - i / 2), lift=0.02 * up,
                 eye_l=(eyes, 1.0), eye_r=(eyes, 1.0), mouth=("open", 0.6 + 0.9 * up) if up > 0.3 else ("frown", 1.0),
                 arm_l=(18 + 140 * up, -8 * up), arm_r=(18 + 140 * up, -8 * up), sway=14 * up * wave(i, 2))


def _gutter(i):
    return dict(_hungry(0), pitch=19.0, squat=0.6, eye_l=("closed", 1.0), eye_r=("closed", 1.0))


def _attack(i):
    """frames 0-4 wind up, 5-7 the blow (it lands on frame 6), 8-11 recover"""
    pitch = (-4, -9, -14, -18, -19, 6, 27, 24, 17, 10, 4, 0)[i]
    splay = (30, 40, 52, 62, 66, 34, 8, 6, 14, 20, 24, 24)[i]
    forward = (-8, -24, -40, -52, -56, 40, 108, 100, 66, 34, 12, 0)[i]
    lift = (0, 0.01, 0.02, 0.03, 0.035, 0.015, 0, 0, 0, 0, 0, 0)[i]
    punch = (0, 0, 0, 0, 0, 0.6, 1.0, 1.0, 0.7, 0.4, 0.1, 0)[i]
    mouth = ("open", 1.45) if 5 <= i < 9 else ("flat", 0.9)
    eyes = "angry" if i < 10 else "neutral"
    return _body(pitch=pitch, lift=lift, breath=0.9 if i < 5 else -0.7 if i < 9 else 0.0,
                 eye_l=(eyes, 1.08), eye_r=(eyes, 1.08), mouth=mouth,
                 arm_l=(splay, forward), arm_r=(splay, forward), sway=(0, -4, -8, -10, -12, 6, 20, 14, 6, 0, 0, 0)[i],
                 punch=punch)


def _attack_flame(i):
    h = (1.0, 1.05, 1.12, 1.2, 1.25, 1.45, 1.7, 1.55, 1.3, 1.15, 1.05, 1.0)[i]
    return _flame(h=h, w=1.0 + 0.12 * (h - 1), pitch=(0, -4, -8, -10, -12, 4, 16, 12, 6, 2, 0, 0)[i], amp=1.2)


class Expr:
    def __init__(self, id_, name, body, flame, palette, step, every=3, blink=False, enter=6):
        self.id, self.name, self.body, self._flame, self.palette = id_, name, body, flame, palette
        self.step, self.every, self.blink, self.enter = step, every, blink, enter

    def flame(self, i):
        return self._flame(i)


def _eat_flame(i):
    flare = (1.0, 1.55, 1.25, 1.05)[i % 4]
    return _flame(h=flare, w=0.95 + 0.35 * (flare - 1), amp=0.8)


def _cough_flame(i):
    h = (0.85, 0.7, 0.42, 0.45, 0.7, 0.55, 0.72, 0.68, 0.8, 0.85, 0.9, 0.95)[i]
    return _flame(h=h, pitch=(-2, -4, 2, 8, 6, 2, 2, 1, 0, 0, 0, 0)[i], amp=0.45)


def _stretch_flame(i):
    return _flame(h=0.35 + 0.95 * min(1, i / 5), w=0.85 + 0.2 * min(1, i / 5), amp=0.7)


LIST = [
    Expr(0, "idle", _idle, lambda i: _flame(), "normal", step=5, blink=True),
    Expr(1, "content", _content, lambda i: _flame(h=1.14, w=1.05), "bright", step=4, blink=True),
    Expr(2, "hungry", _hungry, lambda i: _flame(h=0.66, w=0.78, pitch=15, amp=1.8), "low", step=3, blink=True),
    Expr(3, "curious", _curious, lambda i: _flame(h=1.05, roll=21, amp=0.8), "normal", step=4, blink=True),
    Expr(4, "happy", _happy, lambda i: _flame(h=1.42, w=1.08, amp=1.25), "happy", step=3),
    Expr(5, "eating", _eating, _eat_flame, "bright", step=3, every=1),
    Expr(6, "sleeping", _sleeping, lambda i: _flame(h=0.40, w=0.72, amp=0.35), "embers", step=8, enter=14),
    Expr(7, "yuck", _yuck, lambda i: _flame(h=0.8 - 0.03 * min(i, 6), amp=1.7), "low", step=2, every=1, enter=5),
    Expr(8, "cough", _cough, _cough_flame, "low", step=2, every=1, enter=3),
    Expr(9, "stretch", _stretch, _stretch_flame, "normal", step=3, every=1, enter=6),
    Expr(10, "joy", _joy, lambda i: _flame(h=1.65, w=1.16, amp=1.4), "happy", step=3),
    Expr(11, "gutter", _gutter, lambda i: _flame(h=0.13, w=0.6, pitch=18, amp=1.5), "embers", step=3, every=1, enter=10),
    Expr(12, "attack", _attack, _attack_flame, "bright", step=2, every=1, enter=3),
]
BY_NAME = {e.name: e for e in LIST}


def _lerp(a, b, t):
    if isinstance(a, tuple):
        if isinstance(a[0], str):                   # eye shapes switch, their size blends
            return (a[0] if t < 0.5 else b[0], a[1] + (b[1] - a[1]) * t)
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    return a + (b - a) * t


def state(expr, i):
    """Body and flame values at keyframe i, with the body interpolated between its keys."""
    i %= N
    a = i - i % expr.every
    b = (a + expr.every) % N
    t = (i - a) / expr.every
    ka, kb = expr.body(a), expr.body(b)
    body = {k: _lerp(ka[k], kb[k], t) for k in ka}
    return body, expr.flame(i)
