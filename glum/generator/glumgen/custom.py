"""Every stage of Glum as custom resource-pack models on item displays (the only look since
2026-12-14; the earlier block-display look is in the archive snapshot).

The same expressions drive them (expressions.py), so health, moods, feeding and growth are
unchanged. About a dozen item displays, each with its own model and textures, replace up to a
hundred block displays. Each stage keeps its original shape (model.SHAPE).

Authoring space is the same as model.py: feet at the origin, +Y up, +Z is his face, lengths
as fractions of the stage height. Geometry inside a model is in "design pixels" around the
part's joint, so every part turns about the right point. The face, flames and glow are
authored once, in the Guardian's proportions, and scaled to the smaller stages.
"""
import functools
import io
import json
import math

import numpy as np
from PIL import Image

from . import config as C
from . import custom_art as art
from . import model
from . import quat as Q
from .expressions import LIST, BY_NAME, N, state
from .pack import NS, floats, num

FOLDER = "custom"
STAGES = (1, 2, 3, 4)
# design pixels per unit of stage height: the small stages get chunkier pixels, like the game's
DP = {1: 32, 2: 40, 3: 52, 4: 64}
REF = 4                                   # shared face, flames and glow use this stage's proportions
PALETTE = {"normal": "hot", "bright": "hot", "happy": "happy", "low": "low", "embers": "embers"}
PALETTES = ("hot", "happy", "low", "embers")
STYLE = {1: "small", 2: "small", 3: "crown", 4: "crown"}
FIST_BASE = 0.235
SPREAD = {1: 0.50, 2: 0.65, 3: 0.82, 4: 1.0}    # how wide the lava veins glow on each stage
FACE_W, FACE_H = 42, 24                   # the face picture, in reference design pixels


def anatomy(stage):
    """the numbers of one stage's body, in units"""
    s = model.SHAPE[stage]
    top, width = s["segs"][-1][1], s["segs"][-1][2]
    v, spacing, size = s["eye"]
    ey = v * top
    eye_w = width
    for y0, _, w in s["segs"]:
        if ey >= y0:
            eye_w = w
    return dict(s=s, top=top, width=width, ey=ey, ex=spacing * eye_w, e=size * eye_w, front=eye_w / 2,
                joint=top * 0.55, flame_w=s["flame"][0], flame_h=s["flame"][1])


A = {s: anatomy(s) for s in STAGES}


# ================================================================ models
class Box:
    def __init__(self, lo, hi, faces, paint, glow=False, rot=None, res=1, tile=None):
        """lo, hi: design pixels from the joint, authoring axes. faces: any of front back xp xn
        up down. paint(face, w, h, t) -> RGBA. rot: (axis, degrees, origin) or (None, (x, y, z),
        origin). res: texture pixels per design pixel, one number or (across, up). tile: faces
        naming the same tile share one picture."""
        self.lo, self.hi, self.faces, self.paint, self.glow, self.rot = lo, hi, faces.split(), paint, glow, rot
        self.res, self.tile = res, tile


class Model:
    def __init__(self, boxes, dp, frames=1, frametime=2, translucent=False, magnify=1.0, smooth=True):
        """smooth: the game blends between animation frames; off for snappy cartoon movement"""
        self.boxes, self.dp, self.frames, self.frametime = boxes, dp, frames, frametime
        self.translucent, self.magnify, self.smooth = translucent, magnify, smooth


def scaled(dp, *values):
    return tuple(v * dp for v in values)


def solid(painter, key, **kw):
    return lambda face, w, h, t: painter(w, h, f"{key}/{face}", **kw)


ALL = "front back xp xn up down"


def _torso(stage):
    a, dp = A[stage], DP[stage]
    s, joint = a["s"], a["joint"]
    boxes = []
    for k, (y0, y1, w) in enumerate(s["segs"]):
        for j, (wx, wz) in enumerate(((w, w * 0.80), (w * 0.80, w))):
            lift = 0.001 * j
            lo = scaled(dp, -wx / 2, y0 - joint + lift, -wz / 2)
            hi = scaled(dp, wx / 2, y1 - joint - lift, wz / 2)
            boxes.append(Box(lo, hi, "front back xp xn", solid(art.bark, f"{stage}log{k}{j}", char_bottom=k == 0,
                                                              char_top=k == len(s["segs"]) - 1)))
            boxes.append(Box(lo, hi, "up down", solid(art.rings, f"{stage}ring{k}{j}")))
    # bark ridges standing proud: a ragged outline and jagged rim (none across the face)
    spots = [(225, 0.00, 1.17), (315, 0.14, 1.06), (135, 0.08, 1.13), (45, 0.00, 0.34), (270, 0.30, 1.11),
             (180, 0.40, 1.14), (90, 0.04, 0.40), (45, 0.78, 1.05), (180, 0.02, 0.30), (315, 0.00, 0.12),
             (270, 0.00, 0.22), (90, 0.82, 1.10)]
    top = a["top"]
    for k, (angle, v0, v1) in enumerate(spots[:s["ridges"]]):
        y0, y1 = v0 * top, v1 * top
        w = s["segs"][0][2]
        for sy0, _, sw in s["segs"]:
            if (y0 + y1) / 2 >= sy0:
                w = sw
        r = math.radians(angle)
        diagonal = angle % 90 != 0
        reach = w * (0.575 if diagonal else 0.487)
        side = 0.0 if diagonal else w * (0.19 if k % 2 else -0.17)
        x = math.sin(r) * reach + math.cos(r) * side
        z = math.cos(r) * reach - math.sin(r) * side
        centre = scaled(dp, x, (y0 + y1) / 2 - joint, z)
        half = scaled(dp, w * 0.08, (y1 - y0) / 2, w * 0.06)
        paint = solid(art.bark if k % 3 else art.char, f"{stage}ridge{k}")
        boxes.append(Box(tuple(c - h for c, h in zip(centre, half)), tuple(c + h for c, h in zip(centre, half)),
                         ALL, paint, rot=("y", angle, centre)))
    return Model(boxes, dp)


