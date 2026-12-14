"""Glum's four body shapes. The look itself is drawn by custom.py; this file is the shape
source it reads: proportions (SHAPE), cracks, eyes, mouths, and the box layout that fixes each
stage's height (unit) and the logic's distances (anatomy, heart). It began as the block-display
body (archived 2026-12-14), which is why it still builds boxes with materials.

Authoring space: feet at the origin, +Y up, +Z is his face. Lengths are fractions of the
stage height (about 1.0 = the top of the idle flame); config.SCALE turns them into blocks.

build(stage, body, flame, i) returns every part, always in the same order, as
(name, layer, material, centre, scale, left rotation, right rotation). A hidden part has size 0.
layer: "f" changes every keyframe (flame), "b" moves with the body, "o" orbiting embers.
Flame tips and leaves are cubes turned by a fixed right rotation and then stretched or
flattened, which makes them pointed.
"""
import functools
import math

from . import config as C
from . import quat as Q
from .expressions import BY_NAME, N, state

FIRE_TALL = 1.4       # the vanilla fire model reaches this far above its block
# right rotation that turns a square footprint into a diamond, for pointed leaves
LEAF = Q.ry(45)
ROOT2 = math.sqrt(2)
# right rotation that stands a cube on one corner, and the width and height of the result
DROP = Q.axis((-0.70710678, 0.0, 0.70710678), 54.7356103)
DROP_W, DROP_H = 1.6329932, 1.7320508


# segs: body segments (y0, y1, width) measured from the hip
# eye: (height as a fraction of the body, half spacing, size) the last two as fractions of the width
SHAPE = {
    1: dict(leg=(0.125, 0.19, 0.19), legx=0.175, segs=[(0.0, 0.47, 0.68)], flame=(0.64, 0.47), arm=(0.14, 0.125),
            eye=(0.56, 0.205, 0.215), ridges=3, cracks=5, embers=2, leaves=2, sparks=0),
    2: dict(leg=(0.125, 0.17, 0.17), legx=0.155, segs=[(0.0, 0.49, 0.60)], flame=(0.58, 0.45), arm=(0.15, 0.125),
            eye=(0.60, 0.205, 0.215), ridges=6, cracks=9, embers=4, leaves=2, sparks=2),
    3: dict(leg=(0.12, 0.14, 0.15), legx=0.130, segs=[(0.0, 0.27, 0.46), (0.265, 0.53, 0.49)], flame=(0.55, 0.43), arm=(0.18, 0.115),
            eye=(0.66, 0.200, 0.205), ridges=8, cracks=13, embers=3, leaves=2, sparks=2),
    4: dict(leg=(0.125, 0.19, 0.20), legx=0.170, segs=[(0.0, 0.30, 0.50), (0.295, 0.60, 0.55)], flame=(0.57, 0.36), arm=(0.19, 0.12),
            eye=(0.73, 0.195, 0.200), ridges=12, cracks=22, embers=4, leaves=4, sparks=2),
}

