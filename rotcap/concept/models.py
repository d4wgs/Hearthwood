"""Concept models of the four Rotcaps. Drafts only: nothing here goes into a pack.

Creature space, in pixels (16 = 1 block before the creature's scale): +x its right, +y up,
-z forward. A creature is a list of parts; each part would be one item display with one item
model, turning around its joint. Boxes are given relative to that joint.
"""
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


def tier(x, y1, y2, z1, z2, top="cap_top", under="cap_under"):
    """one layer of a cap: two crossed slabs, so that its outline is rounded"""
    mat = {"u": top, "d": under, "*": "cap_side"}
    glow = "d" if under == "gill" else ""
    mid, half = (z1 + z2) / 2, (z2 - z1) / 2
    return [box(-x, y1, mid - half * 0.72, x, y2, mid + half * 0.72, mat, glow=glow),
            box(-x * 0.72, y1 + 0.06, z1, x * 0.72, y2 - 0.06, z2, mat, glow=glow)]


def fringe(x, z1, z2, y, front, back, sides, window=0.0):
    """gill teeth hanging under the rounded edge of a cap; `window` leaves the face clear in front"""
    mid, half = (z1 + z2) / 2, (z2 - z1) / 2
    wide, deep = x * 0.72, half * 0.72
    spans = [(-wide, -window), (window, wide)] if window else [(-wide, wide)]
    out = [box(a, y - front, z1 + 0.2, b, y, z1 + 0.2, "fringe", "n", glow="n") for a, b in spans]
    return out + [box(-wide, y - back, z2 - 0.2, wide, y, z2 - 0.2, "fringe", "s", glow="s"),
                  box(x - 0.2, y - sides, mid - deep, x - 0.2, y, mid + deep, "fringe", "e", glow="e"),
                  box(-x + 0.2, y - sides, mid - deep, -x + 0.2, y, mid + deep, "fringe", "w", glow="w")]


# ================================================================ 1  Sporeling
def sporeling():
    leg = [box(-1.5, -3, -1.5, 1.5, 0.5, 1.5, "root"), box(-1.9, -3, -3.4, 1.9, -1.8, -1.2, "root")]
    body = [
        box(-4.6, 0, -4, 4.6, 2.6, 4, "stem"),
        box(-3.8, 2.2, -3.4, 3.8, 7.5, 3.4, "stem"),
        eye(-3.1, 2.6, -3.4, -0.9, 5.0, -12), eye(0.9, 2.6, -3.4, 3.1, 5.0, 12),
        box(-1.5, 0.9, -4.2, -0.2, 1.7, -4.0, "rot", "n"), box(0.2, 1.1, -4.2, 1.5, 1.9, -4.0, "rot", "n"),
        box(-0.6, 0.5, -4.25, 0.5, 1.3, -4.05, "rot", "n"),
    ]
    nub = box(3.6, 1.8, -1, 6.2, 3.4, 1, "stem", rot=("z", -22, (3.8, 2.6, 0)))
    body += [nub, mirrored(nub)]
    cap = [*tier(8.5, 0, 2.2, -8.5, 8.5, under="gill"), *tier(7, 2.2, 4.4, -7, 7), *tier(4.8, 4.4, 6.0, -4.8, 4.8),
           *tier(2.4, 6.0, 7.0, -2.4, 2.4), *fringe(8.5, -8.5, 8.5, 0, 1.0, 2.6, 2.0),
           box(2.6, 5.6, 0.6, 3.4, 9.2, 1.4, "stem", rot=("z", -18, (3, 5.6, 1))),
           box(2.6, 8.6, -0.1, 5.2, 11.0, 2.1, "spore", glow="nsewud")]
    return [
        Part("leg_r", (2.4, 3, 0), leg, (("y", -8),)),
        Part("leg_l", (-2.4, 3, 0), [mirrored(b) for b in leg], (("y", 8),)),
        Part("body", (0, 2.6, 0), body),
        Part("cap", (0, 10.1, 0.4), cap, (("x", 7), ("z", -7))),
    ]