def _mouth_y(stage):
    return A[stage]["ey"] - A[stage]["e"] * 0.90


def _crack_lines(stage):
    """per (face, segment): vein segments in that face picture's pixels, plus small side shoots"""
    a, dp = A[stage], DP[stage]
    s, top = a["s"], a["top"]
    out = {}
    r = art.rng_for("shoots", stage)
    used = 0
    clear = (_mouth_y(stage) - a["e"] * 0.35) / top        # front veins stop below the mouth
    for face, points in model.CRACKS[stage]:
        side = {"front": "front", "back": "back", "right": "xp", "left": "xn"}[face]
        extra = []
        for (u0, v0), (u1, v1) in zip(points, points[1:]):
            if used >= s["cracks"]:
                break
            used += 1
            extra.append(((u0, v0), (u1, v1), (0.55 if v0 < 0.25 else 0.30) * SPREAD[stage] ** 2))
            if r.random() < 0.65 and stage > 1:
                mu, mv = (u0 + u1) / 2, (v0 + v1) / 2
                way = 1 if (u1 - u0) * (v1 - v0) < 0 else -1
                extra.append(((mu, mv), (mu + way * r.uniform(0.16, 0.30), mv + r.uniform(0.04, 0.09)), -0.05))
        for (u0, v0), (u1, v1), thick in extra:
            if side == "front":
                if min(v0, v1) >= clear:
                    continue
                v0, v1 = min(v0, clear), min(v1, clear)
            for k, (y0, y1, w) in enumerate(s["segs"]):
                pw = w * 0.80 * dp

                def at(u, v):
                    return ((u * 0.5 + 0.5) * pw, (v * top - y0) * dp)
                p0, p1 = at(u0, v0), at(u1, v1)
                if min(p0[1], p1[1]) < (y1 - y0) * dp and max(p0[1], p1[1]) > 0:
                    out.setdefault((side, k), []).append((p0, p1, thick))
    return out


def _cracks(stage, palette):
    a, dp = A[stage], DP[stage]
    s, joint = a["s"], a["joint"]
    boxes = []
    for (side, k), lines in sorted(_crack_lines(stage).items()):
        y0, y1, w = s["segs"][k]
        half, out = w * 0.40, w / 2 + 0.006
        lo_y, hi_y = y0 - joint, y1 - joint
        lo, hi = {"front": ((-half, lo_y, out - 0.002), (half, hi_y, out)),
                  "back": ((-half, lo_y, -out), (half, hi_y, -out + 0.002)),
                  "xp": ((out - 0.002, lo_y, -half), (out, hi_y, half)),
                  "xn": ((-out, lo_y, -half), (-out + 0.002, hi_y, half))}[side]
        boxes.append(Box(scaled(dp, *lo), scaled(dp, *hi), side,
                         lambda f, pw, ph, t, ls=lines, base=y0 * dp: art.veins(pw, ph, t, palette, ls, base, SPREAD[stage]),
                         glow=True))
    # ragged embers along the bottom edge: (x, z, length, height, facing sideways)
    w = s["segs"][0][2]
    chips = [(-0.27, 0.50, 0.24, 0.050, False), (0.30, 0.50, 0.17, 0.085, False), (0.50, -0.12, 0.30, 0.055, True),
             (-0.50, 0.14, 0.24, 0.075, True)][:s["embers"]]
    for n, (x, z, length, tall, sideways) in enumerate(chips):
        half = length * w / 2
        if sideways:
            edge = math.copysign(w / 2 + 0.008, x)
            lo, hi = (edge - 0.001, -joint, z * w - half), (edge + 0.001, tall * w - joint, z * w + half)
            face = "xp" if x > 0 else "xn"
        else:
            edge = w / 2 + 0.008
            lo, hi = (x * w - half, -joint, edge - 0.001), (x * w + half, tall * w - joint, edge + 0.001)
            face = "front"
        boxes.append(Box(scaled(dp, *lo), scaled(dp, *hi), face,
                         lambda f, pw, ph, t, n=n: art.swirl(pw, ph, t, palette, f"chip{n}"), glow=True))
    # the bed of coals the flame stands on
    r = a["width"] * 0.40
    boxes.append(Box(scaled(dp, -r, a["top"] - joint + 0.001, -r), scaled(dp, r, a["top"] - joint + 0.008, r), "up",
                     lambda f, pw, ph, t: art.coals(pw, ph, t, palette, "bed"), glow=True))
    return Model(boxes, dp, frames=16, frametime=2 if palette == "low" else 3)


def _face_slots(body, blink):
    """eye and mouth rectangles in face-picture pixels, from the middle of the picture"""
    a, dp = A[REF], DP[REF]
    ey, ex, e = a["ey"], a["ex"], a["e"]
    mid = ey - 0.045
    rim, core, mouth, cheeks = [], [], [], []
    for side, key, big in ((-1, "eye_l", 1.0), (1, "eye_r", 1.16)):
        shape, k = ("blink", body[key][1]) if blink else body[key]
        u = e * big * k
        for n, (bx, by, bw, bh, angle) in enumerate(model.EYES[shape]):
            slot = ((side * ex + side * bx * u) * dp, (ey + by * u - mid) * dp, bw * u * dp * 1.04, bh * u * dp * 1.04,
                    side * angle)
            (rim if n < 2 else core).append(slot)
    shape, k = body["mouth"]
    for bx, by, bw, bh, angle in model.MOUTHS[shape]:
        mouth.append((bx * e * k * dp * 1.25, (ey - e * 0.90 + by * e * k * 1.25 - mid) * dp, bw * e * k * dp * 1.25,
                      max(1.6, bh * e * k * dp * 1.25), angle))
    if body["cheek"] > 0.4:
        cheeks = [(side * ex * 1.45 * dp, (ey - e * 0.92 - mid) * dp) for side in (-1, 1)]
    return rim, core, mouth, shape == "open", cheeks


