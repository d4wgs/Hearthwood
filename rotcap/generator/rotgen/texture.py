"""Lays out one texture sheet per part (one texel per model pixel) and paints it from numbers:
toadstool skin, forest growth and venom. The same model always produces the same pixels.
"""
import math
import random
import zlib

import numpy as np

FACES = {"n": "north", "s": "south", "e": "east", "w": "west", "u": "up", "d": "down"}


def face_size(b, f):
    dx, dy, dz = (b.hi[i] - b.lo[i] for i in range(3))
    w, h = {"n": (dx, dy), "s": (dx, dy), "e": (dz, dy), "w": (dz, dy), "u": (dx, dz), "d": (dx, dz)}[f]
    return max(1, math.ceil(w - 1e-6)), max(1, math.ceil(h - 1e-6))


def pack(boxes):
    """returns (sheet size, {(box index, face): (x, y, w, h)})"""
    items = sorted(((face_size(b, f), i, f) for i, b in enumerate(boxes) for f in b.faces),
                   key=lambda t: (-t[0][1], -t[0][0], t[1], t[2]))
    for size in (32, 64, 128, 256):
        x = y = row = 0
        places = {}
        for (w, h), i, f in items:
            if x + w > size:
                x, y, row = 0, y + row, 0
            if w > size or y + h > size:
                break
            places[(i, f)] = (x, y, w, h)
            x += w
            row = max(row, h)
        else:
            return size, places
    raise ValueError("model too large for one sheet")


VENOM, VENOM_DEEP = (214, 255, 92), (66, 142, 40)
SHELF_RINGS = ((0.22, (74, 34, 62)), (0.38, (128, 58, 78)), (0.50, (190, 108, 62)), (0.60, (146, 74, 70)),
               (0.74, (222, 164, 70)), (0.82, (184, 112, 64)), (1.0, (236, 198, 110)))


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def jag(rng, n, lo=0.35, hi=1.0):
    """an uneven edge: one reach (a share of the height) per column"""
    out, d = [], rng.uniform(lo, hi)
    for _ in range(n):
        d = max(lo, min(hi, d + rng.choice((-0.35, -0.2, 0.2, 0.35))))
        out.append(d)
    return out


LEAVES = {"red": ((196, 46, 40), (118, 20, 30)), "orange": ((236, 128, 34), (160, 66, 20)),
          "yellow": ((244, 190, 52), (180, 118, 24))}


