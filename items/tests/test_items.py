"""Crafts the custom items in the 26.3 server engine, times the axe on a poplar, fights with
the Poison Dagger and counts what Rotcaps drop.

    python items/tests/test_items.py          (everything)
    python items/tests/test_items.py bench    (only the sneak-click crafting at a table)
    python items/tests/test_items.py domino   (only the upgrade stats and the Domino enchantment)

Uses the combined datapack. Crafting is done by a crafter block, which runs the same recipes
as a crafting table.
"""
import json
import math
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "testlib"))
sys.path.insert(0, str(ROOT / "forest" / "tests" / "engine"))

import mc  # noqa: E402
import test_logic as forest  # noqa: E402

Y = forest.Y
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"  [{detail}]" if detail and not passed else ""), flush=True)


def poison(w, craft, message):
    """the Poison Ball, the Poison Dagger, its venom and the Rotcaps' drops"""
    sys.path.insert(0, str(ROOT / "items"))
    import build as items

    s = w.s
    book, sword = "minecraft:command_block_minecart", "minecraft:wooden_sword"
    s.cmd("difficulty normal")
    x, z = w.spot()
    s.cmd("kill @e[type=minecraft:item]")

    def number(command):
        found = re.findall(r"-?[0-9.]+(?=[fds]?$)", message(command))
        return float(found[-1]) if found else None

    # ---- the ball, from its loot table
    s.cmd("kill @e[type=minecraft:item]")
    for _ in range(200):
        if s.cmd(f"loot spawn {x} {Y + 1} {z} loot svmc:drops/mother_rot")[1]:
            break
    ball = message("data get entity @e[type=minecraft:item,limit=1] Item")
    check("a Mother Rot's drop is 4 named Poison Balls",
          book in ball and "count: 4" in ball and "svmc:poison_ball" in ball and "Poison Ball" in ball)

    # ---- chances and counts
    for kind, (chance, count) in items.DROPS.items():
        tries, hits = 1000, 0
        for _ in range(tries):
            hits += bool(s.cmd(f"loot spawn {x} {Y + 1} {z} loot svmc:drops/{kind}")[1])
        s.cmd("kill @e[type=minecraft:item]")
        s.cmd(f"loot replace block {x} {Y} {z} container.0 loot minecraft:empty")
        check(f"{kind}: drops {hits / tries:.1%} of the time, wanted {chance:.0%}", abs(hits / tries - chance) < 0.05)

    # ---- the recipe
    w.player("smith")
    s.cmd("gamemode survival smith")
    s.cmd("kill @e[type=minecraft:item]")
    for _ in range(200):
        if s.cmd(f"loot spawn {x} {Y + 1} {z} loot svmc:drops/sporeling")[1]:
            break
    s.cmd("item replace entity smith inventory.0 from entity @e[type=minecraft:item,limit=1] contents")
    real_ball = f'{book}[' + ",".join(
        (f"{k}" if k.startswith("!") else f"{k}={json.dumps(v)}") for k, v in items.ball_components().items()) + "]"
    got = craft({1: real_ball, 3: real_ball, 4: sword, 5: real_ball, 7: real_ball})
    check("4 Poison Balls around a wooden sword make the Poison Dagger",
          sword in got and "svmc:poison_dagger" in got and "svmc:venom" in got and '"minecraft:max_damage": 100' in got)
    s.cmd("item replace entity smith weapon.mainhand from entity @e[type=minecraft:item,limit=1] contents")
    s.tick(25)
    check("it deals 5 attack damage", abs(number("attribute smith minecraft:attack_damage get") - 5) < 1e-6)
    slime = "minecraft:slime_ball"
    got = craft({1: slime, 3: slime, 4: sword, 5: slime, 7: slime})
    check("slime balls do not make it", "poison_dagger" not in got)

    # ---- right-clicking a ball must not use it up
    s.cmd("item replace entity smith weapon.offhand with minecraft:air")
    s.cmd(f"item replace entity smith hotbar.1 with {real_ball} 5")
    w.player("holder")
    s.cmd("gamemode survival holder")
    s.cmd(f"item replace entity holder weapon.mainhand with {real_ball} 5")
    s.use_air("holder")
    s.tick(2)
    s.use("holder", *(x + 3, Y - 1, z))
    s.tick(2)
    held = message("data get entity holder SelectedItem")
    check(f"right-clicking keeps all 5 balls", "count: 5" in held and "poison_ball" in held)

    check("holding a ball puts the dagger in the recipe book",
          s.test("if entity @a[name=smith,advancements={svmc:poison_dagger_recipe=true}]"))

    # ---- the venom
    def hit(target_tag):
        s.cmd(f"execute at @e[tag={target_tag},limit=1] run tp smith ~1.5 ~ ~ 90 10")
        s.tick(25)
        before = number(f"data get entity @e[tag={target_tag},limit=1] Health")
        s.attack("smith", target_tag)
        s.tick(1)
        return before, number(f"data get entity @e[tag={target_tag},limit=1] Health")

    s.cmd(f"execute positioned {x + 8} {Y} {z + 8} run function rotcap:summon/shelfback")
    s.tick(5)
    s.cmd("tag @e[type=minecraft:husk,tag=rc.mob,limit=1] add victim")
    check("the game's own poison does nothing to a Rotcap",
          not s.cmd("effect give @e[tag=victim,limit=1] minecraft:poison 2 0")[0])
    before, after = hit("victim")
    effects = message("data get entity @e[tag=victim,limit=1] active_effects")
    check(f"a hit lands ({before} -> {after})", after < before - 2)
    check("the Rotcap is slowed", "minecraft:slowness" in effects)
    check("and poisoned by the pack", s.test("if entity @e[tag=victim,tag=svmc.poisoned]"))
    s.tick(85)
    check("still poisoned and slowed after 4 s", s.test("if entity @e[tag=victim,tag=svmc.poisoned]")
          and "slowness" in message("data get entity @e[tag=victim,limit=1] active_effects"))
    s.tick(25)
    later = number("data get entity @e[tag=victim,limit=1] Health")
    poisoned = after - later
    check(f"the poison takes a heart and a half over 5 s ({after} -> {later})", abs(poisoned - 3) < 0.01)
    check("then it ends", not s.test("if entity @e[tag=victim,tag=svmc.poisoned]")
          and "slowness" not in message("data get entity @e[tag=victim,limit=1] active_effects"))
    worn = message("data get entity smith SelectedItem")
    check("one hit costs one durability", '"minecraft:damage": 1' in worn)

    s.cmd("kill @e[type=minecraft:husk]")
    s.cmd(f"summon minecraft:pig {x + 8} {Y} {z + 8} {{Tags:[\"pig\",\"fr.keep\"],NoAI:1b}}")
    s.tick(5)
    before, after = hit("pig")
    check(f"a hit lands on a pig ({before} -> {after})", after < before)
    effects = message("data get entity @e[tag=pig,limit=1] active_effects")
    check("a living animal gets the game's poison and slowness, not the pack's count",
          "minecraft:poison" in effects and "minecraft:slowness" in effects
          and not s.test("if entity @e[tag=pig,tag=svmc.poisoned]"))

    now = number("data get entity @e[tag=pig,limit=1] Health")
    s.tick(115)
    later = number("data get entity @e[tag=pig,limit=1] Health")
    check(f"the game's own poison takes as much from the pig ({now} -> {later})", abs(now - later - poisoned) < 0.01)

    s.cmd(f"item replace entity smith weapon.mainhand with {sword}")
    s.cmd(f"summon minecraft:husk {x + 8} {Y} {z - 8} {{Tags:[\"plain\",\"fr.keep\"],NoAI:1b}}")
    s.tick(5)
    before, after = hit("plain")
    check(f"a plain wooden sword lands too ({before} -> {after})", after < before)
    check("a plain wooden sword has no venom", not s.test("if entity @e[tag=plain,tag=svmc.poisoned]")
          and "slowness" not in message("data get entity @e[tag=plain,limit=1] active_effects"))

    # ---- real Rotcaps: killed ones drop, ones withering at dawn do not
    s.cmd("kill @e[type=minecraft:husk]")
    s.cmd("tp smith 0 200 0")
    s.cmd("tp holder 0 200 0")

    def balls():
        return s.test("if entity @e[type=minecraft:item,nbt={Item:{id:'minecraft:command_block_minecart'}}]")

    def twelve(how):
        s.tick(60)
        s.cmd("kill @e[type=minecraft:item]")
        for i in range(12):
            s.cmd(f"execute positioned {x + 8} {Y} {z - 8} run function rotcap:summon/mother_rot")
        s.tick(5)
        how()
        s.tick(40)
        return balls()

    s.cmd("time set 18000")
    s.cmd("function rotcap:tune {key:\"night_on\",value:0}")
    check("a killed Mother Rot drops balls (12 tries)", twelve(lambda: s.cmd("kill @e[type=minecraft:husk,tag=rc.mob]")))

    def dawn():
        s.cmd("time set 1000")

    check("Rotcaps withering at dawn drop nothing (12 of them)",
          not twelve(dawn) and not s.test("if entity @e[type=minecraft:husk,tag=rc.mob]"))

    # ---- the recording command: a Sporeling at the edge, sure to drop one ball
    s.cmd("time set 6000")
    s.cmd("kill @e[type=minecraft:husk]")
    s.tick(40)
    # Hearth's auto-pickup would carry the ball off to a player before it can be read
    s.cmd("function hearth:tune {key:\"pickup_range\",value:0}")
    gx, gz = w.spot()
    s.cmd(f"execute positioned {gx} {Y} {gz} run function glum:rig/spawn")
    s.tick(5)
    drops = []
    for _ in range(6):
        s.cmd("kill @e[type=minecraft:item]")
        s.cmd(f"execute positioned {gx} {Y} {gz} run function svmc:film/sporeling")
        s.tick(2)
        far = s.test(f"positioned {gx} {Y} {gz} if entity @e[type=minecraft:husk,tag=rc.mob,distance=11..21]")
        s.cmd("kill @e[type=minecraft:husk,tag=rc.mob]")
        s.tick(40)
        drops.append((far, message("data get entity @e[type=minecraft:item,limit=1] Item")))
    check("the recording command raises a Rotcap far from Glum", all(f for f, _ in drops))
    check("and it always drops exactly 1 Poison Ball (6 of 6)",
          all("svmc:poison_ball" in m and "count: 1" in m for _, m in drops))