def face_key(body, palette, blink):
    """expressions that differ by less than this share one picture"""
    def eye(key):
        shape, k = body[key]
        return f"{'blink' if blink else shape}{round(k * 6)}"
    shape, k = body["mouth"]
    return f"{palette}_{eye('eye_l')}_{eye('eye_r')}_{shape}{round(k * 5)}" + ("_puff" if body["cheek"] > 0.4 else "")


def _snapped(body):
    """round the sizes the same way face_key does, so one key always means one picture"""
    out = dict(body)
    for key in ("eye_l", "eye_r"):
        out[key] = (body[key][0], round(body[key][1] * 6) / 6)
    out["mouth"] = (body["mouth"][0], round(body["mouth"][1] * 5) / 5)
    return out


def _face(body, palette, blink):
    slots = _face_slots(_snapped(body), blink)
    return Model([Box((-FACE_W / 2, -FACE_H / 2, -0.05), (FACE_W / 2, FACE_H / 2, 0.05), "front",
                      lambda f, w, h, t: art.face(w, h, 0.15, palette, *slots), glow=True)], DP[REF])


def _legs(stage):
    a, dp = A[stage], DP[stage]
    s = a["s"]
    lh, lw, ld = s["leg"]
    h = lh + 0.02
    boxes = []
    for side in (-1, 1):
        x = side * s["legx"]
        centre = scaled(dp, x, h / 2, 0.015)
        boxes.append(Box(scaled(dp, x - lw / 2, 0, 0.015 - ld / 2), scaled(dp, x + lw / 2, h, 0.015 + ld / 2), ALL,
                         solid(art.bark, f"{stage}leg{side}"), rot=("z", side * (6 if stage == 4 else 2), centre)))
        if stage >= 3:                                       # roots spreading from the foot
            for n, (dx, dz, w, d) in enumerate(((side * 0.11, 0.02, 0.09, 0.07), (side * 0.01, 0.12, 0.07, 0.08),
                                                (side * 0.04, -0.11, 0.07, 0.08))):
                boxes.append(Box(scaled(dp, x + dx - w / 2, 0, dz - d / 2), scaled(dp, x + dx + w / 2, 0.045, dz + d / 2),
                                 "front back xp xn up", solid(art.char, f"{stage}root{side}{n}")))
        if stage > 1:
            toe = x + side * lw * 0.16
            boxes.append(Box(scaled(dp, toe - lw * 0.29, 0.004, 0.015 + ld * 0.50),
                             scaled(dp, toe + lw * 0.29, 0.034, 0.015 + ld * 0.57), "front up xp xn",
                             lambda f, w, hh, t: art.swirl(w, hh, 0.2, "hot", "toe"), glow=True))
    return Model(boxes, dp)


def _arm(stage):
    a, dp = A[stage], DP[stage]
    length, thick = a["s"]["arm"]
    w = thick * 1.05
    end = -length * (0.98 if stage == 4 else 0.88)
    boxes = [Box(scaled(dp, -w / 2, -length * 0.90, -thick / 2), scaled(dp, w / 2, length * 0.10, thick / 2), ALL,
                 solid(art.bark, f"{stage}arm", char_top=False))]
    if stage > 1:                                            # the Ember's arms are plain stubs
        boxes.append(Box(scaled(dp, -thick * 0.66, end - thick * 0.44, -thick * 0.62),
                         scaled(dp, thick * 0.66, end + thick * 0.44, thick * 0.62), ALL, solid(art.char, f"{stage}knuckle")))
    if stage > 2:
        boxes.append(Box(scaled(dp, -thick * 0.14, -length * 0.66, thick / 2), scaled(dp, thick * 0.14, -length * 0.18,
                                                                                    thick / 2 + 0.006), "front",
                         lambda f, pw, ph, t: art.veins(pw, ph, 0.3, "hot", [((pw * 0.7, ph), (pw * 0.35, ph * 0.5), 0.3),
                                                                              ((pw * 0.35, ph * 0.5), (pw * 0.6, 0), 0.3)], 12),
                         glow=True))
    return Model(boxes, dp)


def _planes(half, lo_y, hi_y, layout, paint, res):
    """crossed upright planes seen from both sides. layout: [(angle, offset from the middle, picture)]"""
    boxes = []
    for n, (angle, off, picture) in enumerate(layout):
        boxes.append(Box((-half, lo_y, off - 0.05), (half, hi_y, off + 0.05), "front back",
                         lambda f, w, h, t, k=picture: paint(k, w, h, t), glow=True, rot=("y", angle, (0, 0, 0)),
                         res=res, tile=f"picture{picture}"))
    return boxes


FLAMES = 8                                # animation frames of a flame
# (centre -1..1, height 0..1, half width at the base, phase)
CROWN = ([(-0.02, 0.97, 0.42, 0.0), (-0.57, 0.76, 0.30, 0.55), (0.56, 0.68, 0.30, 0.8), (-0.24, 0.52, 0.36, 0.3),
          (0.26, 0.56, 0.36, 0.15)],
         [(0.0, 0.78, 0.48, 0.4), (-0.48, 0.56, 0.32, 0.9), (0.50, 0.62, 0.30, 0.2)])
SMALL_FLAME = ([(0.0, 0.96, 0.56, 0.0), (-0.48, 0.58, 0.34, 0.55), (0.48, 0.52, 0.34, 0.8)],
               [(0.08, 0.80, 0.52, 0.4), (-0.42, 0.50, 0.34, 0.9), (0.44, 0.58, 0.32, 0.2)])


def _flame_res(stage):
    """texture pixels per design pixel that give the flame the same pixel size as the body"""
    a, r = A[stage], A[REF]
    kx = a["flame_w"] / r["flame_w"]
    ky = a["flame_h"] / r["flame_h"] * (1.08 if stage < 3 else 1.0)
    return DP[stage] * kx / DP[REF], DP[stage] * ky / DP[REF]


