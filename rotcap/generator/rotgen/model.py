"""The four Rotcaps: poisonous toadstool creatures of the autumn wood, built from boxes.

Creature space, in pixels (16 = 1 block before the creature's scale): +x its right, +y up,
-z forward. A creature is a list of parts; each part is one item display with one item model,
turning around its joint. Boxes are given relative to that joint and must stay within 24 pixels
of it. The design is concept draft 2 (pictures in ForestClearing_archive/rotcap_concept/images_v2/).
"""
import math
from dataclasses import dataclass, field


@dataclass
class Box:
    lo: tuple
    hi: tuple
    mat: object                     # a material name, or {face letter: name, "*": name}
    faces: str = "nsewud"
    rot: tuple = ()                 # ((axis, degrees, origin), ...)
    glow: str = ""                  # faces drawn full bright
    centre: tuple = ()              # (x, z) that painted growth rings spread from

    def material(self, face):
        return self.mat if isinstance(self.mat, str) else self.mat.get(face, self.mat.get("*"))


@dataclass
class Part:
    name: str
    joint: tuple
    boxes: list
    rot: tuple = field(default=())  # standing pose: ((axis, degrees), ...) about the joint


def box(x1, y1, z1, x2, y2, z2, mat, faces="nsewud", rot=(), glow=""):
    rot = (rot,) if rot and isinstance(rot[0], str) else tuple(rot)
    return Box((x1, y1, z1), (x2, y2, z2), mat, faces, rot, glow)


def mirrored(b):
    """the same box on the other side of the creature"""
    (x1, y1, z1), (x2, y2, z2) = b.lo, b.hi
    rot = tuple((a, d if a == "x" else -d, (-o[0], o[1], o[2])) for a, d, o in b.rot)
    swap = {"e": "w", "w": "e"}
    mat = b.mat if isinstance(b.mat, str) else {swap.get(k, k): v for k, v in b.mat.items()}
    return Box((-x2, y1, z1), (-x1, y2, z2), mat, "".join(swap.get(f, f) for f in b.faces), rot,
               "".join(swap.get(f, f) for f in b.glow), (-b.centre[0], b.centre[1]) if b.centre else ())


def eye(x1, y1, z, x2, y2, tilt=0.0):
    mid = ((x1 + x2) / 2, (y1 + y2) / 2, z)
    return box(x1, y1, z - 0.35, x2, y2, z, "eye", "n", ("z", tilt, mid) if tilt else (), "n")


def bracket(cx, y, cz, out, r, thick=1.7, tilt=()):
    """a bracket fungus growing from (cx, cz) towards `out`: three steps making a half round,
    banded on top and glowing underneath"""
    mat = {"u": "shelf_top", "d": "gill", "*": "shelf_rim"}
    made = []
    for n, (a1, a2, side) in enumerate(((0.0, 0.5, 1.0), (0.5, 0.8, 0.82), (0.8, 1.0, 0.5))):
        near, far, w = a1 * r, a2 * r, side * r
        lo, hi = {"back": ((cx - w, cz + near), (cx + w, cz + far)), "front": ((cx - w, cz - far), (cx + w, cz - near)),
                  "right": ((cx + near, cz - w), (cx + far, cz + w)), "left": ((cx - far, cz - w), (cx - near, cz + w))}[out]
        b = box(lo[0], y, lo[1], hi[0], y + thick, hi[1], mat, rot=tilt, glow="d")
        b.centre = (cx, cz)
        made.append(b)
    return made


# ================================================================ the creatures
VIOLET = "cap"
BARK = "bark"


# ---------------------------------------------------------------- building pieces
def octa(xr, y1, y2, zr, mat, faces="nsewud", xc=0.0, zc=0.0, k=0.72, glow="", rot=()):
    """two crossed boxes: an eight-cornered, nearly round layer"""
    first = box(xc - xr, y1, zc - zr * k, xc + xr, y2, zc + zr * k, mat, faces, rot, glow)
    second = box(xc - xr * k, y1 + 0.05, zc - zr, xc + xr * k, y2 - 0.05, zc + zr, mat, faces, rot, glow)
    return [first, second]


def radii(R, layers, bell=False):
    if bell:
        return [R * (1 - i / layers) ** 0.85 * 0.9 + R * 0.12 for i in range(layers)]
    return [R * math.sqrt(1 - (i / layers) ** 1.9 * 0.94) for i in range(layers)]


