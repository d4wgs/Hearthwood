"""Painters for Glum's custom textures. Every picture is made here from numbers,
the same way on every build.

A painter returns one animation frame of one face as an RGBA array (height, width, 4).
Row 0 is the top; columns run to the viewer's right when looking straight at that face.
`t` runs from 0 to 1 over the whole loop, so every moving pattern repeats seamlessly.
"""
import math
import random
import zlib

import numpy as np

TAU = 2 * math.pi


def rng_for(*key):
    return random.Random(zlib.crc32("/".join(map(str, key)).encode()))


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def ramp(stops, k):
    """stops: [(position, colour), ...] ascending"""
    if k <= stops[0][0]:
        return stops[0][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if k <= p1:
            return mix(c0, c1, (k - p0) / (p1 - p0))
    return stops[-1][1]


def canvas(w, h):
    return np.zeros((h, w, 4), np.uint8)


def put(img, x, y, colour, alpha=255):
    img[y, x] = [max(0, min(255, int(c))) for c in colour] + [alpha]


class Noise:
    """value noise that wraps every `period` cells downwards, so scrolling it can loop"""

    def __init__(self, seed, period=16):
        r = random.Random(seed)
        self.period = period
        self.grid = [[r.random() for _ in range(64)] for _ in range(period)]

    def at(self, x, y):
        x0, y0 = math.floor(x), math.floor(y)
        fx, fy = x - x0, y - y0
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

        def v(i, j):
            return self.grid[j % self.period][i % 64]
        a = v(x0, y0) + (v(x0 + 1, y0) - v(x0, y0)) * fx
        b = v(x0, y0 + 1) + (v(x0 + 1, y0 + 1) - v(x0, y0 + 1)) * fx
        return a + (b - a) * fy


# ---------------------------------------------------------------- wood
BARK = [(0.0, (34, 12, 14)), (0.30, (62, 24, 24)), (0.55, (98, 39, 33)), (0.78, (128, 55, 40)), (1.0, (166, 82, 52))]


def bark(w, h, key, char_top=False, char_bottom=True):
    """deep vertical grooves with lit ridges, charred ends and the odd ash fleck"""
    r = rng_for("bark", key)
    img = canvas(w, h)
    column, level = [], 0.55
    for x in range(w):
        level = 0.18 if r.random() < 0.2 else max(0.38, min(0.9, level + r.uniform(-0.25, 0.25)))
        column.append(level)
    for x in range(w):
        wander = 0.0
        for y in range(h):
            if r.random() < 0.12:
                wander = r.uniform(-0.14, 0.14)
            k = column[x] + wander + r.uniform(-0.05, 0.05)
            if x > 0 and column[x - 1] < 0.25 <= column[x]:
                k += 0.16                                   # light catches the edge of a groove
            if char_bottom and y > h - 5:
                k -= 0.10 * (y - (h - 5))
            if char_top and y < 3:
                k -= 0.14 * (3 - y)
            c = ramp(BARK, k)
            if r.random() < 0.012:
                c = (176, 140, 128)
            put(img, x, y, c)
    return img


def rings(w, h, key):
    """the cut top of the log: growth rings, charred towards the fire in the middle"""
    r = rng_for("rings", key)
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            d = math.hypot((x + 0.5) / w - 0.5, (y + 0.5) / h - 0.5) * 2
            band = 0.5 + 0.5 * math.sin(d * 17 + r.uniform(-0.5, 0.5))
            c = mix((72, 32, 24), (156, 92, 52), band)
            c = mix((24, 10, 10), c, (d - 0.35) * 1.8)
            if max(abs((x + 0.5) / w - 0.5), abs((y + 0.5) / h - 0.5)) > 0.43:
                c = ramp(BARK, 0.45 + r.uniform(-0.12, 0.2))
            put(img, x, y, c)
    return img


def char(w, h, key):
    r = rng_for("char", key)
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            c = ramp(BARK, 0.14 + r.uniform(-0.08, 0.16) + (0.18 if y == 0 else 0))
            put(img, x, y, c)
    return img


# ---------------------------------------------------------------- fire
# flat cartoon bands: outline, outer, middle, inner, core
BANDS = {
    "hot": ((124, 22, 10), (226, 62, 14), (255, 128, 18), (255, 196, 40), (255, 242, 170)),
    "happy": ((178, 62, 6), (250, 118, 10), (255, 170, 24), (255, 220, 60), (255, 252, 206)),
    "low": ((70, 8, 10), (148, 24, 10), (208, 54, 10), (240, 108, 20), (255, 170, 50)),
    "embers": ((40, 4, 8), (84, 10, 10), (128, 22, 10), (174, 48, 14), (214, 90, 26)),
}
# the little blue-white heart of the flame on his head
HEART = {
    "hot": ((255, 168, 30), (255, 214, 60), (255, 244, 180), (196, 244, 255), (96, 196, 255)),
    "happy": ((255, 192, 40), (255, 230, 90), (255, 252, 220), (206, 250, 255), (128, 214, 255)),
    "low": ((200, 60, 14), (240, 108, 20), (255, 158, 40), (255, 196, 80), (255, 220, 130)),
    "embers": ((108, 20, 10), (148, 38, 12), (188, 68, 18), (214, 98, 30), (230, 128, 50)),
}
# how wide and tall each band is, from the outer edge inwards
SHRINK = ((1.0, 1.0), (0.70, 0.76), (0.45, 0.54), (0.22, 0.32))


def fire(w, h, t, palette, shapes, heart=False, foot=True, outline=True):
    """a cartoon flame: bold rounded tongues that lick from side to side, in flat colour bands
    with a dark outline, plus a couple of sparks popping off the tips.
    shapes: (centre -1..1, height 0..1, half width at the base, phase)"""
    xs = (np.arange(w) + 0.5) / w * 2 - 1
    up = 1 - (np.arange(h) + 0.5) / h
    u, v = np.meshgrid(xs, up)
    band = np.full((h, w), -1)
    for level, (sw, sh) in enumerate(SHRINK):
        inside = np.zeros((h, w), bool)
        for centre, top, half, phase in shapes:
            reach = top * (1 + 0.13 * math.sin(TAU * (t + phase)))
            along = np.clip(v / reach, 0, 1)
            middle = centre * (1 - 0.25 * (1 - sw)) + 0.17 * along ** 1.3 * np.sin(TAU * (t + phase) + along * 4.2)
            width = half * sw * np.clip(1 - along ** 1.5, 0, 1) ** 0.85
            if not foot:
                width = width * np.clip(v / 0.30, 0, 1) ** 0.5               # round underneath
            inside |= (v < reach * sh) & (np.abs(u - middle) < width)
        if foot:
            inside |= (v < 0.10 * sh) & (np.abs(u) < 0.74 * sw)
        band[inside] = level + 1
    for n, (centre, top, half, phase) in enumerate(shapes[:3]):              # sparks
        life = (t + phase + n * 0.31) % 1.0
        sx, sy = centre + 0.18 * math.sin(TAU * (life + phase)), min(0.97, top * (0.78 + 0.34 * life))
        size = 0.085 * (1 - life)
        spark = np.abs(u - sx) + np.abs(v - sy) * h / w * 2 < size * 2
        band[spark & (band < 0)] = 1
    colours = (HEART if heart else BANDS)[palette]
    img = canvas(w, h)
    solid = band >= 0
    padded = np.pad(solid, 1)
    edge = solid & ~(padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:])
    if foot:
        edge[-1] &= ~solid[-1]                                               # no line along the wood
    for level in range(1, 5):
        img[band == level] = (*colours[level], 255)
    # crossing layers take a softer edge: a dark line there would show as a stripe through the flame
    img[edge] = (*colours[0 if outline else 1], 255)
    return img