def _flame_outer(stage, palette):
    a, dp = A[REF], DP[REF]
    half = a["flame_w"] * 0.60 * dp
    lo, hi = -0.23 * dp, 0.24 * dp
    shapes = CROWN if STYLE[stage] == "crown" else SMALL_FLAME

    def paint(k, w, h, t):
        return art.fire(w, h, (t + k * 0.5) % 1, palette, shapes[k], outline=k == 0)
    return Model(_planes(half, lo, hi, [(0, 0.0, 0), (60, 0.0, 1), (120, 0.0, 1)], paint, _flame_res(stage)), dp,
                 frames=FLAMES, frametime=4 if palette == "embers" else 3, smooth=False)


def _flame_core(stage, palette):
    a, dp = A[REF], DP[REF]
    half = a["flame_w"] * 0.30 * dp
    lo, hi = -0.23 * dp, (0.12 if STYLE[stage] == "crown" else 0.09) * dp
    shapes = [(0.0, 0.96, 0.80, 0.1), (-0.44, 0.60, 0.40, 0.6), (0.44, 0.66, 0.40, 0.35)]

    def paint(k, w, h, t):
        return art.fire(w, h, (t + 0.25) % 1, palette, shapes, heart=True, outline=False)
    # one little flame just in front of the crown and one just behind it
    return Model(_planes(half, lo, hi, [(0, 2.4, 0), (0, -2.4, 0)], paint, _flame_res(stage)), dp, frames=FLAMES,
                 frametime=3, smooth=False)


def _fist(palette):
    dp = DP[REF]
    f = FIST_BASE * dp
    shapes = ([(0.0, 0.94, 0.66, 0.2), (-0.46, 0.64, 0.36, 0.7), (0.48, 0.58, 0.34, 0.45), (0.0, 0.46, 0.82, 0.1)],
              [(0.08, 0.84, 0.62, 0.55), (-0.40, 0.54, 0.38, 0.15), (0.40, 0.68, 0.32, 0.85), (0.0, 0.42, 0.80, 0.4)])

    def paint(k, w, h, t):
        return art.fire(w, h, (t + k * 0.37) % 1, palette, shapes[k], foot=False, outline=k == 0)
    boxes = [Box((-f * 0.26, -f * 0.56, -f * 0.24), (f * 0.26, -f * 0.10, f * 0.24), ALL,
                 lambda face, w, h, t: art.swirl(w, h, t, palette, "ember" + face), glow=True)]
    boxes += _planes(f * 0.72, -f * 0.80, f * 1.40, [(0, 0.7, 0), (60, -0.7, 1), (120, 0.0, 1)], paint, 1)
    return Model(boxes, dp, frames=FLAMES, frametime=3, smooth=False)


def _branch(stage):
    """stem and leaves; the joint is half way up the stem. Stage 4 has two twigs and four leaves,
    the younger stages two leaves."""
    dp = DP[stage]
    length = {1: 0.25, 2: 0.23, 3: 0.23, 4: 0.33}[stage]
    thick = 0.048 if stage == 4 else 0.036
    j = length * 0.5
    boxes = []

    def stick(at, angle, ln, th, key):
        cx, cy = at
        r = math.radians(angle)
        mx, my = cx - math.sin(r) * ln / 2, cy + math.cos(r) * ln / 2
        centre = (mx * dp, (my - j) * dp, 0.0)
        half = (th / 2 * dp, ln / 2 * dp, th / 2 * dp)
        boxes.append(Box(tuple(c - h for c, h in zip(centre, half)), tuple(c + h for c, h in zip(centre, half)),
                         ALL, solid(art.char, f"{stage}{key}"), rot=("z", angle, centre)))
        return (cx - math.sin(r) * ln * 0.95, cy + math.cos(r) * ln * 0.95)

    def leaf(at, angle, size, key, tilt, turn, z):
        """from `at`, pointing `angle` degrees anticlockwise from the viewer's right. Two halves
        folded along the midrib give it depth from every side."""
        cx, cy = at[0] * dp, (at[1] - j) * dp
        ln, wd = size * dp, size * 0.74 * dp
        for half, fold, y0, y1 in (("upper", 28, 0.0, wd / 2), ("lower", -28, -wd / 2, 0.0)):
            def paint(face, w, h, t, half=half, key=key):
                img = art.leaf(w, h, f"{stage}{key}", half)
                return img[:, ::-1] if face == "back" else img       # the same leaf from behind
            boxes.append(Box((cx, cy + y0, z - 0.02), (cx + ln, cy + y1, z + 0.02), "front back", paint,
                             rot=(None, (tilt + fold, turn, angle), (cx, cy, z))))

    tip = stick((0.0, 0.0), 0.0, length, thick, "stem")
    if stage == 4:
        mid = (0.0, length * 0.55)
        left = stick(mid, 62, 0.15, thick * 0.6, "twig0")
        right = stick(mid, -80, 0.14, thick * 0.6, "twig1")
        leaf(tip, 28, 0.25, "a", -18, -14, 0.5)
        leaf(tip, 146, 0.22, "b", 20, 18, -0.5)
        leaf(right, -14, 0.23, "c", 12, -26, 0.9)
        leaf(left, 170, 0.21, "d", -24, 24, -0.9)
    else:
        big = {1: 0.30, 2: 0.31, 3: 0.29}[stage]
        # the branch itself leans 34 degrees, which these angles make up for
        leaf(tip, 52, big, "a", -18, -16, 0.4)
        leaf(tip, 178, big * 0.9, "b", 20, 20, -0.4)
    return Model(boxes, dp)


