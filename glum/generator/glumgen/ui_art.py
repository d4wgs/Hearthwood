"""Pictures for Glum's chest menu, all painted from numbers.

- The painted window: one picture per stage. It is an item in the first slot, drawn far larger
  than a slot; the game draws it over the plain title and under the other icons.
- The icons in the slots: animated, 32 x 32 pixels.
- The small pictures and the spacing used in the hover text (font glum:ui).
- The tooltip frame the details appear in.
- A see-through minecart: the menu is a chest minecart held in front of the player's eyes.
"""
import io
import json
import math

import numpy as np
from PIL import Image

from . import custom_art as art
from .pack import NS

TAU = 2 * math.pi
SIZE, FRAMES = 32, 8
STAGE_NAMES = {1: "EMBER", 2: "HEARTHLING", 3: "BONFIRE SPIRIT", 4: "HEARTH GUARDIAN"}
TITLE = {1: (255, 154, 60), 2: (255, 192, 77), 3: (255, 112, 72), 4: (255, 216, 74)}

# ---------------------------------------------------------------- window geometry
WIDTH, LIFT = 176, 14                 # LIFT: rows of the picture above the top of the window
HEIGHT = 72 + LIFT
SHEET = (256, 128)                    # the picture sits in the corner of a power-of-two texture
PANEL_SLOT = 0
SLOTS = {"portrait": 4, "health": 10, "hunger": 12, "growth": 14, "mood": 16, "strike": 19, "food": 21, "next": 23,
         "record": 25}
RIM = {"health": (232, 70, 62), "hunger": (255, 152, 34), "growth": (112, 214, 70), "mood": (92, 200, 255),
       "strike": (188, 132, 70), "food": (188, 132, 70), "next": (188, 132, 70), "record": (188, 132, 70)}

LETTERS = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#", "B": "####.|#...#|####.|#...#|#...#|#...#|####.",
    "D": "####.|#...#|#...#|#...#|#...#|#...#|####.", "E": "#####|#....|####.|#....|#....|#....|#####",
    "F": "#####|#....|####.|#....|#....|#....|#....", "G": ".###.|#...#|#....|#.###|#...#|#...#|.###.",
    "H": "#...#|#...#|#####|#...#|#...#|#...#|#...#", "I": "###|.#.|.#.|.#.|.#.|.#.|###",
    "L": "#....|#....|#....|#....|#....|#....|#####", "M": "#...#|##.##|#.#.#|#...#|#...#|#...#|#...#",
    "N": "#...#|##..#|#.#.#|#..##|#...#|#...#|#...#", "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|####.|#....|#....|#....", "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.", "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.", " ": "..|..|..|..|..|..|..",
}


def canvas(w, h):
    return np.zeros((h, w, 4), np.uint8)


def dot(img, x, y, colour, alpha=255):
    if 0 <= x < img.shape[1] and 0 <= y < img.shape[0]:
        img[y, x] = [max(0, min(255, int(c))) for c in colour] + [alpha]


def over(img, layer, x, y):
    """draw the solid pixels of `layer` at (x, y)"""
    h, w = layer.shape[:2]
    for j in range(h):
        for i in range(w):
            if layer[j, i, 3] > 100:
                dot(img, x + i, y + j, layer[j, i, :3])


def mix(a, b, k):
    return art.mix(a, b, k)


def lettering(img, text, x, y, top, bottom, scale=1):
    for ch in text:
        rows = LETTERS[ch].split("|")
        for pass_, (dx, dy) in enumerate(((1, 1), (0, 0))):
            for j, row in enumerate(rows):
                for i, mark in enumerate(row):
                    if mark == "#":
                        colour = (20, 6, 6) if pass_ == 0 else mix(top, bottom, j / 6)
                        for sx in range(scale):
                            for sy in range(scale):
                                dot(img, x + i * scale + sx + dx, y + j * scale + sy + dy, colour)
        x += (len(rows[0]) + 1) * scale
    return x


def text_width(text, scale=1):
    return sum((len(LETTERS[c].split("|")[0]) + 1) * scale for c in text) - scale