# ================================================================ 2  Capling
def capling():
    leg = [box(-1.7, -4.8, -1.7, 1.7, 0.6, 1.7, "stem"), box(-1.2, -7.2, -1.2, 1.2, -4.4, 1.2, "root"),
           box(-2.2, -7.5, -3.8, 2.2, -6.2, 1.4, "root"), box(1.6, -7.5, -1.2, 4.0, -6.6, 0.2, "root", rot=("y", 25, (1.6, -7, -0.5)))]
    torso = [
        box(-4.2, -0.8, -3, 4.2, 3, 3, "stem"),
        box(-3, 3, -2.4, 3, 6.5, 2.4, "stem"),
        box(-4.6, 6, -3.4, 4.6, 10.4, 3.2, "stem"),
        box(-0.7, 4.2, -3.75, 0.7, 9.2, -3.45, "gill", "n", glow="n"),
        box(-2.2, 6.9, -3.65, -0.7, 7.6, -3.45, "gill", "n", ("z", 22, (-1.4, 7.2, -3.5)), "n"),
        box(0.7, 7.6, -3.65, 2.2, 8.3, -3.45, "gill", "n", ("z", -22, (1.4, 8, -3.5)), "n"),
        # torn veil round the hips
        box(-5, -4.6, -3.6, 5, 1.2, -3.6, "veil", "n", ("x", 8, (0, 1.2, -3.6))),
        box(-5, -5.6, 3.6, 5, 1.2, 3.6, "veil", "s", ("x", -10, (0, 1.2, 3.6))),
        box(4.8, -5, -3.4, 4.8, 1.2, 3.4, "veil", "e", ("z", 10, (4.8, 1.2, 0))),
        box(-4.8, -5, -3.4, -4.8, 1.2, 3.4, "veil", "w", ("z", -10, (-4.8, 1.2, 0))),
        # a young cap sprouting from one shoulder
        box(4.6, 9.6, -1, 6.2, 12.2, 0.8, "stem", rot=("z", -28, (4.8, 9.8, 0))),
        box(4.4, 11.8, -3, 10.2, 13.4, 2.8, {"u": "cap_top", "d": "gill", "*": "cap_side"}, glow="d"),
        box(5.6, 13.4, -1.8, 9.0, 14.6, 1.6, {"u": "cap_top", "*": "cap_side"}),
    ]
    head = [
        box(-3.4, -0.4, -3.4, 3.4, 5.8, 3, "stem"),
        eye(-2.8, 2.0, -3.4, -0.8, 3.9, -18), eye(0.8, 2.0, -3.4, 2.8, 3.9, 18),
        box(-2.2, 0.4, -3.6, 2.2, 1.3, -3.4, "rot", "n"),
        box(-1.6, 0.8, -3.75, -1.0, 1.5, -3.6, "tooth", "n"), box(0.1, 0.3, -3.75, 0.7, 1.0, -3.6, "tooth", "n"),
        box(1.3, 0.8, -3.75, 1.9, 1.5, -3.6, "tooth", "n"),
    ]
    hood = [*tier(9.5, 5.2, 7.2, -7.5, 10, under="gill"), *tier(8, 7.2, 9.6, -6, 8.8), *tier(5.6, 9.6, 11.4, -4, 7),
            *tier(3, 11.4, 12.6, -1.6, 5), *fringe(9.5, -7.5, 10, 5.2, 0.8, 6.2, 3.6)]
    arm = [box(-1.1, -6.4, -1.1, 1.3, 0.6, 1.3, "stem"),
           box(-0.9, -11.6, -1.4, 1.1, -6, 0.6, "root", rot=("x", 16, (0, -6.2, 0))),
           box(-1.6, -14.4, -2.2, -0.7, -11.2, -1.3, "root", rot=("x", 16, (0, -6.2, 0))),
           box(-0.2, -15.4, -2.6, 0.7, -11.2, -1.7, "root", rot=("x", 16, (0, -6.2, 0))),
           box(1.1, -13.8, -1.6, 2.0, -11.2, -0.7, "root", rot=("x", 16, (0, -6.2, 0)))]
    return [
        Part("leg_r", (2.6, 7.5, 0), leg, (("y", -6),)),
        Part("leg_l", (-2.6, 7.5, 0), [mirrored(b) for b in leg], (("y", 6),)),
        Part("torso", (0, 7.5, 0), torso),
        Part("head", (0, 17.9, 0), head + hood, (("x", 4), ("z", 5))),
        Part("arm_r", (5.4, 16.6, 0), arm, (("z", 13), ("x", -8))),
        Part("arm_l", (-5.4, 16.6, 0), [mirrored(b) for b in arm], (("z", -13), ("x", -8))),
    ]


# ================================================================ 3  Shelfback
def shelf(cx, y, cz, out, r, thick=1.7, tilt=()):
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