def _runes(palette):
    """six signs in a ring (Guardian); authored at half size and shown doubled, to fit in one model"""
    dp = DP[REF]
    radius = 0.60 * dp / 2
    boxes = []
    for n in range(6):
        angle = 60 * n
        rise = 2.0 if n % 2 else -2.0
        centre = (math.sin(math.radians(angle)) * radius, rise, math.cos(math.radians(angle)) * radius)
        boxes.append(Box((centre[0] - 2.5, rise - 3.0, centre[2] - 0.05), (centre[0] + 2.5, rise + 3.0, centre[2] + 0.05),
                         "front back", lambda f, w, h, t, k=n: art.rune(w, h, t, palette, k), glow=True,
                         rot=("y", angle, centre)))
    return Model(boxes, dp, frames=16, frametime=3, magnify=2.0)


def _motes(palette):
    """the Bonfire Spirit's ring of orbiting embers"""
    dp = DP[3]
    boxes = []
    for n, y in enumerate((0.64, 0.86, 0.72, 0.60, 0.90, 0.76)):
        angle = math.radians(60 * n)
        c = (math.sin(angle) * 0.47 * dp / 2, (y - 0.75) * dp / 2, math.cos(angle) * 0.47 * dp / 2)
        half = 1.0 if n % 2 else 1.4
        for turn in (0, 90):                                 # crossed, so it shows from every side
            boxes.append(Box((c[0] - half, c[1] - half, c[2] - 0.02), (c[0] + half, c[1] + half, c[2] + 0.02), "front back",
                             lambda f, w, h, t, n=n: art.spark(w, h, t, palette, n / 6), glow=True,
                             rot=("y", turn, c), res=2, tile=f"spark{n}"))
    return Model(boxes, dp, frames=8, frametime=3, magnify=2.0, smooth=False)


def _halo(palette):
    return Model([Box((-17, -17, -0.05), (17, 17, 0.05), "front back", lambda f, w, h, t: art.halo(w, h, 0.0, palette),
                      glow=True, tile="glow")], DP[REF], translucent=True, magnify=2.0)


@functools.lru_cache(maxsize=None)
def build_models():
    models = {}
    for s in STAGES:
        models.update({f"s{s}/torso": _torso(s), f"s{s}/legs": _legs(s), f"s{s}/arm": _arm(s), f"s{s}/branch": _branch(s)})
        for p in PALETTES:
            models[f"s{s}/cracks_{p}"] = _cracks(s, p)
            models[f"s{s}/flame_{p}"] = _flame_outer(s, p)
            models[f"s{s}/core_{p}"] = _flame_core(s, p)
    for p in PALETTES:
        models.update({f"fist_{p}": _fist(p), f"runes_{p}": _runes(p), f"motes_{p}": _motes(p), f"halo_{p}": _halo(p)})
    for expr in LIST:
        palette = PALETTE[expr.palette]
        for i in range(N):
            body, _ = state(expr, i)
            for blink in (False, True) if expr.blink else (False,):
                key = "face/" + face_key(body, palette, blink)
                if key not in models:
                    models[key] = _face(body, palette, blink)
    return models


# ================================================================ pose
# parts of each stage, in a fixed order (their number is their tag)
ORDER = {1: ("legs", "torso", "cracks", "face", "arm_l", "arm_r", "flame", "core", "branch", "halo"),
         4: ("legs", "torso", "cracks", "face", "arm_l", "arm_r", "fist_l", "fist_r", "flame", "core", "branch", "runes", "halo")}
ORDER[2] = ORDER[1]
ORDER[3] = ORDER[1] + ("motes",)
LAYER = {"legs": "b", "torso": "b", "cracks": "b", "face": "b", "arm_l": "b", "arm_r": "b", "fist_l": "f", "fist_r": "f",
         "flame": "f", "core": "f", "branch": "b", "runes": "o", "motes": "o", "halo": "f"}
GLOWING = {"cracks", "face", "fist_l", "fist_r", "flame", "core", "runes", "motes", "halo"}


