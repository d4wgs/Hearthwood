"""Quaternions (x, y, z, w) as tuples, matching JOML / display entity left_rotation."""
import math

IDENTITY = (0.0, 0.0, 0.0, 1.0)


def axis(ax, degrees):
    h = math.radians(degrees) / 2
    s = math.sin(h)
    return (ax[0] * s, ax[1] * s, ax[2] * s, math.cos(h))


def rx(d):
    return axis((1, 0, 0), d)


def ry(d):
    return axis((0, 1, 0), d)


def rz(d):
    return axis((0, 0, 1), d)


def mul(*qs):
    """mul(a, b) applies b first, then a"""
    x1, y1, z1, w1 = qs[0]
    for x2, y2, z2, w2 in qs[1:]:
        x1, y1, z1, w1 = (w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                          w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                          w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
                          w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2)
    return (x1, y1, z1, w1)


def rotate(q, v):
    x, y, z, w = q
    tx = 2 * (y * v[2] - z * v[1])
    ty = 2 * (z * v[0] - x * v[2])
    tz = 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + y * tz - z * ty,
            v[1] + w * ty + z * tx - x * tz,
            v[2] + w * tz + x * ty - y * tx)


def slerp(a, b, t):
    d = sum(i * j for i, j in zip(a, b))
    if d < 0:
        b, d = tuple(-i for i in b), -d
    if d > 0.9995:
        q = tuple(i + (j - i) * t for i, j in zip(a, b))
    else:
        th = math.acos(d)
        s0, s1 = math.sin((1 - t) * th) / math.sin(th), math.sin(t * th) / math.sin(th)
        q = tuple(i * s0 + j * s1 for i, j in zip(a, b))
    n = math.sqrt(sum(i * i for i in q))
    return tuple(i / n for i in q)



def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)
