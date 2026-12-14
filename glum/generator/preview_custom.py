"""Renders Glum's look (custom models) for every stage into glum/previews/custom/.

    python glum/generator/preview_custom.py [stills]

The new models are drawn from the very model files and textures that go into the resource
pack. Lighting, blending and the soft glow only approximate the game.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT.parent / "testlib"))
sys.dont_write_bytecode = True

import mc  # noqa: E402
from glumgen import config as C, custom as G, expressions as E, model, preview, quat as Q  # noqa: E402

OUT = ROOT / "previews" / "custom"
FACE_LIGHT = {"up": 1.0, "north": 0.88, "south": 0.88, "east": 0.74, "west": 0.74, "down": 0.6}
NIGHT = ((14, 14, 30), (44, 30, 44))
AXES = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}

models = G.build_models()
baked = {}


def prepared(key):
    if key not in baked:
        m = models[key]
        side, places, frames = G.sheet(m)
        baked[key] = (m, side, G.model_json(key, m, side, places), frames)
    return baked[key]


def corners(name, lo, hi):
    """top left, top right, bottom right, bottom left of a model face, seen from outside"""
    (x1, y1, z1), (x2, y2, z2) = lo, hi
    return {"north": [(x2, y2, z1), (x1, y2, z1), (x1, y1, z1), (x2, y1, z1)],
            "south": [(x1, y2, z2), (x2, y2, z2), (x2, y1, z2), (x1, y1, z2)],
            "east": [(x2, y2, z2), (x2, y2, z1), (x2, y1, z1), (x2, y1, z2)],
            "west": [(x1, y2, z1), (x1, y2, z2), (x1, y1, z2), (x1, y1, z1)],
            "up": [(x1, y2, z1), (x2, y2, z1), (x2, y2, z2), (x1, y2, z2)],
            "down": [(x1, y1, z2), (x2, y1, z2), (x2, y1, z1), (x1, y1, z1)]}[name]


def turned(p, rot):
    o = rot["origin"]
    v = tuple(p[i] - o[i] for i in range(3))
    if "axis" in rot:
        v = Q.rotate(Q.axis(AXES[rot["axis"]], rot["angle"]), v)
    else:
        for axis in "xyz":                                    # x first, then y, then z
            v = Q.rotate(Q.axis(AXES[axis], rot[axis]), v)
    return tuple(v[i] + o[i] for i in range(3))


def quads(stage, parts, tick, yaw):
    unit = model.unit(stage)
    for name, _, key, joint, scale, q in parts:
        m, side, data, frames = prepared(key)
        at = tick / m.frametime
        a, b, blend = int(at) % m.frames, (int(at) + 1) % m.frames, at - int(at)
        image = frames[a] if m.frames == 1 else (frames[a] * (1 - blend) + frames[b] * blend).astype(np.uint8)
        k = unit * 16 / m.dp * m.magnify
        if name == "halo":
            q = Q.ry(yaw)
            origin = Q.rotate(q, tuple(v * unit for v in joint))
        else:
            origin = tuple(v * unit for v in joint)
        for element in data["elements"]:
            for face, spec in element["faces"].items():
                points = []
                for p in corners(face, element["from"], element["to"]):
                    if element.get("rotation"):
                        p = turned(p, element["rotation"])
                    local = ((8 - p[0]) / 16, (p[1] - 8) / 16, (8 - p[2]) / 16)   # centred, half turn about y
                    v = Q.rotate(q, tuple(local[i] * k * scale[i] for i in range(3)))
                    points.append(tuple(origin[i] + v[i] for i in range(3)))
                u1, v1, u2, v2 = (c * side / 16 for c in spec["uv"])
                region = image[int(round(min(v1, v2))):int(round(max(v1, v2))), int(round(min(u1, u2))):int(round(max(u1, u2)))]
                if u2 < u1:
                    region = region[:, ::-1]
                if v2 < v1:
                    region = region[::-1]
                light = 1.0 if element.get("light_emission") else FACE_LIGHT[face] * 0.80
                yield np.array(points), region, light, m.translucent


def blend_tri(canvas, pts, uv, tex, shade):
    """alpha blending with a depth test and no depth write"""
    h, w = canvas.depth.shape
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 2, w)
    y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 2, h)
    den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
    if x0 >= x1 or y0 >= y1 or abs(den) < 1e-9:
        return
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
    l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
    l2 = 1 - l0 - l1
    inside = (l0 >= 0) & (l1 >= 0) & (l2 > 0)
    depth = 1 / (l0 / z[0] + l1 / z[1] + l2 / z[2])
    hit = inside & (depth < canvas.depth[y0:y1, x0:x1])
    u = (l0 * uv[0, 0] / z[0] + l1 * uv[1, 0] / z[1] + l2 * uv[2, 0] / z[2]) * depth
    v = (l0 * uv[0, 1] / z[0] + l1 * uv[1, 1] / z[1] + l2 * uv[2, 1] / z[2]) * depth
    th, tw = tex.shape[:2]
    texel = tex[np.clip((v * th).astype(int), 0, th - 1), np.clip((u * tw).astype(int), 0, tw - 1)]
    alpha = (texel[:, :, 3:4] / 255.0) * hit[:, :, None]
    region = canvas.rgb[y0:y1, x0:x1]
    region[:] = region * (1 - alpha) + texel[:, :, :3] * shade * alpha


def render(stage, parts, textures, tick=0, yaw=0, pitch=8, width=380, height=420, label=None, view=1.0, ss=2):
    w, h = width * ss, height * ss
    k = C.SCALE[stage]
    cam = preview.Camera((0, k * 0.55, 0), yaw, pitch, (k * 2.45 + 0.5) * view, 35, w, h)
    can = preview.Canvas(w, h, NIGHT)
    for gx in range(-6, 6):
        for gz in range(-6, 6):
            can.box(cam, textures, "moss_block", (gx + 0.5, -0.5, gz + 0.5), (1, 1, 1), Q.IDENTITY, False, ambient=0.42)
    uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float) * 0.9999
    later = []
    for points, tex, light, translucent in quads(stage, parts, tick, yaw):
        normal = np.cross(points[3] - points[0], points[1] - points[0])
        if normal @ (cam.eye - points.mean(0)) <= 0:      # the game draws only the side facing the viewer
            continue
        p = cam.project(points)
        if translucent:
            later.append((p[:, 2].mean(), p, tex, light))
            continue
        for tri in ((0, 1, 2), (0, 2, 3)):
            can.tri(p[list(tri)], uv[list(tri)], tex, light)
    for _, p, tex, light in sorted(later, key=lambda item: -item[0]):
        for tri in ((0, 1, 2), (0, 2, 3)):
            blend_tri(can, p[list(tri)], uv[list(tri)], tex, light)
    img = can.rgb.reshape(height, ss, width, ss, 3).mean((1, 3))
    if label:
        c = preview.Canvas(width, height)
        c.rgb = img
        c.text(8, 8, label, 3)
        img = c.rgb
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def between(a, b, t):
    return [(x[0], x[1], x[2] if t < 0.5 else y[2],
             tuple(i + (j - i) * t for i, j in zip(x[3], y[3])), tuple(i + (j - i) * t for i, j in zip(x[4], y[4])),
             Q.slerp(x[5], y[5], t)) for x, y in zip(a, b)]


def clip(stage, name, loops=1):
    """(parts, tick) for every second game tick of an expression's loop"""
    expr = E.BY_NAME[name]
    poses = [G.pose(stage, expr, i) for i in range(E.N)]
    for tick in range(0, loops * E.N * expr.step, 2):
        f = tick // expr.step
        yield between(poses[f % E.N], poses[(f + 1) % E.N], (tick % expr.step) / expr.step), tick