# ---------------------------------------------------------------- the window
def panel(stage):
    img = canvas(WIDTH, HEIGHT)
    r = art.rng_for("panel", stage)
    accent = TITLE[stage]
    noise = art.Noise(40 + stage, 16)
    # crest: a fire rising behind the top edge
    shapes = [(0.0, 0.98, 0.46, 0.1), (-0.52, 0.72, 0.30, 0.6), (0.52, 0.66, 0.30, 0.35), (-0.80, 0.40, 0.20, 0.8),
              (0.82, 0.44, 0.20, 0.2)]
    over(img, art.fire(66, LIFT + 5, 0.12, "happy" if stage == 4 else "hot", shapes), (WIDTH - 66) // 2, 0)
    # the board of dark wood
    for y in range(LIFT, HEIGHT):
        for x in range(WIDTH):
            wy = y - LIFT
            corner = min(x, WIDTH - 1 - x) + min(wy, 99) < 3
            if corner:
                continue
            edge = min(x, WIDTH - 1 - x, wy)
            if edge == 0:
                c = (10, 4, 6)
            elif edge <= 3:
                grain = noise.at((x if wy <= 3 else y) * 0.35, edge * 1.3)
                c = mix((70, 28, 24), (140, 62, 40), grain + (0.25 if edge == 1 else 0))
            elif edge == 4:
                c = mix((30, 10, 10), accent, 0.45)
            else:
                depth = wy / 72
                c = mix((46, 22, 28), (20, 10, 16), depth)
                c = mix(c, (68, 30, 30), max(0, noise.at(x * 0.09, y * 0.16) - 0.55))
                if r.random() < 0.012:
                    c = mix(c, (255, 140, 40), r.uniform(0.2, 0.55))
            dot(img, x, y, c)
    # glowing seam where the board meets the inventory
    for x in range(1, WIDTH - 1):
        glow = 0.5 + 0.5 * math.sin(x * 0.22)
        dot(img, x, HEIGHT - 1, mix((150, 40, 14), (255, 170, 50), glow))

    def at(slot):
        return 8 + (slot % 9) * 18 + 8, 18 + (slot // 9) * 18 + 8 + LIFT       # centre of a slot

    # lava veins from his portrait to the four vital signs
    px, py = at(SLOTS["portrait"])
    for name in ("health", "hunger", "growth", "mood"):
        sx, sy = at(SLOTS[name])
        side = -1 if sx < px else 1
        path = [(x, py + (1 if (x // 5) % 2 else 0)) for x in range(px + side * 12, sx, side)] + [(sx, y) for y in range(py, sy - 8)]
        for n, (x, y) in enumerate(path):
            k = 0.5 + 0.5 * math.sin(n * 0.5)
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                dot(img, x + dx, y + dy, mix((60, 16, 12), RIM[name], 0.35))
            dot(img, x, y, mix(RIM[name], (255, 236, 160), k * 0.7))
    # sockets
    for name, slot in SLOTS.items():
        cx, cy = at(slot)
        rim = accent if name == "portrait" else RIM[name]
        radius = 12 if name == "portrait" else 9
        for y in range(cy - radius - 2, cy + radius + 2):
            for x in range(cx - radius - 2, cx + radius + 2):
                dx, dy = abs(x + 0.5 - cx), abs(y + 0.5 - cy)
                d = (dx ** 4 + dy ** 4) ** 0.25 if name != "portrait" else math.hypot(dx, dy)
                if d <= radius - 1.4:
                    dot(img, x, y, mix((12, 5, 10), (40, 18, 26), d / radius))
                elif d <= radius - 0.2:
                    dot(img, x, y, mix(rim, (255, 245, 200), 0.45 if y < cy else 0.0))
                elif d <= radius + 0.9:
                    dot(img, x, y, mix((14, 6, 8), rim, 0.30))
    for dx, dy in ((0, -13), (-13, 0), (12, 0), (0, 12)):                      # gems on the portrait ring
        for ox, oy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            dot(img, px + dx + ox, py + dy + oy, (255, 240, 180) if (ox, oy) == (0, 0) else accent)
    # a torch down each side
    for x, phase in ((8, 0.15), (WIDTH - 15, 0.65)):
        over(img, art.fire(7, 13, phase, "happy" if stage == 4 else "hot", [(0.0, 0.96, 0.82, 0.0)], foot=False), x, LIFT + 32)
        over(img, art.bark(3, 20, f"torch{x}"), x + 2, LIFT + 44)
        for y in (44, 45):
            for dx in range(1, 6):
                dot(img, x + dx, LIFT + y, accent if y == 44 else (74, 36, 14))
    # names across the top
    lettering(img, "GLUM", 9, LIFT + 6, (255, 244, 190), (255, 150, 40))
    name = STAGE_NAMES[stage]
    lettering(img, name, WIDTH - 9 - text_width(name), LIFT + 6, mix(accent, (255, 255, 255), 0.45), accent)
    return img


# ---------------------------------------------------------------- icons
def disc(radius, cx=15.5, cy=15.5):
    ys, xs = np.mgrid[0:SIZE, 0:SIZE]
    return np.hypot(xs - cx, ys - cy) <= radius


def glyph(img, rows, cx, cy, colour, scale=2):
    """a little emblem with a dark outline"""
    h, w = len(rows), len(rows[0])
    x0, y0 = cx - w * scale // 2, cy - h * scale // 2
    cells = [(x0 + i * scale + a, y0 + j * scale + b) for j, row in enumerate(rows) for i, mark in enumerate(row)
             if mark == "#" for a in range(scale) for b in range(scale)]
    for x, y in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                dot(img, x + dx, y + dy, (24, 8, 10))
    for x, y in cells:
        dot(img, x, y, colour)


HEART = (".##.##.", "#######", "#######", ".#####.", "..###..", "...#...")
SPROUT = (".....##", "##..###", "###.##.", ".####..", "...#...", "...#...")
FLAME = ("...#...", "..##...", "..###..", ".#####.", ".##.##.", "..###..")
STAR = ("...#...", "..###..", "#######", ".#####.", ".##.##.", "##...##")
ORB = {"health": ((255, 128, 108), (214, 42, 46), (112, 10, 26)), "growth": ((196, 255, 120), (84, 186, 48), (26, 96, 34)),
       "max": ((255, 250, 180), (255, 196, 40), (178, 108, 10)), "hunger": ((255, 214, 90), (250, 120, 16), (150, 40, 8))}


def orb(kind, level, t):
    """a glass ball filled to `level` tenths with something that moves"""
    img = canvas(SIZE, SIZE)
    light, mid, deep = ORB[kind]
    inside, ring = disc(13.2), disc(15.4) & ~disc(13.2)
    flames = None
    if kind == "hunger":
        flames = art.fire(SIZE, SIZE, t, "hot", [(0.0, 0.92, 0.62, 0.1), (-0.5, 0.66, 0.34, 0.6), (0.5, 0.72, 0.34, 0.35)])
    surface = 29 - level / 10 * 26
    for y in range(SIZE):
        for x in range(SIZE):
            if ring[y, x]:
                d = math.hypot(x - 15.5, y - 15.5)
                gold = mix((255, 226, 140), (120, 66, 28), (x + y) / 62)
                dot(img, x, y, (30, 12, 8) if d > 14.6 else gold)
                continue
            if not inside[y, x]:
                continue
            wave = 1.3 * math.sin(x * 0.45 + TAU * t) + 0.6 * math.sin(x * 0.9 - TAU * t * 2)
            depth = y - (surface + (wave if 0 < level < 10 else 0))
            if level > 0 and depth >= 0:
                c = mix(mid, deep, min(1.0, depth / 20))
                if depth < 2:
                    c = light
                if flames is not None and flames[y, x, 3] > 100:
                    c = tuple(flames[y, x, :3])
                for k in range(3):                                          # bubbles
                    bx, by = 9 + k * 6, 30 - ((t + k / 3) % 1) * 22
                    if abs(x - bx) <= 0.5 and abs(y - by) <= 0.5 and depth > 2:
                        c = light
            else:
                c = mix((30, 14, 22), (14, 6, 12), y / 31)
            if (x - 10) ** 2 + (y - 9) ** 2 * 1.8 < 9:                       # glint on the glass
                c = mix(c, (255, 255, 255), 0.55)
            dot(img, x, y, c)
    if kind == "max":
        for n in range(6):
            a = TAU * (n / 6 + t / 6)
            for r_ in (10, 11):
                dot(img, int(15.5 + r_ * math.cos(a)), int(15.5 + r_ * math.sin(a)), (255, 255, 240))
    emblem = {"health": HEART, "growth": SPROUT, "max": STAR, "hunger": FLAME}[kind]
    beat = 1 if kind == "health" and t in (0.0, 0.125) else 0
    glyph(img, emblem, 16, 17 - beat, (255, 252, 236))
    return img


MOODS = {  # mood score: (face colour, eyes, mouth, extra)
    0: ((112, 128, 220), "closed", "flat", "z"), 1: ((226, 150, 50), "sad", "frown", None),
    2: ((206, 190, 170), "round", "flat", None), 3: ((156, 206, 76), "soft", "smile", None),
    4: ((80, 196, 232), "wide", "o", "?"), 5: ((240, 190, 60), "happy", "chew", None),
    6: ((120, 220, 80), "happy", "smile", "spark"), 7: ((226, 104, 64), "cross", "wavy", None),
    8: ((232, 56, 56), "angry", "o", "!"), 9: ((112, 108, 118), "closed", "frown", "smoke"),
    10: ((246, 118, 26), "angry", "grin", "flames")}


def mood(kind, t):
    colour, eyes, mouth, extra = MOODS[kind]
    img = canvas(SIZE, SIZE)
    bob = 1 if math.sin(TAU * t) > 0.5 else 0
    if extra == "flames":
        over(img, art.fire(SIZE, SIZE, t, "hot", [(0.0, 0.99, 0.9, 0.0), (-0.6, 0.85, 0.4, 0.5), (0.6, 0.85, 0.4, 0.8)]), 0, -1)
    face = disc(12.6, 15.5, 17 - bob)
    for y in range(SIZE):
        for x in range(SIZE):
            if face[y, x]:
                d = math.hypot(x - 12, y - 12 + bob)
                c = mix(mix(colour, (255, 255, 255), 0.4), mix(colour, (20, 8, 16), 0.35), d / 20)
                if not disc(11.6, 15.5, 17 - bob)[y, x]:
                    c = (24, 8, 10)
                dot(img, x, y, c)
    ink = (28, 10, 14)

    def put(points, c=ink):
        for x, y in points:
            for a in (0, 1):
                for b in (0, 1):
                    dot(img, x * 2 + a, y * 2 + b - bob, c)

    for side, cx in ((-1, 5), (1, 10)):
        e = {"closed": [(-1, 0), (0, 0), (1, 0)], "round": [(0, -1), (0, 0)], "soft": [(-1, 0), (0, -1), (1, 0)],
             "wide": [(0, -1), (0, 0), (side, -1), (side, 0), (0, -2), (side, -2)] if side > 0 else [(0, -1), (0, 0)],
             "happy": [(-1, 0), (0, -1), (1, 0)], "sad": [(-side, -1), (0, 0), (side, 0)],
             "cross": [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], "angry": [(side, -2), (0, -1), (0, 0), (-side, -1)]}[eyes]
        put([(cx + dx, 7 + dy) for dx, dy in e])
    chew = mouth == "chew" and int(t * 8) % 2
    m = {"flat": [(6, 11), (7, 11), (8, 11), (9, 11)], "frown": [(5, 12), (6, 11), (7, 11), (8, 11), (9, 11), (10, 12)],
         "smile": [(5, 10), (6, 11), (7, 11), (8, 11), (9, 11), (10, 10)], "o": [(7, 10), (8, 10), (6, 11), (9, 11), (7, 12), (8, 12)],
         "chew": [(6, 11), (7, 11), (8, 11), (9, 11)] if chew else [(6, 10), (7, 10), (8, 10), (9, 10), (6, 11), (9, 11), (7, 12), (8, 12)],
         "wavy": [(5, 11), (6, 10), (7, 11), (8, 10), (9, 11), (10, 10)],
         "grin": [(5, 10), (6, 10), (7, 10), (8, 10), (9, 10), (10, 10), (6, 11), (7, 12), (8, 12), (9, 11)]}[mouth]
    put(m)
    if extra == "z":
        k = int(t * 8) % 4
        glyph(img, ("####", "..#.", ".#..", "####"), 26, 8 - k, (210, 226, 255), 1)
    if extra == "?":
        glyph(img, (".##.", "#..#", "..#.", "....", "..#."), 26, 7 - bob, (255, 255, 255), 1)
    if extra == "!" and int(t * 8) % 4 < 3:
        glyph(img, ("##", "##", "##", "..", "##"), 27, 8, (255, 232, 90), 1)
    if extra == "spark":
        for n, (x, y) in enumerate(((4, 5), (27, 8), (24, 27))):
            if (int(t * 8) + n * 3) % 8 < 4:
                glyph(img, (".#.", "###", ".#."), x, y, (255, 252, 190), 1)
    if extra == "smoke":
        for n in range(3):
            life = (t + n / 3) % 1
            for x, y in ((0, 0), (1, 0), (0, 1)):
                dot(img, 21 + n * 3 + x, int(9 - life * 8) + y, (170, 166, 178), int(255 * (1 - life * 0.6)))
    return img


def portrait(stage, t, silhouette=False):
    img = canvas(SIZE, SIZE)
    bw, bh = {1: (18, 13), 2: (20, 15), 3: (19, 17), 4: (20, 16)}[stage]
    x0, y1 = 16 - bw // 2, 30
    y0 = y1 - bh
    shapes = ([(0.0, 0.96, 0.50, 0.0), (-0.48, 0.60, 0.30, 0.55), (0.48, 0.54, 0.30, 0.8)] if stage < 3 else
              [(0.0, 0.97, 0.38, 0.0), (-0.58, 0.78, 0.28, 0.55), (0.58, 0.70, 0.28, 0.8)])
    flame_w = bw + (2 if stage > 2 else 0)
    over(img, art.fire(flame_w, y0 + 2, t, "happy" if stage == 4 else "hot", shapes), 16 - flame_w // 2, 0)
    over(img, art.bark(bw, bh, f"portrait{stage}"), x0, y0)
    for x in (x0, x0 + bw - 3):                                           # feet
        over(img, art.char(3, 2, f"foot{x}"), x, y1)
    if stage == 4:
        for x, phase in ((x0 - 6, 0.0), (x0 + bw - 1, 0.5)):
            over(img, art.fire(7, 11, (t + phase) % 1, "hot", [(0.0, 0.95, 0.8, 0.0)], foot=False), x, y0 + 3)
    ey = y0 + bh // 3 + 1
    for cx in (16 - bw // 4 - 1, 16 + bw // 4):
        for dx in range(-2, 2):
            for dy in range(-2, 2):
                edge = dx in (-2, 1) or dy in (-2, 1)
                if (dx, dy) in ((-2, -2), (1, -2), (-2, 1), (1, 1)):
                    continue
                dot(img, cx + dx + 1, ey + dy + 1, (250, 124, 20) if edge else (255, 236, 140))
    for dx, dy in ((-2, 1), (-1, 0), (0, 0), (1, 1)):
        dot(img, 16 + dx, ey + 4 + dy, (16, 4, 6))
    for x, y in ((16, y1 - 1), (16, y1 - 2), (15, y1 - 3), (17, y1 - 3), (14, y1 - 4)):
        if y > ey + 5:
            dot(img, x, y, (255, 170, 40))
    sprig = np.concatenate([art.leaf(8, 3, f"p{stage}", "upper"), art.leaf(8, 3, f"p{stage}b", "lower")], 0)
    over(img, sprig, x0 + bw - 3, max(0, y0 - 5))
    if silhouette:
        solid = img[..., 3] > 100
        pad = np.pad(solid, 1)
        edge = ~solid & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:])
        img[solid] = (34, 18, 30, 255)
        img[edge] = (255, 204, 70, 255)
        glyph(img, ("..#..", ".###.", "#####", ".###.", ".###."), 6, 9 - (1 if int(t * 8) % 4 < 2 else 0), (150, 244, 96), 2)
    return img


def strike(stage, t):
    img = canvas(SIZE, SIZE)
    palette = {1: "low", 2: "hot", 3: "hot", 4: "happy"}[stage]
    trail = art.fire(20, 30, t, palette, [(0.0, 0.98, 0.8, 0.0), (-0.5, 0.7, 0.4, 0.4), (0.5, 0.75, 0.4, 0.75)], foot=False)
    lean = np.rot90(trail, 1)
    over(img, lean[::-1, :], 0, 4)
    push = 1 if int(t * 8) % 4 < 2 else 0
    over(img, art.char(13, 14, "fist"), 16 + push, 9)
    for y in (11, 15, 19):
        for x in range(24, 29):
            dot(img, x + push, y, (24, 8, 8))
    for x, y in ((18, 12), (19, 13), (19, 17), (21, 20), (20, 16)):
        dot(img, x + push, y, (255, 170, 40))
    for n in range(stage):
        glyph(img, ("##", "##"), 5 + n * 7, 29, (255, 224, 90), 1)
    return img


def food(t):
    img = canvas(SIZE, SIZE)
    over(img, art.bark(22, 11, "foodlog"), 8, 18)
    for y in range(18, 29):
        for x in range(8, 13):
            if (x - 10) ** 2 * 3 + (y - 23) ** 2 < 32:
                dot(img, x, y, (190, 128, 76) if ((x - 10) ** 2 * 3 + (y - 23) ** 2) % 9 > 3 else (120, 72, 40))
    bob = 1 if int(t * 8) % 4 < 2 else 0
    cap = disc(9.5, 12, 15 - bob)
    for y in range(3, 15 - bob + 1):
        for x in range(2, 23):
            if cap[y, x]:
                c = mix((255, 214, 110), (206, 92, 24), math.hypot(x - 9, y - 7 + bob) / 11)
                pad = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, -1))]
                if any(not cap[j, i] for i, j in pad):
                    c = (44, 14, 6)
                dot(img, x, y, c)
    for x in range(3, 22):                                                 # the pale underside
        dot(img, x, 16 - bob, (255, 236, 196))
        dot(img, x, 17 - bob, (196, 152, 104) if x % 3 else (255, 236, 196))
        dot(img, x, 18 - bob, (44, 14, 6))
    for x, y in ((8, 7), (9, 6), (10, 6), (15, 9)):
        dot(img, x, y - bob, (255, 248, 220))
    return img


def crown(t):
    img = canvas(SIZE, SIZE)
    over(img, art.fire(26, 18, t, "happy", [(0.0, 0.98, 0.34, 0.0), (-0.66, 0.8, 0.28, 0.4), (0.66, 0.8, 0.28, 0.7)]), 3, 4)
    for y in range(20, 28):
        for x in range(4, 28):
            edge = x in (4, 27) or y in (20, 27)
            dot(img, x, y, (60, 30, 6) if edge else mix((255, 236, 130), (186, 116, 18), (y - 20) / 7))
    for n, x in enumerate((9, 16, 23)):
        glyph(img, ("##", "##"), x, 24, (255, 90, 80) if n == int(t * 3) % 3 else (120, 220, 255), 1)
    return img


def record(t):
    img = canvas(SIZE, SIZE)
    for y in range(5, 29):
        for x in range(6, 27):
            edge = x in (6, 26) or y in (5, 28)
            c = (34, 10, 8) if edge else mix((150, 66, 40), (82, 30, 26), (x - 6) / 20)
            if x >= 23 and not edge:
                c = (236, 220, 176) if y % 3 else (196, 176, 132)
            if x == 9 and not edge:
                c = (50, 18, 14)
            dot(img, x, y, c)
    glyph(img, FLAME, 16, 16 - (1 if int(t * 8) % 4 < 2 else 0), (255, 214, 80))
    for y in range(26, 32):
        for x in (18, 19, 20):
            if not (y == 31 and x == 19):
                dot(img, x, y, (232, 62, 50))
    return img


def icons():
    """{name: [frames]}"""
    steps = [n / FRAMES for n in range(FRAMES)]
    out = {}
    for level in range(11):
        for kind in ("health", "hunger", "growth"):
            out[f"{kind}_{level}"] = [orb(kind, level, t) for t in steps]
    out["growth_max"] = [orb("max", 10, t) for t in steps]
    for kind in MOODS:
        out[f"mood_{kind}"] = [mood(kind, t) for t in steps]
    for stage in (1, 2, 3, 4):
        out[f"portrait_{stage}"] = [portrait(stage, t) for t in steps]
        out[f"strike_{stage}"] = [strike(stage, t) for t in steps]
        if stage > 1:
            out[f"next_{stage}"] = [portrait(stage, t, silhouette=True) for t in steps]
    out["next_max"] = [crown(t) for t in steps]
    out["food"] = [food(t) for t in steps]
    out["record"] = [record(t) for t in steps]
    out["blank"] = [canvas(16, 16)]
    return out


# ---------------------------------------------------------------- small pictures in the hover text
FONT = f"{NS}:ui"
INK = {"k": (22, 8, 8), "r": (236, 58, 62), "p": (255, 150, 140), "o": (250, 128, 22), "y": (255, 214, 74),
       "w": (255, 250, 232), "g": (96, 200, 58), "G": (186, 250, 116), "b": (150, 94, 48), "B": (206, 146, 82),
       "d": (100, 62, 36), "s": (196, 206, 220), "S": (118, 128, 150), "c": (110, 220, 255), "e": (96, 80, 84),
       "t": (255, 232, 190), "m": (222, 110, 28)}
PICTURES = {
    "heart": "..........|.kk...kk..|krrk.krrk.|kprrkrrrk.|krrrrrrrk.|.krrrrrk..|..krrrk...|...krk....|....k.....",
    "flame": "....k.....|...kok....|...kook...|..koyook..|.kooyyook.|.koyyyyok.|.koywwyok.|..koyyok..|...kkkk...",
    "sprout": "..........|......kkk.|.kk..kGGk.|kGGk.kGgk.|kgGGkkgk..|.kggkgk...|..kkkgk...|....kgk...|....kkk...",
    "sword": "......kkk.|.....kssk.|....kssSk.|...kssSk..|.kkssSk...|.kysSk....|..kyk.....|.kbkyk....|kbk.kk....",
    "burn": "..k....k..|.kok..kok.|.koykkoyk.|kooyooyyok|koyyyyyyok|koywyywyok|.koywwyok.|..koyyok..|...kkkk...",
    "push": "..........|.kk..kk...|.kck.kck..|..kck.kck.|...kck.kck|..kck.kck.|.kck.kck..|.kk..kk...|..........",
    "clock": "...kkk....|.kkwwwkk..|.kwwkwwk..|kwwwkwwwk.|kwwwkkkwk.|kwwwwwwwk.|.kwwwwwk..|.kkwwwkk..|...kkk....",
    "meal": "..........|..kkkkk...|.kBBBBBk..|kBtBBBBBk.|kBBBBBBBk.|.kbbbbbk..|..kbbbk...|...kkk....|..........",
    "star": "....k.....|...kyk....|...kyk....|kkkyyykkk.|kyyywyyyk.|.kyyyyyk..|..kyyyk...|.kyykyyk..|.kkk.kkk..",
    "nostar": "....k.....|...kek....|...kek....|kkkeeekkk.|keeeeeeek.|.keeeeek..|..keeek...|.keekeek..|.kkk.kkk..",
    "stick": "......kkk.|.....kBbk.|....kBbk..|...kBbk...|..kBbk....|.kBbk.....|kBbk......|kbk.......|kk........",
    "log": "..........|.kkkkkkk..|kttkBdbdk.|ktbtkdbdk.|kbtbkBdbk.|ktbtkdbdk.|kttkBdBdk.|.kkkkkkk..|..........",
    "sapling": "....k.....|...kok....|..koyok...|.kooooyk..|..koyok...|.koooook..|..kkbkk...|...kbk....|...kkk....",
    "mushroom": "..........|...kkkk...|..kyymmk..|.kywymmmk.|kyymmmmmmk|kttttttttk|.ktBtBtBk.|..kkkkkk..|..........",
}
PICTURE_CHAR = {name: chr(0xE500 + n) for n, name in enumerate(PICTURES)}
PAD_BASE, PAD_SIZES = 0xF820, (64, 32, 16, 8, 4, 2, 1)
GLYPH = 10                            # advance of one small picture, in pixels
# advance of the default font's characters that are not 6 pixels wide
NARROW = {" ": 4, "!": 2, "'": 2, ",": 2, ".": 2, ":": 2, ";": 2, "i": 2, "|": 2, "`": 3, "l": 3,
          '"': 4, "(": 4, ")": 4, "*": 4, "I": 4, "[": 4, "]": 4, "t": 4, "{": 4, "}": 4, "<": 5, ">": 5, "f": 5, "k": 5,
          "@": 7, "~": 7}


def width(words):
    """pixels the default font needs for plain characters"""
    return sum(NARROW.get(c, 6) for c in words)


def pad(pixels):
    """an invisible gap of exactly this many pixels, in font glum:ui"""
    out = ""
    for size in PAD_SIZES:
        while pixels >= size:
            out += chr(PAD_BASE + PAD_SIZES.index(size))
            pixels -= size
    return out


def picture(name):
    rows = PICTURES[name].split("|")
    img = canvas(10, 9)
    for y, row in enumerate(rows):
        for x, mark in enumerate(row[:9]):
            if mark != ".":
                dot(img, x, y, INK[mark])
    img[0, 8, 3] = max(img[0, 8, 3], 1)           # every picture advances the same distance
    return img[:, :9]


def text_font():
    sheet = np.concatenate([picture(n) for n in PICTURES], 1)
    return sheet, {"providers": [
        {"type": "space", "advances": {chr(PAD_BASE + n): size for n, size in enumerate(PAD_SIZES)}},
        {"type": "bitmap", "file": f"{NS}:font/ui.png", "height": 9, "ascent": 8,
         "chars": ["".join(PICTURE_CHAR.values())]}]}


def panel_sheet(stage):
    img = canvas(*SHEET)
    img[:HEIGHT, :WIDTH] = panel(stage)
    return img


def panel_model(stage):
    """a flat picture 176 x 86 GUI pixels, placed so that from slot 0 it covers the chest's top"""
    w, h = WIDTH / 4, HEIGHT / 4
    return {"textures": {"p": f"{NS}:item/ui/panel_{stage}", "particle": f"{NS}:item/ui/panel_{stage}"}, "gui_light": "front",
            "elements": [{"from": [8 - w / 2, 8 - h / 2, 8], "to": [8 + w / 2, 8 + h / 2, 8], "faces": {
                "south": {"uv": [0, 0, 16 * WIDTH / SHEET[0], 16 * HEIGHT / SHEET[1]], "texture": "#p"}}}],
            # slot 0 is centred at (16, 26) in the window; the picture at (88, 29)
            "display": {"gui": {"translation": [72, -3, 0], "scale": [4, 4, 4]}}}


# ---------------------------------------------------------------- tooltip frame
def tooltip():
    back, frame = canvas(100, 100), canvas(100, 100)
    r = art.rng_for("tooltip")
    for y in range(100):
        for x in range(100):
            edge = min(x, y, 99 - x, 99 - y)
            corner = min(x, 99 - x) + min(y, 99 - y)
            if edge >= 5 and corner >= 13:
                c = mix((38, 16, 24), (16, 8, 14), y / 99)
                if r.random() < 0.004:
                    c = (120, 56, 24)
                dot(back, x, y, c, 244)
            if corner < 12:
                continue
            if edge == 6:
                dot(frame, x, y, mix((255, 214, 96), (206, 66, 20), (x + y) / 198))
            elif edge == 5:
                dot(frame, x, y, (48, 14, 8))
            elif edge == 7:
                dot(frame, x, y, mix((150, 56, 20), (90, 20, 12), y / 99), 200)
    for cx, cy in ((9, 9), (90, 9), (9, 90), (90, 90)):                        # an ember in each corner
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                d = abs(dx) + abs(dy)
                if d <= 3:
                    dot(frame, cx + dx, cy + dy, ((255, 248, 200), (255, 206, 70), (240, 112, 22), (80, 20, 8))[d])
    return back, frame


# ---------------------------------------------------------------- resource pack
def png(array):
    data = io.BytesIO()
    Image.fromarray(array, "RGBA").save(data, "PNG", optimize=True)
    return data.getvalue()


def text(value):
    return (json.dumps(value) + "\n").encode()


def resources():
    files = {}
    base = f"assets/{NS}"
    sheet, font = text_font()
    files[f"{base}/textures/font/ui.png"] = png(sheet)
    files[f"{base}/font/ui.json"] = text(font)
    for stage in (1, 2, 3, 4):
        files[f"{base}/textures/item/ui/panel_{stage}.png"] = png(panel_sheet(stage))
        files[f"{base}/models/item/ui/panel_{stage}.json"] = text(panel_model(stage))
        # while it is carried on the cursor (the moment before it is put back) it is not drawn
        files[f"{base}/items/ui/panel_{stage}.json"] = text({"oversized_in_gui": True, "model": {
            "type": "minecraft:condition", "property": "minecraft:carried", "on_true": {"type": "minecraft:empty"},
            "on_false": {"type": "minecraft:model", "model": f"{NS}:item/ui/panel_{stage}"}}})
    for name, frames in icons().items():
        files[f"{base}/textures/item/ui/{name}.png"] = png(np.concatenate(frames, 0))
        if len(frames) > 1:
            files[f"{base}/textures/item/ui/{name}.png.mcmeta"] = text({"animation": {"frametime": 3}})
        files[f"{base}/models/item/ui/{name}.json"] = text(
            {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/ui/{name}"}})
        files[f"{base}/items/ui/{name}.json"] = text(
            {"model": {"type": "minecraft:model", "model": f"{NS}:item/ui/{name}"}})
    back, frame = tooltip()
    for name, image, scaling in (("ember_background", back, {"type": "nine_slice", "width": 100, "height": 100, "border": 14}),
                                 ("ember_frame", frame, {"type": "nine_slice", "width": 100, "height": 100, "border": 14,
                                                         "stretch_inner": True})):
        files[f"{base}/textures/gui/sprites/tooltip/{name}.png"] = png(image)
        files[f"{base}/textures/gui/sprites/tooltip/{name}.png.mcmeta"] = text({"gui": {"scaling": scaling}})
    # the menu is a chest minecart in front of the player's eyes: it must not be seen
    files["assets/minecraft/textures/entity/minecart/minecart.png"] = png(canvas(64, 32))
    return files