# cracks: (face, [(u, v), ...]) ; u in -1..1 across the flat face, v in 0..1 up the body.
# Listed by importance: a stage uses the first `cracks` segments.
CRACKS = {
    1: [("front", [(0.10, 0.03), (-0.04, 0.14), (0.08, 0.22)]), ("right", [(0.15, 0.08), (-0.20, 0.55)]),
        ("back", [(-0.15, 0.08), (0.12, 0.62)]), ("left", [(-0.10, 0.10), (0.25, 0.48)])],
    2: [("front", [(0.08, 0.03), (-0.08, 0.14), (0.06, 0.22)]), ("front", [(-0.82, 0.06), (-0.70, 0.24), (-0.84, 0.40)]),
        ("front", [(0.82, 0.08), (0.88, 0.36)]), ("right", [(0.1, 0.06), (-0.2, 0.34), (0.05, 0.66)]),
        ("left", [(-0.1, 0.08), (0.25, 0.44)]), ("back", [(-0.35, 0.08), (-0.18, 0.48)]),
        ("back", [(0.35, 0.22), (0.22, 0.80)])],
    3: [("front", [(0.04, 0.03), (-0.14, 0.15), (0.08, 0.28), (-0.02, 0.38)]), ("front", [(-0.84, 0.06), (-0.66, 0.24), (-0.86, 0.40)]),
        ("front", [(0.82, 0.10), (0.62, 0.22), (0.80, 0.42)]), ("right", [(0.1, 0.06), (-0.2, 0.30), (0.1, 0.55)]),
        ("left", [(-0.1, 0.10), (0.2, 0.36), (-0.1, 0.66)]), ("back", [(-0.35, 0.07), (-0.18, 0.46)]),
        ("back", [(0.35, 0.16), (0.20, 0.52), (0.34, 0.82)])],
    4: [("front", [(0.02, 0.03), (-0.16, 0.15), (0.08, 0.28), (-0.10, 0.42), (0.02, 0.54)]), ("front", [(-0.16, 0.15), (-0.52, 0.28), (-0.50, 0.40)]),
        ("front", [(0.08, 0.28), (0.46, 0.40), (0.58, 0.55)]), ("front", [(-0.86, 0.05), (-0.72, 0.20), (-0.90, 0.34)]),
        ("front", [(0.84, 0.06), (0.68, 0.18), (0.86, 0.32)]), ("right", [(0.1, 0.06), (-0.25, 0.28), (0.15, 0.50), (-0.05, 0.72)]),
        ("left", [(-0.1, 0.08), (0.25, 0.30), (-0.15, 0.52)]), ("back", [(-0.40, 0.06), (-0.18, 0.30), (-0.36, 0.56)]),
        ("back", [(0.36, 0.14), (0.16, 0.44), (0.38, 0.70), (0.22, 0.90)])],
}

# eye shapes: four glowing slots (x, y, width, height, angle) in eye units, +x outward:
# two orange rim slots behind two yellow core slots. A negative angle droops the outer end.
_OFF = (0, 0, 0, 0, 0)
EYES = {
    "neutral": [(0, 0, 0.78, 1.28, -10), (0, -0.03, 1.14, 0.84, -10), (0.02, -0.02, 0.56, 0.92, -10), (0.01, -0.05, 0.82, 0.54, -10)],
    "content": [(0, 0.02, 0.80, 1.08, -4), (0, 0.0, 1.14, 0.70, -4), (0.02, 0.02, 0.58, 0.76, -4), (0.01, 0.0, 0.82, 0.44, -4)],
    "sad": [(0.02, -0.22, 0.84, 0.78, -26), (-0.04, -0.28, 1.18, 0.50, -26), (-0.02, -0.27, 0.62, 0.50, -26), (-0.10, -0.34, 0.74, 0.28, -26)],
    "wide": [(0, 0.02, 0.98, 1.60, -5), (0, -0.02, 1.42, 1.06, -5), (0.02, 0.0, 0.72, 1.18, -5), (0.01, -0.04, 1.04, 0.72, -5)],
    "happy": [(-0.30, -0.02, 0.94, 0.46, 40), (0.30, -0.02, 0.94, 0.46, -40), (-0.30, -0.02, 0.76, 0.24, 40), (0.30, -0.02, 0.76, 0.24, -40)],
    "closed": [(-0.28, -0.13, 0.74, 0.30, -4), (0.28, -0.13, 0.74, 0.30, 4), (-0.27, -0.13, 0.62, 0.13, -4), (0.27, -0.13, 0.62, 0.13, 4)],
    "yuck": [(0.0, 0.23, 1.10, 0.44, 28), (0.0, -0.23, 1.10, 0.44, -28), (0.0, 0.23, 0.94, 0.23, 28), (0.0, -0.23, 0.94, 0.23, -28)],
    "angry": [(0.0, -0.04, 0.92, 0.84, 24), (0.0, -0.08, 1.18, 0.56, 24), (0.02, -0.07, 0.62, 0.54, 24), (0.01, -0.10, 0.80, 0.34, 24)],
    "blink": [(0, -0.09, 1.16, 0.28, -6), _OFF, (0, -0.09, 1.00, 0.12, -6), _OFF],
}
# mouth shapes: two dark bars (x, y, width, height, angle) in eye units
MOUTHS = {
    "frown": [(-0.22, 0, 0.56, 0.20, 30), (0.22, 0, 0.56, 0.20, -30)],
    "pout": [(-0.20, 0, 0.58, 0.22, 42), (0.20, 0, 0.58, 0.22, -42)],
    "smile": [(-0.22, 0, 0.56, 0.19, -32), (0.22, 0, 0.56, 0.19, 32)],
    "flat": [(-0.13, 0, 0.34, 0.14, 0), (0.13, 0, 0.34, 0.14, 0)],
    "open": [(0, -0.05, 0.50, 0.50, 0), (0, -0.05, 0.46, 0.46, 45)],
}


