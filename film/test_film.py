"""hw_film in the real 26.3 server engine, next to the combined pack (the build in the
"Glum Guardian Prototype" world). A flat test world, never the user's save.

    python combined/build.py               (only if the combined zip is out of date)
    python film/build.py
    python film/test_film.py [--raid]       --raid also times a normal night raid on an Ember

Every hw_film command runs as a simulated player "vi" standing near the Glum.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "testlib"))
import mc  # noqa: E402
import world as worlds  # noqa: E402

COMBINED = ROOT / "combined" / "SVMC_Hearthwood.zip"
FILM = ROOT / "film" / "hw_film.zip"
Y = worlds.Y
GX, GZ = 40.5, 40.5
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail="", show=False):
    checks[text] = bool(passed)
    if SHOW_ALL or show or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


def main():
    folder = mc.WORK / "film_pack"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SVMC_Glum1.zip").write_bytes(COMBINED.read_bytes())
    worlds.ROOT = folder
    w = worlds.World("film")
    s = w.s
    shutil.copy(FILM, s.root / "universe/w/datapacks/hw_film.zip")
    s.cmd("reload")
    s.tick(2)
    s.cmd('datapack enable "file/hw_film.zip"')
    s.tick(2)
    enabled = s.cmd("datapack list enabled")[2]
    check("hw_film is enabled next to the combined pack", any("hw_film" in m for m in enabled), enabled[0][:160])
    errors = [l for l in s.log if ("hw_film" in l and ("ERROR" in l or "Whilst" in l or "WARN" in l))]
    check("no hw_film load errors", not errors, errors[:3])

    def run(f):
        return s.cmd(f"execute as vi at vi run function hw_film:{f}")

    def tod():
        return s.cmd("time of minecraft:overworld query time")[1] % 24000

    def rule(name):
        return s.cmd(f"gamerule {name}")[1]

    def store(path):
        ok, v, m = s.cmd(f"data get storage {path}")
        return v if ok else None

    # ------------------------------------------------ normal play before filming
    s.cmd("difficulty easy")
    for c in ("gamerule advance_time true", "gamerule spawn_mobs true", "gamerule advance_weather true", "time set 53000"):
        s.cmd(c)
    gid = w.spawn(GX, GZ)
    g = w.g(gid)
    w.player("vi", GX, GZ + 6, 180)
    s.tick(40)
    before_tod = tod()
    check("setup: Glum attacks, shows bars, raids on", store("glum:config attack") == 1 and store("glum:config hud") == 1
          and store("rotcap:config night_on") == 1, "")

    # make a mess: a hurt Hearthling, a Rotcap, items on the ground
    s.cmd("execute as vi at vi run function glum:set_stage {stage:2}")
    w.wait_for(lambda: w.get(gid, "seq") == 0, 200)
    w.set(gid, health=30)
    s.cmd(f"execute positioned {GX + 10} {Y} {GZ} run function rotcap:summon/capling")
    s.cmd(f"summon minecraft:item {GX + 3} {Y} {GZ + 3} {{Item:{{id:\"minecraft:poplar_log\",count:5}}}}")
    s.tick(5)

    # ------------------------------------------------ reset
    run("reset")
    before_tod = store("hw_film:saved time.t")
    s.tick(2)
    check("reset: film mode is on", w.score("#active", "hwf") == 1)
    check("reset: time, weather cycle and mob spawns stopped",
          (rule("advance_time"), rule("spawn_mobs"), rule("advance_weather")) == (0, 0, 0))
    check("reset: Glum's hunger frozen, raids off", store("glum:config freeze") == 1 and store("rotcap:config night_on") == 0)
    check("reset: dropped items cleared", w.count("@e[type=minecraft:item]") == 0)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 200)
    s.tick(25)
    check("reset: no Rotcaps left", w.count("@e[type=minecraft:husk,tag=rc.mob]") == 0)
    check("reset: Glum is an Ember at full health, alight",
          (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "out")) == (1, 60, 0),
          (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "out")))
    fuel = w.get(gid, "fuel")
    check("reset: fuel 75% (48 of 64)", fuel == 48, fuel)
    # an Ember that has gone out also comes back
    w.set(gid, health=1)
    s.cmd("execute as vi at vi run function glum:damage {amount:5}")
    s.tick(2)
    went_out = w.get(gid, "out")
    run("reset")
    w.wait_for(lambda: w.get(gid, "seq") == 0, 200)
    check("reset: relights an Ember that went out", went_out == 1 and w.get(gid, "out") == 0 and w.get(gid, "health") == 60,
          (went_out, w.get(gid, "out"), w.get(gid, "health")))

    # ------------------------------------------------ day
    run("day")
    s.tick(5)
    check("day: time of day 11000", tod() == 11000, tod())
    check("day: bars hidden", store("glum:config hud") == 0)
    t0 = tod()
    s.tick(100)
    check("day: time stands still", tod() == t0, (t0, tod()))

    # ------------------------------------------------ shot 1: diamond, spat back
    run("shot1")
    ok, n, _ = s.cmd("clear vi minecraft:diamond 0")
    check("shot1: 4 diamonds given", n == 4, n)
    w.throw("vi", GX + 0.3, GZ + 0.6, "minecraft:diamond")
    held = w.wait_for(lambda: w.count("@e[type=minecraft:item,tag=gl.held]") == 1, 20)
    check("shot1: Glum grabs the diamond", held is not None, held)
    path = []
    for _ in range(80):
        s.tick(1)
        pos = w.data("@e[type=minecraft:item,limit=1]", "Pos")
        if pos:
            path.append([float(v.rstrip("d")) for v in pos.strip("[]").split(", ")])
    spat = w.count("@e[type=minecraft:item,tag=gl.spat]") == 1
    end = path[-1] if path else None
    check("shot1: the diamond is spat out and lands toward the player", spat and end and end[2] > GZ + 2,
          f"lands at x {end[0]:.1f} z {end[2]:.1f}, player at x {GX} z {GZ + 6}" if end else "no item")
    s.cmd("kill @e[type=minecraft:item]")

    # ------------------------------------------------ shot 2: idle held
    run("shot2")
    s.tick(10)
    check("shot2: idle face held", (w.get(gid, "force"), w.get(gid, "expr")) == (0, 0),
          (w.get(gid, "force"), w.get(gid, "expr")))

    # ------------------------------------------------ shot 3: axe
    run("shot3")
    inv = s.cmd("data get entity vi Inventory")[2][0]
    check("shot3: netherite axe with Efficiency V", "netherite_axe" in inv and '"minecraft:efficiency": 5' in inv, inv[-160:])

    # ------------------------------------------------ shot 4: shelf mushroom cheer
    run("shot4")
    ok, n, _ = s.cmd("clear vi minecraft:shelf_mushroom 0")
    check("shot4: 4 shelf mushrooms given", n == 4, n)
    check("shot4: idle hold released", w.get(gid, "force") == -1)
    w.throw("vi", GX + 0.3, GZ + 0.6, "minecraft:shelf_mushroom")
    ate = w.wait_for(lambda: w.get(gid, "seq") == 1, 20)
    joy = w.wait_for(lambda: w.get(gid, "hexpr") == 10 and w.get(gid, "seq") == 0, 80)
    check("shot4: he eats it and plays the favourite-food cheer", ate is not None and joy is not None,
          f"meal after {ate} ticks, cheer {joy} ticks later")

    # ------------------------------------------------ marks and shot 5
    w.tp("vi", GX + 6, GZ - 4)
    run("mark {n:1}")
    w.tp("vi", GX - 6, GZ - 4)
    run("mark {n:2}")
    w.tp("vi", GX, GZ + 6, 180)
    check("marks: two markers placed", w.count("@e[type=minecraft:marker,tag=hw_film.mark]") == 2)
    hp0, hits0 = w.get(gid, "health"), w.get(gid, "hits")
    run("shot5")
    s.tick(2)
    check("shot5: midnight", tod() == 18000, tod())
    n = w.count("@e[type=minecraft:husk,tag=rc.mob,tag=rc.t.sporeling]")
    check("shot5: two Sporelings rise", n == 2, n)
    near1 = w.count("@e[type=minecraft:husk,tag=rc.mob,x=46.5,y=4,z=36.5,distance=..1]")
    check("shot5: one rose on mark 1", near1 == 1, near1)
    s.tick(20 * 30)
    n = w.count("@e[type=minecraft:husk,tag=rc.mob]")
    check("shot5: still only two after 30 s (no raid fill-up)", n <= 2, n)
    hp1, hits1 = w.get(gid, "health"), w.get(gid, "hits")
    check("shot5: 30 s of two Sporelings vs a full Ember (measured)", True,
          f"health {hp0} -> {hp1}, Glum's blows {hits1 - hits0}, out={w.get(gid, 'out')}, Sporelings left {n}")

    # ------------------------------------------------ shot 6: calm, he turns
    if w.count("@e[type=minecraft:husk,tag=rc.mob]") < 2:
        s.cmd("kill @e[type=minecraft:husk,tag=rc.mob]")
        run("shot5")
        s.tick(20 * 8)
    hits_before = w.get(gid, "hits")
    run("shot6")
    s.tick(20)          # a strike already started when shot6 runs may still land in this second
    hp2, hits2 = w.get(gid, "health"), w.get(gid, "hits")
    s.tick(20 * 20)
    check("shot6: after 1 s, 20 s with Rotcaps at him: no hits either way",
          w.get(gid, "hits") == hits2 and w.get(gid, "health") >= hp2,
          f"in the first second {hits2 - hits_before} blows; then health {hp2} -> {w.get(gid, 'health')}, blows {hits2} -> {w.get(gid, 'hits')}")
    yaw0 = w.get(gid, "yaw")
    w.tp("vi", GX + 6, GZ, 90)
    s.tick(40)
    yaw1 = w.get(gid, "yaw")
    want = -900   # facing +x: Minecraft yaw -90
    check("shot6: Glum turns to the player who walked round him", abs(yaw1 - want) <= 160,
          f"yaw {yaw0 / 10} -> {yaw1 / 10}, player at yaw {want / 10}")
    run("shot6_off")
    check("shot6_off: Glum's attack back on", store("glum:config attack") == 1)

    # ------------------------------------------------ restore
    run("restore")
    s.tick(5)
    check("restore: game rules back", (rule("advance_time"), rule("spawn_mobs"), rule("advance_weather")) == (1, 1, 1))
    check("restore: time of day back", abs(tod() - before_tod) <= 10, (before_tod, tod()))
    check("restore: Glum's bars, hunger, attack and raids back",
          (store("glum:config hud"), store("glum:config freeze"), store("glum:config attack"), store("rotcap:config night_on")) == (1, 0, 1, 1))
    s.tick(25)
    check("restore: film Rotcaps gone", w.count("@e[type=minecraft:husk,tag=rc.mob]") == 0)
    check("restore: film mode off", w.score("#active", "hwf") == 0)

    # ------------------------------------------------ uninstall
    run("shot2")
    run("uninstall")
    s.tick(2)
    check("uninstall: restored first", store("glum:config freeze") == 0 and rule("advance_time") == 1)
    check("uninstall: markers and objective gone",
          w.count("@e[type=minecraft:marker,tag=hw_film.mark]") == 0 and not s.cmd("scoreboard objectives list")[2][0].count("hwf"))
    ok = s.cmd('datapack disable "file/hw_film.zip"')[0]
    check("uninstall: datapack disables", ok)

    if "--raid" in sys.argv:
        raid(w, s, gid)
    errors = [l for l in s.log if "hw_film" in l and ("ERROR" in l or "Whilst" in l)]
    check("no hw_film errors in the whole run", not errors, errors[:3])
    s.close()
    passed = sum(checks.values())
    print(f"\n{passed}/{len(checks)} passed")
    return passed == len(checks)


def raid(w, s, gid):
    """A normal raid (hw_film off) on a full Ember with the player at 6 blocks: how long until he goes out?"""
    s.cmd("kill @e[type=minecraft:husk,tag=rc.mob]")
    s.cmd("execute as vi at vi run function glum:set_stage {stage:1}")
    w.wait_for(lambda: w.get(gid, "seq") == 0, 200)
    s.cmd('function glum:freeze_hunger {on:1}')
    s.cmd("gamerule advance_time false")
    s.cmd("time set 15000")
    w.tp("vi", GX, GZ + 6, 180)
    first = None
    for sec in range(1, 301):
        s.tick(20)
        n = w.count("@e[type=minecraft:husk,tag=rc.mob]")
        if first is None and n:
            first = sec
        if w.get(gid, "out") == 1:
            check("raid (measured): a normal raid puts a full Ember out", True,
                  f"first Rotcap after {first} s, out after {sec} s, kinds: sporeling x{w.count('@e[tag=rc.t.sporeling]')}", show=True)
            return
    check("raid (measured): Ember still lit after 300 s", True, f"health {w.get(gid, 'health')}", show=True)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