def pose(stage, expr, i, blink=False):
    """[(name, layer, model key, joint (units), scale factors, rotation)] in ORDER[stage]"""
    a, r = A[stage], A[REF]
    s, top, width = a["s"], a["top"], a["width"]
    guardian = stage == 4
    b, f = state(expr, i)
    palette = PALETTE[expr.palette]
    hip = s["leg"][0] * (1 - 0.38 * b["squat"])
    lift = b["lift"]
    br = b["breath"]
    sx, sy = 1 - 0.016 * br, 1 + 0.030 * br
    tilt = Q.mul(Q.ry(b["yaw"]), Q.rx(b["pitch"]), Q.rz(b["roll"]))

    def on_body(c):
        c = Q.rotate(tilt, (c[0] * sx, c[1] * sy, c[2] * sx))
        return (c[0], c[1] + hip + lift, c[2])

    parts = {}

    def add(name, key, joint, scale=(1, 1, 1), q=Q.IDENTITY):
        parts[name] = (name, LAYER[name], key, joint, scale, q)

    body_scale = (sx, sy, sx)
    add("legs", f"s{stage}/legs", (0, lift, 0), (1, (hip + 0.02) / (s["leg"][0] + 0.02), 1))
    middle = on_body((0, a["joint"], 0))
    add("torso", f"s{stage}/torso", middle, body_scale, tilt)
    add("cracks", f"s{stage}/cracks_{palette}", middle, body_scale, tilt)
    k = a["e"] / r["e"]                                     # the shared face, shrunk to this stage
    face_at = on_body((0, a["ey"] - 0.045 * k, a["front"] + 0.012))
    add("face", "face/" + face_key(b, palette, blink), face_at, (k * sx, k * sy, k), tilt)

    flick_t = i / N
    amp = f["amp"]

    def flick(m, ph):
        return math.sin(2 * math.pi * (m * flick_t + ph))

    # arms (and the Guardian's flame fists)
    length, thick = s["arm"]
    seg_w = s["segs"][0][2]
    for y0, _, w in s["segs"]:
        if top * (0.62 if guardian else 0.42) >= y0:
            seg_w = w
    size = 0.60 + 0.40 * min(1.4, f["h"])
    for side, name, key in ((-1, "l", "arm_l"), (1, "r", "arm_r")):
        splay, forward = b[key]
        splay += 38 if guardian else 24
        if guardian and b[key][0] < 0:                      # eating: fists stay clear of his face
            splay, forward = 18, forward * 0.55
        splay += (4 - splay) * b["punch"]                      # a strike drives both arms straight ahead
        shoulder = (side * (seg_w / 2 + thick * 0.05), top * (0.66 if guardian else 0.45), 0.02 + 0.10 * b["punch"])
        q = Q.mul(Q.rx(-forward), Q.rz(side * splay))
        if not guardian and b[key][0] < 0:                  # eating: arms reach round to hold the log
            shoulder = (side * seg_w * 0.41, a["ey"] - a["e"] * 1.05, a["front"] * 0.84)
            q = Q.mul(Q.ry(-side * 36), Q.rx(-forward))
        add(f"arm_{name}", f"s{stage}/arm", on_body(shoulder), body_scale, Q.mul(tilt, q))
        if guardian:
            hand = Q.add(shoulder, Q.scale(Q.rotate(q, (0, -1, 0)), length * 1.30))
            ph = 0.2 if side < 0 else 0.7
            grow = 1 + 0.09 * amp * flick(2, ph)
            rise = 1 + 0.15 * amp * flick(3, ph + 0.3)
            at = (hand[0] + side * FIST_BASE * size * 0.14, hand[1], hand[2])
            add(f"fist_{name}", f"fist_{palette}", on_body(at), (size * grow, size * rise, size * grow),
                Q.mul(tilt, Q.ry(side * 30 * flick(1, ph)), Q.rz(amp * 5 * flick(1, ph + 0.5))))

    # the flame: the outer crown sways, the heart turns inside it
    h, w = f["h"], f["w"]
    kx, ky = a["flame_w"] / r["flame_w"], a["flame_h"] / r["flame_h"]
    if stage < 3:
        ky *= 1.08
    base = on_body((0, top - 0.015, 0))
    lean = Q.mul(tilt, Q.rz(f["roll"] * 0.6 + amp * 4 * flick(1, 0.1)), Q.rx(f["pitch"] * 0.6 + amp * 3 * flick(2, 0.4)))

    def flame_joint(height_factor):
        up = Q.rotate(lean, (0, 0.23 * height_factor, 0))
        return Q.add(base, up)

    outer_y = h * (1 + amp * 0.07 * flick(2, 0.2)) * ky
    add("flame", f"s{stage}/flame_{palette}", flame_joint(outer_y), (w * kx, outer_y, w * kx),
        Q.mul(lean, Q.ry(14 * flick(1, 0.0))))
    core_y = h * (1 + amp * 0.10 * flick(3, 0.6)) * ky
    add("core", f"s{stage}/core_{palette}", flame_joint(core_y), (w * kx, core_y, w * kx),
        Q.mul(lean, Q.ry(12 * flick(1, 0.5))))

    droop, sway = b["droop"], b["sway"]
    q = Q.mul(tilt, Q.rz(-34 - sway * 0.6 - droop * 0.8), Q.rx(droop * 0.4))
    root = on_body((width * 0.38, top - 0.02, width * 0.34))
    half = {1: 0.125, 2: 0.115, 3: 0.115, 4: 0.165}[stage]
    add("branch", f"s{stage}/branch", Q.add(root, Q.rotate(q, (0, half, 0))), (1, 1, 1), q)

    ring = 0.55 if palette == "embers" else 1.0
    if guardian:
        add("runes", f"runes_{palette}", (0, 0.13 + lift + 0.016 * br, 0), (ring, ring, ring))
    if stage == 3:
        add("motes", f"motes_{palette}", (0, 0.75 + lift + 0.012 * br, 0), (ring, 1, ring))
    glow = (0.72 + 0.28 * min(1.5, h)) * (kx + ky) / 2
    add("halo", f"halo_{palette}", (0, base[1] + 0.12 * h * ky, -0.30 * kx), (glow, glow, 1))
    return [parts[n] for n in ORDER[stage]]


def transformation(stage, part, m):
    """display transformation of a part (blocks). Design pixels become blocks through the scale."""
    _, _, _, joint, scale, q = part
    unit = model.unit(stage)
    k = unit * 16 / m.dp * m.magnify
    return ("{translation:%s,left_rotation:%s,scale:%s,right_rotation:[0f,0f,0f,1f]}"
            % (floats(Q.scale(joint, unit)), floats(q), floats(tuple(k * s for s in scale))))


def item(key):
    return 'item:{id:"minecraft:stick",count:1,components:{"minecraft:item_model":"%s:%s/%s"}}' % (NS, FOLDER, key)


def height(stage):
    """blocks above his feet where the display clears every expression's flame"""
    top = 0.0
    for expr in (e for e in LIST if e.name != "attack"):       # a strike may reach into it for a moment
        for i in range(N):
            parts = {p[0]: p for p in pose(stage, expr, i)}
            flame = parts["flame"]
            top = max(top, flame[3][1] + 0.235 * flame[4][1])
    return round(top * model.unit(stage) + 0.12, 3)


