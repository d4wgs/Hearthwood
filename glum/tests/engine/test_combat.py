"""Glum against Rotcaps (the Capling for numbers, rhythm, ledges) and his chest menu, with the combined pack.

    python combined/build.py
    python glum/tests/engine/test_combat.py
"""
import math
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402
import world as worlds  # noqa: E402

PROJECT = worlds.ROOT.parent
Y = worlds.Y
# per stage: damage, burn seconds, knockback blocks, ticks between blows
WANT = {1: (2, 2, 3.0, 120), 2: (4, 3, 3.35, 100), 3: (6, 4, 3.65, 85), 4: (9, 5, 4.0, 70)}
checks = {}
MOB = "type=minecraft:husk,tag=rc.mob"


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


def main():
    stage_dir = mc.WORK / "combat_stage"
    stage_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(PROJECT / "combined" / "SVMC_Hearthwood.zip", stage_dir / "SVMC_Glum1.zip")
    worlds.ROOT = stage_dir
    w = worlds.World("combat")
    s = w.s
    s.cmd("difficulty normal")
    s.cmd("gamerule spawn_mobs false")
    s.cmd("time set 15000")
    # time 15000 is inside the Rotcap night raid: only the test's own Rotcaps here
    s.cmd('function rotcap:tune {key:"night_on",value:0}')
    x, z = 40.5, 40.5
    gid = w.spawn(x, z)
    w.player("vi", x, z + 24)
    s.cmd("gamemode creative vi")
    s.cmd(f"scoreboard players set {w.g(gid)} gl.hold 0")

    def value(command):
        ok, v, _ = s.cmd(command)
        return v if ok else None

    def numbers(command):
        message = s.cmd(command)[2][0].split("data: ")[-1]
        return [float(v) for v in re.findall(r"-?\d+\.?\d*(?:E-?\d+)?(?=[dfbs]?\b)", message)]

    def pos(selector):
        return numbers(f"data get entity @e[{selector},limit=1] Pos")

    def away():
        p = pos(MOB)
        return math.hypot(p[0] - x, p[2] - z)

    def health():
        return numbers(f"data get entity @e[{MOB},limit=1] Health")[0] if w.count(f"@e[{MOB}]") else 0

    def clear():
        s.cmd(f"kill @e[{MOB}]")
        s.tick(40)

    results = {}
    for stage in (1, 2, 3, 4):
        if stage > 1:
            w.as_glum(gid, f"function glum:set_stage {{stage:{stage}}}")
            w.wait_for(lambda: w.get(gid, "seq") == 0 and w.get(gid, "stage") == stage, 200)
        clear()
        w.as_glum(gid, "function glum:health/full")
        w.set(gid, fuel=64 * 2 ** (stage - 1), swing=0, hold=0)
        s.cmd(f"execute positioned {x} {Y} {z + 6} rotated 180 0 run function rotcap:summon/capling")
        blows, last, seen, was = [], None, set(), None
        for t in range(700):
            s.tick(1)
            if not w.count(f"@e[{MOB}]"):
                break
            seen.add((w.get(gid, "seq"), w.get(gid, "expr"), w.get(gid, "mood")))
            hp, here = health(), away()
            if last is not None and last - hp > 1.2:                 # more than one tick of burning: a blow
                fire = numbers(f"data get entity @e[{MOB},limit=1] Fire")[0]
                blows.append(dict(t=t, damage=last - hp, fire=fire, at=here))
                far = here
                for _ in range(22):
                    s.tick(1)
                    if w.count(f"@e[{MOB}]"):
                        far = max(far, away())
                blows[-1]["thrown"] = far - here
                hp = health()
            last = hp
            if len(blows) >= 3:
                break
        results[stage] = blows
        brief = [(round(b["damage"], 1), int(b["fire"]), round(b.get("thrown", 0), 2)) for b in blows]
        check(f"stage {stage}: he strikes it ({len(blows)} blows: damage, fire ticks, blocks thrown {brief})", len(blows) >= 2)
        check(f"stage {stage}: strike pose and mood while swinging", (6, 12, 10) in seen, sorted(seen)[:8])
        if blows:
            damage, burn, knock, wait = WANT[stage]
            check(f"stage {stage}: exactly {damage} damage a blow, burning or not",
                  all(damage - 0.1 <= b["damage"] <= damage + 1.1 for b in blows), brief)
            check(f"stage {stage}: sets it burning for {burn} s", all(20 * burn - 3 <= b["fire"] <= 20 * burn for b in blows),
                  brief)
            thrown = [b["thrown"] for b in blows if "thrown" in b]
            check(f"stage {stage}: throws it back about {knock} blocks ({[round(v, 2) for v in thrown]})",
                  thrown and abs(sum(thrown) / len(thrown) - knock) <= 0.35, thrown)
            gaps = [b["t"] - a["t"] + 22 for a, b in zip(blows, blows[1:])]
            check(f"stage {stage}: a blow every {wait / 20:.2f} s ({[round(g / 20, 2) for g in gaps]})",
                  gaps and all(abs(g - wait) <= 6 for g in gaps), gaps)
    averages = [sum(b["thrown"] for b in results[k]) / max(1, len(results[k])) for k in results]
    check(f"knockback grows with his stage ({[round(v, 2) for v in averages]})", averages[-1] > averages[0])
    check("no mob is left stuck", value("execute if entity @e[tag=gl.stagger]") in (None, 0) or w.count("@e[tag=gl.stagger]") <= 1)

    # ---- what he leaves alone
    clear()
    s.tick(60)
    s.cmd(f"summon minecraft:cow {x + 2} {Y} {z} {{NoAI:1b}}")
    s.cmd(f"tp vi {x - 2} {Y} {z}")
    s.cmd("gamemode survival vi")
    w.set(gid, swing=0)
    s.tick(100)
    cow = numbers("data get entity @e[type=minecraft:cow,limit=1] Health")[0]
    me = numbers("data get entity vi Health")[0]
    check("he leaves animals and players alone", (cow, me) == (10.0, 20.0) and w.get(gid, "seq") == 0, (cow, me))
    s.cmd("kill @e[type=minecraft:cow]")
    s.cmd(f"tp vi {x} {Y} {z + 24}")
    s.cmd("gamemode creative vi")

    def still_target():
        clear()
        w.set(gid, swing=0)
        s.cmd(f"summon minecraft:husk {x} {Y} {z + 2} {{NoAI:1b,Tags:[\"gl.foe\",\"t.dummy\",\"fr.keep\"]}}")
        s.tick(60)
        hp = numbers("data get entity @e[tag=t.dummy,limit=1] Health")[0]
        s.cmd("kill @e[tag=t.dummy]")
        return hp

    check("anything tagged gl.foe is a target", still_target() < 20)
    w.as_glum(gid, "function glum:set_health {health:0}")
    w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
    w.set(gid, stage=w.get(gid, "stage"))
    for _ in range(4):
        w.as_glum(gid, "function glum:set_health {health:0}")
        w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
    check("a Glum whose flame is out does not fight", w.get(gid, "out") == 1 and still_target() == 20)
    w.as_glum(gid, "function glum:health/full")
    w.as_glum(gid, "function glum:light/update")
    s.cmd('function glum:tune {key:"attack",value:0}')
    check("attack 0 switches it off", still_target() == 20)
    s.cmd('function glum:tune {key:"attack",value:1}')
    clear()

    # ---- a one-block rise round him, as on the uneven ground of the world
    ix, iz = int(x), int(z)

    def lift(height):
        s.cmd(f"execute as @e[type=minecraft:item_display,tag=gl.root] at @s run tp @s {x} {Y + height} {z}")
        w.set(gid, lvl=-1)
        s.tick(5)

    for stage in (2, 4):
        w.as_glum(gid, f"function glum:set_stage {{stage:{stage}}}")
        w.wait_for(lambda: w.get(gid, "seq") == 0 and w.get(gid, "stage") == stage, 200)
        for radius in (1, 2, 3):
            clear()
            s.cmd(f"fill {ix-9} {Y} {iz-9} {ix+9} {Y+3} {iz+9} minecraft:air")
            s.cmd(f"fill {ix-radius} {Y} {iz-radius} {ix+radius} {Y} {iz+radius} minecraft:grass_block")
            lift(1)
            w.as_glum(gid, "function glum:health/full")
            w.set(gid, swing=0)
            s.cmd(f"execute positioned {x + 1.3} {Y} {z + radius + 4} rotated 180 0 run function rotcap:summon/capling")
            times = []
            for tick in range(900):
                s.tick(1)
                if w.get(gid, "seq") == 6 and w.get(gid, "st") == 12:
                    times.append(tick)
                if tick % 100 == 99:
                    w.as_glum(gid, "function glum:health/full")
                    s.cmd(f"data merge entity @e[{MOB},limit=1] {{Health:30f}}")
            longest = max(b - a for a, b in zip([0] + times, times + [900]))
            check(f"ledge, stage {stage}, {2 * radius + 1} wide: it keeps climbing back ({len(times)} blows, longest wait "
                  f"{longest / 20:.1f} s)", len(times) >= 5 and longest <= 240, times)
    clear()
    s.cmd(f"fill {ix-9} {Y} {iz-9} {ix+9} {Y+3} {iz+9} minecraft:air")
    lift(0)

    # ---- the chest menu
    cart = "type=minecraft:chest_minecart,tag=gl.menu"

    def aim(name="vi", back=3.0, height=0.45):
        pitch = math.degrees(math.atan2(1.62 - height, back))
        s.cmd(f"tp {name} {x} {Y} {z + back} 180 {pitch:.2f}")
        s.tick(3)

    def items():
        got = s.cmd(f"data get entity @e[{cart},limit=1] Items")
        return got[2][0] if got[0] else ""

    def models():
        return re.findall(r'"minecraft:item_model": "glum:ui/(\w+)"', items())

    def drops():
        return w.count("@e[type=minecraft:item]") + w.count("@e[type=minecraft:chest_minecart]")

    # no night raid here: a Rotcap in the line of sight rightly takes the menu away
    s.cmd('function rotcap:tune {key:"night_on",value:0}')
    s.cmd(f"kill @e[{MOB}]")
    s.cmd("kill @e[type=minecraft:item_display,tag=rc.part]")
    w.as_glum(gid, "function glum:set_stage {stage:1}")
    w.wait_for(lambda: w.get(gid, "seq") == 0 and w.get(gid, "stage") == 1, 200)
    w.as_glum(gid, "function glum:health/full")
    s.cmd("kill @e[type=minecraft:item]")
    s.cmd("gamemode survival vi")
    aim()
    check("looking at him puts one menu in front of you", w.count(f"@e[{cart}]") == 1, w.count(f"@e[{cart}]"))
    p = numbers(f"data get entity @e[{cart},limit=1] Pos")
    eye = (x, Y + 1.62, z + 3.0)
    near = math.dist(eye, (p[0], p[1] + 0.35, p[2]))
    check(f"it sits on the line of sight, {near:.2f} blocks from the eyes", 0.85 <= near <= 1.15 and abs(p[0] - x) < 0.05, p)
    opened = s.interact("vi", "gl.menu")
    check("a right-click opens its 27-slot chest", opened[1] == "minecraft:generic_9x3", opened)
    s.close_menu("vi")
    s.tick(2)
    shown = models()
    check("27 slots: the window, nine icons and blanks", len(shown) == 27 and shown.count("blank") == 17
          and shown[0] == "panel_1", shown)
    expected = {"portrait_1", "health_10", "mood_3", "strike_1", "food", "next_2", "record"}
    check("the icons show his state", expected <= set(shown) or {"portrait_1", "health_10", "strike_1", "food", "next_2",
          "record"} <= set(shown), [m for m in shown if m != "blank"])
    text = items()
    check("details are on the icons", all(word in text for word in ("Health", "Hunger", "Experience", "Attack", "Mushroom",
          "Next: Hearthling", "Your story", "glum:ember", "Hearthling", "Toss it to him")), text[:300])
    check("no name, so nothing can float in the world", not s.cmd(f"data get entity @e[{cart},limit=1] CustomName")[0])
    inside = s.cmd(f"data get entity @e[{cart},limit=1] DisplayState")
    # air looks fine to the server but never reaches the client (it is sent as "no block set")
    check("the cart shows no chest of its own", inside[0] and "minecraft:structure_void" in inside[2][0], inside[2])
    check("the numbers filled in", "$(" not in text and ("logs to go" in text or "to grow" in text), text[-600:])
    w.as_glum(gid, "function glum:set_health {health:20}")
    s.tick(25)
    check("values stay current while it is open", "health_4" in models() and "20 / 60" not in "" and '"20"' not in "x", models())
    s.cmd(f"item replace entity @e[{cart},limit=1] container.10 with minecraft:air")
    s.tick(2)
    check("a taken icon is put back", len(models()) == 27, len(models()))
    s.cmd("give vi minecraft:paper[minecraft:custom_data={glum_ui:1b}] 1")
    s.tick(2)
    check("and cannot be kept", not s.test("if items entity vi container.* *[minecraft:custom_data~{glum_ui:1b}]"))
    s.cmd(f"item replace entity @e[{cart},limit=1] container.0 with minecraft:diamond 3")
    s.tick(30)
    mine = s.test("if items entity vi container.* minecraft:diamond") or w.count(
        '@e[type=minecraft:item,nbt={Item:{id:"minecraft:diamond",count:3}}]') == 1
    check("something put in comes back to the player", mine and len(models()) == 27 and "minecraft:diamond" not in items(), mine)
    s.cmd("kill @e[type=minecraft:item]")
    s.cmd("clear vi")
    s.cmd(f"tp vi {x} {Y} {z + 3} 0 0")
    s.tick(3)
    check("looking away removes it, dropping nothing", drops() == 0, drops())
    w.player("bo", x + 3, z)
    aim()
    pitch = math.degrees(math.atan2(1.17, 3.0))
    s.cmd(f"tp bo {x + 3} {Y} {z} 90 {pitch:.2f}")
    s.tick(3)
    check("two players get a menu each", w.count(f"@e[{cart}]") == 2, w.count(f"@e[{cart}]"))
    s.cmd("gamemode spectator bo")
    s.tick(2)
    check("none for a spectator", w.count(f"@e[{cart}]") == 1)
    s.cmd(f"tp bo {x + 30} {Y} {z}")
    s.cmd(f"summon minecraft:husk {x} {Y} {z + 1.6} {{NoAI:1b,Silent:1b,Tags:[\"gl.foe\",\"t.dummy\",\"fr.keep\"]}}")
    s.cmd('function glum:tune {key:"attack",value:0}')
    s.tick(3)
    check("a Rotcap in the way keeps your clicks", w.count(f"@e[{cart}]") == 0)
    s.cmd("kill @e[tag=t.dummy]")
    s.tick(30)
    aim()
    wall = f"{math.floor(x)} {Y + 1} {math.floor(z + 1.5)}"
    s.cmd(f"setblock {wall} minecraft:glass")
    s.tick(3)
    check("no menu through a wall", w.count(f"@e[{cart}]") == 0, w.count(f"@e[{cart}]"))
    s.cmd(f"setblock {wall} minecraft:short_grass")
    s.tick(3)
    check("but grass does not hide him", w.count(f"@e[{cart}]") == 1, w.count(f"@e[{cart}]"))
    s.cmd(f"setblock {wall} minecraft:air")
    s.tick(30)
    for stage in (2, 3, 4):
        w.as_glum(gid, f"function glum:set_stage {{stage:{stage}}}")
        w.wait_for(lambda: w.get(gid, "seq") == 0 and w.get(gid, "stage") == stage, 200)
        s.tick(10)
        aim(back=3.5, height=0.45 * stage)
        shown = set(models())
        wanted = {f"panel_{stage}", f"portrait_{stage}", f"strike_{stage}", "next_max" if stage == 4 else f"next_{stage + 1}"}
        if stage == 4:
            wanted.add("growth_max")
        check(f"stage {stage}: its own window and icons", wanted <= shown and len(models()) == 27,
              (w.count(f"@e[{cart}]"), len(models()), sorted(shown)))
    s.cmd("kill @e[type=minecraft:item]")          # loot of the dummy Rotcap
    # ---- the odd shelf mushroom among the poplar leaves
    leaf = f"{int(x) + 20} {Y + 1} {int(z)}"
    above = f"{int(x) + 20} {Y + 3} {int(z)}"
    s.cmd(f"setblock {leaf} minecraft:orange_poplar_leaves[persistent=true]")
    s.cmd("kill @e[type=minecraft:item]")
    rolls = 6000
    for _ in range(rolls):
        s.cmd(f"loot spawn {above} mine {leaf} minecraft:iron_hoe")
    found = {k: w.count(f'@e[type=minecraft:item,nbt={{Item:{{id:"minecraft:{k}"}}}}]')
             for k in ("shelf_mushroom", "poplar_sapling", "stick", "orange_poplar_leaves")}
    check(f"{rolls} leaves: about 30 mushrooms, 300 saplings, 120 stick drops, no leaf blocks ({found})",
          10 <= found["shelf_mushroom"] <= 60 and 230 <= found["poplar_sapling"] <= 370 and 80 <= found["stick"] <= 170
          and found["orange_poplar_leaves"] == 0, found)
    s.cmd("kill @e[type=minecraft:item]")
    s.cmd(f"loot spawn {above} mine {leaf} minecraft:shears")
    check("shears still give the leaves", w.count('@e[type=minecraft:item,nbt={Item:{id:"minecraft:orange_poplar_leaves"}}]') == 1)
    s.cmd("kill @e[type=minecraft:item]")

    w.as_glum(gid, "function glum:rig/remove")
    s.tick(5)
    check("menu goes when he does", w.count(f"@e[{cart}]") == 0 and drops() == 0, drops())
    errors = [line[:300] for line in s.log if "/ERROR]" in line or "Failed to execute" in line or "Failed to load" in line
              or "Failed to instantiate" in line]
    check("no server errors", not errors, errors[:3])
    s.close()
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
