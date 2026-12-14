"""Lets the game spawn mobs naturally in a copy of a forest world and reports what appears.

    python forest/tests/engine/spawn_check.py <copy of a forest world> <pack zip name in it>

First with the pack's removal of other animals switched off, so only the biome's spawn list
decides what appears; then with the default settings. The copy is not saved.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # the project folder
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools" / "world"))
os.environ["SVMC_PACK"] = sys.argv[2]

import make_world as forest  # noqa: E402
import server  # noqa: E402

KINDS = ("sheep", "cow", "chicken", "pig", "rabbit", "fox", "wolf", "bat", "squid", "glow_squid", "horse",
         "zombie", "skeleton", "spider", "creeper", "slime", "enderman", "witch", "zombie_villager", "phantom",
         "wandering_trader", "drowned", "pillager")
FARM = ("sheep", "cow", "chicken")


def main():
    world = Path(sys.argv[1]).resolve()
    server.compile_server()
    w = server.World(world.parent, world.name)
    stable = any(line.startswith("@@LIFE") and "Stable" in line for line in w.log)
    w.join("tester")
    w.ok("attribute tester minecraft:gravity base set 0")
    w.ok("gamemode creative tester")
    w.ok(f"tp tester {forest.CX} 140 {forest.CZ}")
    w.load(forest.X1, forest.Z1, forest.X2, forest.Z2, timeout=900)
    for rule in ("spawn_mobs true", "random_tick_speed 3"):
        w.cmd(f"gamerule {rule}")
    w.cmd("kill @e[type=!minecraft:player,type=!minecraft:item_display,type=!minecraft:block_display,"
          "type=!minecraft:interaction,type=!minecraft:marker]")
    w.cmd("difficulty normal")
    results = {}
    for label, passive_off in (("biome list alone", 0), ("default settings", 1)):
        w.cmd(f'function forest:tune {{key:"passive_off",value:{passive_off}}}')
        seen = {}
        for step in range(150):                      # 30000 ticks: a day and a night, and more
            if step % 75 == 0:
                w.cmd(f"time set {1000 if step % 150 == 0 else 14000}")
            w.tick(200)
            for kind in KINDS:
                r = w.cmd(f"tag @e[type=minecraft:{kind},tag=!t.seen] add t.seen")
                if r[0] and r[1]:
                    seen[kind] = seen.get(kind, 0) + r[1]
            w.log[:] = [line for line in w.log if "/ERROR]" in line or line.startswith("@@LIFE")]
        alive = {k: r[1] for k in KINDS if (r := w.cmd(f"execute if entity @e[type=minecraft:{k}]"))[0]}
        results[label] = seen
        print(f"{label}: spawned {seen or 'nothing'}; alive at the end {alive or 'nothing'}", flush=True)
        w.cmd("kill @e[tag=t.seen]")
        w.tick(40)
    errors = [line for line in w.log if "/ERROR]" in line]
    w.p.kill()
    checks = {"opens without the experimental-world warning": stable,
              "no server errors": not errors}
    for label, seen in results.items():
        checks[f"{label}: only sheep, cows and chickens appear"] = set(seen) <= set(FARM)
    checks["farm animals do spawn naturally"] = any(sum(s.values()) for s in results.values())
    for text, passed in checks.items():
        print(("  ok    " if passed else "  FAIL  ") + text)
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