def cap(R, H, y0=0.0, zc=0.0, layers=5, bell=False, lip=1.2, xc=0.0, rot=()):
    """a domed (or pointed) toadstool cap: glowing gills under it, a lip turned down at the rim"""
    out = []
    for i, r in enumerate(radii(R, layers, bell)):
        mat = {"u": "cap_top2", "d": "gill2", "*": "cap_side2"}
        out += octa(r, y0 + H * i / layers, y0 + H * (i + 1) / layers, r, mat, "nsewud" if i == 0 else "nsewu",
                    xc, zc, glow="d" if i == 0 else "", rot=rot)
    if not bell:
        out += octa(R * 0.36, y0 + H - 0.05, y0 + H * 1.13, R * 0.36, {"u": "cap_top2", "*": "cap_side2"}, "nsewu",
                    xc, zc, rot=rot)
    if lip:
        a, t = R * 0.72, 1.1
        for x1, z1, x2, z2, faces in ((-a, -R, a, -R + t, "nsd"), (-a, R - t, a, R, "nsd"), (-R, -a, -R + t, a, "ewd"),
                                      (R - t, -a, R, a, "ewd")):
            out.append(box(xc + x1, y0 - lip, zc + z1, xc + x2, y0 + 0.3, zc + z2, "cap_lip", faces, rot))
    return out


def warts(R, H, spots, y0=0.0, zc=0.0, layers=5, bell=False, rot=()):
    """raised venom warts on the ledges of a cap; spots: (layer, degrees, size)"""
    rs = radii(R, layers, bell)
    out = []
    for layer, degrees, s in spots:
        outer = rs[layer]
        inner = rs[layer + 1] if layer + 1 < layers else 0.0
        d = (outer + inner) / 2 if layer + 1 < layers else outer * 0.35
        x, z = d * math.cos(math.radians(degrees)), zc + d * math.sin(math.radians(degrees))
        y = y0 + H * (layer + 1) / layers
        out.append(box(x - s, y - 0.7, z - s, x + s, y + s * 0.75, z + s, "wart", "nsewu", rot))
    return out


def toadstool(x, y, z, s, lean=0.0, turn="z"):
    """a small toadstool growing on something: three boxes, its spots are painted"""
    rot = (turn, lean, (x, y, z)) if lean else ()
    top = {"u": "cap_top2", "d": "gill2", "*": "cap_side2"}
    return [box(x - 0.34 * s, y - 0.3, z - 0.34 * s, x + 0.34 * s, y + 2.0 * s, z + 0.34 * s, "flesh", "nsew", rot),
            box(x - 1.5 * s, y + 1.8 * s, z - 1.5 * s, x + 1.5 * s, y + 2.6 * s, z + 1.5 * s, top, "nsewud", rot, "d"),
            box(x - 0.95 * s, y + 2.6 * s, z - 0.95 * s, x + 0.95 * s, y + 3.35 * s, z + 0.95 * s, top, "nsewu", rot)]


def leaf(x, y, z, size, colour, yaw=0.0, tilt=0.0):
    """a fallen poplar leaf stuck flat on top of something"""
    h = size / 2
    return box(x - h, y, z - h, x + h, y, z + h, f"leaf_{colour}", "u", (("x", tilt, (x, y, z)), ("y", yaw, (x, y, z))))


def tuft(x, y, z, size, colour, yaw=0.0):
    """leaves still on a branch: two crossed upright pictures"""
    h = size / 2
    return [box(x - h, y - h, z, x + h, y + h, z, f"leaf_{colour}", "ns", ("y", yaw + turn, (x, y, z))) for turn in (0, 90)]


def fern(x, y, z, w, h, yaw=0.0, tilt=0.0):
    return box(x - w / 2, y, z, x + w / 2, y + h, z, "fern", "ns", (("x", tilt, (x, y, z)), ("y", yaw, (x, y, z))))


def vine(x, top, z, w, length, side=False, mat="vine", rot=()):
    """hanging moss and creeper"""
    if side:
        return box(x, top - length, z - w / 2, x, top, z + w / 2, mat, "ew", rot)
    return box(x - w / 2, top - length, z, x + w / 2, top, z, mat, "ns", rot)


def drip(x, top, z, length, side=False):
    b = vine(x, top, z, 3.0, length, side, "drip")
    b.glow = b.faces
    return b