# ================================================================ functions
def generate(p, stage, info):
    """writes one stage's animation functions; returns text that changes whenever the models do"""
    from . import anim                                      # imported late: anim imports this module
    models = build_models()
    s = stage
    order = ORDER[s]

    def snbt(part):
        return transformation(s, part, models[part[2]])

    def move(index, part, ticks):
        return anim.merge(index, f"start_interpolation:0,interpolation_duration:{ticks},transformation:{snbt(part)}")

    idle = pose(s, BY_NAME["idle"], 0)
    info[s] = dict(parts=len(idle))
    for expr in LIST:
        base = f"anim/s{s}/e{expr.id}"
        poses = [pose(s, expr, j) for j in range(N)]

        def pose_lines(duration):
            lines = [f"scoreboard players set @s gl.expr {expr.id}", "scoreboard players set @s gl.f 0",
                     f"scoreboard players set @s gl.w {duration}", "scoreboard players set @s gl.blink 0"]
            if expr.id in anim.MOOD_OF:
                lines.append(f"scoreboard players set @s gl.mood {anim.MOOD_OF[expr.id]}")
            for i, part in enumerate(poses[0]):
                if part[1] == "o":
                    lines.append(anim.merge(i, f"teleport_duration:{expr.step}"))
                lines.append(anim.merge(i, f"{item(part[2])},start_interpolation:0,interpolation_duration:{duration},"
                                           f"transformation:{snbt(part)}"))
            return lines

        p.fn(f"{base}/enter", f"{C.STAGE_NAMES[s]}: start '{expr.name}'", pose_lines(expr.enter))
        if expr.name == "happy":
            p.fn(f"anim/s{s}/grow", "scale up out of the burst", pose_lines(10))
        if expr.name == "hungry":
            p.fn(f"anim/s{s}/settle", "scale back up after shrinking", pose_lines(10))
        branches = []
        face = order.index("face")
        for f in range(N):
            lines = []
            prev = poses[(f - 1) % N]
            for i, part in enumerate(poses[f]):
                if part[2] != prev[i][2]:                    # a different picture: switch at once
                    lines.append(anim.merge(i, item(part[2])))
                if part[1] == "f" and snbt(part) != snbt(prev[i]):
                    lines.append(move(i, part, expr.step))
            if (f - 1) % expr.every == 0:
                start, target = poses[(f - 1) % N], poses[(f - 1 + expr.every) % N]
                for i, part in enumerate(target):
                    if part[1] in "bo" and snbt(part) != snbt(start[i]):
                        lines.append(move(i, part, expr.step * expr.every))
            if expr.blink and f % 3 == 2:
                closed = pose(s, expr, (f + 1) % N, blink=True)[face]
                p.fn(f"{base}/shut{f}", "close the eyes",
                     ["scoreboard players set @s gl.blink 1", anim.merge(face, item(closed[2]))])
                lines.append(f"execute if predicate {NS}:blink run function {NS}:{base}/shut{f}")
            if expr.blink and f % 3 == 0:
                p.fn(f"{base}/open{f}", "open the eyes",
                     ["scoreboard players set @s gl.blink 0", anim.merge(face, item(poses[f][face][2]))])
                lines.append(f"execute if score @s gl.blink matches 1 run function {NS}:{base}/open{f}")
            lines += anim.particles(s, expr, f)
            if lines:
                p.fn(f"{base}/f{f}", f"keyframe {f}", lines)
                branches.append((f, f"function {NS}:{base}/f{f}"))
        step = [f"scoreboard players set @s gl.w {expr.step}"]
        if "o" in (LAYER[n] for n in order):
            turn = (6 if s == 4 else anim.ORBIT_STEP) // (2 if expr.name == "sleeping" else 1)
            step.append(f"execute on passengers if entity @s[tag=gl.orbit] rotated as @s run rotate @s ~{turn} ~")
        step += p.tree(f"{base}/pick", "@s gl.f", branches, "keyframe search")
        p.fn(f"{base}/step", f"{C.STAGE_NAMES[s]} '{expr.name}': next keyframe", step)
    p.fn(f"anim/s{s}/step", "expression search",
         p.tree(f"anim/s{s}/find", "@s gl.expr", [(e.id, f"function {NS}:anim/s{s}/e{e.id}/step") for e in LIST],
                "expression search"))

    heart = model.heart(s) / model.unit(s)
    folded = [(n, layer, key, (0.0, heart, 0.0), tuple(v * 0.06 for v in scale), q) for n, layer, key, _, scale, q in idle]
    p.fn(f"anim/s{s}/collapse", "fold into the heart",
         ["scoreboard players set @s gl.w 100000"] + [move(i, part, 11) for i, part in enumerate(folded)])
    rig = passengers(s, folded)
    p.fn(f"rig/swap/{s}", f"wear the {C.STAGE_NAMES[s]} model (folded). Run as the root, tagged gl.cur.", f"""
        execute on passengers run kill @s
        summon minecraft:item_display ~ ~ ~ {{Tags:["gl.carrier"],Passengers:{rig}}}
        execute as @e[type=minecraft:item_display,tag=gl.carrier,distance=..1,limit=1] on passengers run function {NS}:rig/adopt
        kill @e[type=minecraft:item_display,tag=gl.carrier,distance=..1]
        execute rotated as @s on passengers run rotate @s ~ 0
        scoreboard players set @s gl.stage {s}
        scoreboard players set @s gl.expr -1
        scoreboard players operation @s gl.ver = #ver gl.cfg
        """)
    if s == 1:                                               # a new Glum is born wearing this
        p.fn("rig/spawn", "A new Ember at the current position and rotation.", f"""
            summon minecraft:item_display ~ ~ ~ {{Tags:["gl.root","gl.fresh"],Passengers:{passengers(1, pose(1, BY_NAME["hungry"], 0))}}}
            execute as @e[type=minecraft:item_display,tag=gl.fresh,distance=..1,limit=1] run rotate @s ~ 0
            execute as @e[type=minecraft:item_display,tag=gl.fresh,distance=..1,limit=1] at @s run function {NS}:rig/init
            """)
    return rig + repr([pose(s, e, 3) for e in LIST])