def spark(w, h, t, palette, phase):
    """a floating cartoon ember: a little four-pointed star that twinkles"""
    xs = (np.arange(w) + 0.5) / w * 2 - 1
    ys = (np.arange(h) + 0.5) / h * 2 - 1
    u, v = np.meshgrid(xs, ys)
    pulse = 0.8 + 0.2 * math.sin(TAU * (t + phase))
    d = (np.abs(u) + np.abs(v)) / pulse
    colours = BANDS[palette]
    img = canvas(w, h)
    for limit, colour in ((1.15, colours[1]), (0.85, colours[2]), (0.55, colours[3]), (0.30, colours[4])):
        img[d < limit] = (*colour, 255)
    return img


def stops(palette):
    c = BANDS[palette]
    return [(0.0, c[0]), (0.3, c[1]), (0.55, c[2]), (0.8, c[3]), (1.0, c[4])]


HEAT = {p: stops(p) for p in BANDS}


def swirl(w, h, t, palette, key):
    """molten core: slow turning arms of heat"""
    noise = Noise(zlib.crc32(key.encode()), 16)
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            dx, dy = (x + 0.5) / w - 0.5, (y + 0.5) / h - 0.5
            d, a = math.hypot(dx, dy) * 2, math.atan2(dy, dx)
            wave = 0.5 + 0.5 * math.sin(3 * a + d * 7 - TAU * t * 2)
            k = 0.80 - d * 0.55 + wave * 0.30 + (noise.at(x * 0.4, y * 0.4 + t * 16) - 0.5) * 0.35
            put(img, x, y, ramp(HEAT[palette], max(0.0, min(1.0, k))))
    return img


