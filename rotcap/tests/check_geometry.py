"""Every box in the resource pack must land where the design puts it.  python rotcap/tests/check_geometry.py

Rebuilds each element's corners the way the game turns them (one axis, or x then y then z)
and compares them with the design's own turns.
"""
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generator"))
from rotgen import anim, resources as R  # noqa: E402
from rotgen.quat import axis  # noqa: E402


def turn(name, degrees):
    return R.matrix(axis(name, degrees))


worst, boxes = 0.0, 0
for kind, parts in anim.PARTS.items():
    for part in parts:
        model, _ = R.part_model(kind, part.name, part.boxes)
        built = iter(model["elements"])
        for b in part.boxes:
            glow = [any((f in b.glow) == g for f in b.faces) for g in (False, True)]
            for _ in range(sum(glow)):
                e = next(built)
                boxes += 1
                for corner in range(8):
                    pick = [(corner >> k) & 1 for k in range(3)]
                    want = np.array([b.hi[k] if pick[k] else b.lo[k] for k in range(3)], float)
                    for a, degrees, o in b.rot:
                        want = turn(a, degrees) @ (want - o) + o
                    got = np.array([(e["to"] if pick[k] else e["from"])[k] - 8 for k in range(3)], float)
                    r = e.get("rotation")
                    if r:
                        o = np.array(r["origin"], float) - 8
                        m = (turn(r["axis"], r["angle"]) if "axis" in r
                             else turn("z", r["z"]) @ turn("y", r["y"]) @ turn("x", r["x"]))
                        got = m @ (got - o) + o
                    worst = max(worst, float(np.abs(got - want).max()))
print(f"{boxes} elements; largest corner error {worst:.4f} pixels")
sys.exit(0 if worst < 0.01 else 1)
