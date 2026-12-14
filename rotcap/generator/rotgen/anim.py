"""Keyframes. A pose is a handful of joint angles (and small shifts) on top of the standing
design; solve() turns it into where every part goes and how it is rotated. The game blends from
one keyframe to the next by itself.

Angles are degrees in creature space (see model.py). Positive x swings a hanging limb forwards
and tips an upright part backwards; y turns; z rolls sideways. lift raises the whole body and
push moves it forwards, in pixels; size scales it.

A part named here follows its parent: when the parent turns, it is carried round with it.
"""
import math

from . import model as M
from .quat import axis, euler, mul, rotate

# part: parent (parts not listed stand on their own)
PARENTS = {
    "sporeling": {"cap": "body"},
    "capling": {"head": "torso", "arm_r": "torso", "arm_l": "torso"},
    "shelfback": {"head": "torso", "arm_r": "torso", "arm_l": "torso"},
    "mother_rot": {"head": "torso", "arm_r": "torso", "arm_l": "torso", "motes": "torso", "crown": "head",
                   "lanterns": "crown"},
}
PARTS = {key: M.MODELS[key]() for key in M.MODELS}
NONE = (0.0, 0.0, 0.0)


def pose(lift=0.0, push=0.0, size=1.0, **parts):
    """parts: name=(x, y, z) angles, name_at=(x, y, z) shift in pixels"""
    return dict(lift=lift, push=push, size=size, **parts)


def solve(kind, p):
    """{part: (joint position in pixels from the feet, quaternion)} in creature space"""
    parts = {part.name: part for part in PARTS[kind]}
    parents = PARENTS[kind]
    carried = {}                                   # part: (position, turn it passes to its children)

    def place(name):
        if name in carried:
            return carried[name]
        part = parts[name]
        turn = euler(*p.get(name, NONE))
        shift = p.get(name + "_at", NONE)
        if name in parents:
            parent = parents[name]
            at, outer = place(parent)
            offset = tuple(part.joint[i] - parts[parent].joint[i] + shift[i] for i in range(3))
            r = rotate(outer, offset)
            at = tuple(at[i] + r[i] for i in range(3))
            turn = mul(outer, turn)
        else:
            at = (part.joint[0] + shift[0], part.joint[1] + shift[1] + p["lift"], part.joint[2] + shift[2] - p["push"])
        carried[name] = (at, turn)
        return carried[name]

    out = {}
    for name, part in parts.items():
        at, turn = place(name)
        standing = (0.0, 0.0, 0.0, 1.0)
        for a, degrees in part.rot:
            standing = mul(axis(a, degrees), standing)
        out[name] = (at, mul(turn, standing))
    unknown = [k for k in p if k not in ("lift", "push", "size") and k.removesuffix("_at") not in parts]
    assert not unknown, (kind, unknown)
    return out


BREATH = (0.0, 1.0, 0.3, -0.6)
TILT = (0.0, 7.0, 2.0, -8.0)
WALK = 8


def _angle(i):
    return 2 * math.pi * i / WALK


# ================================================================ Sporeling: a waddling toadstool that headbutts
def _spore_idle(i):
    b, t = BREATH[i], TILT[i]
    return pose(body=(2 * b, 0, 0), body_at=(0, 0.35 * b, 0), cap=(-3 * b, t * 0.5, t), cap_at=(0, 0.25 * b, 0))


def _spore_walk(i):
    a = _angle(i)
    swing = 36 * math.sin(a)
    return pose(lift=-0.3 * (1 - math.cos(math.radians(swing))),
                body=(-6 + 3 * math.cos(2 * a), 7 * math.sin(a), 8 * math.sin(a)), body_at=(0, 0.9 * abs(math.sin(a)), 0),
                cap=(5 * math.cos(2 * a), -5 * math.sin(a), -7 * math.sin(a - 0.9)),
                leg_r=(swing, 0, 0), leg_l=(-swing, 0, 0))


