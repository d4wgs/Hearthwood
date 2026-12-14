"""Renders the built resource pack, posed by the animation data, into rotcap/previews/.

    python rotcap/generator/build.py
    python rotcap/generator/preview.py [stills]

Boxes, textures and keyframes are the ones in the packs; lighting and the forest behind only
suggest the game.
"""
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
sys.path.insert(0, str(ROOT / "concept"))
sys.dont_write_bytecode = True

from rotgen import anim, texture, types as T  # noqa: E402
from rotgen.quat import axis, rotate  # noqa: E402

ARGS = sys.argv[1:]
sys.argv = [sys.argv[0], "v2"]
import render as R  # noqa: E402  (the concept renderer)

OUT = ROOT / "previews"
LETTER = {v: k for k, v in texture.FACES.items()}


def load():
    """{kind: {part: [(corners in model pixels about the joint, picture, face, glows)]}}"""
    z = zipfile.ZipFile(ROOT / "SVMC_Rotcap1_resources.zip")
    out = {}
    for kind, parts in anim.PARTS.items():
        out[kind] = {}
        for part in parts:
            model = json.loads(z.read(f"assets/rotcap/models/item/{kind}/{part.name}.json"))
            sheet = np.array(Image.open(io.BytesIO(z.read(f"assets/rotcap/textures/item/{kind}/{part.name}.png"))))
            side = sheet.shape[0]
            faces = []
            for e in model["elements"]:
                b = type("B", (), {"lo": [v - 8 for v in e["from"]], "hi": [v - 8 for v in e["to"]]})
                r = e.get("rotation")
                for name, face in e["faces"].items():
                    letter = LETTER[name]
                    points = []
                    for p in R.corners(b, letter):
                        if r:
                            o = tuple(v - 8 for v in r["origin"])
                            turns = [(r["axis"], r["angle"])] if "axis" in r else [(a, r[a]) for a in "xyz"]
                            for a, degrees in turns:
                                q = rotate(axis(a, degrees), tuple(p[k] - o[k] for k in range(3)))
                                p = tuple(q[k] + o[k] for k in range(3))
                        points.append(p)
                    x1, y1, x2, y2 = (int(round(v * side / 16)) for v in face["uv"])
                    faces.append((points, sheet[y1:y2, x1:x2], letter, "light_emission" in e))
            out[kind][part.name] = faces
    return out


PACK = load()


def quads(kind, pose):
    k = T.KINDS[kind]
    unit = k.size * pose["size"] / 16
    out = []
    for part, (at, q) in anim.solve(kind, pose).items():
        for points, picture, letter, glow in PACK[kind][part]:
            placed = []
            for p in points:
                r = rotate(q, p)
                placed.append(tuple((at[i] + r[i]) * unit for i in range(3)))
            out.append((np.array(placed), picture, letter, glow))
    return out


def blend(a, b, t):
    out = {}
    for key in set(a) | set(b):
        zero = (0.0, 0.0, 0.0)
        x, y = a.get(key, zero), b.get(key, zero)
        if key in ("lift", "push", "size"):
            out[key] = a[key] + (b[key] - a[key]) * t
        else:
            if key == "motes":                          # the shorter way round, as the game turns
                y = (y[0], x[1] + (y[1] - x[1] + 180) % 360 - 180, y[2])
            out[key] = tuple(x[i] + (y[i] - x[i]) * t for i in range(3))
    return out


def frames(kind, clip, loops=1):
    """the pose on every game tick"""
    looping, keys = anim.CLIPS[kind][clip]
    previous = keys[-1][1] if looping else anim.pose()
    poses = []
    for _ in range(loops):
        for ticks, target in keys:
            poses += [blend(previous, target, i / ticks) for i in range(1, ticks + 1)]
            previous = target
    return poses


SPOTS = {"sporeling": 0.09, "capling": 0.255, "shelfback": 0.495, "mother_rot": 0.80}


def scene(poses, size=(1280, 600), zoom=118, night=False, yaw=38):
    groups = [(quads(kind, pose), SPOTS[kind], 0) for kind, pose in poses.items()]
    return R.render(groups, size, zoom, yaw=yaw, night=night, feet=0.88)


def main():
    OUT.mkdir(exist_ok=True)
    rest = {kind: anim.pose() for kind in anim.CLIPS}
    standing = scene(rest, (1600, 750), 148, yaw=26)
    standing.save(OUT / "standing.png")
    rows = []
    for clip in ("attack",):
        keys = {kind: anim.CLIPS[kind][clip][1] for kind in anim.CLIPS}
        for i in (1, 3):
            image = scene({kind: keys[kind][i][1] for kind in anim.CLIPS}, yaw=62)
            R.write(image, (16, 12), "attack: wind up" if i == 1 else "attack: the blow", 24)
            rows.append(image)
    sheet = Image.new("RGB", (1280, 1204))
    for i, image in enumerate(rows):
        sheet.paste(image, (0, i * 604))
    sheet.save(OUT / "attack_poses.png")
    if "stills" not in ARGS:
        for clip, yaw, night, loops in (("walk", 55, False, 1), ("attack", 62, True, 1), ("rise", 38, False, 1),
                                        ("collapse", 38, False, 1)):
            tracks = {kind: frames(kind, clip, loops) for kind in anim.CLIPS}
            length = max(len(t) for t in tracks.values())
            images = [scene({k: t[min(n, len(t) - 1)] for k, t in tracks.items()}, (960, 450), 88, night, yaw)
                      for n in range(length)]
            if clip != "walk":
                images += [images[-1]] * 14
            images[0].save(OUT / f"{clip}.gif", save_all=True, append_images=images[1:], duration=50, loop=0)
            print("wrote", clip, len(images), "frames")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