def ooze(x1, y1, z, x2, y2, tilt=0.0):
    mid = ((x1 + x2) / 2, (y1 + y2) / 2, z)
    return box(x1, y1, z - 0.3, x2, y2, z, "ooze", "n", ("z", tilt, mid) if tilt else (), "n")


def glare(x1, y1, z, x2, y2, tilt=0.0):
    b = eye(x1, y1, z, x2, y2, tilt)
    b.mat = "eye2"
    return b


def mouth(y, z, half):
    """a jagged glowing grin"""
    step = half * 2 / 5
    return [ooze(-half + i * step, y + (0.55 if i % 2 else 0.0), z, -half + (i + 1) * step, y + 0.85 + (0.55 if i % 2 else 0.0))
            for i in range(5)]


# ================================================================ 1  Sporeling
def sporeling():
    leg = [box(-1.5, -2.8, -1.5, 1.5, 0.6, 1.5, BARK),
           box(-2.3, -2.8, -3.6, -0.3, -1.6, -1.2, "root", rot=("y", 18, (-1.2, -2, -1.2))),
           box(0.3, -2.8, -3.2, 2.1, -1.7, -1.2, "root", rot=("y", -22, (1.2, -2, -1.2))),
           box(-0.6, -2.8, 1.2, 0.8, -1.9, 3.0, "root")]
    body = [*octa(4.9, 0, 2.5, 4.5, "flesh_low", "nsewu"), *octa(4.4, 2.5, 5.8, 4.0, "flesh", "nsewu"),
            *octa(3.4, 5.8, 9.4, 3.1, "flesh", "nsewu"), *octa(5.2, -0.3, 0.9, 4.8, "moss2", "nsewu"),
            glare(-2.9, 2.9, -4.0, -0.8, 5.4, -14), glare(0.8, 2.9, -4.0, 2.9, 5.4, 14),
            *mouth(0.9, -4.5, 1.9),
            *toadstool(4.6, 0.8, 1.2, 1.0, -34), *toadstool(3.8, 0.5, 3.4, 0.65, -20),
            fern(-4.2, 0.4, 2.6, 5, 5.5, 40, 24)]
    nub = box(3.8, 2.6, -1.0, 6.8, 3.9, 0.4, "root", rot=("z", -28, (4.0, 3.2, 0)))
    twig = box(6.0, 2.0, -0.8, 7.0, 3.2, 0.0, "root", rot=("z", 20, (6.5, 2.8, 0)))
    body += [nub, twig, mirrored(nub), mirrored(twig)]
    R, H = 9.4, 7.6
    hat = [*cap(R, H, layers=4),
           *warts(R, H, ((0, 215, 0.9), (0, 20, 0.8), (1, 262, 0.9), (1, 130, 0.8), (2, 320, 0.8), (3, 190, 0.7)), layers=4),
           leaf(-2.4, 7.75, 0.8, 7, "orange", 25), leaf(6.0, 4.0, -4.6, 4.6, "yellow", -40, -22),
           drip(7.9, -1.0, -3.4, 3.8, True), drip(-8.9, -1.0, 2.6, 3.0, True), drip(2.4, -1.0, 8.9, 3.4)]
    return [
        Part("leg_r", (2.4, 2.8, 0), leg, (("y", -10),)),
        Part("leg_l", (-2.4, 2.8, 0), [mirrored(b) for b in leg], (("y", 10),)),
        Part("body", (0, 2.6, 0), body),
        Part("cap", (0, 12.2, 0.7), hat, (("x", 12), ("z", -7))),
    ]


