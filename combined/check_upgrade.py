"""Opens a copy of a played world with the new combined pack and checks that nothing is lost.

    python combined/check_upgrade.py <copy of the world folder>

Replace the datapack in the copy before running. Nothing is saved.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools" / "world"))
PACK = "SVMC_Hearthwood.zip"
os.environ["SVMC_PACK"] = PACK

import server  # noqa: E402
import void_outside  # noqa: E402

GLUM = "type=minecraft:item_display,tag=gl.root"
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text, flush=True)


def main():
    world = Path([a for a in sys.argv[1:] if a != "--all"][0]).resolve()
    # what the game saved before the new pack ever ran
    saved = void_outside.read_nbt(world / "data" / "minecraft" / "scoreboard.dat")["data"][1]["PlayerScores"][1][1]
    before = {s["Objective"][1]: s.get("Score", (0, 0))[1] for s in saved if s["Objective"][1] in ("gl.stage", "gl.growth", "gl.fuel")}
    server.compile_server()
    w = server.World(world.parent, world.name)
    check("opens without the experimental-world warning",
          any(line.startswith("@@LIFE") and "Stable" in line for line in w.log))
    w.load(-744, 248, -648, 344)
    w.tick(60)

    def count(selector):
        r = w.cmd(f"execute if entity @e[{selector}]")
        return r[1] if r[0] else 0

    def score(objective):
        r = w.cmd(f"scoreboard players get @e[{GLUM},limit=1] {objective}")
        return r[1] if r[0] else None

    after = {k: score(k) for k in before}
    check(f"one Glum, as he was ({before} -> {after})", count(GLUM) == 1 and after["gl.stage"] == before["gl.stage"]
          and after["gl.growth"] == before["gl.growth"] and 0 <= before["gl.fuel"] - after["gl.fuel"] <= 1)
    full = {1: 60, 2: 100, 3: 160, 4: 240}[after["gl.stage"]]
    check(f"he now has full health ({score('gl.health')} of {full})", score("gl.health") == full and score("gl.out") == 0)
    text = " ".join(w.cmd("data get entity @e[type=minecraft:text_display,tag=gl.hud,limit=1] text")[2])
    check("the display is over his head", count("type=minecraft:text_display,tag=gl.hud") == 1 and "glum:hud" in text)
    # model pieces per stage (item displays); a world from before 2026-12-03 may still wear the
    # old block-display body until the next stage change swaps it
    parts = {1: 10, 2: 10, 3: 11, 4: 13}[after["gl.stage"]]
    have = count("type=minecraft:item_display,tag=gl.part")
    check(f"his body is intact ({have} model pieces, at least {parts})", have >= parts)
    check("Rotcap settings added", w.cmd("scoreboard players get #damage_capling rc.cfg")[1] == 6)
    check("nothing left of the Snuffer", not w.cmd("scoreboard players get #damage sn.cfg")[0]
          and count("tag=sn.mob") + count("tag=sn.part") + count("tag=sn.bait") == 0)
    check("the forest settings are intact", w.cmd("scoreboard players get #night_mobs_off fr.cfg")[1] == 1)
    errors = [line for line in w.log if "/ERROR]" in line or "Failed to load" in line or "Couldn't" in line]
    check(f"no server errors ({errors[:2]})", not errors)
    w.p.kill()
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
