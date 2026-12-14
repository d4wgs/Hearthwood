"""Paints and renders the Rotcap drafts into rotcap/concept/images/.

    python rotcap/concept/render.py         draft 1 -> images/
    python rotcap/concept/render.py v2      draft 2 -> images_v2/

A small software renderer. Shapes and textures are the drafted ones; lighting and the forest
behind them only suggest the game. Glowing surfaces are drawn full bright, with no bloom.
"""
import math
import random
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "rotcap" / "generator"))
sys.dont_write_bytecode = True

DRAFT = 2 if "v2" in sys.argv else 1
M = __import__("models_v2" if DRAFT == 2 else "models")
import materials_v2  # noqa: E402
from rotgen import texture  # noqa: E402  (only its sheet layout and sizes)
from rotgen.quat import axis, rotate  # noqa: E402

OUT = HERE / ("images_v2" if DRAFT == 2 else "images")
TEAL, TEAL_DEEP = (150, 255, 226), (22, 142, 140)
ACCENT = (204, 246, 118) if DRAFT == 2 else (150, 244, 214)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ---------------------------------------------------------------- materials
SHELF_RINGS = ((0.22, (74, 34, 62)), (0.38, (128, 58, 78)), (0.50, (190, 108, 62)), (0.60, (146, 74, 70)),
               (0.74, (222, 164, 70)), (0.82, (184, 112, 64)), (1.0, (236, 198, 110)))


def ramp_shelf(d):
    return next((colour for limit, colour in SHELF_RINGS if d <= limit), SHELF_RINGS[-1][1])

def blobs(rng, w, h, count, lo, hi):
    return [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(lo, hi)) for _ in range(count)]