# ================================================================ 2  Capling
def capling():
    leg = [box(-1.3, -4.6, -1.3, 1.3, 0.8, 1.3, BARK),
           box(-1.0, -7.6, -1.9, 1.0, -4.0, 0.2, "root", rot=("x", -8, (0, -4.4, 0))),
           box(-2.8, -7.8, -3.9, -1.0, -6.6, -0.6, "root", rot=("y", 30, (-1.2, -7, -1))),
           box(-0.5, -7.8, -4.6, 0.9, -6.5, -0.8, "root"),
           box(1.0, -7.8, -2.8, 3.8, -6.8, -1.2, "root", rot=("y", 24, (1.2, -7, -1.5))),
           box(-0.5, -7.8, 0.6, 0.7, -6.9, 3.4, "root")]
    torso = [
        *octa(3.5, -0.9, 2.2, 3.0, "flesh_low"), *octa(2.5, 2.2, 6.2, 2.2, "flesh"), *octa(3.9, 6.2, 10.8, 3.2, "flesh"),
        ooze(-0.5, 3.6, -3.25, 0.4, 7.6, -8), ooze(0.2, 6.8, -3.35, 1.8, 7.5, 32), ooze(-1.8, 4.9, -3.0, -0.2, 5.6, -30),
        # a mantle of moss over the shoulders, trailing creeper
        *octa(5.4, 8.6, 10.4, 4.0, "moss2", "nsewu"),
        vine(-3.0, 9.6, -4.3, 4.0, 5.2), vine(3.6, 9.6, -4.3, 2.6, 3.4), vine(0.0, 9.6, 4.35, 8.0, 10.5),
        vine(-5.5, 9.6, 0.0, 5.0, 6.0, True), vine(5.5, 9.6, 0.0, 5.0, 4.4, True),
        *toadstool(5.4, 10.0, 0.4, 1.35, -30), *toadstool(3.6, 10.4, 2.8, 0.8, -8), *toadstool(6.6, 9.4, -1.8, 0.6, -52),
        fern(-3.4, 8.0, 3.6, 6, 10, 24, -34), fern(1.8, 6.0, 3.8, 5, 8, -26, -44),
        leaf(-3.8, 10.55, -1.4, 4.2, "red", 30), leaf(1.2, 10.55, 2.0, 3.4, "yellow", -50),
    ]
    head = [*octa(3.4, -0.6, 2.8, 3.2, "flesh"), *octa(3.0, 2.8, 6.2, 2.8, "flesh"),
            glare(-2.9, 2.1, -3.25, -0.6, 4.7, -22), glare(0.6, 2.1, -3.25, 2.9, 4.7, 22),
            *mouth(0.0, -3.25, 1.8)]
    R, H, base = 9.0, 11.0, 6.0
    bell = [*cap(R, H, base, 1.2, 5, True, lip=1.2),
            *warts(R, H, ((0, 215, 0.9), (0, 40, 0.8), (1, 270, 0.9), (1, 150, 0.8), (2, 330, 0.8), (3, 100, 0.7)),
                   base, 1.2, 5, True),
            # the tip curls over and carries a spore sac
            box(-1.1, 16.6, 0.4, 1.1, 19.4, 2.6, "cap_side2", rot=("x", 34, (0, 16.8, 1.4))),
            box(-0.8, 18.2, 2.4, 0.8, 19.8, 5.4, "cap_side2", rot=("x", 12, (0, 19, 2.8))),
            *octa(1.4, 16.0, 18.6, 1.4, "spore2", zc=6.0, glow="nsewud"),
            leaf(-4.6, 8.4, -3.6, 5.0, "orange", 35, -28),
            drip(8.4, 4.9, -1.4, 5.0, True), drip(-8.5, 4.9, 3.8, 6.2, True),
            drip(-2.0, 4.9, 10.1, 6.8), drip(4.6, 4.9, 9.4, 4.2)]
    bend = ("x", 18, (0, -6.2, 0))
    arm = [box(-1.1, -6.4, -1.1, 1.2, 0.6, 1.2, BARK),
           box(-0.9, -11.4, -1.3, 0.9, -5.8, 0.5, "root", rot=bend),
           box(-1.5, -7.6, -1.5, 1.6, -5.4, 1.3, "moss2"),
           box(-2.0, -15.2, -2.2, -1.1, -10.8, -1.3, "root", rot=bend),
           box(-0.4, -15.9, -2.6, 0.4, -10.8, -1.7, "root", rot=bend),
           box(1.1, -14.4, -1.6, 1.9, -10.8, -0.7, "root", rot=bend),
           box(0.6, -10.4, -0.2, 3.4, -9.5, 0.6, "root", rot=("z", 34, (0.8, -10, 0))),
           vine(1.3, -4.0, 0.0, 2.4, 5.6, True)]
    return [
        Part("leg_r", (2.6, 8, 0), leg, (("y", -8),)),
        Part("leg_l", (-2.6, 8, 0), [mirrored(b) for b in leg], (("y", 8),)),
        Part("torso", (0, 8, 0), torso),
        Part("head", (0, 18.6, -0.2), head + bell, (("x", 5), ("z", 6))),
        Part("arm_r", (5.2, 17.0, 0), arm, (("z", 15), ("x", -9))),
        Part("arm_l", (-5.2, 17.0, 0), [mirrored(b) for b in arm], (("z", -15), ("x", -9))),
    ]