def bench(w, message):
    """sneak-right-click a crafting table: the axe upgrades, the SVMC wooden axe, the Poison Dagger"""
    sys.path.insert(0, str(ROOT / "items"))
    import build as items

    s = w.s
    bx, bz = w.spot()
    s.cmd(f"fill {bx - 2} {Y} {bz - 3} {bx + 2} {Y + 3} {bz + 2} minecraft:air")
    s.cmd(f"setblock {bx} {Y} {bz} minecraft:crafting_table")
    w.player("carpenter", tool=None)
    # a sneaking player's eyes are 1.27 up; look at the middle of the table from 2 blocks off
    pitch = math.degrees(math.atan2(1.27 - 0.5, 2.0))
    s.cmd(f"tp carpenter {bx + 0.5} {Y} {bz - 1.5} 0 {pitch:.2f}")
    box = "@e[type=minecraft:interaction,tag=svmc.bench]"
    base = f'minecraft:wooden_axe[minecraft:item_model="{items.BASE_AXE_MODEL}"]'

    def hold(item):
        s.cmd(f"item replace entity carpenter weapon.mainhand with {item}")

    def count(what):
        return s.cmd(f"clear carpenter {what} 0")[1]

    def held():
        return message("data get entity carpenter SelectedItem")

    def click():
        s.tick(3)
        clicked = s.interact("carpenter", "svmc.bench")[0]
        s.tick(1)
        return clicked

    def tier(n):
        return s.test(f"if items entity carpenter weapon.mainhand minecraft:wooden_axe"
                      f"[minecraft:custom_data~{{svmc_axe:{n}}},minecraft:item_model=\"svmc:axe_upgrade_{n}\"]")

    hold(base)
    s.tick(3)
    check("standing (not sneaking) at a table makes no click box", not s.test(f"if entity {box}"))
    s.sneak("carpenter", True)
    hold("minecraft:wooden_axe")
    s.cmd("give carpenter minecraft:oak_log 64")
    s.tick(3)
    check("sneaking with a wooden axe, looking at the table: one click box over it",
          s.cmd(f"execute if entity {box}")[1] == 1 and s.test(
              f"positioned {bx + 0.5} {Y} {bz + 0.5} if entity @e[type=minecraft:interaction,tag=svmc.bench,distance=..0.05]"))
    check("the click lands on the box", click())
    check("a vanilla wooden axe is not upgraded, its 64 logs stay",
          not s.test("if items entity carpenter weapon.mainhand *[minecraft:custom_data]") and count("#minecraft:logs") == 64)
    # someone else, not sneaking, clicks the box the carpenter keeps alive: no craft for them
    w.player("visitor", tool=None)
    s.cmd(f"tp visitor {bx + 0.5} {Y} {bz - 1.5} 0 {pitch:.2f}")
    s.cmd("item replace entity visitor weapon.mainhand with minecraft:stick")
    s.tick(2)
    s.interact("visitor", "svmc.bench")
    s.tick(1)
    check("a player who is not sneaking crafts nothing on someone else's box",
          s.test("if items entity visitor weapon.mainhand minecraft:stick")
          and not s.test("if items entity visitor container.* minecraft:wooden_axe"))
    s.cmd(f"tp visitor {bx + 30} {Y} {bz}")

    # the SVMC axe, worn and enchanted, with one log too few
    s.cmd("clear carpenter #minecraft:logs")
    hold(base[:-1] + ',minecraft:damage=10,minecraft:enchantments={"minecraft:efficiency":1}]')
    s.cmd("give carpenter minecraft:oak_log 40")
    s.cmd("give carpenter minecraft:poplar_log 23")
    click()
    check("63 logs are too few for Upgrade 1, and none are taken", not tier(1) and count("#minecraft:logs") == 63)
    s.cmd("give carpenter minecraft:birch_log 1")
    click()
    got = held()
    check("64 mixed logs make Upgrade 1 and are all taken", tier(1) and count("#minecraft:logs") == 0)
    check("it keeps its wear and enchantments", '"minecraft:damage": 10' in got and "minecraft:efficiency" in got)
    check("still a wooden axe, still enchantable",
          'id: "minecraft:wooden_axe"' in got and s.test("if items entity carpenter weapon.mainhand *[minecraft:enchantable]"))
    s.cmd("item replace entity carpenter hotbar.6 from entity carpenter weapon.mainhand")

    for n in sorted(items.AXE_TIERS)[1:]:
        need = 4 * items.AXE_TIERS[n]["logs_per_arm"]
        s.cmd(f"give carpenter minecraft:spruce_log {need - 1}")
        click()
        check(f"{need - 1} logs are too few for Upgrade {n}", tier(n - 1) and count("#minecraft:logs") == need - 1)
        s.cmd("give carpenter minecraft:spruce_log 1")
        click()
        check(f"{need} logs make Upgrade {n} from Upgrade {n - 1}", tier(n) and count("#minecraft:logs") == 0)
        s.cmd(f"item replace entity carpenter hotbar.{5 + n} from entity carpenter weapon.mainhand")
    top = max(items.AXE_TIERS)
    s.cmd("give carpenter minecraft:oak_log 256")
    click()
    check(f"Upgrade {top} goes no further and keeps the logs", tier(top) and count("#minecraft:logs") == 256)

    # the same chopping speed as the plain wooden axe
    s.cmd(f"setblock {bx + 2} {Y} {bz} minecraft:oak_log")
    upgraded = s.progress("carpenter", bx + 2, Y, bz)
    # the upgraded axe still carries the Efficiency I it was given before Upgrade 1
    hold('minecraft:wooden_axe[minecraft:enchantments={"minecraft:efficiency":1}]')
    s.tick(2)
    plain = s.progress("carpenter", bx + 2, Y, bz)
    check(f"Upgrade {top} breaks a log outside the forest as fast as a wooden axe ({upgraded:.4f} vs {plain:.4f})",
          abs(upgraded - plain) < 1e-9)

    # the SVMC wooden axe from sticks and planks
    s.cmd("clear carpenter #minecraft:logs")
    hold("minecraft:stick")
    s.cmd("give carpenter minecraft:stick 1")
    s.cmd("give carpenter minecraft:oak_planks 2")
    click()
    check("2 planks are too few for the SVMC wooden axe",
          count("minecraft:stick") == 2 and count("#minecraft:planks") == 2 and not count(base))
    s.cmd("give carpenter minecraft:poplar_planks 1")
    click()
    check("a stick in hand + 3 planks + 2 sticks make the SVMC wooden axe",
          count(base) == 1 and count("minecraft:stick") == 0 and count("#minecraft:planks") == 0)
    check("it lands in the empty hand", s.test(f"if items entity carpenter weapon.mainhand {base}"))
    s.cmd("give carpenter minecraft:oak_log 64")
    click()
    check("that axe upgrades too", tier(1))
    s.cmd("item replace entity carpenter hotbar.5 with " + base)

    # the Poison Dagger
    real_ball = f'{items.BALL_ITEM}[' + ",".join(
        (f"{k}" if k.startswith("!") else f"{k}={json.dumps(v)}") for k, v in items.ball_components().items()) + "]"
    hold("minecraft:wooden_sword")
    s.cmd(f"give carpenter {real_ball} 3")
    s.cmd(f"give carpenter {items.BALL_ITEM} 5")
    click()
    check("3 Poison Balls (and 5 plain minecarts) do not make the dagger",
          "poison_dagger" not in held() and count(items.BALL_ITEM) == 8)
    s.cmd(f"give carpenter {real_ball} 1")
    click()
    got = held()
    check("a wooden sword in hand + 4 Poison Balls make the Poison Dagger",
          "svmc:poison_dagger" in got and "svmc:venom" in got and '"minecraft:max_damage": 100' in got
          and count(real_ball) == 0 and count(items.BALL_ITEM) == 5)

    # an enchantment made later reaches every tier through the tag (svmc_test:probe exists only here)
    for slot, label in ((5, "the SVMC axe"), *((5 + n, f"Upgrade {n}") for n in items.AXE_TIERS)):
        s.cmd(f"item replace entity carpenter weapon.mainhand from entity carpenter hotbar.{slot}")
        check(f"an enchantment on #svmc:upgrade_axes goes on {label}", s.cmd("enchant carpenter svmc_test:probe")[0])

    s.sneak("carpenter", False)
    s.tick(3)
    check("no click box once the player stands up", not s.test(f"if entity {box}"))