SPORELING = {
    "idle": (True, [(12, _spore_idle(i)) for i in range(4)]),
    "walk": (True, [(3, _spore_walk(i)) for i in range(WALK)]),
    "attack": (False, [
        (7, pose(push=-1.5, body=(15, 0, 0), cap=(-2, 0, 0), leg_r=(-10, 0, 0), leg_l=(-10, 0, 0))),
        (5, pose(push=-2.0, lift=0.5, body=(21, 0, 5), cap=(-4, 0, -8), leg_r=(-12, 0, 0), leg_l=(-12, 0, 0))),
        (3, pose(push=4.5, lift=2.0, body=(-30, 0, 0), cap=(2, 0, 0), leg_r=(34, 0, 4), leg_l=(-26, 0, -4))),
        (4, pose(push=5.0, lift=0.4, body=(-33, 0, 0), cap=(-3, 0, 4), leg_r=(36, 0, 4), leg_l=(-28, 0, -4))),
        (11, pose()),
    ]),
    "rise": (False, [
        (0, pose(lift=-13, size=0.05, cap=(-20, 0, 0))),
        (9, pose(lift=-7, size=0.8, body=(-20, 0, 0), cap=(-28, 0, 10))),
        (8, pose(lift=1.8, body=(10, 0, 0), cap=(14, 0, -12))),
        (8, pose()),
    ]),
    "collapse": (False, [
        (4, pose(lift=1.2, body=(16, 0, 14), cap=(22, 0, 20))),
        (6, pose(lift=-4, body=(-18, 0, 55), cap=(-20, 0, 36), leg_r=(45, 0, 25), leg_l=(40, 0, -25))),
        (6, pose(lift=-8, size=0.04, body=(-30, 0, 80), cap=(-30, 0, 50))),
    ]),
}


# ================================================================ Capling: a stalker that brings both claws down
def _cap_idle(i):
    b, t = BREATH[i], TILT[i]
    return pose(torso=(-3 - 2.5 * b, 0, 0), torso_at=(0, 0.35 * b, 0), head=(3 * b, t * 0.7, t),
                arm_r=(5 * b, 0, 3 * b), arm_l=(-4 * b, 0, -3 * b))


def _cap_walk(i):
    a = _angle(i)
    swing = 30 * math.sin(a)
    return pose(lift=-8 * (1 - math.cos(math.radians(swing))),
                torso=(-10 + 3 * math.cos(2 * a), 5 * math.sin(a), 3 * math.sin(a)), torso_at=(0, 0.5 * abs(math.cos(a)), 0),
                head=(6 - 3 * math.cos(2 * a), -5 * math.sin(a), 5 * math.sin(a - 0.8)),
                arm_r=(8 - 24 * math.sin(a), 0, 0), arm_l=(8 + 24 * math.sin(a), 0, 0),
                leg_r=(swing, 0, 0), leg_l=(-swing, 0, 0))


CAPLING = {
    "idle": (True, [(12, _cap_idle(i)) for i in range(4)]),
    "walk": (True, [(3, _cap_walk(i)) for i in range(WALK)]),
    "attack": (False, [
        (7, pose(lift=0.6, push=-1.5, torso=(13, 0, 0), head=(-2, 0, 0), arm_r=(140, 0, 8), arm_l=(140, 0, -8),
                 leg_r=(-8, 0, 0), leg_l=(14, 0, 0))),
        (5, pose(lift=1.0, push=-2.0, torso=(18, 0, 0), head=(-4, 0, 9), arm_r=(156, 0, 14), arm_l=(156, 0, -14),
                 leg_r=(-10, 0, 0), leg_l=(16, 0, 0))),
        (3, pose(lift=-2.0, push=3.5, torso=(-34, 0, 0), head=(24, 0, 0), arm_r=(84, 0, -24), arm_l=(84, 0, 24),
                 leg_r=(30, 0, 3), leg_l=(-28, 0, -3))),
        (4, pose(lift=-2.4, push=4.0, torso=(-38, 0, 0), head=(20, 0, -4), arm_r=(74, 0, -30), arm_l=(74, 0, 30),
                 leg_r=(32, 0, 3), leg_l=(-30, 0, -3))),
        (11, pose()),
    ]),
    "rise": (False, [
        (0, pose(lift=-22, size=0.05, torso=(-50, 0, 0), head=(-25, 0, 0))),
        (9, pose(lift=-12, size=0.8, torso=(-42, 0, 0), head=(-28, 0, 0), arm_r=(40, 0, 25), arm_l=(40, 0, -25),
                 leg_r=(30, 0, 10), leg_l=(30, 0, -10))),
        (8, pose(lift=0.6, torso=(8, 0, 0), head=(18, 0, -12), arm_r=(25, 0, 45), arm_l=(25, 0, -45))),
        (8, pose()),
    ]),
    "collapse": (False, [
        (4, pose(lift=0.8, torso=(18, 0, 8), head=(26, 0, 18), arm_r=(65, 0, 55), arm_l=(50, 0, -60))),
        (6, pose(lift=-9, torso=(-48, 0, -10), head=(-35, 0, -22), arm_r=(22, 0, 35), arm_l=(14, 0, -40),
                 leg_r=(50, 0, 20), leg_l=(40, 0, -20))),
        (6, pose(lift=-14, size=0.04, torso=(-75, 0, 0), head=(-35, 0, 0), leg_r=(70, 0, 28), leg_l=(70, 0, -28))),
    ]),
}