def paint(mat, face, w, h, rng, centre=None, reach=1.0):
    if DRAFT == 2 and mat in materials_v2.NAMES:
        return materials_v2.paint(mat, face, w, h, rng)
    out = np.zeros((h, w, 4), np.uint8)
    streak = [rng.uniform(-1, 1) for _ in range(w)]
    teeth, depth = [], 0.7
    for u in range(w):
        depth = max(0.2, min(1.0, depth + rng.choice((-0.45, -0.25, 0.25, 0.45))))
        teeth.append(depth if u % 3 != 2 else depth * 0.35)
    spots = blobs(rng, w, h, max(1, w * h // 30), 0.7, 2.1) if mat == "cap_top" else []
    drips = {u: rng.randint(1, max(1, h)) for u in range(w) if rng.random() < 0.3}
    rim = blobs(rng, w, h, max(1, w * h // 60), 0.8, 2.0)
    for v in range(h):
        for u in range(w):
            top = v / max(1, h - 1)
            n = rng.uniform(-1, 1)
            alpha = 255
            if mat == "cap_top":
                edge = min(u, v, w - 1 - u, h - 1 - v) / max(1, min(w, h) / 2)
                c = mix((74, 24, 74), (146, 52, 122), edge * 1.2)
                c = tuple(x + 8 * n for x in c)
                for bx, by, r in spots:
                    d = math.hypot(u - bx, v - by)
                    if d < r:
                        c = mix((236, 214, 150), (196, 150, 92), d / r)
                    elif d < r + 0.8:
                        c = mix(c, (40, 10, 40), 0.45)
                if rng.random() < 0.03:
                    c = (188, 96, 160)
            elif mat == "cap_side":
                c = mix((120, 40, 104), (56, 18, 62), top)
                c = tuple(x + 12 * streak[u] + 5 * n for x in c)
                if v == 0:
                    c = mix(c, (214, 130, 186), 0.5)
                if u in drips and v < drips[u]:
                    c = mix(c, (214, 176, 112), 0.55)
                if v == h - 1:
                    c = mix(c, (24, 8, 30), 0.4)
            elif mat == "cap_under":
                c = tuple(x + 6 * n for x in (48, 20, 52))
            elif mat == "gill":
                ang = math.atan2(v - h / 2 + 0.5, u - w / 2 + 0.5)
                rays = (int((ang + math.pi) * 9) % 2 == 0) if face in "ud" else (u % 2 == 0)
                far = math.hypot((u - w / 2 + 0.5) / max(1, w / 2), (v - h / 2 + 0.5) / max(1, h / 2))
                c = mix(TEAL, TEAL_DEEP, far * 0.75) if rays else mix(TEAL_DEEP, (10, 56, 72), far)
            elif mat == "fringe":
                reach = teeth[u] * h
                if v > reach:
                    alpha = 0
                c = mix((24, 96, 110), TEAL, (v / max(1.0, reach)) ** 1.6)
                if u % 3 == 1:
                    c = mix(c, (12, 60, 80), 0.35)
            elif mat == "stem":
                c = mix((232, 220, 196), (170, 148, 132), top)
                c = tuple(x + 11 * streak[u] + 5 * n for x in c)
                if rng.random() < 0.06 + 0.22 * max(0, top - 0.6):
                    c = mix(c, (112, 74, 96), 0.55)
                if u in (0, w - 1):
                    c = mix(c, (92, 66, 90), 0.4)
                if v == 0:
                    c = mix(c, (120, 90, 110), 0.35)
            elif mat == "root":
                c = mix((112, 76, 68), (50, 30, 38), top)
                c = tuple(x + 16 * streak[u] + 6 * n for x in c)
                if u == 0:
                    c = mix(c, (172, 128, 104), 0.35)
            elif mat == "rotwood":
                c = mix((98, 74, 84), (46, 32, 46), top)
                c = tuple(x + 12 * streak[u] + 6 * n for x in c)
                if (u + int(2 * streak[(u * 3) % w])) % 4 == 0:
                    c = mix(c, (22, 12, 24), 0.5)
                for bx, by, r in rim:
                    if math.hypot(u - bx, v - by) < r * 0.8:
                        c = mix((96, 122, 66), (62, 82, 52), top)
                if u == 0 or v == 0:
                    c = mix(c, (156, 118, 138), 0.3)
            elif mat == "shelf_top":
                # growth rings spreading from where it joins the body, with a pale lip
                d = math.hypot(u + 0.5 - centre[0], v + 0.5 - centre[1]) / reach
                c = (248, 232, 190) if d > 0.9 else ramp_shelf(d + 0.025 * n)
                c = tuple(x + 6 * n for x in c)
            elif mat == "shelf_rim":
                c = (246, 228, 182) if v == 0 else mix((206, 160, 108), (122, 76, 78), top)
                c = tuple(x + 6 * streak[u] + 4 * n for x in c)
            elif mat == "veil":
                c = mix((224, 214, 206), (158, 134, 156), top)
                c = tuple(x + 8 * streak[u] + 4 * n for x in c)
                hole = (u % 3 == 1 and v % 3 == 1 and v > 1) or rng.random() < 0.04 + 0.2 * top ** 2
                if hole or v > h * (0.55 + 0.45 * teeth[u]):
                    alpha = 0
            elif mat == "moss":
                c = mix((126, 150, 68), (52, 78, 46), top)
                c = tuple(x + 20 * n for x in c)
                if face in "nsew" and v > h * (0.6 + 0.4 * teeth[u]):
                    alpha = 0
            elif mat == "rot":
                c = tuple(x + 4 * n for x in (26, 8, 22))
            elif mat == "tooth":
                c = mix((244, 232, 204), (178, 150, 120), top)
            elif mat == "eye":
                mid = math.hypot((u + 0.5) / w - 0.5, (v + 0.5) / h - 0.5) * 2
                c = mix((240, 255, 214), (46, 232, 190), mid)
            elif mat == "spore":
                mid = math.hypot((u + 0.5) / w - 0.5, (v + 0.5) / h - 0.5) * 1.7
                c = mix((250, 255, 190), (96, 214, 110), mid)
                c = tuple(x + 14 * n for x in c)
            else:
                raise KeyError(mat)
            out[v, u] = [max(0, min(255, int(x))) for x in c] + [alpha]
    return out


def skin(creature, part):
    """one texture sheet for a part, laid out as it would be in the resource pack"""
    side, places = texture.pack(part.boxes)
    sheet = np.zeros((side, side, 4), np.uint8)
    for (i, f), (x, y, w, h) in sorted(places.items()):
        rng = random.Random(zlib.crc32(f"{creature}/{part.name}/{i}/{f}".encode()))
        b = part.boxes[i]
        centre, reach = None, 1.0
        if not b.centre:
            fw, fh = texture.face_size(b, f)
            centre, reach = (fw / 2, 0.0), max(fw / 2, fh) * 1.05
        else:                                                  # the ring centre, in this face's pixels
            centre = (b.centre[0] - b.lo[0], b.centre[1] - b.lo[2])
            reach = max(max(abs(o.lo[k] - o.centre[k // 2]), abs(o.hi[k] - o.centre[k // 2]))
                        for o in part.boxes if o.centre == b.centre for k in (0, 2))
        sheet[y:y + h, x:x + w] = paint(b.material(f), f, w, h, rng, centre, reach)
    return side, sheet, places


# ---------------------------------------------------------------- geometry
def corners(b, f):
    (x1, y1, z1), (x2, y2, z2) = b.lo, b.hi
    return {"n": [(x2, y2, z1), (x1, y2, z1), (x1, y1, z1), (x2, y1, z1)],
            "s": [(x1, y2, z2), (x2, y2, z2), (x2, y1, z2), (x1, y1, z2)],
            "e": [(x2, y2, z2), (x2, y2, z1), (x2, y1, z1), (x2, y1, z2)],
            "w": [(x1, y2, z1), (x1, y2, z2), (x1, y1, z2), (x1, y1, z1)],
            "u": [(x1, y2, z1), (x2, y2, z1), (x2, y2, z2), (x1, y2, z2)],
            "d": [(x1, y1, z2), (x2, y1, z2), (x2, y1, z1), (x1, y1, z1)]}[f]


def build(key):
    """(quads in blocks, facts about the budget)"""
    name, _, scale, maker = M.ROTCAPS[key]
    parts = maker()
    quads, boxes, sheets = [], 0, []
    for part in parts:
        side, sheet, places = skin(key, part)
        sheets.append(side)
        boxes += len(part.boxes)
        for i, b in enumerate(part.boxes):
            for c in (*b.lo, *b.hi):
                assert -24 <= c <= 24, (key, part.name, c)         # what one item model can hold
            for f in b.faces:
                points = []
                for p in corners(b, f):
                    for a, degrees, o in b.rot:
                        r = rotate(axis(a, degrees), tuple(p[k] - o[k] for k in range(3)))
                        p = tuple(r[k] + o[k] for k in range(3))
                    for a, degrees in part.rot:
                        p = rotate(axis(a, degrees), p)
                    points.append(tuple((part.joint[k] + p[k]) * scale / 16 for k in range(3)))
                x, y, w, h = places[(i, f)]
                quads.append((np.array(points), sheet[y:y + h, x:x + w], f, f in b.glow))
    ys = np.concatenate([q[0][:, 1] for q in quads])
    facts = {"name": name, "parts": len(parts), "boxes": boxes, "faces": len(quads), "sheets": sheets,
             "height": float(ys.max() - min(0.0, ys.min())), "low": float(ys.min())}
    return quads, facts


def player_dummy():
    """a plain grey figure 1.8 blocks tall, for scale"""
    out = []
    for lo, hi in (((-4, 0, -2), (-0.2, 12, 2)), ((0.2, 0, -2), (4, 12, 2)), ((-4, 12, -2), (4, 24, 2)),
                   ((-8, 12, -2), (-4.2, 24, 2)), ((4.2, 12, -2), (8, 24, 2)), ((-4, 24, -4), (4, 32, 4))):
        b = M.box(*lo, *hi, "x")
        for f in "nsewud":
            points = np.array([tuple(c * 0.9 / 16 for c in p) for p in corners(b, f)])
            tex = np.zeros((1, 1, 4), np.uint8)
            tex[0, 0] = (128, 124, 134, 255)
            out.append((points, tex, f, False))
    return out


# ---------------------------------------------------------------- drawing
def backdrop(w, h, horizon, night, seed=4):
    """a soft autumn wood and its floor"""
    rng = random.Random(seed)
    sky_top, sky_low = ((10, 14, 30), (30, 28, 46)) if night else ((158, 190, 224), (226, 210, 196))
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=tuple(int(c) for c in mix(sky_top, sky_low, y / max(1, horizon))))
    leaves = ((150, 36, 38), (188, 84, 28), (206, 140, 34), (128, 28, 40), (170, 62, 30))
    size = max(10, w // 60)
    for _ in range(int(w * horizon / size ** 2 * 1.5)):
        x, y = rng.randrange(-size, w), rng.randrange(int(horizon * 0.08), horizon)
        c = rng.choice(leaves)
        k = 0.22 if night else rng.uniform(0.62, 0.9)
        d.rectangle([x, y, x + size, y + size], fill=tuple(int(v * k) for v in c))
    x = rng.randrange(size)
    while x < w:
        trunk = (28, 22, 30) if night else rng.choice(((92, 70, 66), (70, 54, 58), (112, 90, 80)))
        d.rectangle([x, int(horizon * rng.uniform(0.35, 0.6)), x + int(size * rng.uniform(0.5, 1.3)), horizon], fill=trunk)
        x += int(size * rng.uniform(3.5, 9))
    im = im.filter(ImageFilter.GaussianBlur(size * 0.28))
    d = ImageDraw.Draw(im)
    near, far = ((60, 26, 28), (32, 18, 28)) if night else ((172, 84, 40), (122, 62, 42))
    for y in range(horizon, h):
        d.line([(0, y), (w, y)], fill=tuple(int(c) for c in mix(far, near, (y - horizon) / max(1, h - horizon))))
    for _ in range(w * (h - horizon) // 260):
        x, y = rng.randrange(w), rng.randrange(horizon, h)
        c = rng.choice(leaves)
        k = 0.35 if night else 0.92
        d.rectangle([x, y, x + size // 2, y + size // 5], fill=tuple(int(v * k) for v in c))
    return im


def render(groups, size, zoom, yaw=0.0, pitch=11.0, night=False, feet=0.88, seed=4):
    """groups: [(quads, x position on screen as a fraction, extra yaw)]"""
    W, H = size
    S = 2
    W2, H2 = W * S, H * S
    ground = int(H2 * feet)
    horizon = int(ground - H2 * 0.13)
    image = np.array(backdrop(W2, H2, horizon, night, seed)).astype(float)
    # a soft shadow under each creature
    yy, xx = np.mgrid[0:H2, 0:W2]
    for quads, centre, _ in groups:
        pts = np.concatenate([q[0] for q in quads])
        radius = max(np.ptp(pts[:, 0]), np.ptp(pts[:, 2])) * 0.5 * zoom * S
        d = ((xx - W2 * centre) / max(1, radius)) ** 2 + ((yy - ground) / max(1, radius * 0.24)) ** 2
        image *= (1 - 0.45 * np.clip(1.15 - d, 0, 1))[..., None]
    depth = np.full((H2, W2), np.inf)
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    for quads, centre, turn in groups:
        cy, sy = math.cos(math.radians(yaw + turn)), math.sin(math.radians(yaw + turn))
        for points, tex, f, glow in quads:
            x, y, z = points[:, 0], points[:, 1], points[:, 2]
            xr = x * cy + z * sy
            zr = -x * sy + z * cy
            v = np.stack([W2 * centre - xr * zoom * S, ground - (y * cp + zr * sp) * zoom * S, zr * cp - y * sp], 1)
            normal = np.cross(points[1] - points[0], points[3] - points[0])
            normal = np.abs(normal / (np.linalg.norm(normal) or 1))
            level = normal[1] ** 2 * (1.0 if f != "d" else 0.55) + normal[2] ** 2 * 0.86 + normal[0] ** 2 * 0.66
            shade = np.array((1.0, 1.0, 1.0)) if glow else level * np.array((0.28, 0.31, 0.50) if night else (1.08, 1.03, 0.99))
            h, w = tex.shape[:2]
            uv = np.array([(0, 0), (w, 0), (w, h), (0, h)], float)
            for tri in ((0, 1, 2), (0, 2, 3)):
                t, tuv = v[list(tri)], uv[list(tri)]
                x1, y1 = np.maximum(np.floor(t[:, :2].min(0)).astype(int), 0)
                x2, y2 = np.minimum(np.ceil(t[:, :2].max(0)).astype(int), (W2 - 1, H2 - 1))
                if x2 < x1 or y2 < y1:
                    continue
                (ax, ay), (bx, by), (cx_, cy_) = t[:, :2]
                area = (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax)
                if abs(area) < 1e-9:
                    continue
                gx, gy = np.meshgrid(np.arange(x1, x2 + 1) + 0.5, np.arange(y1, y2 + 1) + 0.5)
                w0 = ((bx - gx) * (cy_ - gy) - (by - gy) * (cx_ - gx)) / area
                w1 = ((cx_ - gx) * (ay - gy) - (cy_ - gy) * (ax - gx)) / area
                w2 = 1 - w0 - w1
                inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
                zz = w0 * t[0, 2] + w1 * t[1, 2] + w2 * t[2, 2]
                u = np.clip((w0 * tuv[0, 0] + w1 * tuv[1, 0] + w2 * tuv[2, 0]).astype(int), 0, w - 1)
                r = np.clip((w0 * tuv[0, 1] + w1 * tuv[1, 1] + w2 * tuv[2, 1]).astype(int), 0, h - 1)
                texels = tex[r, u]
                show = inside & (zz < depth[y1:y2 + 1, x1:x2 + 1]) & (texels[..., 3] > 25)
                image[y1:y2 + 1, x1:x2 + 1][show] = texels[..., :3][show] * shade
                depth[y1:y2 + 1, x1:x2 + 1][show] = zz[show]
    out = Image.fromarray(np.clip(image, 0, 255).astype(np.uint8))
    return out.resize((W, H), Image.LANCZOS)


def write(image, xy, words, size=18, anchor="la", colour=(255, 248, 236)):
    d = ImageDraw.Draw(image)
    d.text(xy, words, fill=colour, font=ImageFont.load_default(size=size), anchor=anchor, stroke_width=max(1, size // 10),
           stroke_fill=(18, 8, 18))


def main():
    OUT.mkdir(exist_ok=True)
    built = {key: build(key) for key in M.ROTCAPS}

    for night, name in ((False, "lineup.png"), (True, "lineup_night.png")):
        spots = {"player": 0.065, "sporeling": 0.17, "capling": 0.30, "shelfback": 0.485, "mother_rot": 0.785}
        groups = [(player_dummy(), spots["player"], 18)]
        groups += [(built[k][0], spots[k], 26) for k in M.ROTCAPS]
        sheet = render(groups, (1600, 760), 150, night=night, feet=0.84)
        write(sheet, (int(1600 * spots["player"]), 668), "player", 18, "ma", (214, 208, 220))
        for key, (_, facts) in built.items():
            _, glum, _, _ = M.ROTCAPS[key]
            x = int(1600 * spots[key])
            write(sheet, (x, 660), facts["name"], 24, "ma")
            write(sheet, (x, 694), f"{facts['height']:.1f} blocks", 16, "ma", (222, 210, 214))
            write(sheet, (x, 716), f"meets {glum}", 16, "ma", ACCENT)
        write(sheet, (24, 20), f"ROTCAPS - draft {DRAFT}" + (", at night" if night else ""), 30)
        sheet.save(OUT / name)

    for number, (key, (quads, facts)) in enumerate(built.items(), 1):
        zoom = min(300 / facts["height"], 150) * 1.35 * (0.8 if key == "shelfback" else 1.0)      # it is wide
        views = ((0, "front", False), (38, "three quarter", False), (90, "side", False), (180, "back", False))
        tiles = []
        for yaw, label, _ in views:
            tile = render([(quads, 0.5, 0)], (400, 520), zoom if key != "mother_rot" else zoom * 0.86, yaw=yaw, feet=0.9, seed=number)
            write(tile, (14, 482), label, 18)
            tiles.append(tile)
        hero = render([(quads, 0.5, 0)], (800, 760), zoom * (1.55 if key != "mother_rot" else 1.34), yaw=32, pitch=7, night=True,
                      feet=0.9, seed=number + 9)
        write(hero, (14, 722), "at night", 20)
        sheet = Image.new("RGB", (1606, 1046), (14, 8, 16))
        for i, tile in enumerate(tiles):
            sheet.paste(tile, ((i % 2) * 402, (i // 2) * 524))
        sheet.paste(hero, (806, 0))
        write(sheet, (830, 800), f"{number}. {facts['name']}", 52)
        write(sheet, (832, 872), f"meets Glum: {M.ROTCAPS[key][1]}", 24, colour=ACCENT)
        write(sheet, (832, 912), f"{facts['height']:.1f} blocks tall", 24)
        write(sheet, (832, 952), f"{facts['parts']} moving parts, {facts['boxes']} boxes, {facts['faces']} faces", 24)
        sheet.save(OUT / f"{number}_{key}.png")

    if DRAFT == 2 and (HERE / "images" / "lineup.png").exists():
        old, new = Image.open(HERE / "images" / "lineup.png"), Image.open(OUT / "lineup.png")
        both = Image.new("RGB", (new.width, old.height + new.height + 8), (14, 8, 16))
        both.paste(old, (0, 0))
        both.paste(new, (0, old.height + 8))
        both.save(OUT / "before_after.png")

    for key, (_, facts) in built.items():
        print(key, {k: v for k, v in facts.items() if k != "name"})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