def shelfback():
    leg = [box(-2.6, -5.5, -2.4, 2.6, 1.2, 2.8, "rotwood"), box(-3.1, -9, -4.4, 3.1, -5.2, 2.4, "root"),
           box(-3.2, -9, -5.8, -1.4, -7.6, -4.2, "tooth"), box(1.4, -9, -5.8, 3.2, -7.6, -4.2, "tooth")]
    hunch = ("x", -16, (0, 5, 0))
    torso = [
        box(-6.5, -1.5, -5, 6.5, 7, 5.5, "rotwood"),
        box(-9.2, 4.6, -8, 9.2, 14.4, 4.6, "rotwood", rot=hunch),
        box(-9.5, 14.2, -6, -2, 15.2, 1, "moss", rot=hunch), box(2.5, 14.2, -2, 8.5, 15.0, 4.8, "moss", rot=hunch),
        # glowing rot between the ribs
        *[box(sx, h, -8.35, sx + 2.4, h + 0.8, -8.0, "gill", "n", hunch, "n") for sx in (-6.4, 4.0) for h in (6.6, 8.8, 11.0)],
        # the fungi on its back, overlapping like armor
        *shelf(-3.5, 13.0, 0.0, "left", 9.5, 2.0, (("z", 16, (-3.5, 13, 0)),)),
        *shelf(3.5, 15.0, -2.0, "right", 10.0, 2.0, (("z", -18, (3.5, 15, -2)),)),
        *shelf(-0.5, 16.4, -2.0, "back", 8.0, 2.0, (("x", -10, (-0.5, 16.4, -2)),)),
        *shelf(-5.0, 9.4, 3.6, "back", 7.0, 1.6, (("x", 6, (-5, 9.4, 3.6)),)),
        *shelf(5.2, 7.0, 4.6, "back", 6.4, 1.6, (("x", 14, (5, 7, 4.6)),)),
        *shelf(-1.0, 2.4, 5.0, "back", 5.6, 1.4, (("x", 20, (-1, 2.4, 5)),)),
    ]
    head = [
        box(-4.4, -5.4, -6.4, 4.4, 2.2, 1.5, "rotwood"),
        *tier(6.8, 2.0, 4.2, -9.0, 2.0, under="gill"), *tier(4.8, 4.2, 6.0, -7.2, 1.0), *tier(2.4, 6.0, 7.0, -5.0, -0.4),
        eye(-3.6, -0.6, -6.4, -1.2, 1.0, -14), eye(1.2, -0.6, -6.4, 3.6, 1.0, 14),
        box(-3.6, -4.2, -6.6, 3.6, -2.2, -6.4, "rot", "n"),
        *[box(x, -3.1 + dy, -6.9, x + 0.9, -2.0 + dy, -6.5, "tooth", "nsewd") for x, dy in ((-3.0, 0), (-0.4, 0.2), (2.1, 0))],
        *[box(x, -5.0, -7.1, x + 1.0, -3.4, -6.5, "tooth", "nsewu") for x in (-3.9, 2.9)],
    ]
    arm = [box(-2.6, -8.5, -2.6, 2.8, 1.4, 2.8, "rotwood"),
           box(-3.6, -16.4, -4.2, 4.0, -7.6, 3.2, "rotwood", rot=("x", 6, (0, -8, 0))),
           box(-4.0, -17.6, -5.8, 4.4, -14.2, -1.8, "root"),
           *[box(x, -17.6, -7.4, x + 1.6, -15.8, -5.6, "tooth") for x in (-3.4, -0.6, 2.2)],
           *shelf(0.6, 0.2, 0.0, "right", 6.4, 1.6, (("z", -28, (0.6, 0.2, 0)),)),
           *shelf(3.6, -11.6, 0.0, "right", 4.2, 1.3, (("z", -10, (3.6, -11, 0)),))]
    return [
        Part("leg_r", (4.8, 9, 4.5), leg, (("y", -12),)),
        Part("leg_l", (-4.8, 9, 4.5), [mirrored(b) for b in leg], (("y", 12),)),
        Part("torso", (0, 9, 2.5), torso),
        Part("head", (0, 17.5, -8.5), head, (("x", -4),)),
        Part("arm_r", (11.4, 17.4, -3), arm, (("z", 5),)),
        Part("arm_l", (-11.4, 17.4, -3), [mirrored(b) for b in arm], (("z", -5),)),
    ]