# ================================================================ Shelfback: knuckle walks, rears up and slams
def _shelf_idle(i):
    b, t = BREATH[i], TILT[i]
    return pose(torso=(2 * b, 0, 0), torso_at=(0, 0.45 * b, 0), head=(3.5 * b, t, t * 0.4),
                arm_r=(-2 * b, 0, 1.5 * b), arm_l=(-2 * b, 0, -1.5 * b))


def _shelf_walk(i):
    a = _angle(i)
    s = 22 * math.sin(a)
    return pose(torso=(-3 + 2.5 * math.cos(2 * a), 5 * math.sin(a), 4 * math.sin(a)), torso_at=(0, 0.6 * abs(math.cos(a)), 0),
                head=(4 - 3 * math.cos(2 * a), -7 * math.sin(a), -3 * math.sin(a)),
                # opposite corners step together, the forward arm picked up off the ground
                arm_r=(s, 0, 0), arm_r_at=(0, 1.4 * max(0.0, math.cos(a)), 0),
                arm_l=(-s, 0, 0), arm_l_at=(0, 1.4 * max(0.0, -math.cos(a)), 0),
                leg_r=(-1.1 * s, 0, 0), leg_l=(1.1 * s, 0, 0))


SHELFBACK = {
    "idle": (True, [(12, _shelf_idle(i)) for i in range(4)]),
    "walk": (True, [(3, _shelf_walk(i)) for i in range(WALK)]),
    "attack": (False, [
        (7, pose(push=-1.0, torso=(15, 0, 0), torso_at=(0, 1.0, 0), head=(12, 0, 0), arm_r=(85, 0, 8), arm_l=(85, 0, -8))),
        (5, pose(push=-1.5, lift=0.8, torso=(21, 0, 0), torso_at=(0, 1.4, 0), head=(18, 0, 8), arm_r=(108, 0, 14),
                 arm_l=(108, 0, -14))),
        (3, pose(push=3.5, lift=-0.8, torso=(-17, 0, 0), head=(-6, 0, 0), arm_r=(40, 0, -6), arm_l=(40, 0, 6),
                 leg_r=(-18, 0, 0), leg_l=(-18, 0, 0))),
        (4, pose(push=4.0, lift=-1.0, torso=(-19, 0, 0), head=(-9, 0, -4), arm_r=(34, 0, -8), arm_l=(34, 0, 8),
                 leg_r=(-20, 0, 0), leg_l=(-20, 0, 0))),
        (11, pose()),
    ]),
    "rise": (False, [
        (0, pose(lift=-24, size=0.05, torso=(-25, 0, 0), head=(-20, 0, 0))),
        (9, pose(lift=-13, size=0.82, torso=(-22, 0, 0), head=(-25, 0, 0), arm_r=(30, 0, 20), arm_l=(30, 0, -20))),
        (8, pose(lift=1.0, torso=(10, 0, 0), head=(20, 0, -10), arm_r=(45, 0, 24), arm_l=(45, 0, -24))),
        (8, pose()),
    ]),
    "collapse": (False, [
        (4, pose(lift=1.0, torso=(14, 0, 6), head=(24, 0, 16), arm_r=(50, 0, 35), arm_l=(35, 0, -40))),
        (6, pose(lift=-9, torso=(-28, 0, -10), head=(-30, 0, -20), arm_r=(20, 0, 40), arm_l=(12, 0, -42),
                 leg_r=(40, 0, 24), leg_l=(34, 0, -24))),
        (6, pose(lift=-16, size=0.04, torso=(-45, 0, 0), head=(-30, 0, 0))),
    ]),
}


# ================================================================ Mother Rot: glides on her roots, spores circling
def _mother_idle(i):
    b, t = BREATH[i], TILT[i]
    return pose(torso=(-1.5 * b, 0, 0), torso_at=(0, 0.4 * b, 0), head=(2 * b, t * 0.8, t * 0.5), crown=(-2 * b, 0, t * 0.4),
                arm_r=(4 * b, 0, 3 * b), arm_l=(-3 * b, 0, -3 * b), lanterns=(5 * b, 0, t * 0.8),
                motes=(0, 90 * i, 0), motes_at=(0, 0.8 * b, 0))