def paint(mat, face, w, h, rng, centre=None, reach=1.0):
    """RGBA (h, w, 4) for one face"""
    out = np.zeros((h, w, 4), np.uint8)
    streak = [rng.uniform(-1, 1) for _ in range(w)]
    edge = jag(rng, w)
    patches = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.8, 2.4)) for _ in range(max(1, w * h // 22))]
    if mat == "cap_top2":
        spots = [(rng.uniform(1, max(1.1, w - 1)), rng.uniform(1, max(1.1, h - 1)), rng.uniform(0.8, 1.7))
                 for _ in range(max(1, w * h // 70))]
    else:                                                  # a few small ones on the sides
        spots = [(rng.uniform(0, w), rng.uniform(0, h), 0.8) for _ in range(w // 9)]

    def patch(u, v):
        return any(math.hypot(u - x, v - y) < r * 0.85 for x, y, r in patches)

    for v in range(h):
        for u in range(w):
            top = v / max(1, h - 1)
            n = rng.uniform(-1, 1)
            alpha = 255
            if mat in ("cap_top2", "cap_side2", "cap_lip"):
                # one even violet, so that the layers read as one smooth dome; spots like a toadstool's
                c = tuple(x + 6 * n for x in (128, 38, 136))
                c = tuple(c[i] + (9 * streak[u] if mat != "cap_top2" else 0) for i in range(3))
                if patch(u, v):
                    c = mix(c, (156, 50, 156), 0.55)
                for sx, sy, sr in spots:
                    d = math.hypot(u + 0.5 - sx, v + 0.5 - sy)
                    if d < sr:
                        c = (226, 250, 150) if d < sr * 0.6 else (172, 214, 86)
                    elif d < sr + 0.7:
                        c = mix(c, (66, 14, 80), 0.6)
                if mat == "cap_lip" and v == h - 1:
                    c = mix(c, VENOM, 0.55)
            elif mat == "wart":
                c = mix((240, 255, 166), (150, 196, 62), top * 0.9)
                c = tuple(x + 8 * n for x in c)
                if face in "nsew" and v == h - 1:
                    c = mix(c, (62, 84, 30), 0.55)
                if rng.random() < 0.1:
                    c = (252, 255, 214)
            elif mat == "gill2":
                if face in "ud":
                    ang = math.atan2(v - h / 2 + 0.5, u - w / 2 + 0.5)
                    rays = int((ang + math.pi) * 10) % 2 == 0
                else:
                    rays = u % 2 == 0
                far = math.hypot((u - w / 2 + 0.5) / max(1, w / 2), (v - h / 2 + 0.5) / max(1, h / 2))
                c = mix(VENOM, VENOM_DEEP, far * 0.8) if rays else mix(VENOM_DEEP, (24, 56, 30), far)
            elif mat in ("flesh", "flesh_low"):
                base = ((128, 168, 142), (78, 108, 98)) if mat == "flesh" else ((92, 118, 100), (64, 58, 56))
                c = mix(base[0], base[1], top)
                c = tuple(x + 13 * streak[u] + 5 * n for x in c)        # fibres running up the stem
                if patch(u, v):
                    c = mix(c, (112, 58, 118), 0.6)                      # violet blotches
                if rng.random() < 0.05:
                    c = (196, 226, 108)
                if u in (0, w - 1):
                    c = mix(c, (52, 52, 44), 0.35)
            elif mat == "bark":
                c = mix((108, 86, 70), (58, 44, 40), top)
                c = tuple(x + 12 * streak[u] + 6 * n for x in c)
                if (u + int(2.5 * streak[(u * 5) % w])) % 4 == 0 and face in "nsew":
                    c = mix(c, (30, 20, 20), 0.55)                       # furrows
                if patch(u, v) and rng.random() < 0.55:
                    c = mix((118, 136, 62), (70, 92, 46), rng.random())  # moss and lichen
                if u == 0 or v == 0:
                    c = mix(c, (160, 128, 98), 0.25)
            elif mat == "root":
                c = mix((104, 76, 54), (52, 36, 30), top)
                c = tuple(x + 16 * streak[u] + 6 * n for x in c)
                if u == 0:
                    c = mix(c, (158, 124, 86), 0.35)
                if rng.random() < 0.08:
                    c = (98, 118, 52)
            elif mat == "moss2":
                c = ((124, 148, 48), (96, 126, 40), (76, 104, 38), (148, 164, 58))[rng.randrange(4)]
                c = tuple(x + 7 * n for x in c)
                if face in "nsew":
                    c = mix(c, (38, 54, 26), top * 0.6)
                    if v > 0 and v > h * (0.45 + 0.55 * edge[u]):
                        alpha = 0
                if rng.random() < 0.03:
                    c = (220, 96, 36) if rng.random() < 0.5 else (232, 178, 52)      # caught leaf litter
            elif mat == "log_end":
                d = math.hypot(u - w / 2 + 0.5, v - h / 2 + 0.5)
                c = (196, 152, 96) if int(d) % 2 == 0 else (150, 108, 70)
                if max(abs(u - w / 2 + 0.5) / (w / 2), abs(v - h / 2 + 0.5) / (h / 2)) > 0.78:
                    c = (62, 46, 40)
                c = tuple(x + 6 * n for x in c)
            elif mat.startswith("leaf_"):
                light, dark = LEAVES[mat[5:]]
                x, y = (u + 0.5) / w - 0.5, (v + 0.5) / h - 0.5
                inside = abs(x) * (1.15 + 0.5 * max(0.0, -y)) + abs(y) * 0.95 < 0.5 - 0.04 * ((u + v) % 2)
                stalk = u == w // 2 and v >= h - 2
                c = mix(light, dark, abs(x) * 1.6 + max(0.0, y) * 0.7)
                if u == w // 2:
                    c = mix(c, (92, 46, 20), 0.55)
                c = tuple(k + 8 * n for k in c)
                if not (inside or stalk):
                    alpha = 0
            elif mat == "fern":
                mid = abs(u + 0.5 - w / 2)
                reach = (0.25 + 0.75 * math.sin(math.pi * min(1.0, (1 - top) * 0.9 + 0.05))) * w / 2
                blade = (v + int(mid * 0.9)) % 3 != 0 and mid <= reach
                c = mix((148, 176, 62), (56, 90, 36), top * 0.8 + mid / w)
                if mid < 0.8:
                    c, blade = (104, 88, 40), True
                c = tuple(k + 8 * n for k in c)
                if not blade:
                    alpha = 0
            elif mat == "vine":
                strand = u % 2 == 0 or rng.random() < 0.18
                reach = h * edge[u]
                c = mix((118, 140, 48), (60, 88, 36), v / max(1.0, reach))
                c = tuple(k + 14 * n for k in c)
                if rng.random() < 0.07:
                    c = (222, 112, 36)
                if not strand or v > reach or (v > 2 and rng.random() < 0.08):
                    alpha = 0
            elif mat == "drip":
                mid = abs(u + 0.5 - w / 2)
                bulb = v >= h - 2 and u >= 1                           # a hanging drop
                thread = mid < 0.6
                c = mix(VENOM_DEEP, VENOM, v / max(1, h - 1))
                if v == h - 2 and mid < 0.6:
                    c = (236, 255, 178)
                if not (thread or bulb):
                    alpha = 0
            elif mat == "thorn":
                c = mix((186, 150, 96), (58, 36, 30), top * 0.95)
                c = tuple(k + 6 * n for k in c)
            elif mat == "rot":
                c = tuple(k + 4 * n for k in (28, 12, 22))
            elif mat == "ooze":
                c = mix((238, 255, 150), (108, 190, 36), abs((u + 0.5) / w - 0.5) * 1.2 + top * 0.3)
                c = tuple(k + 12 * n for k in c)
            elif mat == "eye2":
                mid = math.hypot((u + 0.5) / w - 0.5, (v + 0.5) / h - 0.5) * 2
                c = mix((255, 255, 204), (176, 244, 36), mid)
            elif mat == "spore2":
                mid = math.hypot((u + 0.5) / w - 0.5, (v + 0.5) / h - 0.5) * 1.7
                c = mix((250, 255, 176), (132, 214, 52), mid)
                c = tuple(k + 14 * n for k in c)
            elif mat == "shelf_top":
                # growth rings spreading from where the bracket joins the body, with a pale lip
                d = math.hypot(u + 0.5 - centre[0], v + 0.5 - centre[1]) / reach
                c = (248, 232, 190) if d > 0.9 else next((col for limit, col in SHELF_RINGS if d + 0.025 * n <= limit),
                                                         SHELF_RINGS[-1][1])
                c = tuple(k + 6 * n for k in c)
            elif mat == "shelf_rim":
                c = (246, 228, 182) if v == 0 else mix((206, 160, 108), (122, 76, 78), top)
                c = tuple(k + 6 * streak[u] + 4 * n for k in c)
            else:
                raise KeyError(mat)
            out[v, u] = [max(0, min(255, int(k))) for k in c] + [alpha]
    return out


def sheet(creature, part, boxes):
    """(RGBA sheet, {(box index, face): (x, y, w, h)})"""
    side, places = pack(boxes)
    image = np.zeros((side, side, 4), np.uint8)
    for (i, f), (x, y, w, h) in sorted(places.items()):
        rng = random.Random(zlib.crc32(f"{creature}/{part}/{i}/{f}".encode()))
        b = boxes[i]
        if not b.centre:
            fw, fh = face_size(b, f)
            centre, reach = (fw / 2, 0.0), max(fw / 2, fh) * 1.05
        else:                                                      # the ring centre, in this face's pixels
            centre = (b.centre[0] - b.lo[0], b.centre[1] - b.lo[2])
            reach = max(max(abs(o.lo[k] - o.centre[k // 2]), abs(o.hi[k] - o.centre[k // 2]))
                        for o in boxes if o.centre == b.centre for k in (0, 2))
        image[y:y + h, x:x + w] = paint(b.material(f), f, w, h, rng, centre, reach)
    return image, places