# ================================================================ 4  Mother Rot
def mother_rot():
    half = [
        box(0, -12, -8.4, 9.6, -9.2, 8.4, "root"),
        box(0, -9.4, -6.8, 7.8, -4.4, 6.8, "stem"),
        box(0, -4.6, -5.2, 5.8, 0.2, 5.2, "stem"),
        box(0, 0, -3.8, 4.4, 2.6, 3.8, "stem"),
        box(9.9, -11.6, -8.4, 9.9, -2.5, 8.4, "veil", "e", ("z", 10, (9.9, -2.5, 0))),
        box(0, -11.6, -8.8, 9.6, -3.5, -8.8, "veil", "n", ("x", 6, (0, -3.5, -8.8))),
        box(0, -11.6, 8.8, 9.6, -2.5, 8.8, "veil", "s", ("x", -8, (0, -2.5, 8.8))),
        box(7.5, -12, -7.4, 16.5, -10.6, -5.6, "root", rot=("y", 30, (8, -11, -6.5))),
        box(8.5, -12, -0.8, 18.5, -10.4, 1.2, "root", rot=("y", -6, (8.5, -11, 0))),
        box(7.0, -12, 5.4, 15.0, -10.8, 7.0, "root", rot=("y", -38, (7.5, -11, 6))),
        box(2.2, -12, -13.5, 3.8, -10.8, -8, "root", rot=("y", -14, (3, -11, -8))),
        *[box(x, y, z - 0.4, x + 3.2, y + 1.0, z + 0.2, {"u": "shelf_top", "d": "gill", "*": "shelf_rim"}, glow="d")
          for x, y, z in ((2.4, -6.4, -7.0), (3.6, -2.2, -5.4))],
    ]
    torso = [
        box(-3.4, 0, -2.4, 3.4, 5.6, 2.4, "stem"),
        box(-5.2, 5, -3, 5.2, 11.6, 3, "stem"),
        box(-2.4, 4.2, -3.25, 2.4, 10.2, -3.0, "rot", "n"),
        box(-1.5, 5.6, -4.0, 1.5, 8.8, -3.1, "spore", glow="nsewud"),
        # roots closing over the glowing heart like a lantern cage
        *[box(sx, 3.8, -4.7, sx + 0.7, 10.6, -4.0, "root", rot=("z", lean, (sx + 0.35, 7.2, -4.3)))
          for sx, lean in ((-1.9, 14), (1.2, -14))],
        # a ruff of gills round the shoulders, parted in front
        box(-8.2, 7.4, -3.6, -2.8, 11.6, -3.6, "fringe", "n", ("x", 12, (0, 11.6, -3.6)), "n"),
        box(2.8, 7.4, -3.6, 8.2, 11.6, -3.6, "fringe", "n", ("x", 12, (0, 11.6, -3.6)), "n"),
        box(-8.2, 5.6, 3.6, 8.2, 11.6, 3.6, "fringe", "s", ("x", -14, (0, 11.6, 3.6)), "s"),
        box(-11.4, 9.4, -3.4, -6.4, 11.6, 3.4, {"u": "cap_top", "d": "gill", "*": "cap_side"}, rot=("z", 14, (-5, 11.5, 0)), glow="d"),
        box(-10.2, 11.6, -2.0, -7.6, 13.0, 2.0, {"u": "cap_top", "*": "cap_side"}, rot=("z", 14, (-5, 11.5, 0))),
        box(6.2, 9.8, -3.8, 13.0, 12.2, 3.8, {"u": "cap_top", "d": "gill", "*": "cap_side"}, rot=("z", -16, (5, 12, 0)), glow="d"),
        box(7.6, 12.2, -2.4, 11.6, 14.0, 2.4, {"u": "cap_top", "*": "cap_side"}, rot=("z", -16, (5, 12, 0))),
    ]
    head = [
        box(-1.6, -1.8, -1.4, 1.6, 1, 1.6, "stem"),
        box(-3.2, 0.6, -3.0, 3.2, 7.6, 2.8, "stem"),
        eye(-2.9, 2.6, -3.0, -0.7, 5.8, 24), eye(0.7, 2.6, -3.0, 2.9, 5.8, -24),
        box(-0.5, 5.9, -3.35, 0.5, 7.0, -3.0, "eye", "n", ("z", 45, (0, 6.45, -3.0)), "n"),
        box(-1.5, 1.7, -3.2, 1.5, 2.2, -3.0, "rot", "n"), box(-0.3, 1.0, -3.2, 0.3, 2.2, -3.0, "rot", "n"),
        # hanging moss hair
        box(-4.0, -3.6, -2.4, -3.2, 7.4, 2.8, "moss"), box(3.2, -2.4, -2.4, 4.0, 7.4, 2.8, "moss"),
        box(-4.0, -4.6, 2.8, 4.0, 7.4, 2.8, "veil", "s"),
    ]
    crown = [
        *tier(20, -0.6, 1.4, -18.5, 18.5, under="gill"), *tier(16.5, 1.4, 4.0, -15, 15.3),
        *tier(12, 4.0, 6.6, -10.5, 11), *tier(7.5, 6.6, 8.6, -6.5, 7), *tier(3.5, 8.6, 9.8, -3, 3.5),
        *fringe(20, -18.5, 18.5, -0.6, 2.4, 9.0, 6.0, window=5.5),
        # a ring of little caps standing round the top like a crown
        *[b for x, z, h in ((-10.5, -9.0, 3.4), (9.0, -9.5, 4.6), (-12.0, 4.0, 5.0), (11.5, 5.5, 3.6), (-1.0, 10.0, 4.4))
          for b in (box(x - 0.7, 3.5, z - 0.7, x + 0.7, 4.0 + h, z + 0.7, "stem"),
                    box(x - 2.4, 4.0 + h, z - 2.4, x + 2.4, 5.4 + h, z + 2.4, {"u": "cap_top", "d": "gill", "*": "cap_side"}, glow="d"),
                    box(x - 1.3, 5.4 + h, z - 1.3, x + 1.3, 6.4 + h, z + 1.3, {"u": "cap_top", "*": "cap_side"}))],
    ]
    lanterns = [b for x, z, drop, s in ((-15.5, -13.0, 11.5, 1.5), (15.0, -12.0, 14.0, 1.8), (-16.5, 9.0, 15.5, 1.9),
                                        (16.0, 11.0, 10.5, 1.4), (-7.0, 15.5, 13.0, 1.3))
                for b in (box(x - 0.2, -drop, z - 0.2, x + 0.2, -0.6, z + 0.2, "root"),
                          box(x - s, -drop - 2 * s, z - s, x + s, -drop, z + s, "spore", glow="nsewud"))]
    bend = ("x", 14, (0, -9, 0))
    arm = [box(-1.2, -9.6, -1.2, 1.2, 0.8, 1.2, "stem"), box(-0.9, -17.5, -1.4, 0.9, -9, 0.4, "root", rot=bend),
           box(-2.6, -22.6, -2.4, -1.8, -17, -1.6, "root", rot=bend), box(-0.9, -23.9, -2.9, -0.1, -17, -2.1, "root", rot=bend),
           box(0.6, -23.2, -2.6, 1.4, -17, -1.8, "root", rot=bend), box(2.0, -21.0, -1.2, 2.8, -17, -0.4, "root", rot=bend),
           box(1.3, -15.0, -1.2, 1.3, -3.0, 1.2, "veil", "e")]
    motes = [box(x - s, y - s, z - s, x + s, y + s, z + s, "spore", glow="nsewud")
             for x, y, z, s in ((14, 4, -6, 0.6), (-13, 9, -8, 0.5), (-16, -2, 3, 0.7), (12, -5, 9, 0.5),
                                (8, 12, -12, 0.4), (-9, 15, 8, 0.5), (17, 13, 2, 0.4), (-12, -9, -9, 0.4))]
    return [
        Part("skirt_r", (0, 12, 0), half), Part("skirt_l", (0, 12, 0), [mirrored(b) for b in half]),
        Part("torso", (0, 13.8, 0), torso),
        Part("head", (0, 27.2, -0.6), head),
        Part("crown", (0, 36.2, 0.8), crown, (("x", 11), ("z", -3))),
        Part("arm_r", (7.4, 24.2, 0), arm, (("z", 22), ("x", -6))),
        Part("arm_l", (-7.4, 24.2, 0), [mirrored(b) for b in arm], (("z", -22), ("x", -6))),
        Part("lanterns", (0, 36.2, 0.8), lanterns, (("x", 4),)),
        Part("motes", (0, 22, 0), motes),
    ]


# key: (name, matching Glum stage, scale, builder)
ROTCAPS = {
    "sporeling": ("Sporeling", "Ember", 0.95, sporeling),
    "capling": ("Capling", "Hearthling", 1.05, capling),
    "shelfback": ("Shelfback", "Bonfire Spirit", 1.2, shelfback),
    "mother_rot": ("Mother Rot", "Hearth Guardian", 1.38, mother_rot),
}