def passengers(stage, parts):
    models = build_models()
    out = []
    for i, part in enumerate(parts):
        name, layer = part[0], part[1]
        tags = ['"gl.part"', f'"gl.p{i}"', f'"gl.g_{name}"'] + (['"gl.orbit"'] if layer == "o" else [])
        nbt = ['id:"minecraft:item_display"', "Tags:[%s]" % ",".join(tags), item(part[2]),
               f"transformation:{transformation(stage, part, models[part[2]])}", "teleport_duration:4",
               "width:10f", "height:10f"]
        if name == "halo":
            nbt.append('billboard:"vertical"')
        if name in GLOWING:
            nbt.append("brightness:{sky:15,block:15}")
        out.append("{%s}" % ",".join(nbt))
    a = model.anatomy(stage)
    width = max(0.9, a["half"] * 2 * 1.15)
    out.append('{id:"minecraft:interaction",Tags:["gl.part","gl.hit"],width:%sf,height:%sf,response:1b}'
               % (num(width), num(max(a["body_top"] * 1.05, C.SCALE[stage] * 0.8))))
    return "[" + ",".join(out) + "]"


def extras(p):
    """the glow switch"""
    p.fn("halo", "Macro. Usage: /function glum:halo {on:0}", [
        "$scoreboard players set #v gl.tmp $(on)",
        "execute if score #v gl.tmp matches 0 as @e[tag=gl.g_halo] run data merge entity @s {view_range:0f}",
        "execute if score #v gl.tmp matches 1 as @e[tag=gl.g_halo] run data merge entity @s {view_range:1f}"])


# ================================================================ resource pack
def sheet(m):
    """pack every picture into one square sheet per frame; frames stack downwards"""
    sizes, shared = {}, {}
    for i, box in enumerate(m.boxes):
        dx, dy, dz = (box.hi[k] - box.lo[k] for k in range(3))
        for face in box.faces:
            w, h = {"front": (dx, dy), "back": (dx, dy), "xp": (dz, dy), "xn": (dz, dy), "up": (dx, dz), "down": (dx, dz)}[face]
            rx, ry = box.res if isinstance(box.res, tuple) else (box.res, box.res)
            size = (max(1, math.ceil(w * rx - 1e-6)), max(1, math.ceil(h * ry - 1e-6)))
            tile = (box.tile, size) if box.tile else (i, face)
            sizes.setdefault(tile, (size, i, face))
            shared[(i, face)] = tile
    ordered = sorted(sizes.items(), key=lambda kv: (-kv[1][0][1], -kv[1][0][0], kv[1][1], kv[1][2]))
    for side in (16, 32, 64, 128, 256, 512):
        x = y = row = 0
        spots = {}
        for tile, ((w, h), _, _) in ordered:
            if x + w > side:
                x, y, row = 0, y + row, 0
            if w > side or y + h > side:
                break
            spots[tile] = (x, y, w, h)
            x += w
            row = max(row, h)
        else:
            break
    else:
        raise ValueError("model too large for one sheet")
    frames = []
    for n in range(m.frames):
        image = np.zeros((side, side, 4), np.uint8)
        for tile, (x, y, w, h) in spots.items():
            _, i, face = sizes[tile]
            image[y:y + h, x:x + w] = m.boxes[i].paint(face, w, h, n / m.frames)
        frames.append(image)
    return side, {face: spots[tile] for face, tile in shared.items()}, frames


# authoring face -> Minecraft's name once the model faces north (the display turns it half round)
MC_FACE = {"front": "north", "back": "south", "xp": "west", "xn": "east", "up": "up", "down": "down"}


def round_(v):
    return int(v) if abs(v - round(v)) < 1e-9 else round(v, 4)


def model_json(key, m, side, places):
    def mc(point):
        return [round_(8 - point[0]), round_(8 + point[1]), round_(8 - point[2])]
    elements = []
    for i, box in enumerate(m.boxes):
        a, b = mc(box.lo), mc(box.hi)
        element = {"from": [min(a[k], b[k]) for k in range(3)], "to": [max(a[k], b[k]) for k in range(3)]}
        assert all(-16 <= v <= 32 for v in element["from"] + element["to"]), (key, element)
        if box.rot:
            axis, angle, origin = box.rot
            if axis is None:                                 # all three turns: x, then y, then z
                x, y, z = angle
                element["rotation"] = {"origin": mc(origin), "x": round_(-x), "y": round_(y), "z": round_(-z)}
            else:
                element["rotation"] = {"origin": mc(origin), "axis": axis,
                                       "angle": round_(angle if axis == "y" else -angle)}
        if box.glow:
            element["light_emission"] = 15
        faces = {}
        for face in box.faces:
            x, y, w, h = places[(i, face)]
            uv = [x, y, x + w, y + h]
            if face in ("up", "down"):
                uv = [x + w, y + h, x, y]                  # the half turn about y turns these pictures too
            faces[MC_FACE[face]] = {"uv": [round_(c * 16 / side) for c in uv], "texture": "#sheet"}
        element["faces"] = faces
        elements.append(element)
    sprite = f"{NS}:item/{FOLDER}/{key}"
    texture = {"sprite": sprite, "force_translucent": True} if m.translucent else sprite
    return {"textures": {"sheet": texture, "particle": sprite}, "elements": elements}


def resources():
    """({path: bytes}) for the custom looks, to be added to Glum's resource pack"""
    files = {}
    for key, m in build_models().items():
        side, places, frames = sheet(m)
        base = f"assets/{NS}"
        files[f"{base}/models/item/{FOLDER}/{key}.json"] = json.dumps(model_json(key, m, side, places),
                                                                      separators=(",", ":")).encode()
        files[f"{base}/items/{FOLDER}/{key}.json"] = (json.dumps(
            {"model": {"type": "minecraft:model", "model": f"{NS}:item/{FOLDER}/{key}"}}) + "\n").encode()
        png = io.BytesIO()
        Image.fromarray(np.concatenate(frames, 0), "RGBA").save(png, "PNG", optimize=True)
        files[f"{base}/textures/item/{FOLDER}/{key}.png"] = png.getvalue()
        if m.frames > 1:
            files[f"{base}/textures/item/{FOLDER}/{key}.png.mcmeta"] = (json.dumps(
                {"animation": {"frametime": m.frametime, "interpolate": m.smooth}}) + "\n").encode()
    return files