def sheet(images, columns, path):
    w, h = images[0].size
    out = Image.new("RGB", (w * columns + 4 * (columns - 1), h * ((len(images) + columns - 1) // columns)
                            + 4 * ((len(images) - 1) // columns)), (0, 0, 0))
    for i, image in enumerate(images):
        out.paste(image, ((i % columns) * (w + 4), (i // columns) * (h + 4)))
    out.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    textures = preview.Textures(mc.GAME)
    idle = E.BY_NAME["idle"]
    pairs = [render(s, G.pose(s, idle, 0), textures, tick=7, yaw=18, label=f"{s} {C.STAGE_NAMES[s]}", width=340, height=380)
              for s in G.STAGES]
    sheet(pairs, 4, OUT / "stages.png")
    for s in G.STAGES:
        faces = [render(s, G.pose(s, E.BY_NAME[n], f), textures, tick=7, yaw=14, label=n, width=300, height=340)
                 for n, f in (("idle", 0), ("happy", 4), ("curious", 0), ("eating", 1),
                              ("hungry", 0), ("sleeping", 0), ("yuck", 7), ("gutter", 11))]
        faces_attack = [render(s, G.pose(s, E.BY_NAME["attack"], f), textures, tick=2 * f, yaw=62, label=n, width=300, height=340)
                        for n, f in (("wind up", 4), ("swing", 5), ("blow", 6), ("recover", 9))]
        sheet(faces_attack, 4, OUT / f"attack_stage{s}.png")
        sheet(faces, 4, OUT / f"expressions_stage{s}.png")
    angles = [render(4, G.pose(4, idle, 0), textures, tick=20, yaw=y, label=n, width=300, height=340)
              for y, n in ((0, "front"), (90, "side"), (180, "back"), (270, "other side"))]
    sheet(angles, 4, OUT / "angles.png")
    close = [render(4, G.pose(4, idle, 0), textures, tick=t, yaw=22, pitch=6, width=420, height=420, view=0.62, label=n)
             for t, n in ((3, "close up"), (17, "a moment later"))]
    sheet(close, 2, OUT / "closeup.png")
    if "stills" in sys.argv:
        return
    for s, name in ((4, "idle"), (1, "idle"), (4, "attack")):
        frames = [render(s, parts, textures, tick=t, yaw=18, width=340, height=390) for parts, t in clip(s, name)]
        frames[0].save(OUT / f"stage{s}_{name}.gif", save_all=True, append_images=frames[1:], duration=100, loop=0)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