def coals(w, h, t, palette, key):
    r = rng_for("coals", key)
    seeds = [(r.uniform(0, w), r.uniform(0, h), r.random()) for _ in range(max(4, w * h // 26))]
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            near = sorted((math.hypot(x + 0.5 - sx, y + 0.5 - sy), p) for sx, sy, p in seeds)[:2]
            seam = near[1][0] - near[0][0]
            breathe = 0.5 + 0.5 * math.sin(TAU * (t + near[0][1]))
            k = 0.95 - seam * 0.32 if seam < 2.2 else 0.08 + 0.34 * breathe
            put(img, x, y, ramp(HEAT[palette], max(0.0, min(1.0, k))))
    return img


# ---------------------------------------------------------------- lava veins
VEIN = {
    "hot": ((255, 244, 170), (255, 150, 24), (176, 40, 12)),
    "happy": ((255, 252, 210), (255, 186, 36), (214, 82, 14)),
    "low": ((255, 150, 50), (206, 48, 16), (96, 14, 14)),
    "embers": ((196, 74, 28), (118, 24, 14), (58, 10, 12)),
}


def veins(w, h, t, palette, lines, y_base, spread=1.0):
    """glowing cracks. lines: [((x, y), (x, y), thickness)] in this face's own pixels, y up from
    the face's bottom edge. A wave of light climbs them; y_base keeps it continuous across faces."""
    core, mid, edge = VEIN[palette]
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            px, py = x + 0.5, h - y - 0.5
            best = None
            for (ax, ay), (bx, by), thick in lines:
                vx, vy = bx - ax, by - ay
                k = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy or 1)))
                d = math.hypot(px - ax - k * vx, py - ay - k * vy) - thick
                if best is None or d < best:
                    best = d
            if best is None or best > 1.25 * spread:
                continue
            surge = 0.5 + 0.5 * math.sin(TAU * (t - (py + y_base) / 26))
            if best <= 0.15 * spread:
                c = mix(mid, core, 0.15 + 0.85 * surge)
            elif best <= 0.7 * spread:
                c = mix(edge, mid, 0.35 + 0.65 * surge)
            else:
                c = mix((70, 16, 16), edge, surge)
            put(img, x, y, c)
    return img


# ---------------------------------------------------------------- face
EYE = {
    "hot": ((255, 255, 232), (255, 214, 66), (252, 124, 18), (150, 38, 12)),
    "happy": ((255, 255, 246), (255, 230, 96), (255, 150, 24), (176, 50, 12)),
    "low": ((255, 196, 110), (250, 112, 30), (200, 40, 18), (96, 14, 14)),
    "embers": ((214, 98, 44), (168, 52, 24), (112, 22, 18), (60, 10, 12)),
}


def face(w, h, t, palette, rim, core_slots, mouth, mouth_open, cheeks):
    """slots are (centre x, centre y, width, height, degrees) in face pixels, x from the middle of
    the face and y up from its middle"""
    white, yellow, orange, dark = EYE[palette]
    img = canvas(w, h)

    def inside(px, py, slot, grow=0.0):
        cx, cy, sw, sh, angle = slot
        if sw <= 0 or sh <= 0:
            return None
        a = math.radians(angle)
        dx, dy = px - cx, py - cy
        rx, ry = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        hw, hh = sw / 2 + grow, sh / 2 + grow
        k = (abs(rx) / hw) ** 3 + (abs(ry) / hh) ** 3
        return (rx / hw, ry / hh, k) if k <= 1 else None

    flicker = 0.5 + 0.5 * math.sin(TAU * t * 2)
    for x in range(w):
        for y in range(h):
            px, py = x + 0.5 - w / 2, h / 2 - y - 0.5
            colour = None
            for slot in rim:
                if inside(px, py, slot, 2.0):
                    colour = (28, 6, 8)
            for slot in rim:
                if inside(px, py, slot, 1.0):
                    colour = dark
            for slot in mouth:
                if inside(px, py, slot, 2.0):
                    colour = (30, 8, 8)
            for slot in mouth:
                if inside(px, py, slot, 1.0):
                    colour = mix(dark, orange, 0.10 + 0.18 * flicker)
            for bx, by in cheeks:
                d = math.hypot(px - bx, (py - by) * 1.5)
                if d < 3.2:
                    colour = mix(orange, dark, d / 3.2)
            if any(inside(px, py, slot) for slot in rim):
                colour = mix(orange, yellow, 0.25 * flicker)
            for slot in core_slots:
                hit = inside(px, py, slot)
                if hit:
                    rx, ry, k = hit
                    glow = math.hypot(rx * 0.9, ry - 0.2)
                    colour = ramp([(0.0, white), (0.45, mix(white, yellow, 0.6)), (1.0, yellow)], glow + 0.10 * flicker)
                    # a bright mote circling inside the eye
                    sx, sy = 0.45 * math.cos(TAU * t), 0.42 * math.sin(TAU * t)
                    if math.hypot(rx - sx, ry - sy) < 0.30:
                        colour = (255, 255, 255) if palette in ("hot", "happy") else white
            for slot in mouth:
                hit = inside(px, py, slot)
                if hit:
                    colour = (6, 0, 4)
                    if mouth_open and hit[2] < 0.35:
                        colour = mix(dark, orange, flicker)
            if colour is not None:
                put(img, x, y, colour)
    return img


