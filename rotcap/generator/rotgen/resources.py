"""The resource pack: one item model, item definition and texture per body part."""
import io
import json
import math

import numpy as np
from PIL import Image

from . import anim, texture
from .quat import axis, mul, rotate

NS = "rotcap"
DESCRIPTION = "SVMC Rotcap 1 - toadstool creature models and textures"
FORMAT = [97, 1]          # Java 26.3 resource pack format, from the game's version.json
JOINT = 8                 # a part's joint sits at the model's centre


def round_(v):
    return int(round(v)) if abs(v - round(v)) < 1e-6 else round(float(v), 4)


def matrix(q):
    return np.array([rotate(q, e) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]).T


def one_turn(box):
    """A box may carry several turns about different points; an element takes one. Returns
    (shift of the box, rotation json or None) that puts every corner where the turns would."""
    if not box.rot:
        return np.zeros(3), None
    if len(box.rot) == 1:
        a, degrees, origin = box.rot[0]
        return np.zeros(3), {"origin": [round_(c + JOINT) for c in origin], "axis": a, "angle": round_(degrees)}
    q, t = (0.0, 0.0, 0.0, 1.0), np.zeros(3)
    for a, degrees, origin in box.rot:                       # p -> R p + t, one turn after another
        step = axis(a, degrees)
        t = matrix(step) @ (t - np.array(origin)) + np.array(origin)
        q = mul(step, q)
    r = matrix(q)
    origin = np.linalg.lstsq(np.eye(3) - r, t, rcond=1e-6)[0]
    if np.abs(origin).max() > 40:
        origin = np.array(box.rot[-1][2], float)
    shift = r.T @ (t - origin) + origin                      # what a turn about `origin` leaves over
    b = math.asin(max(-1.0, min(1.0, -r[2, 0])))             # Euler: x first, then y, then z
    x = math.atan2(r[2, 1], r[2, 2])
    z = math.atan2(r[1, 0], r[0, 0])
    return shift, {"origin": [round_(c + JOINT) for c in origin],
                   "x": round_(math.degrees(x)), "y": round_(math.degrees(b)), "z": round_(math.degrees(z))}


def part_model(kind, name, boxes):
    """(model json, png bytes)"""
    image, places = texture.sheet(kind, name, boxes)
    size = image.shape[0]
    elements = []
    for i, b in enumerate(boxes):
        shift, rotation = one_turn(b)
        lo = [round_(b.lo[k] + shift[k] + JOINT) for k in range(3)]
        hi = [round_(b.hi[k] + shift[k] + JOINT) for k in range(3)]
        assert all(-16 <= v <= 32 for v in lo + hi), (kind, name, i, lo, hi)
        for glowing in (False, True):                        # light is per element, so glow is split off
            wanted = [f for f in b.faces if (f in b.glow) == glowing]
            if not wanted:
                continue
            element = {"from": lo, "to": hi}
            if rotation:
                element["rotation"] = rotation
            if glowing:
                element["light_emission"] = 15
            faces = {}
            for f in wanted:
                x, y, w, h = places[(i, f)]
                face = {"uv": [round_(c * 16 / size) for c in (x, y, x + w, y + h)], "texture": "#sheet"}
                if not glowing:
                    face["tintindex"] = 0          # lets the hurt flash colour everything but the glow
                faces[texture.FACES[f]] = face
            element["faces"] = faces
            elements.append(element)
    sprite = f"{NS}:item/{kind}/{name}"
    model = {"textures": {"sheet": sprite, "particle": sprite}, "elements": elements}
    png = io.BytesIO()
    Image.fromarray(image, "RGBA").save(png, "PNG")
    return model, png.getvalue()


def generate(p):
    p.json("pack.mcmeta", {"pack": {"description": DESCRIPTION, "min_format": FORMAT, "max_format": FORMAT}})
    for kind, parts in anim.PARTS.items():
        for part in parts:
            model, png = part_model(kind, part.name, part.boxes)
            p.file(f"assets/{NS}/models/item/{kind}/{part.name}.json", json.dumps(model, separators=(",", ":")))
            p.file(f"assets/{NS}/textures/item/{kind}/{part.name}.png", png)
            p.json(f"assets/{NS}/items/{kind}/{part.name}.json", {"model": {
                "type": "minecraft:model", "model": f"{NS}:item/{kind}/{part.name}",
                "tints": [{"type": "minecraft:custom_model_data", "index": 0, "default": -1}]}})
    icon, _ = texture.sheet("sporeling", "cap", next(q.boxes for q in anim.PARTS["sporeling"] if q.name == "cap"))
    png = io.BytesIO()
    Image.fromarray(icon, "RGBA").save(png, "PNG")
    p.file("pack.png", png.getvalue())