def domino(w, message):
    """the upgrades' boosts (forest log speed, durability) and the Domino enchantment"""
    sys.path.insert(0, str(ROOT / "items"))
    import build as items

    s = w.s
    base = f'minecraft:wooden_axe[minecraft:item_model="{items.BASE_AXE_MODEL}"]'
    w.player("lumber", tool=None)
    w.demo(0)
    w.tune(wear_per_log=1, timber_fall=1, domino_radius=6, domino_delay=12)

    def hold(item):
        s.cmd(f"item replace entity lumber weapon.mainhand with {item}")

    def make(n, damage=0):
        """the SVMC axe taken to upgrade n the way the crafting table does it"""
        hold(base)
        for k in range(1, n + 1):
            s.cmd(f"item modify entity lumber weapon.mainhand svmc:axe/upgrade_{k}")
        if damage:
            s.cmd('item modify entity lumber weapon.mainhand '
                  f'{{type:"minecraft:set_components",components:{{"minecraft:damage":{damage}}}}}')

    def damage():
        ok, v, _ = s.cmd('data get entity lumber SelectedItem.components."minecraft:damage"')
        return v if ok else 0

    def domino_level(n):
        return s.test('if items entity lumber weapon.mainhand '
                      f'*[minecraft:enchantments~[{{enchantments:"svmc:domino",levels:{n}}}]]')

    # ---- stats on the item
    for n, top in ((1, 65), (2, 71), (3, 77)):
        make(n)
        got = message("data get entity lumber SelectedItem")
        check(f"Upgrade {n}: durability {top}, Domino {n}, still custom_data svmc_axe:{n}",
              f'"minecraft:max_damage": {top}' in got and domino_level(n)
              and s.test(f"if items entity lumber weapon.mainhand minecraft:wooden_axe[minecraft:custom_data~{{svmc_axe:{n}}}]"))
    hold(base)
    check("the SVMC axe has no Domino and the vanilla durability",
          not domino_level(1) and "max_damage" not in message("data get entity lumber SelectedItem"))
    check("/enchant puts Domino II on the SVMC axe (through #svmc:upgrade_axes)",
          s.cmd("enchant lumber svmc:domino 2")[0] and domino_level(2))
    hold("minecraft:stone_axe")
    check("/enchant refuses Domino on a stone axe", not s.cmd("enchant lumber svmc:domino 1")[0])
    with zipfile.ZipFile(ROOT / "combined" / "SVMC_Hearthwood.zip") as z:
        spec = json.loads(z.read("data/svmc/enchantment/domino.json"))
        table = [n for n in z.namelist() if n.startswith("data/minecraft/tags/enchantment/")
                 and "svmc:domino" in z.read(n).decode()]
    check("the enchanting table never offers Domino (no primary_items, in no vanilla enchantment tag)",
          "primary_items" not in spec and spec["max_level"] == 3 and not table, f"{table}")

    # ---- break speed on a forest tree, bottom log and one higher up
    x, z = w.tree()
    hold(base)
    check("aiming at a poplar's bottom log", w.aim_any("lumber", x, z))
    plain = s.progress("lumber", x, Y, z)
    hold("minecraft:wooden_axe")
    s.tick(2)
    vanilla = s.progress("lumber", x, Y, z)
    check(f"bottom log: the SVMC axe and a vanilla wooden axe are unchanged ({plain:.5f} vs {vanilla:.5f})",
          abs(plain - vanilla) < 1e-9)
    for n in (1, 2, 3):
        make(n)
        s.tick(2)
        got = s.progress("lumber", x, Y, z)
        check(f"bottom log: Upgrade {n} breaks {10 * n}% faster ({got / plain:.3f}x)",
              abs(got / plain - (1 + 0.1 * n)) < 0.015)
    w.aim_close("lumber", x, z, 2)
    hold(base)
    s.tick(2)
    plain = s.progress("lumber", x, Y + 2, z)
    make(3)
    s.tick(2)
    got = s.progress("lumber", x, Y + 2, z)
    check(f"a log higher up: Upgrade 3 breaks 30% faster ({got / plain:.3f}x)", abs(got / plain - 1.3) < 0.015)
    w.clean()

    # ---- wear ends at each axe's own durability
    for n, top in ((0, 59), (1, 65), (2, 71), (3, 77)):
        for start, survives in ((top - 6, True), (top - 4, False)):
            make(n, start)
            s.cmd("scoreboard players set lumber fr.n 5")
            s.cmd("execute as lumber at lumber run function forest:chop/wear")
            s.tick(1)
            kept = s.test("if items entity lumber weapon.mainhand minecraft:wooden_axe")
            label = "the SVMC axe" if not n else f"Upgrade {n}"
            if survives:
                check(f"wear: {label} at {start} + 4 = {top - 2} still holds", kept and damage() == top - 2, f"{damage()}")
            else:
                check(f"wear: {label} breaks at exactly {top}", not kept)

    # ---- chains: a row of trees 4 blocks apart, the end one cut by hand
    def row(count, gap=4):
        cx, cz = w.spot()
        xs = [cx - gap * (count - 1) // 2 + gap * i for i in range(count)]
        for tx in xs:
            w.tree(at=(tx, cz))
        return xs, cz

    def records(xs, cz):
        return w.entities(f"@e[type=minecraft:marker,tag=fr.tree,x={xs[0] - 1},y={Y - 1},z={cz - 1},"
                          f"dx={xs[-1] - xs[0] + 2},dy=3,dz=2]")

    def logs_of(tx, cz):
        assert w.aim_any("lumber", tx, cz), f"could not aim at the tree at {tx} {cz}"
        return w.score("lumber", "fr.n")

    def cut(xs, cz):
        assert w.aim_any("lumber", xs[0], cz), "could not aim at the first tree"
        n = w.score("lumber", "fr.n")
        w.fell("lumber", xs[0], cz)
        w.park("lumber")
        for _ in range(40):
            if not w.entities("@e[type=minecraft:marker,tag=fr.domino]"):
                break
            s.tick(5)
        s.tick(35)
        return n

    def standing(xs, cz):
        return [tx for tx in xs if w.block(tx, Y, cz, "minecraft:poplar_log")]

    # Upgrade 1 and wear: two trees fall, each costs what cutting it does (1 per log that comes
    # down: a branch both trunks reach is counted by the one that falls first); the third stays
    xs, cz = row(3)
    before = w.count(xs[1], cz, "minecraft:poplar_log", r=9)
    make(1)
    cut(xs, cz)
    check(f"Upgrade 1 (Domino I): 2 trees fall, the third stays ({records(xs, cz)} records)",
          records(xs, cz) == 2 and standing(xs, cz) == [xs[2]], f"standing {standing(xs, cz)}")
    gone = before - w.count(xs[1], cz, "minecraft:poplar_log", r=9)
    check(f"wear: the domino tree costs what cutting it would (1 per log, {gone} logs came down)",
          gone > 0 and damage() == gone, f"damage {damage()}")
    w.clean()

    # Upgrade 2 and drops: 3 of 5 trees fall, every log comes down as an item
    xs, cz = row(5)
    mid = (xs[0] + xs[-1]) // 2
    before = w.count(mid, cz, "minecraft:poplar_log", r=11)
    make(2)
    cut(xs, cz)
    s.tick(10)
    fallen = before - w.count(mid, cz, "minecraft:poplar_log", r=11)
    dropped = w.item_total(mid, cz)
    check(f"Upgrade 2 (Domino II): 3 trees fall, 2 stay ({records(xs, cz)} records)",
          records(xs, cz) == 3 and standing(xs, cz) == xs[3:], f"standing {standing(xs, cz)}")
    check(f"drops: every felled log is an item on the ground ({dropped} items, {fallen} logs gone)",
          fallen > 0 and dropped == fallen)
    stacks = w.entities(f"@e[type=minecraft:item,x={mid},y={Y},z={cz},distance=..24]")
    ready = w.entities(f"@e[type=minecraft:item,x={mid},y={Y},z={cz},distance=..24,nbt={{PickupDelay:0s}}]")
    check(f"drops: every stack can be picked up ({ready} of {stacks})", stacks >= 3 and ready == stacks)
    w.clean()

    # Upgrade 3 in demo mode: 4 of 5 fall, each gets its sapling and grows back
    w.demo(1)
    xs, cz = row(5)
    make(3)
    cut(xs, cz)
    felled = xs[:4]
    check(f"Upgrade 3 (Domino III): 4 trees fall, 1 stays ({records(xs, cz)} records)",
          records(xs, cz) == 4 and standing(xs, cz) == xs[4:], f"standing {standing(xs, cz)}")
    check("every felled tree was handed to the tree_felled hook (each one toppled with its own record)",
          all(w.entities(w.marker(tx, cz)) == 1 for tx in felled))
    sapling = {tx: False for tx in felled}
    for _ in range(300):
        s.tick(2)
        for tx in felled:
            if w.stage(tx, cz) == 2 and w.entities(f"@e[type=minecraft:block_display,tag=fr.sapling,x={tx},y={Y},z={cz},distance=..1.5]") == 1:
                sapling[tx] = True
        if all(sapling.values()) and not any(w.entities(w.marker(tx, cz)) for tx in felled):
            break
    s.tick(5)
    check("saplings: each domino tree had its sapling on its own spot", all(sapling.values()), f"{sapling}")
    back = [tx for tx in felled if w.block(tx, Y, cz, "#forest:logs") and not w.entities(w.marker(tx, cz))]
    check("regrowth: every felled tree is back, records gone", back == felled, f"back {back}")
    w.demo(0)
    w.clean()

    # the axe breaks partway: the tree that breaks it still falls, the chain stops
    xs, cz = row(3)
    n1 = logs_of(xs[0], cz)
    make(3, 77 - min(n1, 30) - 1)
    cut(xs, cz)
    check(f"wear: the axe breaks on the second tree and the chain stops ({records(xs, cz)} records)",
          records(xs, cz) == 2 and standing(xs, cz) == [xs[2]]
          and not s.test("if items entity lumber weapon.mainhand *"), f"standing {standing(xs, cz)}")
    w.clean()

    # player-built logs: a bare pillar and one dressed in placed leaves stay
    cx, cz = w.spot()
    w.tree(at=(cx - 4, cz))
    s.cmd(f"fill {cx} {Y} {cz} {cx} {Y + 5} {cz} minecraft:poplar_log")
    s.cmd(f"fill {cx - 4} {Y} {cz + 4} {cx - 4} {Y + 5} {cz + 4} minecraft:poplar_log")
    # the real tree's own leaves must not touch the pillars (that would make them look natural);
    # the forest looks for them up to 15 above the base, and a big poplar hangs over 4 blocks out
    for px, pz in ((cx, cz), (cx - 4, cz + 4)):
        s.cmd(f"fill {px - 1} {Y} {pz - 1} {px + 1} {Y + 16} {pz + 1} minecraft:air replace #forest:natural_leaves")
    s.cmd(f"fill {cx - 5} {Y + 3} {cz + 3} {cx - 3} {Y + 6} {cz + 5} minecraft:orange_poplar_leaves[persistent=true] keep")
    make(3)
    cut([cx - 4, cx], cz)
    pillars = w.count(cx, cz, "minecraft:poplar_log", r=0) + w.count(cx - 4, cz + 4, "minecraft:poplar_log", r=0)
    check(f"player-built logs are left alone ({pillars} of 12 logs, "
          f"{w.entities('@e[type=minecraft:marker,tag=fr.tree]')} records)",
          pillars == 12 and w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 1)
    w.clean()

    # a clearing zone: the tree next to it is not toppled
    xs, cz = row(2)
    s.cmd(f"data modify storage forest:config zones set value [{{x:{xs[1]},z:{cz},r:1}}]")
    make(3)
    cut(xs, cz)
    check(f"a tree in a clearing zone stays ({records(xs, cz)} records)",
          records(xs, cz) == 1 and standing(xs, cz) == [xs[1]])
    s.cmd("data modify storage forest:config zones set value []")
    w.clean()

    # no Domino, no chain
    xs, cz = row(2)
    hold(base)
    cut(xs, cz)
    check("the SVMC axe without Domino fells one tree", records(xs, cz) == 1 and standing(xs, cz) == [xs[1]])
    w.clean()
    check("no chain is left running", not w.entities("@e[type=minecraft:marker,tag=fr.domino]"))


def finish(s):
    errors = [line for line in s.log if "/ERROR]" in line or "Failed to load" in line or "Parsing error" in line
              or "Couldn't parse" in line]
    check(f"no server errors ({errors[:2]})", not errors)
    s.close()
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


# a stand-in for an enchantment made later, only in the test's copy of the pack
PROBE = {"description": "probe", "supported_items": "#svmc:upgrade_axes", "weight": 1, "max_level": 1,
         "min_cost": {"base": 1, "per_level_above_first": 0}, "max_cost": {"base": 50, "per_level_above_first": 0},
         "anvil_cost": 1, "slots": ["mainhand"]}


def main():
    # the forest tests' flat test floor, loaded with the combined pack under the name they expect
    stage = mc.WORK / "items_stage"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "combined" / "SVMC_Hearthwood.zip", stage / "SVMC_Forest1.zip")
    with zipfile.ZipFile(stage / "SVMC_Forest1.zip", "a") as z:
        z.writestr("data/svmc_test/enchantment/probe.json", json.dumps(PROBE))
    forest.ROOT = stage
    mc.compile_harness()
    w = forest.World("items")
    s = w.s
    x, z = w.spot()

    def message(command):
        return " ".join(s.cmd(command)[2])

    def craft(slots):
        """put ingredients in a crafter (slots 0..8), pulse it, return the dropped item's data"""
        s.cmd("kill @e[type=minecraft:item]")
        s.cmd(f"setblock {x} {Y} {z} minecraft:air")
        s.cmd(f'setblock {x} {Y} {z} minecraft:crafter[orientation=up_north]')
        for slot, item in slots.items():
            s.cmd(f"item replace block {x} {Y} {z} container.{slot} with {item}")
        s.cmd(f"setblock {x + 1} {Y} {z} minecraft:redstone_block")
        s.tick(12)
        s.cmd(f"setblock {x + 1} {Y} {z} minecraft:air")
        return message("data get entity @e[type=minecraft:item,limit=1] Item")

    if "bench" in sys.argv:              # quick check: only the sneak-click crafting
        bench(w, message)
        return finish(s)
    if "domino" in sys.argv:             # quick check: only the upgrade boosts and Domino
        domino(w, message)
        return finish(s)

    plank, stick = "minecraft:poplar_planks", "minecraft:stick"
    shapes = {
        "poplar planks": {0: plank, 1: plank, 3: plank, 4: stick, 7: stick},
        "mirrored, oak planks": {1: "minecraft:oak_planks", 2: "minecraft:oak_planks", 5: "minecraft:oak_planks",
                                 4: stick, 7: stick},
        "right-hand columns, crimson planks": {1: "minecraft:crimson_planks", 2: "minecraft:crimson_planks",
                                               4: "minecraft:crimson_planks", 5: stick, 8: stick},
    }
    for label, slots in shapes.items():
        got = craft(slots)
        check(f"{label}: a wooden axe with the custom look",
              'id: "minecraft:wooden_axe"' in got and '"minecraft:item_model": "svmc:wooden_axe"' in got)
        if label == "poplar planks":
            print("   ", got.split("data: ")[-1])
    other = craft({0: "minecraft:cobblestone", 1: "minecraft:cobblestone", 3: "minecraft:cobblestone", 4: stick, 7: stick})
    check("a stone axe is still the vanilla one", "minecraft:stone_axe" in other and "svmc" not in other)

    # ---- chopping speed on a standing poplar
    s.cmd(f"setblock {x} {Y} {z} minecraft:air")
    craft(shapes["poplar planks"])
    w.player("axe")
    s.cmd("gamemode survival axe")
    tx, tz = w.spot()
    placed = s.cmd(f"place feature minecraft:orange_poplar {tx} {Y} {tz}")[0]
    s.tick(5)
    eye_x = tx + 0.5 - 1.6
    s.cmd(f"fill {tx - 2} {Y} {tz} {tx - 1} {Y + 1} {tz} minecraft:air")
    yaw = -90.0
    pitch = -math.degrees(math.atan2((Y + 0.5) - (Y + 1.62), 1.6))
    s.cmd(f"tp axe {eye_x} {Y} {tz + 0.5} {yaw} {pitch:.2f}")

    def speed(setup):
        s.cmd("item replace entity axe weapon.mainhand with minecraft:air")
        s.cmd(setup)
        s.tick(30)
        return s.progress("axe", tx, Y, tz), message("data get entity axe SelectedItem")

    custom, holding = speed("item replace entity axe weapon.mainhand from entity @e[type=minecraft:item,limit=1] contents")
    vanilla, plain = speed("item replace entity axe weapon.mainhand with minecraft:wooden_axe")
    fist, _ = speed("item replace entity axe weapon.mainhand with minecraft:air")
    s.cmd(f"tp axe {eye_x} {Y} {tz + 0.5} 90 0")
    unslowed, _ = speed("item replace entity axe weapon.mainhand with minecraft:wooden_axe")
    print(f"    ticks to fell: custom {1 / custom:.0f}, plain wooden {1 / vanilla:.0f}, "
          f"bare hand {1 / fist:.0f}")
    check("the crafted axe is in hand", placed and "svmc:wooden_axe" in holding and "svmc" not in plain)
    check("it chops exactly as fast as the pack's wooden axe", abs(custom - vanilla) < 1e-9)
    check("that is the forest's slowed speed, still faster than a bare hand", custom < unslowed / 2 and custom > fist)

    poison(w, craft, message)
    bench(w, message)
    domino(w, message)
    # ---- uninstall (last: it removes the scoreboards)
    s.cmd("function svmc:uninstall")
    s.tick(2)
    check("uninstall removes its scoreboards and stops the tick",
          not s.cmd("scoreboard players get #5 svmc.venom")[0]
          and s.test("if data storage svmc:config {installed:0b}"))
    finish(s)


if __name__ == "__main__":
    main()