# ================================================================ 3  Shelfback
def shelf(*args, **kwargs):
    """a bracket fungus with the venom-green underside"""
    made = bracket(*args, **kwargs)
    for b in made:
        b.mat = {**b.mat, "d": "gill2"}
    return made


def shelfback():
    leg = [box(-2.7, -5.6, -2.5, 2.7, 1.2, 2.8, BARK),
           box(-3.1, -9, -4.2, 3.1, -5.2, 2.4, "root"),
           box(-3.4, -9, -6.2, -1.9, -7.8, -4.0, "thorn", rot=("y", 16, (-2.6, -8, -4.2))),
           box(-0.7, -9, -6.6, 0.7, -7.7, -4.0, "thorn"),
           box(1.9, -9, -6.2, 3.4, -7.8, -4.0, "thorn", rot=("y", -16, (2.6, -8, -4.2))),
           box(-3.2, -5.8, -2.9, 3.2, -4.4, 3.2, "moss2")]
    hunch = ("x", -16, (0, 5, 0))
    torso = [
        box(-6.5, -1.5, -5, 6.5, 7, 5.5, BARK),
        box(-9.0, 4.6, -7.6, 9.0, 14.0, 4.4, BARK, rot=hunch),
        # a thick pelt of moss on the hump, hanging at the sides
        box(-9.6, 13.0, -8.1, 9.6, 15.2, 4.9, "moss2", rot=hunch),
        box(-6.4, 15.2, -5.6, 5.0, 16.6, 2.8, "moss2", rot=hunch),
        vine(-9.7, 13.4, -2.0, 9.0, 7.4, True, rot=hunch), vine(9.7, 13.4, -1.0, 8.0, 5.8, True, rot=hunch),
        # venom glowing in the splits of the bark
        *[b for x, y, lean in ((-6.2, 5.8, -14), (4.6, 6.4, 18)) for b in (
            box(x, y, -8.0, x + 0.8, y + 5.4, -7.65, "ooze", "n", (("z", lean, (x, y, -7.8)), hunch), "n"),
            box(x - 0.9, y + 2.2, -8.05, x + 1.7, y + 2.9, -7.7, "ooze", "n", (("z", -lean, (x, y + 2.5, -7.8)), hunch), "n"))],
        # bracket fungi stepping down its back
        *shelf(-3.5, 12.6, 0.5, "left", 9.0, 2.0, (("z", 16, (-3.5, 12.6, 0.5)),)),
        *shelf(3.5, 13.6, -1.0, "right", 9.4, 2.0, (("z", -18, (3.5, 13.6, -1)),)),
        *shelf(-4.6, 8.6, 4.0, "back", 6.8, 1.6, (("x", 8, (-4.6, 8.6, 4)),)),
        *shelf(4.8, 6.0, 4.8, "back", 6.2, 1.6, (("x", 14, (4.8, 6, 4.8)),)),
        *shelf(-1.0, 1.8, 5.0, "back", 5.4, 1.4, (("x", 20, (-1, 1.8, 5)),)),
        # a little wood growing on top: toadstools, ferns, a snapped branch still in leaf
        *toadstool(1.6, 16.4, 0.4, 2.0, -8), *toadstool(-3.6, 16.2, 2.0, 1.35, 20), *toadstool(5.2, 15.0, 2.6, 0.9, -28),
        fern(-6.8, 14.6, -0.6, 6, 8, 70, -16), fern(3.6, 15.0, 3.4, 5.5, 7, -30, -30),
        box(-7.0, 13.8, 2.0, -5.4, 21.4, 3.6, BARK, rot=("z", 24, (-6.2, 14, 2.8))),
        box(-10.4, 18.8, 2.4, -6.8, 19.8, 3.2, BARK, rot=("z", -14, (-7, 19.2, 2.8))),
        *tuft(-10.6, 20.4, 2.8, 5.0, "orange", 20), *tuft(-8.8, 21.4, 2.8, 4.2, "red", 55),
        leaf(6.6, 15.9, -4.6, 4.2, "yellow", 55, -16),
    ]
    R, H = 7.2, 5.6
    head = [
        box(-4.4, -5.2, -6.4, 4.4, 2.2, 1.5, BARK),
        *cap(R, H, 2.9, -3.0, 3, lip=1.1),
        *warts(R, H, ((0, 225, 0.8), (1, 280, 0.8), (1, 40, 0.7)), 2.9, -3.0, 3),
        box(-3.0, 2.1, -5.4, 3.0, 3.0, 0.4, BARK),
        glare(-3.6, -0.9, -6.4, -1.1, 0.9, -16), glare(1.1, -0.9, -6.4, 3.6, 0.9, 16),
        box(-3.6, -4.4, -6.6, 3.6, -2.0, -6.4, "rot", "n"),
        *mouth(-3.5, -6.65, 3.0),
        *[box(x, -2.9 + dy, -7.3, x + 0.8, -1.4 + dy, -6.5, "thorn", rot=("z", lean, (x + 0.4, -1.6, -6.9)))
          for x, dy, lean in ((-3.3, -0.1, -14), (-0.4, 0.2, 6), (2.4, -0.2, 16))],
        *[box(x, -5.6, -7.4, x + 1.0, -3.2, -6.4, "thorn", rot=("z", lean, (x + 0.5, -5, -6.9)))
          for x, lean in ((-4.3, 22), (3.3, -22))],
        vine(-3.4, -4.6, -6.5, 2.4, 3.6), vine(2.4, -4.8, -6.5, 3.0, 2.6),
    ]
    arm = [box(-2.6, -8.5, -2.6, 2.8, 1.4, 2.8, BARK),
           # the forearm is a broken log, rings showing at the end
           box(-3.6, -16.2, -4.0, 4.0, -7.4, 3.2, {"u": "log_end", "d": "log_end", "*": BARK}, rot=("x", 6, (0, -8, 0))),
           box(-3.9, -17.6, -5.6, 4.3, -14.6, -2.0, "root"),
           *[box(x, -17.6, -7.8, x + 1.5, -16.0, -5.4, "thorn", rot=("y", yaw, (x + 0.7, -17, -5.6)))
             for x, yaw in ((-3.4, 16), (-0.5, 0), (2.4, -16))],
           box(-3.9, -8.2, -4.2, 4.3, -6.8, 3.5, "moss2"),
           *shelf(0.8, 0.0, 0.0, "right", 5.8, 1.6, (("z", -28, (0.8, 0, 0)),)),
           *toadstool(4.0, -12.2, -0.4, 0.95, -62), vine(-2.0, -7.0, -4.3, 3.0, 4.6)]
    return [
        Part("leg_r", (4.8, 9, 4.5), leg, (("y", -12),)),
        Part("leg_l", (-4.8, 9, 4.5), [mirrored(b) for b in leg], (("y", 12),)),
        Part("torso", (0, 9, 2.5), torso),
        Part("head", (0, 17.2, -8.5), head, (("x", -4),)),
        Part("arm_r", (11.2, 17.4, -3), arm, (("z", 5),)),
        Part("arm_l", (-11.2, 17.4, -3), [mirrored(b) for b in arm], (("z", -5),)),
    ]