class _Builder:
    def __init__(self, stage, body):
        self.s = SHAPE[stage]
        self.stage = stage
        self.b = body
        self.leg_h = self.s["leg"][0]
        self.hip = self.leg_h * (1 - 0.38 * body["squat"])
        self.parts = []
        br = body["breath"]
        self.sy, self.sx = 1 + 0.030 * br, 1 - 0.016 * br
        self.tilt = Q.mul(Q.ry(body["yaw"]), Q.rx(body["pitch"]), Q.rz(body["roll"]))

    def raw(self, name, layer, mat, c, size, q=Q.IDENTITY, r=Q.IDENTITY):
        self.parts.append((name, layer, mat, tuple(c), tuple(max(0.0, v) for v in size), q, r))

    def on_body(self, name, layer, mat, c, size, q=Q.IDENTITY, r=Q.IDENTITY):
        """c is relative to the hip; applies breathing, then the whole-body tilt"""
        c = (c[0] * self.sx, c[1] * self.sy, c[2] * self.sx)
        size = (size[0] * self.sx, size[1] * self.sy, size[2] * self.sx)
        c = Q.rotate(self.tilt, c)
        c = (c[0], c[1] + self.hip + self.b["lift"], c[2])
        self.raw(name, layer, mat, c, size, Q.mul(self.tilt, q), r)

    # ---------------------------------------------------------------- surfaces
    def seg_at(self, y):
        found = self.s["segs"][0]
        for seg in self.s["segs"]:
            if y >= seg[0]:
                found = seg
        return found

    @property
    def top(self):
        return self.s["segs"][-1][1]

    @property
    def width(self):
        return self.s["segs"][-1][2]

    def legs(self):
        lh, lw, ld = self.s["leg"]
        h = self.hip + 0.02
        lift = self.b["lift"]
        for side in (-1, 1):
            x = side * self.s["legx"]
            self.raw(f"leg{side}", "b", "bark", (x, lift + h / 2, 0.015), (lw, h, ld), Q.rz(side * (6 if self.stage == 4 else 2)))
        for side in (-1, 1) if self.stage > 1 else ():
            # a glowing chip at each toe
            x = side * (self.s["legx"] + lw * 0.16)
            self.raw(f"toe{side}", "b", "crack", (x, lift + 0.018, 0.015 + ld * 0.44), (lw * 0.58, 0.030, ld * 0.16))

    def torso(self):
        for k, (y0, y1, w) in enumerate(self.s["segs"]):
            h = y1 - y0
            cy = (y0 + y1) / 2
            # two crossed boxes read as a rounded log; the first shows wood rings underneath
            self.on_body(f"log{k}a", "b", "rings", (0, cy, 0), (w, h, w * 0.80))
            self.on_body(f"log{k}b", "b", "bark", (0, cy + 0.001, 0), (w * 0.80, h - 0.006, w))
        # ragged embers along the bottom edge: (x, z, length, height, facing)
        w = self.s["segs"][0][2]
        chips = [(-0.27, 0.50, 0.24, 0.050, 0), (0.30, 0.50, 0.17, 0.085, 0), (0.50, -0.12, 0.30, 0.055, 90),
                 (-0.50, 0.14, 0.24, 0.075, 90)][:self.s["embers"]]
        for k, (x, z, length, tall, yaw) in enumerate(chips):
            size = (length * w, tall * w, 0.012) if yaw == 0 else (0.012, tall * w, length * w)
            self.on_body(f"glow{k}", "b", "crack", (x * w, tall * w / 2 + 0.002, z * w * 1.004), size)

    def ridges(self):
        """strips of bark standing proud of the log: a ragged outline and a jagged rim"""
        top = self.top
        # (angle, bottom, top) as fractions of the body; above 1 sticks up past the rim
        spots = [(225, 0.00, 1.16), (315, 0.14, 1.05), (135, 0.08, 1.12), (45, 0.00, 0.34), (270, 0.30, 1.10), (180, 0.40, 1.13),
                 (90, 0.04, 0.40), (45, 0.76, 1.04), (180, 0.02, 0.30), (315, 0.00, 0.10), (270, 0.00, 0.20), (90, 0.80, 1.09)]
        for k, (a, v0, v1) in enumerate(spots[:self.s["ridges"]]):
            y0, y1 = v0 * top, v1 * top
            w = self.seg_at(min(top, (y0 + y1) / 2))[2]
            r = math.radians(a)
            diagonal = a % 90 != 0
            reach = w * (0.575 if diagonal else 0.487)
            side = 0.0 if diagonal else w * (0.19 if k % 2 else -0.17)
            x = math.sin(r) * reach + math.cos(r) * side
            z = math.cos(r) * reach - math.sin(r) * side
            self.on_body(f"ridge{k}", "b", ("char", "rings", "bark")[k % 3], (x, (y0 + y1) / 2, z), (w * 0.17, y1 - y0, w * 0.12), Q.ry(a))

    def cracks(self):
        used = 0
        for face, pts in CRACKS[self.stage]:
            for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
                if used >= self.s["cracks"]:
                    return
                y0, y1 = v0 * self.top, v1 * self.top
                w = self.seg_at((y0 + y1) / 2)[2]
                half = w * 0.40
                dx, dy = (u1 - u0) * half, y1 - y0
                length = math.hypot(dx, dy) + 0.010
                ang = math.degrees(math.atan2(dy, dx))
                mu, my = (u0 + u1) / 2 * half, (y0 + y1) / 2
                d = w / 2 + 0.001 + 0.0005 * (used % 3)      # overlapping joints must not flicker
                yaw = {"front": 0, "right": 90, "back": 180, "left": 270}[face]
                c = Q.rotate(Q.ry(yaw), (mu, 0, d))
                thick = {1: 0.030, 2: 0.025, 3: 0.021, 4: 0.019}[self.stage] * (1.0 if used % 3 else 1.3)
                self.on_body(f"crack{used}", "b", "crack", (c[0], my, c[2]), (length, thick, 0.008), Q.mul(Q.ry(yaw), Q.rz(ang)))
                used += 1

    def face_numbers(self):
        v, sx, size = self.s["eye"]
        ey = v * self.top
        w = self.seg_at(ey)[2]
        return ey, sx * w, size * w, w / 2

    def face(self):
        ey, ex, e, d = self.face_numbers()
        b = self.b
        for side, key, big in ((-1, "eye_l", 1.0), (1, "eye_r", 1.16)):
            shape, k = b[key]
            u = e * big * k
            x = side * ex
            for n, (bx, by, bw, bh, ang) in enumerate(EYES[shape]):
                mat = ("eye_rim", "eye_rim", "eye_core", "eye_core")[n]
                self.on_body(f"eye{side}_{n}", "b", mat, (x + side * bx * u, ey + by * u, d + 0.002 + n * 0.0016),
                             (bw * u, bh * u, 0.008 if bw else 0), Q.rz(side * ang))
        shape, k = b["mouth"]
        for n, (bx, by, bw, bh, ang) in enumerate(MOUTHS[shape]):
            self.on_body(f"mouth{n}", "b", "mouth", (bx * e * k, ey - e * 0.82 + by * e * k, d + 0.009 + n * 0.001),
                         (bw * e * k, bh * e * k, 0.008), Q.rz(ang))
        ck = b["cheek"]
        for side in (-1, 1):
            at = (side * ex * 1.38, ey - e * 0.92)
            if ck > 0.02:
                self.on_body(f"cheek{side}", "b", "cheek", (at[0], at[1], d + 0.016 * ck),
                             (e * 0.80 * ck, e * 0.52 * ck, 0.052 * ck), Q.rz(side * 8))
            else:
                self.on_body(f"cheek{side}", "b", "cheek", (at[0], at[1], d - 0.03), (0, 0, 0))

    def arms(self):
        """returns the hand positions relative to the hip (used by the flame fists)"""
        if not self.s["arm"]:
            return {}
        length, thick = self.s["arm"]
        guardian = self.stage == 4
        w = self.seg_at(self.top * (0.62 if guardian else 0.42))[2]
        hands = {}
        for side, key in ((-1, "arm_l"), (1, "arm_r")):
            splay, fwd = self.b[key]
            splay += 24                                  # stubby arms stick out from the sides
            if guardian:
                splay += 14
                if self.b[key][0] < 0:                   # his fists stay clear of his face
                    splay, fwd = 18, fwd * 0.55
            splay += (4 - splay) * self.b["punch"]             # a strike drives both arms straight ahead
            shoulder = (side * (w / 2 + thick * 0.05), self.top * (0.66 if guardian else 0.45), 0.02 + 0.10 * self.b["punch"])
            q = Q.mul(Q.rx(-fwd), Q.rz(side * splay))
            if not guardian and self.b[key][0] < 0:      # eating: arms reach round to hold the log under his face
                ey, _, e, front = self.face_numbers()
                shoulder = (side * w * 0.41, ey - e * 1.05, front * 0.84)
                q = Q.mul(Q.ry(-side * 36), Q.rx(-fwd))
            down = Q.rotate(q, (0, -1, 0))
            c = Q.add(shoulder, Q.scale(down, length * 0.40))
            self.on_body(f"arm{side}", "b", "bark", c, (thick * 1.05, length, thick), q)
            if self.stage > 1:                           # the Ember's arms are plain stubs
                end = Q.add(shoulder, Q.scale(down, length * (0.98 if guardian else 0.88)))
                self.on_body(f"hand{side}", "b", "char", end, (thick * 1.20, thick * 0.92, thick * 1.14), q)
            hands[side] = Q.add(shoulder, Q.scale(down, length * 1.32))
        return hands

    def sapling(self):
        w, top = self.width, self.top
        droop, sway = self.b["droop"], self.b["sway"]
        branch = self.stage == 4
        root = (w * 0.38, top - 0.02, w * 0.34)
        length = {1: 0.25, 2: 0.23, 3: 0.23, 4: 0.33}[self.stage]
        q = Q.mul(Q.rz(-34 - sway * 0.6 - droop * 0.8), Q.rx(droop * 0.4))
        up = Q.rotate(q, (0, 1, 0))
        thick = 0.050 if branch else 0.036
        self.on_body("stem", "b", "stem", Q.add(root, Q.scale(up, length / 2)), (thick, length, thick), q)
        tip = Q.add(root, Q.scale(up, length * 0.96))
        mid = Q.add(root, Q.scale(up, length * 0.55))
        ends = []
        if branch:
            for k, (at, ang, ln) in enumerate(((mid, 62, 0.17), (mid, -80, 0.15))):
                q2 = Q.mul(Q.rz(ang - sway - droop * 0.6), Q.ry(20 - 40 * k))
                u2 = Q.rotate(q2, (0, 1, 0))
                self.on_body(f"twig{k}", "b", "stem", Q.add(at, Q.scale(u2, ln / 2)), (thick * 0.6, ln, thick * 0.6), q2)
                ends.append(Q.add(at, Q.scale(u2, ln * 0.95)))
        big = {1: 0.30, 2: 0.31, 3: 0.29, 4: 0.26}[self.stage]
        # (anchor, direction in degrees, yaw, length)
        spots = {1: [(tip, 18, 6, big), (tip, 146, -6, big * 0.9)],
                 2: [(tip, 18, 6, big), (tip, 146, -6, big * 0.9), (tip, 82, 50, big * 0.6), (mid, 168, 20, big * 0.55)],
                 3: [(tip, 18, 6, big), (tip, 146, -6, big * 0.9), (tip, 84, 50, big * 0.7), (mid, 170, 20, big * 0.6)],
                 4: [(tip, 80, 8, big), (tip, 156, -12, big * 0.9), (ends[1] if ends else tip, 112, 25, big),
                     (ends[0] if ends else tip, 22, -10, big), (ends[0] if ends else tip, -34, 30, big * 0.85),
                     (tip, 10, 45, big * 0.9)]}[self.stage][:self.s["leaves"]]
        for k, (at, ang, yaw, size) in enumerate(spots):
            low = -1 if ang < 90 else 1
            a = ang + sway * (1.2 if k % 2 else 0.8) + droop * 1.1 * low
            ql = Q.mul(Q.ry(yaw), Q.rz(a), Q.rx(66))
            c = Q.add(at, Q.rotate(ql, (size * 0.50, 0, 0)))
            self.on_body(f"leaf{k}", "b", "leaf" if k % 2 == 0 else "leaf2", c,
                         (size / ROOT2, 0.020, size * 0.60 / ROOT2), ql, LEAF)

    # ---------------------------------------------------------------- flame
    def flame(self, f, i, hands):
        fw, fh = self.s["flame"]
        base = self.top - 0.015
        H = fh * f["h"]
        W = fw * f["w"]
        amp = f["amp"]
        roll, pitch = f["roll"], f["pitch"]

        def flick(m, ph):
            return math.sin(2 * math.pi * (i * m / N + ph))

        def lean(x, z, u, ph, extra=0.0):
            """where a flame column sits at fraction u of the flame height, and how it tips"""
            r = roll * u + extra + amp * 7.0 * u * flick(1, ph)
            p = pitch * u + amp * 5.0 * u * flick(2, ph + 0.31)
            q = Q.mul(Q.rz(r), Q.rx(p))
            at = Q.rotate(q, (0, u * H, 0))
            return (x * W + at[0], base + at[1], z * W + at[2]), q

        def column(name, mat, x, z, w, u0, u1, ph, m=2, tip=0.0, point=False):
            """one upright block of flame from fraction u0 to u1; its top flickers up and down.
            A point is a corner-stood cube, used for the tips."""
            hi = u1 * (1 + amp * (0.13 * flick(m, ph) + 0.06 * flick(3, ph * 2.3)))
            lo = u0 * (1 + amp * 0.09 * flick(m, ph))
            c, q = lean(x, z, (lo + hi) / 2, ph * 0.4, tip)
            wd = w * W * (1 + amp * 0.08 * flick(m, ph + 0.5))
            if point:
                self.on_body(name, "f", mat, c, (wd * 1.25 / DROP_W, (hi - lo) * H * 1.35 / DROP_H, wd * 1.25 / DROP_W),
                             Q.mul(q, Q.ry(amp * 6 * flick(1, ph + 0.6))), DROP)
            else:
                self.on_body(name, "f", mat, c, (wd, (hi - lo) * H, wd), q)

        def fire(name, x, z, w, u0, u1, yaw, ph):
            """the vanilla fire model: the game animates its pixels, we stretch and sway it"""
            hi = u1 * (1 + amp * 0.10 * flick(2, ph))
            sy = (hi - u0) * H / FIRE_TALL
            c, q = lean(x, z, u0, ph * 0.4)
            c = Q.add(c, Q.rotate(q, (0, sy / 2, 0)))
            wd = w * W * (1 + amp * 0.06 * flick(1, ph + 0.4))
            self.on_body(name, "f", "fire", c, (wd, sy, wd), Q.mul(q, Q.ry(yaw + amp * 6 * flick(1, ph))))

        self.on_body("bed", "b", "bed", (0, self.top + 0.004, 0), (self.width * 0.74, 0.014, self.width * 0.74), Q.ry(45))
        s = self.stage
        fire("fire0", 0.0, 0.05, 0.62, 0.0, 0.66, 45, 0.10)
        if s in (1, 2):
            column("ob", "f_orange", -0.03, -0.06, 0.60, 0.0, 0.42, 0.00)
            column("oc", "f_orange", -0.12, 0.00, 0.34, 0.32, 0.80, 0.27, point=True)
            column("ot", "f_red", -0.02, -0.02, 0.22, 0.62, 1.06, 0.46, m=3, point=True)
            column("rl", "f_red", -0.37, 0.02, 0.28, 0.0, 0.62, 0.13, tip=9, point=True)
            column("rr", "f_red", 0.35, -0.04, 0.27, 0.0, 0.52, 0.61, tip=-9, point=True)
            column("yf", "f_yellow", 0.05, 0.30, 0.40, -0.14, 0.34, 0.18, point=True)
            column("rb", "f_red", 0.16, -0.30, 0.30, 0.10, 0.78, 0.80, point=True)
            if s == 2:
                column("om", "f_orange", 0.22, 0.12, 0.24, 0.18, 0.72, 0.66, m=3, point=True)
                column("rlt", "f_red", -0.42, 0.02, 0.15, 0.50, 0.86, 0.38, m=3, tip=14, point=True)
                column("yb", "f_yellow", -0.06, -0.31, 0.34, -0.14, 0.30, 0.58, point=True)
        else:
            column("ob", "f_orange", 0.0, -0.05, 0.62, 0.0, 0.36, 0.00)
            column("yf", "f_yellow", 0.04, 0.31, 0.42, -0.14, 0.36, 0.18, point=True)
            column("yb", "f_yellow", -0.05, -0.31, 0.34, -0.14, 0.30, 0.58, point=True)
            column("ht", "f_hot", -0.02, 0.45, 0.16, -0.08, 0.17, 0.72, m=3, point=True)
            # the crown: three separate tips with sky between them
            for tag, x, spread, tall, ph in (("m", -0.03, 0.0, 1.06, 0.05), ("l", -0.33, 18.0, 0.82, 0.55), ("r", 0.33, -18.0, 0.74, 0.80)):
                column(f"{tag}0", "f_orange", x, 0.0, 0.31, 0.18, tall * 0.62, ph, tip=spread)
                column(f"{tag}1", "f_orange" if tag == "m" else "f_red", x * 1.10, 0.0, 0.24, tall * 0.48, tall * 0.84, ph + 0.2,
                       tip=spread, point=True)
                column(f"{tag}2", "f_red", x * 1.16 + 0.05, 0.0, 0.13, tall * 0.74, tall * 1.02, ph + 0.4, m=3, tip=spread * 1.2, point=True)
            column("rl", "f_red", -0.45, 0.08, 0.22, 0.0, 0.52, 0.13, tip=10, point=True)
            column("rr", "f_red", 0.45, -0.06, 0.22, 0.0, 0.44, 0.61, tip=-10, point=True)
            if s == 4:
                column("rb", "f_red", 0.14, -0.38, 0.30, 0.0, 0.66, 0.80, point=True)
        for k in range(self.s["sparks"]):
            u = ((i / N) + 0.5 * k + 0.1) % 1.0
            vis = max(0.0, math.sin(math.pi * (u * 1.25 - 0.12)))
            size = 0.036 * vis * min(1.2, f["h"])
            x = (-1) ** k * W * (0.40 + 0.22 * u)
            self.on_body(f"spark{k}", "f", "spark", (x, base + H * (0.60 + 0.70 * u), W * 0.12 * (1 - 2 * k)), (size, size, size))
        if s == 4:
            self.fists(f, i, hands, flick, amp)

    def fists(self, f, i, hands, flick, amp):
        """two big flames hanging from his arms: round and yellow below, red tongues above"""
        F = 0.235 * (0.60 + 0.40 * min(1.4, f["h"]))
        for side in (-1, 1):
            x, y, z = hands[side]
            x += side * F * 0.14
            ph = 0.2 if side < 0 else 0.7
            grow = 1 + 0.09 * amp * flick(2, ph)
            rise = 1 + 0.15 * amp * flick(3, ph + 0.3)

            def part(name, mat, dx, dy, dz, w, h, ang, point=False):
                q = Q.rz(-side * ang + amp * 5 * flick(1, ph))
                at = (x + side * dx * F, y + dy * F, z + dz * F)
                if point:
                    self.on_body(f"fist{side}{name}", "f", mat, at, (w * F * 1.2 / DROP_W, h * F * 1.3 / DROP_H, w * F * 1.2 / DROP_W), q, DROP)
                else:
                    self.on_body(f"fist{side}{name}", "f", mat, at, (w * F, h * F, w * F * 0.92), q)

            part("a", "f_orange", 0.0, -0.46, 0.0, 0.92 * grow, 0.96, 0, True)
            part("b", "f_orange", 0.0, -0.16, 0.0, 0.94 * grow, 0.58, 4)
            part("c", "f_yellow", -0.05, -0.28, 0.28, 0.58 / grow, 0.62, 0)
            part("d", "f_orange", 0.10, 0.30 * rise, 0.0, 0.70, 0.76 * rise, 8, True)
            part("e", "f_red", 0.24, 0.74 * rise, 0.0, 0.44, 0.72 * rise, 15, True)
            part("f", "f_red", -0.32, 0.48 * rise, -0.1, 0.28, 0.64 * rise, -8, True)

    def embers(self):
        if self.stage != 3:
            return
        for k, y in enumerate((0.64, 0.86, 0.72, 0.60, 0.90, 0.76)):
            a = math.radians(60 * k)
            c = (math.sin(a) * 0.47, y, math.cos(a) * 0.47)
            size = 0.036 if k % 2 == 0 else 0.026
            self.raw(f"ember{k}", "o", "ember", c, (size,) * 3, Q.ry(60 * k))


