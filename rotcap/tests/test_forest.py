"""Each Rotcap through the real forest of a copy of a played world, in the real 26.3 engine.

    python rotcap/tests/test_forest.py <copy of a world that has the combined pack>

Comes in from the edge of Glum's clearing and from about 26 blocks deep among the trees, from
twelve sides, and must reach him. Where the canopy hangs too low for its height there is no
place to stand, and that side is skipped. Nothing is saved.
"""
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools" / "world"))
sys.path.insert(0, str(ROOT / "rotcap" / "generator"))
os.environ["SVMC_PACK"] = "SVMC_Hearthwood.zip"

import server  # noqa: E402
from rotgen import types as T  # noqa: E402

MOB = "type=minecraft:husk,tag=rc.mob"
GLUM = "type=minecraft:item_display,tag=gl.root"
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


def main():
    world = Path([a for a in sys.argv[1:] if a != "--all"][0]).resolve()
    server.compile_server()
    w = server.World(world.parent, world.name)

    def count(selector):
        r = w.cmd(f"execute if entity @e[{selector}]")
        return r[1] if r[0] else 0

    def pos(selector):
        message = w.cmd(f"data get entity @e[{selector},limit=1] Pos")[2][0].split("data: ")[-1]
        return [float(v) for v in re.findall(r"-?\d+\.?\d*(?:E-?\d+)?(?=[dfbs]?\b)", message)]

    w.load(-696 - 48, 296 - 48, -696 + 48, 296 + 48)
    w.tick(10)
    gx, gy, gz = pos(GLUM)
    for command in ("gamerule spawn_mobs false", "gamerule advance_time false", "kill @e[type=#forest:hostile]", "time set 15000", "weather clear",
                    'function glum:tune {key:"attack",value:0}'):
        w.cmd(command)
    w.tick(40)
    stage = w.cmd(f"scoreboard players get @e[{GLUM},limit=1] gl.stage")[1]
    errors_before = len(w.log)

    def refill():
        w.cmd(f"scoreboard players set @e[{GLUM}] gl.fuel {64 * 2 ** (stage - 1)}")
        w.cmd(f"execute as @e[{GLUM}] at @s run function glum:health/full")
        w.cmd(f"scoreboard players set @e[{GLUM}] gl.shield 0")

    def distance():
        x, _, z = pos(MOB)
        return math.hypot(x - gx, z - gz)

    def clear():
        w.cmd("function rotcap:dispel")
        w.tick(50)

    refill()
    for key, k in T.KINDS.items():
        near = T.STAGES[k.stage][0] + k.reach + 1.2
        arrivals = []
        for trial in range(6):
            w.cmd(f"execute positioned {gx} {gy} {gz} run function rotcap:ambush_kind {{kind:\"{key}\"}}")
            w.tick(1)
            if count(MOB) == 0:
                arrivals.append(None)
                continue
            away, took = distance(), None
            for t in range(0, 900, 20):
                w.tick(20)
                if count(MOB) and distance() <= near:
                    took = t + 20
                    break
            arrivals.append((round(away, 1), took))
            clear()
            refill()
        good = [a for a in arrivals if a and a[1]]
        check(f"{key}: from the clearing edge, {len(good)} of 6 arrive (blocks away, ticks) {arrivals}", len(good) >= 5)
        deep = []
        for angle in range(0, 360, 30):
            w.cmd(f"execute as @e[{GLUM}] at @s rotated {angle} 0 positioned ^ ^ ^26 align xyz positioned ~0.5 ~6 ~0.5 "
                  f"run function rotcap:ambush/down")
            w.tick(1)
            if count(MOB) == 0:
                deep.append("no spot")
                continue
            took = None
            for t in range(0, 1200, 20):
                w.tick(20)
                if count(MOB) and distance() <= near:
                    took = t + 20
                    break
            deep.append(took or f"stuck at {distance():.0f}")
            clear()
            refill()
        arrived = sum(isinstance(d, int) for d in deep)
        stuck = [d for d in deep if isinstance(d, str) and d.startswith("stuck")]
        check(f"{key}: from 26 blocks inside the forest, {arrived} arrive, none stuck (ticks) {deep}", arrived >= 2 and not stuck)
    # several together, and what a server tick costs
    w.cmd("time set 15000")
    refill()
    w.tick(300)
    idle = " ".join(w.cmd("tick query")[2]).split("second.")[-1].strip()
    for i, key in enumerate(T.KINDS):
        for dx, dz in ((8, 0), (-8, 0), (0, 8)):
            w.cmd(f"execute positioned {gx + dx + i} {gy} {gz + dz - i} run function rotcap:summon/{key}")
    w.tick(300)
    busy = " ".join(w.cmd("tick query")[2]).split("second.")[-1].strip()
    print(f"    no Rotcaps: {idle}\n    twelve at once: {busy}")
    check("twelve at once, all alive with full bodies", count(MOB) == 12)
    errors = [l for l in w.log[errors_before:] if "/ERROR]" in l or "Failed to execute function" in l or "Whilst parsing" in l]
    check(f"no server errors ({errors[:2]})", not errors)
    w.p.kill()
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