# ================================================================ 4  Mother Rot
def mother_rot():
    def root(x1, x2, y, z, thick, drop, turn=0.0):
        """a buttress root leaving the stump and reaching down to the ground"""
        return box(x1, y, z - thick / 2, x2, y + thick, z + thick / 2, BARK,
                   rot=(("z", -drop, (x1, y + thick / 2, z)), ("y", turn, (0, y, 0))))

    half = [
        box(0, -12, -4.6, 5.2, 0.6, 4.6, BARK), box(0, -12, -6.2, 3.6, -3.4, 6.2, BARK),
        root(3.5, 17.0, -6.6, -2.0, 2.8, 22, 8), root(3.0, 15.5, -8.0, 1.0, 2.4, 17, -36), root(2.5, 14.0, -5.0, 0.0, 2.2, 28, 48),
        root(2.5, 16.0, -9.0, 0.0, 2.0, 11, -68), root(3.0, 11.0, -3.0, 0.0, 1.6, 42, 18),
        # moss banked up round the foot
        *octa(5.0, -12, -9.8, 9.4, "moss2", "nsewu", 4.6, 0.0), *octa(3.6, -9.8, -8.2, 6.4, "moss2", "nsewu", 3.4, 0.0),
        *toadstool(10.6, -11.8, -6.4, 1.9, -12), *toadstool(8.0, -9.0, 5.6, 1.4, -20),
        fern(9.0, -11.8, 6.8, 8, 11, 34, 22), fern(5.2, -11.8, -9.6, 6, 7, -12, -18),
        leaf(11.0, -9.7, 2.0, 5.0, "red", 20), leaf(6.0, -9.7, -7.6, 4.4, "orange", -35),
    ]
    torso = [
        box(-3.2, -2.0, -2.6, 3.2, 5.2, 2.6, BARK), box(-4.6, 4.2, -3.0, 4.6, 11.4, 3.0, BARK),
        box(-2.3, 4.6, -3.25, 2.3, 10.2, -3.0, "rot", "n"),
        *octa(1.7, 5.8, 8.8, 0.9, "spore2", zc=-3.6, glow="nsewud"),
        # roots closing over the glowing sac like a cage
        *[box(sx, 3.8, -4.9, sx + 0.7, 10.8, -4.2, "root", rot=("z", lean, (sx + 0.35, 7.3, -4.5)))
          for sx, lean in ((-1.9, 16), (1.2, -16))],
        ooze(-2.6, -0.6, -2.65, -1.8, 4.0, -18), ooze(1.4, 0.4, -2.65, 2.2, 3.8, 22),
        # mossy shoulders thick with toadstools, creeper trailing
        *octa(7.6, 10.2, 12.8, 4.6, "moss2"),
        *toadstool(-9.4, 10.8, -0.2, 1.7, 38), *toadstool(-6.6, 12.2, 2.8, 1.0, 16), *toadstool(9.6, 10.8, 0.8, 1.9, -36),
        vine(-5.8, 10.4, -4.7, 4.0, 8.4), vine(5.8, 10.4, -4.7, 4.0, 6.6), vine(0.0, 10.4, 4.75, 12.0, 15.0),
        vine(-7.5, 10.4, 0.0, 7.0, 9.0, True), vine(7.5, 10.4, 0.0, 7.0, 7.4, True),
        leaf(-3.0, 12.95, -3.0, 4.4, "yellow", 15), leaf(3.8, 12.95, 2.6, 5.0, "orange", -60),
    ]
    head = [
        box(-1.6, -1.8, -1.4, 1.6, 1.0, 1.6, BARK),
        *octa(3.4, 0.6, 4.4, 3.2, "flesh"), *octa(3.0, 4.4, 8.0, 2.8, "flesh"),
        glare(-2.9, 2.6, -3.25, -0.7, 5.6, 26), glare(0.7, 2.6, -3.25, 2.9, 5.6, -26),
        glare(-0.5, 6.1, -2.9, 0.5, 7.3, 45),
        *mouth(1.1, -3.25, 1.7),
        box(-3.6, 5.4, -3.2, -0.9, 6.3, -2.4, BARK, rot=("z", 22, (-2.2, 5.8, -2.8))),
        box(0.9, 5.4, -3.2, 3.6, 6.3, -2.4, BARK, rot=("z", -22, (2.2, 5.8, -2.8))),
        vine(-3.55, 7.8, 0.0, 5.4, 12.0, True), vine(3.55, 7.8, 0.0, 5.4, 10.0, True), vine(0.0, 7.8, 3.3, 7.0, 13.0),
    ]
    R, H = 18.0, 11.0
    crown = [
        *cap(R, H, -0.4, 0.0, 5, lip=2.0),
        *warts(R, H, ((0, 215, 1.5), (0, 330, 1.2), (0, 70, 1.3), (1, 250, 1.6), (1, 20, 1.3), (1, 120, 1.2),
                      (2, 305, 1.3), (2, 170, 1.4), (3, 70, 1.2), (4, 230, 1.1)), -0.4, 0.0, 5),
        # dead poplar branches rising through the cap like antlers
        *[b for s in (-1, 1) for b in (
            box(s * 8.0 - 0.9, 6.0, -0.9, s * 8.0 + 0.9, 15.0, 0.9, BARK, rot=("z", -s * 34, (s * 8.0, 7.0, 0))),
            box(s * 11.6 - 0.6, 11.0, -0.6, s * 11.6 + 0.6, 17.0, 0.6, BARK, rot=("z", s * 8, (s * 11.6, 11.4, 0))),
            box(s * 14.0 - 0.5, 11.6, -0.5, s * 14.0 + 0.5, 16.0, 0.5, BARK, rot=("z", -s * 50, (s * 12.8, 12.0, 0))),
            *tuft(s * 11.0, 18.0, 0.0, 6.0, "orange", s * 30), *tuft(s * 17.0, 15.2, 0.0, 5.4, "red", -s * 20))],
        leaf(-4.0, 10.8, 2.0, 7.0, "red", 30), leaf(8.6, 7.0, -8.6, 6.4, "orange", -20, -18),
        leaf(-12.4, 5.0, -5.4, 5.4, "yellow", 50, -22),
        *toadstool(3.4, 10.3, -2.0, 1.4, -10),
        # venom running off the rim, parted in front of the face
        drip(-9.8, -2.0, -17.0, 5.6), drip(10.4, -2.0, -17.0, 4.4), drip(-13.0, -2.0, -12.6, 3.4),
        drip(17.2, -2.0, -7.4, 7.6, True), drip(17.2, -2.0, 5.8, 5.0, True), drip(-17.2, -2.0, -4.6, 5.4, True),
        drip(-17.2, -2.0, 8.0, 8.2, True), drip(-6.0, -2.0, 17.2, 8.8), drip(3.8, -2.0, 17.2, 5.6),
        drip(11.0, -2.0, 13.4, 7.0),
    ]
    lanterns = [b for x, z, drop, s in ((-14.0, -8.4, 11.0, 1.6), (14.0, -7.4, 13.6, 1.9), (-12.0, 10.2, 15.4, 2.0),
                                        (12.6, 10.8, 10.2, 1.5), (-4.6, 14.0, 12.6, 1.4))
                for b in (vine(x, -0.8, z, 2.2, drop - 0.6),
                          *octa(s, -drop - 1.7 * s, -drop, s, "spore2", xc=x, zc=z, glow="nsewud"),
                          box(x - s * 0.7, -drop - 0.2, z - s * 0.7, x + s * 0.7, -drop + 0.7, z + s * 0.7, "moss2", "nsewu"))]
    bend = ("x", 14, (0, -9, 0))
    arm = [box(-1.3, -9.6, -1.3, 1.3, 0.8, 1.3, BARK), box(-1.0, -17.4, -1.5, 1.0, -9.0, 0.5, BARK, rot=bend),
           box(-2.8, -22.4, -2.4, -2.0, -16.8, -1.6, "root", rot=bend), box(-1.0, -23.9, -2.9, -0.2, -16.8, -2.1, "root", rot=bend),
           box(0.7, -23.0, -2.6, 1.5, -16.8, -1.8, "root", rot=bend), box(2.2, -21.0, -1.2, 3.0, -16.8, -0.4, "root", rot=bend),
           box(-1.7, -10.4, -1.8, 1.8, -8.2, 1.6, "moss2"),
           *toadstool(1.6, -8.4, 0.0, 1.0, -56), vine(1.45, -3.0, 0.0, 4.0, 11.0, True), vine(0.0, -9.6, 1.7, 3.0, 7.0)]
    motes = [box(x - s, y - s, z - s, x + s, y + s, z + s, "spore2", glow="nsewud")
             for x, y, z, s in ((14, 4, -6, 0.6), (-13, 9, -8, 0.5), (-16, -2, 3, 0.7), (12, -5, 9, 0.5),
                                (8, 12, -12, 0.4), (-9, 15, 8, 0.5))]
    return [
        Part("roots_r", (0, 12, 0), half), Part("roots_l", (0, 12, 0), [mirrored(b) for b in half]),
        Part("torso", (0, 13.8, 0), torso),
        Part("head", (0, 27.2, -0.6), head),
        Part("crown", (0, 38.2, 1.0), crown, (("x", 13), ("z", -3))),
        Part("arm_r", (7.6, 24.4, 0), arm, (("z", 22), ("x", -6))),
        Part("arm_l", (-7.6, 24.4, 0), [mirrored(b) for b in arm], (("z", -22), ("x", -6))),
        Part("lanterns", (0, 38.2, 1.0), lanterns, (("x", 4),)),
        Part("motes", (0, 22, 0), motes),
    ]


MODELS = {"sporeling": sporeling, "capling": capling, "shelfback": shelfback, "mother_rot": mother_rot}