def build(stage, body, flame, i):
    b = _Builder(stage, body)
    b.legs()
    b.torso()
    b.ridges()
    b.cracks()
    b.face()
    hands = b.arms()
    b.sapling()
    b.flame(flame, i, hands)
    b.embers()
    return b.parts


def extent(part):
    """the part's highest point (fire reaches above its block)"""
    _, _, mat, c, s, q, r = part
    ys = (-0.5, FIRE_TALL - 0.5) if mat == "fire" else (-0.5, 0.5)
    top = -1e9
    for x in (-0.5, 0.5):
        for y in ys:
            for z in (-0.5, 0.5):
                v = Q.rotate(r, (x, y, z))
                top = max(top, c[1] + Q.rotate(q, (v[0] * s[0], v[1] * s[1], v[2] * s[2]))[1])
    return top


@functools.lru_cache(maxsize=None)
def tallness(stage):
    """highest point of the idle loop in authoring units (sparks and orbiting embers aside)"""
    top = 0.0
    for i in range(N):
        body, flame = state(BY_NAME["idle"], i)
        for part in build(stage, body, flame, i):
            if part[1] == "o" or part[0].startswith("spark") or min(part[4]) <= 0:
                continue
            top = max(top, extent(part))
    return top


def unit(stage):
    """blocks per authoring unit: makes the idle height exactly config.SCALE blocks"""
    return C.SCALE[stage] / tallness(stage)


def heart(stage):
    """height of the point Glum folds into during a transformation, blocks"""
    s = SHAPE[stage]
    return (s["leg"][0] + s["segs"][-1][1] * 0.55) * unit(stage)


def anatomy(stage):
    """distances used by the logic: front of the face, mouth height, flame top, half width (blocks)"""
    s = SHAPE[stage]
    k = unit(stage)
    top = s["segs"][-1][1]
    ey = s["eye"][0] * top
    w = max(seg[2] for seg in s["segs"])
    face_w = max(seg[2] for seg in s["segs"] if ey >= seg[0])
    e = s["eye"][2] * face_w
    return dict(face=face_w / 2 * k, mouth=(s["leg"][0] + ey - e * 0.82) * k, top=C.SCALE[stage], half=w / 2 * k,
                body_top=(s["leg"][0] + top) * k, eye=(s["leg"][0] + ey) * k)