def _mother_walk(i):
    a = _angle(i)
    s = math.sin(a)
    return pose(torso=(-4 + 2 * math.cos(2 * a), 4 * s, 3 * s), torso_at=(0, 0.6 * abs(math.cos(a)), 0),
                head=(3 - 2 * math.cos(2 * a), -3 * s, -2 * s), crown=(2 * math.cos(2 * a), 0, -3 * math.sin(a - 0.8)),
                arm_r=(-13 * s, 0, 3 * s), arm_l=(13 * s, 0, 3 * s),
                lanterns=(10 * math.sin(a - 1.2), 0, 7 * math.cos(a - 1.2)), motes=(0, 45 * i, 0),
                # the two halves of the root mound creep forward in turn
                roots_r=(0, 7 * s, 0), roots_r_at=(0, 1.0 * max(0.0, s), 1.2 * math.cos(a)),
                roots_l=(0, 7 * s, 0), roots_l_at=(0, 1.0 * max(0.0, -s), -1.2 * math.cos(a)))


MOTHER = {
    "idle": (True, [(12, _mother_idle(i)) for i in range(4)]),
    "walk": (True, [(3, _mother_walk(i)) for i in range(WALK)]),
    "attack": (False, [
        (7, pose(push=-1.0, torso=(9, 0, 0), head=(2, 0, 0), crown=(-6, 0, 0), arm_r=(105, 0, 16), arm_l=(105, 0, -16),
                 lanterns=(-18, 0, 0), motes=(0, 70, 0), motes_at=(0, 3, 0))),
        (5, pose(push=-1.5, lift=1.0, torso=(14, 0, 0), head=(3, 0, 6), crown=(-10, 0, 5), arm_r=(138, 0, 22),
                 arm_l=(138, 0, -22), lanterns=(-26, 0, 8), motes=(0, 140, 0), motes_at=(0, 5, 0))),
        (3, pose(push=3.0, lift=-1.6, torso=(-24, 0, 0), head=(14, 0, 0), crown=(6, 0, 0), arm_r=(58, 0, -26),
                 arm_l=(58, 0, 26), lanterns=(30, 0, 0), motes=(0, 220, 0), motes_at=(0, -3, 6))),
        (4, pose(push=3.4, lift=-2.0, torso=(-27, 0, 0), head=(14, 0, -3), crown=(7, 0, -3), arm_r=(50, 0, -30),
                 arm_l=(50, 0, 30), lanterns=(20, 0, -6), motes=(0, 290, 0), motes_at=(0, -4, 7))),
        (11, pose()),
    ]),
    "rise": (False, [
        (0, pose(lift=-40, size=0.05, torso=(-20, 0, 0), crown=(-20, 0, 0))),
        (9, pose(lift=-20, size=0.85, torso=(-20, 0, 0), head=(-22, 0, 0), crown=(-18, 0, 8), arm_r=(25, 0, 25),
                 arm_l=(25, 0, -25), motes=(0, 120, 0))),
        (8, pose(lift=1.2, torso=(6, 0, 0), head=(14, 0, -8), crown=(10, 0, -8), arm_r=(35, 0, 45), arm_l=(35, 0, -45),
                 lanterns=(-20, 0, 0), motes=(0, 250, 0))),
        (8, pose()),
    ]),
    "collapse": (False, [
        (4, pose(lift=1.0, torso=(13, 0, 8), head=(18, 0, 12), crown=(16, 0, 14), arm_r=(60, 0, 50), arm_l=(45, 0, -55),
                 lanterns=(-30, 0, 20), motes_at=(0, 6, 0))),
        (6, pose(lift=-14, torso=(-34, 0, -14), head=(-28, 0, -16), crown=(-24, 0, -18), arm_r=(20, 0, 30),
                 arm_l=(12, 0, -36), roots_r=(0, 0, 18), roots_l=(0, 0, -18))),
        (6, pose(lift=-26, size=0.04, torso=(-55, 0, 0), crown=(-35, 0, 0))),
    ]),
}

# kind: {clip: (loops, [(ticks to blend into this keyframe, pose), ...])}
CLIPS = {"sporeling": SPORELING, "capling": CAPLING, "shelfback": SHELFBACK, "mother_rot": MOTHER}