# ---------------------------------------------------------------- leaves, runes, glow
def leaf(w, h, key, half):
    """one half of a cartoon leaf, folded along the midrib: bold outline, two greens, a pale rib.
    w runs from the stalk to the tip; `half` is "upper" (midrib along the bottom row) or "lower"."""
    r = rng_for("leaf", key)
    light, dark = ((136, 206, 54), (112, 184, 44)) if half == "upper" else ((88, 158, 38), (70, 134, 34))
    inside = np.zeros((h, w), bool)
    for x in range(w):
        a = (x + 0.5) / w
        reach = math.sin(math.pi * min(1.0, a ** 0.78 * 0.95 + 0.03)) ** 0.75 if a > 0.08 else 0.0
        for y in range(h):
            d = (h - 1 - y) / h if half == "upper" else y / h                # 0 at the midrib
            inside[y, x] = d < reach
    img = canvas(w, h)
    for x in range(w):
        for y in range(h):
            from_rib = h - 1 - y if half == "upper" else y
            if not inside[y, x]:
                if (x + 0.5) / w <= 0.2 and from_rib == 0:
                    put(img, x, y, (92, 66, 30))                             # stalk
                continue
            away = y - 1 if half == "upper" else y + 1
            rim = (x == w - 1 or not inside[y, x + 1] or (x > 0 and not inside[y, x - 1]) or not 0 <= away < h
                   or not inside[away, x])
            if rim and from_rib > 0:
                c = (28, 70, 24)
            elif from_rib == 0:
                c = (198, 240, 108)                                          # midrib
            elif (x - from_rib) % 4 == 1:
                c = light if half == "lower" else (178, 230, 88)             # side veins
            else:
                c = light if r.random() < 0.7 else dark
            put(img, x, y, c)
    return img


GLYPHS = (("..#..", ".###.", "#.#.#", "..#..", "..#..", ".#.#."), ("#...#", ".#.#.", "..#..", "..#..", ".#.#.", "#...#"),
          (".###.", "#...#", "#.#.#", "#...#", ".###.", "..#.."), ("##...", "..#..", "...##", "..#..", "##...", "..#.."),
          ("..#..", "..#..", "#####", ".#.#.", "..#..", "..#.."), ("#.#.#", "#.#.#", ".###.", "..#..", ".#.#.", "#...#"))
RUNE = {"hot": ((190, 246, 255), (62, 170, 255)), "happy": ((255, 252, 214), (255, 190, 40)),
        "low": ((255, 140, 60), (180, 32, 20)), "embers": ((130, 50, 30), (70, 16, 16))}


def rune(w, h, t, palette, index):
    """a bare glowing sign with a thin dim edge; everything around it is see-through"""
    bright, deep = RUNE[palette]
    img = canvas(w, h)
    pulse = 0.5 + 0.5 * math.sin(TAU * (t + index / 6))
    glyph = GLYPHS[index % len(GLYPHS)]
    ox, oy = (w - 5) // 2, (h - 6) // 2

    def lit(x, y):
        gx, gy = x - ox, y - oy
        return 0 <= gx < 5 and 0 <= gy < 6 and glyph[gy][gx] == "#"
    for x in range(w):
        for y in range(h):
            if lit(x, y):
                put(img, x, y, mix(deep, bright, 0.35 + 0.65 * pulse))
            elif any(lit(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                put(img, x, y, mix((10, 12, 30), deep, 0.25 + 0.45 * pulse))
    return img


GLOW = {"hot": (255, 138, 30), "happy": (255, 180, 50), "low": (214, 46, 18), "embers": (140, 24, 14)}


def halo(w, h, t, palette):
    img = canvas(w, h)
    swell = 0.5 + 0.5 * math.sin(TAU * t)
    for x in range(w):
        for y in range(h):
            dx, dy = (x + 0.5) / w * 2 - 1, (y + 0.5) / h * 2 - 1
            d = math.hypot(dx, dy)
            if d >= 1:
                continue
            ray = 0.5 + 0.5 * math.sin(7 * math.atan2(dy, dx) + TAU * t)
            strength = (1 - d) ** 1.5 * (0.80 + 0.12 * swell + 0.08 * ray)
            alpha = int(92 * strength * (0.45 if palette == "embers" else 1.0))
            if alpha > 3:
                put(img, x, y, GLOW[palette], alpha)
    return img
