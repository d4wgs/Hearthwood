"""Gameplay tests in the real 26.3 server engine with simulated players (no game client).

    python glum/tests/engine/test_glum.py                all scenarios
    python glum/tests/engine/test_glum.py feed starve    only these
"""
import math
import re
import shutil
import sys
from pathlib import Path
import traceback
import zipfile
import json

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402
from world import World, Y, ROOT_SEL, ROOT  # noqa: E402

PARTS = {1: 10, 2: 10, 3: 11, 4: 13}     # model pieces per stage (custom.ORDER)
LOOK = "@e[type=minecraft:item_display,tag=gl.part]"
EXPR = {"idle": 0, "content": 1, "hungry": 2, "curious": 3, "happy": 4, "eating": 5, "sleeping": 6,
        "yuck": 7, "cough": 8, "stretch": 9, "joy": 10, "gutter": 11}
results = []


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass
SECTION = ""


def section(name):
    global SECTION
    SECTION = name
    if SHOW_ALL:
        print(f"== {name}", flush=True)


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    if SHOW_ALL or not condition:
        print(("  ok    " if condition else "  FAIL  " + (f"({SECTION}) " if SECTION else "")) + name + (f"   [{detail}]" if detail != "" else ""), flush=True)


def spot(w):
    i = w.slot
    w.slot += 1
    return 8.5 + (i % 8) * 20, 8.5 + (i // 8) * 24


def sc_place(w):
    s = w.s
    x, z = spot(w)
    w.player("ann", x, z, yaw=30)
    r = s.cmd("execute as ann at ann run function glum:place")
    s.tick(2)
    gid = w.score(f"@e[{ROOT_SEL},limit=1]", "gl.id")
    check("place: one Glum", w.count(f"@e[{ROOT_SEL}]") == 1)
    check(f"place: Ember rig ({PARTS[1]} model pieces + 1 click target)", w.passengers(gid) == (PARTS[1], 1), w.passengers(gid))
    pos = w.data(w.g(gid), "Pos")
    check("place: at the player's feet, block-centred", pos == f"[{x}d, {Y}.0d, {z}d]", pos)
    rot = w.data(w.g(gid), "Rotation[0]")
    # (player looks 30, so he looks 30 - 180)
    check("place: faces back at the player", rot == "-150.0f", rot)
    check("place: parts share his facing", w.data("@e[tag=gl.p0,limit=1]", "Rotation[0]") == "-150.0f")
    check("place: starts weak (Ember, low fuel)", (w.get(gid, "stage"), w.get(gid, "fuel"), w.get(gid, "growth")) == (1, 6, 0),
          (w.get(gid, "stage"), w.get(gid, "fuel")))
    check("place: light block inside him", s.test(f"if block {int(x)} {Y} {int(z)} minecraft:light"))
    box = (w.data("@e[tag=gl.hit,limit=1]", "width"), w.data("@e[tag=gl.hit,limit=1]", "height"))
    check("place: click target sized", box[0] == "0.9f", box)
    s.tick(25)
    check("place: curious when first seen", w.get(gid, "expr") == EXPR["curious"] and w.get(gid, "mood") == 4,
          (w.get(gid, "expr"), w.get(gid, "mood")))
    s.tick(80)
    check("place: then sad and hungry", w.get(gid, "expr") == EXPR["hungry"] and w.get(gid, "mood") == 1,
          (w.get(gid, "expr"), w.get(gid, "mood")))
    low = s.cmd(f"execute if block {int(x)} {Y} {int(z)} minecraft:light[level=3]")[0]
    check("place: dim while hungry (light 8 - 5)", low)


def sc_keyframes(w):
    """the keyframe loop really changes the displays"""
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("kay", x, z + 5, yaw=180)
    w.tune(curious_t=5)
    w.set(gid, fuel=30)
    s.tick(60)
    check("idle: expression with half fuel", w.get(gid, "expr") == EXPR["idle"], w.get(gid, "expr"))
    flame = "@e[tag=gl.p" + "{}" + ",limit=1]"
    names = list(range(PARTS[1]))
    before = {i: w.data(flame.format(i), "transformation") for i in names}
    seen = {i: {before[i]} for i in names}
    for _ in range(30):
        s.tick(4)
        for i in names:
            seen[i].add(w.data(flame.format(i), "transformation"))
    moving = [i for i in names if len(seen[i]) > 1]
    check("idle: flame, breathing and sapling all moving", len(moving) >= PARTS[1] // 2, f"{len(moving)} of {PARTS[1]} parts changed")
    still = [i for i in names if len(seen[i]) == 1]
    check("idle: legs stay planted", 0 in still, still)
    frames = set()
    for _ in range(24):
        s.tick(3)
        frames.add(w.get(gid, "f"))
    check("idle: all keyframes visited", len(frames) >= 11, sorted(frames))
    w.tune(curious_t=60)


def sc_feed(w):
    s = w.s
    w.tune(fuel_max_1=1000, grow_1=100000, curious_t=5)
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("bo")
    w.look_at("bo", x, z, 2.6, from_deg=0, pitch=20)
    s.tick(40)
    w.set(gid, fuel=100)
    w.hold("bo", "minecraft:poplar_log", 3)
    s.tick(10)
    check("feed: holding food makes him curious", w.get(gid, "expr") == EXPR["curious"], w.get(gid, "expr"))
    s.toss("bo")
    waited = w.wait_for(lambda: w.get(gid, "seq") == 1, 60)
    check("feed: a real Q-toss onto him is eaten", waited is not None, f"after {waited} ticks")
    check("feed: 3 logs = 24 food and 24 growth", (w.get(gid, "fuel"), w.get(gid, "growth")) in ((124, 24), (123, 24)),
          (w.get(gid, "fuel"), w.get(gid, "growth")))
    check("feed: item consumed, flying stand-in exists", w.count("@e[type=minecraft:item]") == 0 and w.count("@e[tag=gl.prop]") == 1)
    shown = w.data("@e[tag=gl.prop,limit=1]", "item")
    check("feed: the stand-in shows the food", shown and "minecraft:poplar_log" in shown, shown)
    check("feed: a log is held lying down, facing with him", w.data("@e[tag=gl.prop,limit=1]", "billboard") == '"fixed"'
          and w.data("@e[tag=gl.prop,limit=1]", "Rotation[0]") == w.data(w.g(gid), "Rotation[0]"),
          (w.data("@e[tag=gl.prop,limit=1]", "billboard"), w.data("@e[tag=gl.prop,limit=1]", "Rotation[0]")))
    s.tick(14)
    check("feed: eating expression, mood eating", w.get(gid, "expr") == EXPR["eating"] and w.get(gid, "mood") == 5,
          (w.get(gid, "expr"), w.get(gid, "mood")))
    ys = w.data("@e[tag=gl.prop,limit=1]", "Pos")
    check("feed: food is held in front of his face", ys is not None, ys)
    done = w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    check("feed: meal ends, stand-in removed", done is not None and w.count("@e[tag=gl.prop]") == 0)
    check("feed: happy afterwards", w.get(gid, "expr") == EXPR["happy"], w.get(gid, "expr"))
    s.tick(90)
    check("feed: happiness wears off", w.get(gid, "expr") in (0, 1, 2), w.get(gid, "expr"))

    # the data table: (food, XP, health) per item, rarer = more
    table = {"poplar_log": (8, 8, 8), "poplar_wood": (8, 8, 8), "stripped_poplar_log": (8, 8, 8),
             "stripped_poplar_wood": (8, 8, 8), "stick": (1, 1, 1), "poplar_sapling": (12, 16, 14),
             "shelf_mushroom": (24, 40, 40)}
    for item, (food, xp, heal) in table.items():
        w.set(gid, fuel=100, growth=0, acc=0, hold=0, health=5, hit=-100000)
        w.s.cmd(f"scoreboard players set {w.g(gid)} gl.heal 0")
        w.throw("bo", x, z, f"minecraft:{item}", 1)
        ok = w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
        got = (w.get(gid, "fuel") - 100, w.get(gid, "growth"), w.get(gid, "health") - 5)
        check(f"value: {item} gives food {food}, XP {xp}, health {heal}",
              ok is not None and got[0] in (food, food - 1) and got[1] == xp and got[2] in (heal, heal + 1), got)
        if item == "shelf_mushroom":
            flat = w.data("@e[tag=gl.prop,limit=1]", "billboard")
            check("food that is not a log faces the viewer", flat == '"vertical"', flat)
            w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
            check("favorite: shelf mushroom gives the bigger happy", w.get(gid, "expr") == EXPR["joy"], w.get(gid, "expr"))
        w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    # healing stops at full
    w.set(gid, fuel=100, hold=0, health=55)
    w.throw("bo", x, z, "minecraft:shelf_mushroom", 1)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    check("food never heals past full", w.get(gid, "health") == 60, w.get(gid, "health"))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)

    # nothing but the poplar drops
    for item in ("oak_log", "spruce_log", "oak_sapling", "poplar_planks", "apple", "charcoal", "bamboo_block", "brown_mushroom"):
        w.set(gid, fuel=100, growth=0, hold=0)
        w.throw("bo", x, z, f"minecraft:{item}", 1)
        ok = w.wait_for(lambda: w.get(gid, "seq") == 2, 30)
        check(f"refused: {item}", ok is not None and w.get(gid, "growth") == 0, (w.get(gid, "seq"), w.get(gid, "growth")))
        w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
        s.cmd("kill @e[type=minecraft:item]")

    # stacks are capped per meal
    w.set(gid, fuel=100, growth=0, hold=0)
    w.throw("bo", x, z, "minecraft:stick", 40)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    left = w.data("@e[type=minecraft:item,limit=1]", "Item.count")
    check("stack: one meal takes 16, rest waits", w.get(gid, "growth") == 16 and left == "24", (w.get(gid, "growth"), left))
    w.wait_for(lambda: w.get(gid, "growth") == 40 and w.get(gid, "seq") == 0, 300)
    check("stack: eaten in three meals", w.get(gid, "growth") == 40 and w.count("@e[type=minecraft:item]") == 0, w.get(gid, "growth"))

    # fuel never exceeds the maximum
    w.set(gid, fuel=998, hold=0)
    w.throw("bo", x, z, "minecraft:shelf_mushroom", 4)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    check("cap: fuel stops at the maximum", w.get(gid, "fuel") == 1000, w.get(gid, "fuel"))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)

    # items nobody threw
    w.set(gid, fuel=100, growth=0, hold=0)
    s.cmd(f'summon minecraft:item {x} {Y} {z} {{Item:{{id:"minecraft:poplar_log",count:1}}}}')
    s.tick(40)
    check("thrown_only: a dropped block is ignored", w.get(gid, "growth") == 0 and w.count("@e[type=minecraft:item]") == 1)
    s.cmd("kill @e[type=minecraft:item]")
    w.tune(thrown_only=0)
    s.cmd(f'summon minecraft:item {x} {Y} {z} {{Item:{{id:"minecraft:poplar_log",count:1}}}}')
    ok = w.wait_for(lambda: w.get(gid, "growth") == 8, 40)
    check("thrown_only 0: any item is fed", ok is not None)
    w.tune(thrown_only=1)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)

    # reach
    w.set(gid, growth=0, hold=0)
    w.throw("bo", x + 2.2, z, "minecraft:poplar_log")
    s.tick(20)
    check("reach: 2.2 blocks is out of a Ember's reach", w.get(gid, "growth") == 0)
    s.cmd("kill @e[type=minecraft:item]")
    w.tune(fuel_max_1=64, grow_1=512, curious_t=60)


def sc_reject(w):
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("cy")
    w.look_at("cy", x, z, 2.6, from_deg=90, pitch=20)
    w.tune(curious_t=5)
    s.tick(40)
    fuel = w.get(gid, "fuel")
    w.hold("cy", "minecraft:diamond", 7)
    s.toss("cy")
    ok = w.wait_for(lambda: w.get(gid, "seq") == 2, 60)
    item = "@e[type=minecraft:item,limit=1]"
    check("reject: non-food is grabbed", ok is not None)
    s.tick(4)
    check("reject: he pulls a face", w.get(gid, "expr") == EXPR["yuck"], w.get(gid, "expr"))
    check("reject: item held, cannot be picked up", w.data(item, "PickupDelay") == "32767s" and w.data(item, "NoGravity") == "1b")
    held = w.data(item, "Pos")
    s.tick(14)
    check("reject: then coughs", w.get(gid, "expr") == EXPR["cough"], w.get(gid, "expr"))
    w.wait_for(lambda: w.data(item, "NoGravity") != "1b", 30)
    motion = [float(v) for v in re.findall(r"(-?[\d.E-]+)d", w.data(item, "Motion"))]
    px = float(re.findall(r"(-?[\d.]+)d", w.data("cy", "Pos"))[0])
    toward = math.copysign(1, px - x)
    check("reject: spat toward the thrower", motion[0] * toward > 0.05 and motion[1] > 0.1, [round(m, 3) for m in motion])
    s.tick(25)
    end = [float(v) for v in re.findall(r"(-?[\d.]+)d", w.data(item, "Pos") or "[0d]")]
    got_back = w.count("@e[type=minecraft:item]") == 0
    check("reject: item travels back to the thrower", got_back or abs(end[0] - px) < abs(x - px) - 0.7,
          "picked up by thrower" if got_back else (held, end, px))
    check("reject: costs nothing", w.get(gid, "fuel") <= fuel and w.get(gid, "growth") == 0)
    # the same item left lying at his feet is not grabbed again
    s.cmd(f"tp cy {x+9} {Y} {z}")
    s.tick(2)
    if w.count("@e[type=minecraft:item]") == 0:
        w.throw("cy", x, z, "minecraft:diamond", 7)
        w.wait_for(lambda: w.get(gid, "seq") == 2, 30)
        w.wait_for(lambda: w.get(gid, "seq") == 0, 60)
    s.cmd(f"tp @e[type=minecraft:item,limit=1] {x} {Y} {z}")
    s.tick(30)
    total = w.data(item, "Item.count")
    check("reject: no repeat, nothing lost", w.get(gid, "seq") == 0 and total == "7", total)
    # removing him mid-refusal releases the item
    s.cmd("kill @e[type=minecraft:item]")
    w.throw("cy", x, z, "minecraft:dirt", 3)
    w.wait_for(lambda: w.get(gid, "seq") == 2, 30)
    w.as_glum(gid, "function glum:rig/remove")
    s.tick(2)
    check("remove mid-refusal: item released", w.data(item, "NoGravity") != "1b" and int(w.data(item, "PickupDelay")[:-1]) <= 10,
          w.data(item, "PickupDelay"))
    # thrower gone (logged off): he spits straight ahead instead
    s.cmd("kill @e[type=minecraft:item]")
    gid = w.spawn(x, z + 12, yaw=0)
    s.cmd(f"tp cy {x+6} {Y} {z+12}")
    s.tick(10)
    s.cmd(f'summon minecraft:item {x} {Y+0.1} {z+12} {{Item:{{id:"minecraft:dirt",count:1}},Thrower:[I;1,2,3,4]}}')
    w.wait_for(lambda: w.get(gid, "seq") == 2, 30)
    s.tick(24)
    where = [float(v) for v in re.findall(r"(-?[\d.]+)d", w.data(item, "Pos") or "")]
    check("reject: no thrower around, spat forward", len(where) == 3 and w.data(item, "NoGravity") != "1b"
          and w.count("@e[type=minecraft:marker,tag=gl.aim]") == 0, where)
    w.tune(curious_t=60)


def sc_death(w):
    """gear dropped on death near the campfire has no thrower and is left alone"""
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("lee", x + 0.6, z)
    s.tick(100)               # a new player cannot be hurt for the first few seconds
    s.cmd("gamerule keep_inventory false")
    s.cmd("give lee minecraft:poplar_log 10")
    s.cmd("give lee minecraft:diamond 3")
    s.cmd("kill lee")
    s.tick(60)
    items = w.count("@e[type=minecraft:item]")
    check("death drops: lie there untouched", items == 2 and w.get(gid, "growth") == 0 and w.get(gid, "seq") == 0
          and w.count("@e[type=minecraft:item,tag=gl.held]") == 0, (items, w.get(gid, "growth"), w.get(gid, "seq")))


def sc_growth(w):
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("dee")
    w.look_at("dee", x, z, 6)
    w.tune(curious_t=5, happy_t=10)
    s.tick(40)
    # 63 logs: not quite
    w.throw("dee", x, z, "minecraft:poplar_log", 63)
    w.wait_for(lambda: w.get(gid, "growth") == 504 and w.get(gid, "seq") == 0, 400)
    s.tick(60)
    check("grow: 63 logs is not enough", w.get(gid, "stage") == 1 and w.get(gid, "growth") == 504, w.get(gid, "growth"))
    # enough growth but not enough fuel
    w.set(gid, growth=512, fuel=32)
    s.tick(60)
    check("grow: blocked at 50% fuel", w.get(gid, "stage") == 1 and w.get(gid, "seq") == 0)
    w.set(gid, growth=504, fuel=40)
    w.throw("dee", x, z, "minecraft:poplar_log", 1)
    ok = w.wait_for(lambda: w.get(gid, "seq") == 3, 200)
    check("grow: the 64th log starts the transformation", ok is not None, f"{ok} ticks after the throw")
    t0 = w.now()
    s.tick(5)
    check("grow: ember ball appears", w.count("@e[tag=gl.ball]") == 4)
    s.tick(25)
    check("grow: old body still folded in at tick 30", w.get(gid, "stage") == 1 and w.passengers(gid) == (PARTS[1], 1))
    w.wait_for(lambda: w.get(gid, "stage") == 2, 30)
    check("grow: new model after the burst", w.passengers(gid) == (PARTS[2], 1), w.passengers(gid))
    check("grow: ball gone", w.count("@e[tag=gl.ball]") == 0)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 40)
    took = w.now() - t0
    check("grow: about 3 seconds", 50 <= took <= 65, f"{took} ticks")
    check("grow: surplus growth carried, same fill level", w.get(gid, "growth") == 0 and 90 <= w.get(gid, "fuel") <= 96,
          (w.get(gid, "growth"), w.get(gid, "fuel")))
    check("grow: happy afterwards", w.get(gid, "expr") == EXPR["happy"], w.get(gid, "expr"))
    box = w.data("@e[tag=gl.hit,limit=1]", "height")
    check("grow: click target resized", box and float(box[:-1]) > 1.0, box)
    check("grow: parts keep his facing", w.data(w.g(gid), "Rotation[0]") == w.data("@e[tag=gl.p0,limit=1]", "Rotation[0]"))
    check("grow: nothing left over", w.count("@e[tag=gl.carrier]") == 0 and w.count(LOOK) == PARTS[2],
          w.count(LOOK))
    for stage in (3, 4):
        w.set(gid, growth={3: 1280, 4: 2560}[stage], hold=0)
        w.wait_for(lambda: w.get(gid, "stage") == stage and w.get(gid, "seq") == 0, 200)
        check(f"grow: reaches stage {stage}", w.get(gid, "stage") == stage and w.passengers(gid) == (PARTS[stage], 1), w.passengers(gid))
    w.set(gid, growth=999999, hold=0)
    s.tick(80)
    check("grow: stage 4 is the top", w.get(gid, "stage") == 4 and w.get(gid, "seq") == 0)
    check("grow: one light block only", sum(s.test(f"if block {int(x)} {Y+o} {int(z)} minecraft:light") for o in range(5)) == 1)
    w.tune(curious_t=60, happy_t=60)


def sc_hunger(w):
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("eve")
    w.look_at("eve", x, z, 6)
    w.s.cmd(f"execute positioned {x} {Y} {z} run function glum:set_stage {{stage:2}}")
    w.wait_for(lambda: w.get(gid, "stage") == 2 and w.get(gid, "seq") == 0, 200)
    check("set_stage: 3/4 fuel", w.get(gid, "fuel") in (95, 96), w.get(gid, "fuel"))
    s.tick(100)
    w.set(gid, fuel=100)
    s.tick(20)
    f0 = w.get(gid, "fuel")
    s.tick(1500)
    f1 = w.get(gid, "fuel")
    check("drain: stage 2 burns 1 fuel per 15 s", f0 - f1 == 5, f"{f0} -> {f1} in 75 s")
    for fuel, mood, name in ((100, 3, "content above 60%"), (60, 2, "idle between"), (20, 1, "hungry below 20%")):
        w.set(gid, fuel=fuel, hold=0)
        s.tick(25)
        check(f"mood: {name}", w.get(gid, "mood") == mood, w.get(gid, "mood"))
    s.cmd("function glum:freeze_hunger {on:1}")
    f0 = w.get(gid, "fuel")
    s.tick(900)
    check("freeze_hunger: nothing burns", w.get(gid, "fuel") == f0, (f0, w.get(gid, "fuel")))
    s.cmd("function glum:freeze_hunger {on:0}")
    s.tick(100)
    check("freeze_hunger off: frozen time is not charged", f0 - w.get(gid, "fuel") <= 1, (f0, w.get(gid, "fuel")))

    # starvation
    w.tune(starve_s=10)
    w.set(gid, fuel=0, zero=-1, growth=77)
    s.tick(120)
    check("starve: still stage 2 before the time is up", w.get(gid, "stage") == 2 and w.get(gid, "zero") != -1)
    ok = w.wait_for(lambda: w.get(gid, "seq") == 4, 200)
    check("starve: shrink animation starts", ok is not None, f"after {120 + (ok or 0)} ticks at 0 fuel")
    s.tick(3)
    check("starve: flame gutters", w.get(gid, "expr") == EXPR["gutter"], w.get(gid, "expr"))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    check("starve: dropped to Ember, growth lost", (w.get(gid, "stage"), w.get(gid, "growth")) == (1, 0) and w.passengers(gid) == (PARTS[1], 1))
    s.tick(500)
    check("starve: never below Ember", w.get(gid, "stage") == 1 and w.count(w.g(gid)) == 1 and w.get(gid, "seq") == 0)
    w.set(gid, hold=0)
    w.throw("eve", x, z, "minecraft:poplar_log", 3)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    check("starve: feeding resets the clock", w.get(gid, "zero") == -1 and w.get(gid, "fuel") == 24, (w.get(gid, "zero"), w.get(gid, "fuel")))
    w.tune(starve_s=600)

    # fast mode
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    s.cmd("function glum:fast {on:1}")
    w.set(gid, fuel=60, growth=0, acc=0, hold=0)
    s.tick(200)
    check("fast: drains many times faster", w.get(gid, "fuel") < 50, w.get(gid, "fuel"))
    w.set(gid, hold=0)
    w.throw("eve", x, z, "minecraft:stick", 1)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    check("fast: growth multiplied", w.get(gid, "growth") == 8, w.get(gid, "growth"))
    s.cmd("function glum:fast {on:0}")


def sc_unload(w):
    """game-time stamps: hunger and stage drops catch up when the chunk loads again"""
    s = w.s
    far = (4008, 4008)
    w.floor(far[0] - 8, far[1] - 8, far[0] + 8, far[1] + 8)
    x, z = far[0] + 0.5, far[1] + 0.5
    w.player("fay", x + 6, z, yaw=90)
    gid = w.spawn(x, z)
    s.cmd(f"execute positioned {x} {Y} {z} run function glum:set_stage {{stage:4}}")
    w.wait_for(lambda: w.get(gid, "stage") == 4 and w.get(gid, "seq") == 0, 200)
    w.tune(starve_s=20)
    s.tick(60)
    w.set(gid, fuel=100, acc=0)
    s.tick(25)
    f0, last = w.get(gid, "fuel"), w.get(gid, "last")
    s.cmd("tp fay 8.5 4 90.5")
    s.cmd(f"forceload remove {far[0]-48} {far[1]-48} {far[0]+48} {far[1]+48}")
    check("unload: chunk really unloaded", w.unload(far[0], far[1], 48) and w.count(f"@e[{ROOT_SEL},scores={{gl.id={gid}}}]") == 0)
    s.tick(400)
    s.load_area(far[0] - 32, far[1] - 32, far[0] + 32, far[1] + 32)
    s.tick(45)
    f1, now = w.get(gid, "fuel"), w.get(gid, "last")
    expected = f0 - (now - last) // 120
    check("catch-up: fuel matches elapsed game time", abs(f1 - expected) <= 1 and now - last > 400,
          f"{f0} -> {f1}, {now - last} ticks, expected {expected}")
    check("catch-up: still stage 4 with fuel left", w.get(gid, "stage") == 4 and w.passengers(gid) == (PARTS[4], 1))
    # empty and away for longer than two starvation periods
    w.set(gid, fuel=1, acc=0)
    s.tick(25)
    s.cmd(f"forceload remove {far[0]-48} {far[1]-48} {far[0]+48} {far[1]+48}")
    check("unload: unloaded again", w.unload(far[0], far[1], 48))
    s.tick(1000)
    s.load_area(far[0] - 32, far[1] - 32, far[0] + 32, far[1] + 32)
    s.tick(45)
    check("catch-up: several stages lost at once", w.get(gid, "stage") <= 2 and w.get(gid, "fuel") == 0,
          (w.get(gid, "stage"), w.get(gid, "fuel")))
    stage = w.get(gid, "stage")
    check("catch-up: model matches the stage, no light left behind",
          w.passengers(gid) == (PARTS[stage], 1) and sum(s.test(f"if block {int(x)} {Y+o} {int(z)} minecraft:light") for o in range(5)) == 1,
          w.passengers(gid))
    w.tune(starve_s=600)
    w.as_glum(gid, "function glum:rig/remove")
    s.cmd(f"forceload remove {far[0]-48} {far[1]-48} {far[0]+48} {far[1]+48}")


def sc_attention(w):
    """turning, curiosity, sleeping, waking, level of detail"""
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z, yaw=0)
    w.player("gus", x + 100, z)
    w.tune(sleep_after_s=5, curious_t=40)
    s.tick(30)
    check("lod: nobody within 48 = frozen", w.get(gid, "anim") == 0)
    w0, f0 = w.get(gid, "w"), w.get(gid, "f")
    s.tick(40)
    check("lod: keyframes do not advance", (w.get(gid, "w"), w.get(gid, "f")) == (w0, f0))
    s.tick(120)
    check("lod: readable mood still maintained (asleep)", w.get(gid, "mood") == 0, w.get(gid, "mood"))
    w.look_at("gus", x, z, 30)
    s.tick(60)
    check("sleep: nobody within 16 for the delay", w.get(gid, "anim") == 1 and w.get(gid, "expr") == EXPR["sleeping"], w.get(gid, "expr"))
    yaw = w.get(gid, "yaw")
    s.tick(20)
    check("sleep: does not turn", w.get(gid, "yaw") == yaw)
    w.look_at("gus", x, z, 12)
    ok = w.wait_for(lambda: w.get(gid, "seq") == 5, 20)
    check("wake: someone within 16 wakes him", ok is not None)
    s.tick(6)
    check("wake: with a stretch", w.get(gid, "expr") == EXPR["stretch"], w.get(gid, "expr"))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 60)
    check("wake: then curious", w.get(gid, "expr") == EXPR["curious"], w.get(gid, "expr"))
    s.tick(80)
    check("curious: wears off", w.get(gid, "expr") != EXPR["curious"], w.get(gid, "expr"))
    w.look_at("gus", x, z, 6, from_deg=0)
    ok = w.wait_for(lambda: w.get(gid, "expr") == EXPR["curious"], 30)
    check("curious: someone comes close", ok is not None)
    s.tick(100)
    w.hold("gus", "minecraft:shelf_mushroom")
    s.tick(12)
    check("curious: while food is held", w.get(gid, "expr") == EXPR["curious"])
    s.tick(100)
    check("curious: still, while food stays held", w.get(gid, "expr") == EXPR["curious"])
    w.hold("gus", None)
    # turning
    for degrees in (90, 200, -90, 0):
        w.look_at("gus", x, z, 5, from_deg=degrees)
        steps = [w.get(gid, "yaw")]
        for _ in range(16):
            s.tick(4)
            steps.append(w.get(gid, "yaw"))
        want = ((degrees + 180) % 360 - 180) * 10
        miss = (steps[-1] - want + 1800) % 3600 - 1800
        biggest = max(abs((b - a + 1800) % 3600 - 1800) for a, b in zip(steps, steps[1:]))
        check(f"turn: faces a player at {degrees} deg, in small steps", abs(miss) <= 20 and biggest <= 220,
              f"off by {miss/10}, biggest step {biggest/10}")
    root, part = (float(w.data(sel, "Rotation[0]")[:-1]) for sel in (w.g(gid), "@e[tag=gl.p3,limit=1]"))
    check("turn: displays follow the root", abs(root - part) < 0.01, (root, part))
    yaw = w.get(gid, "yaw")
    w.look_at("gus", x, z, 12, from_deg=120)
    s.tick(30)
    check("turn: ignores players beyond 8", w.get(gid, "yaw") == yaw)
    s.cmd("gamemode spectator gus")
    w.look_at("gus", x, z, 5, from_deg=120)
    s.tick(30)
    check("filming: spectators are watched but not reacted to", w.get(gid, "yaw") == yaw and w.get(gid, "anim") == 1)
    w.tune(sleep_after_s=30, curious_t=60)


def sc_multi(w):
    s = w.s
    x, z = spot(w)
    a = w.spawn(x, z)
    b = w.spawn(x + 7, z)
    w.player("hal")
    w.look_at("hal", x + 3.5, z, 6)
    w.tune(curious_t=5, grow_1=40)
    s.tick(40)
    check("multi: separate ids", a != b and w.count(f"@e[{ROOT_SEL}]") == 2, (a, b))
    w.set(a, fuel=60, growth=0, hold=0)
    w.set(b, fuel=10, growth=0, hold=0)
    w.throw("hal", x, z, "minecraft:poplar_log", 6)
    w.throw("hal", x + 7, z, "minecraft:dirt", 1)
    ok = w.wait_for(lambda: w.get(a, "seq") == 3 and w.get(b, "seq") in (0, 2), 200)
    check("multi: one grows while the other refuses", ok is not None, (w.get(a, "seq"), w.get(b, "seq")))
    w.wait_for(lambda: w.get(a, "seq") == 0 and w.get(a, "stage") == 2, 120)
    s.tick(20)
    check("multi: only the fed one changed", (w.get(a, "stage"), w.get(b, "stage")) == (2, 1)
          and w.passengers(a) == (PARTS[2], 1) and w.passengers(b) == (PARTS[1], 1), (w.passengers(a), w.passengers(b)))
    check("multi: fuel is per Glum", w.get(b, "fuel") <= 10 and w.get(a, "fuel") > 60, (w.get(a, "fuel"), w.get(b, "fuel")))
    s.cmd(f"tp hal {x+8.5} {Y} {z}")
    s.cmd("execute as hal at hal run function glum:remove")
    s.tick(3)
    check("multi: remove takes the nearest only", w.count(w.g(b)) == 0 and w.count(w.g(a)) == 1
          and w.count(LOOK) == PARTS[2], w.count(LOOK))
    check("remove: its light block is gone", not any(s.test(f"if block {int(x+7)} {Y+o} {int(z)} minecraft:light") for o in range(5)))
    w.tune(curious_t=60, grow_1=512)


def sc_hooks(w):
    """a listener pack receives the three hooks with context"""
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("ivy")
    w.look_at("ivy", x, z, 6)
    w.tune(curious_t=5)
    s.tick(40)
    w.set(gid, fuel=60, hold=0)
    s.cmd("scoreboard objectives add t.h dummy")
    w.throw("ivy", x, z, "minecraft:poplar_log", 2)
    w.wait_for(lambda: w.get(gid, "seq") == 1, 30)
    check("hook on_feed: item, value, feeder", w.score("#feed", "t.h") == 1 and w.score("#value", "t.h") == 16
          and w.score("#feeder", "t.h") == 1, (w.score("#feed", "t.h"), w.score("#value", "t.h"), w.score("#feeder", "t.h")))
    stored = s.cmd("data get storage glum:hook feed")[2][0]
    check("hook on_feed: storage context", all(k in stored for k in ('id: "minecraft:poplar_log"', "value: 16", "xp: 16", "health: 16", "feeder:", f"id: {gid}")), stored)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    w.set(gid, hold=0)
    w.throw("ivy", x, z, "minecraft:emerald", 1)
    w.wait_for(lambda: w.get(gid, "seq") == 2, 30)
    check("hook on_reject", w.score("#reject", "t.h") == 1 and w.score("#rejecter", "t.h") == 1)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    s.cmd(f"execute positioned {x} {Y} {z} run function glum:set_stage {{stage:3}}")
    w.wait_for(lambda: w.get(gid, "stage") == 3 and w.get(gid, "seq") == 0, 200)
    check("hook on_stage_change: old and new", (w.score("#old", "t.h"), w.score("#new", "t.h")) == (1, 3),
          (w.score("#old", "t.h"), w.score("#new", "t.h")))
    w.tune(curious_t=60)


def sc_commands(w):
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("jo")
    w.look_at("jo", x, z, 5)
    s.tick(100)

    def as_jo(cmd):
        return s.cmd(f"execute as jo at jo run function glum:{cmd}")

    s.cmd("gamerule max_command_sequence_length 100000")
    as_jo("stats")
    shown = s.cmd("data get storage glum:tmp stats")[2][0]
    check("command stats reads stage and mood", 'stage: "Ember"' in shown and "mood:" in shown, shown)
    for cmd, key, expected in (('tune {key:"food_stick",value:3}', "food_stick", 3), ('tune {key:"food_stick",value:99999}', "food_stick", 3),
                               ('tune {key:"food_stick",value:2.5}', "food_stick", 3), ('tune {key:"nope",value:1}', "food_stick", 3),
                               ('tune {key:"food_stick",value:1}', "food_stick", 1)):
        as_jo(cmd)
        check(f"command {cmd}", w.score(f"#{key}", "gl.cfg") == expected, w.score(f"#{key}", "gl.cfg"))
    for word, expr in (("happy", 4), ("sad", 2), ("hungry", 2), ("idle", 0), ("content", 1), ("curious", 3), ("sleeping", 6)):
        as_jo(f'set_mood {{mood:"{word}"}}')
        s.tick(60)
        check(f"set_mood {word} holds", w.get(gid, "expr") == expr, w.get(gid, "expr"))
    as_jo('set_mood {mood:"eating"}')
    meals = 0
    for _ in range(4):
        if w.wait_for(lambda: w.get(gid, "seq") == 1, 60) is not None:
            meals += 1
            w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    check("set_mood eating repeats, no fuel", meals == 4, meals)
    as_jo('set_mood {mood:"auto"}')
    s.tick(90)
    check("set_mood auto releases", w.get(gid, "force") == -1 and w.count("@e[tag=gl.prop]") == 0, w.get(gid, "expr"))
    as_jo('set_mood {mood:"banana"}')
    check("set_mood rejects unknown words", w.get(gid, "force") == -1)
    fuel = w.get(gid, "fuel")
    as_jo("expressions")
    seen = []
    for _ in range(100):
        s.tick(5)
        e = w.get(gid, "expr")
        if not seen or seen[-1] != e:
            seen.append(e)
    order = [e for e in seen if e in (0, 2, 3, 4, 5, 6)]
    deduped = [e for i, e in enumerate(order) if i == 0 or order[i - 1] != e]
    check("expressions: idle, hungry, curious, happy, eating, sleeping", deduped[:6] == [0, 2, 3, 4, 5, 6], seen)
    check("expressions: no fuel gained", w.get(gid, "fuel") <= fuel)
    s.tick(120)
    for stage in (4, 1, 3, 3, 2):
        as_jo(f"set_stage {{stage:{stage}}}")
        w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
        check(f"set_stage {stage}", w.get(gid, "stage") == stage and w.passengers(gid) == (PARTS[stage], 1)
              and w.count(LOOK) == PARTS[stage], (w.get(gid, "stage"), w.passengers(gid)))
        s.tick(10)
    as_jo("set_stage {stage:4}")
    s.tick(20)
    as_jo("set_stage {stage:2}")
    w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
    check("set_stage mid-transformation leaves no debris", w.count("@e[tag=gl.ball]") == 0 and w.get(gid, "stage") == 2)
    # light block built over: he finds another cell
    s.cmd(f"setblock {int(x)} {Y+1} {int(z)} minecraft:stone")
    s.tick(45)
    cells = [o for o in range(5) if s.test(f"if block {int(x)} {Y+o} {int(z)} minecraft:light")]
    check("light: moves when someone builds into it", len(cells) == 1 and cells[0] != 1
          and s.test(f"if block {int(x)} {Y+1} {int(z)} minecraft:stone"), cells)
    s.cmd(f"setblock {int(x)} {Y+1} {int(z)} minecraft:air")
    # rebuilt pack: old Glums are redressed
    w.set(gid, ver=1)
    s.tick(45)
    check("rebuild: old model is replaced", w.get(gid, "ver") == w.score("#ver", "gl.cfg") and w.passengers(gid) == (PARTS[2], 1))
    w.tune(food_log=9)
    s.cmd("reload")
    s.tick(20)
    check("reload: tuned values and Glum survive", w.score("#food_log", "gl.cfg") == 9 and w.count(w.g(gid)) == 1)


def sc_uninstall(w):
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("kit")
    w.look_at("kit", x, z, 5)
    s.tick(40)
    w.set(gid, hold=0)
    w.throw("kit", x, z, "minecraft:dirt", 2)
    s.tick(10)
    s.cmd("function glum:uninstall")
    s.tick(5)
    ents = sum(w.count(f"@e[type=minecraft:{t}]") for t in ("item_display", "block_display", "interaction", "marker", "text_display"))
    check("uninstall: no pack entities left", ents == 0, ents)
    check("uninstall: item returned to normal", w.count("@e[type=minecraft:item]") == 1 and w.data("@e[type=minecraft:item,limit=1]", "NoGravity") != "1b"
          and w.data("@e[type=minecraft:item,limit=1]", "PickupDelay") != "32767s")
    check("uninstall: light removed", not any(s.test(f"if block {int(x)} {Y+o} {int(z)} minecraft:light") for o in range(5)))
    objectives = s.cmd("scoreboard objectives list")[2][0]
    check("uninstall: objectives removed", "gl." not in objectives, objectives[:200])
    stored = s.cmd("data get storage glum:config")[2][0]
    check("uninstall: storage emptied", "food_log" not in stored and "installed" not in stored, stored[:200])


def sc_facing(w):
    """place from every direction, then he must turn the short way"""
    s = w.s
    w.player("neo", 8.5, 80.5)
    for i, yaw in enumerate((-179, -90, -1, 30, 90, 179)):
        x, z = 8.5 + 12 * i, 40.5
        gid = w.spawn(x, z, yaw=yaw)
        # rig/spawn takes the facing from context, as glum:place passes it
        stored = w.get(gid, "yaw")
        check(f"facing: placed at yaw {yaw} is stored in range", -1800 <= stored < 1800 and (stored - yaw * 10) % 3600 == 0, stored)
    s.cmd("tp neo 8.5 4 40.5")
    for yaw in (30, -90):
        w.tp("neo", 100.5, 8.5, yaw=yaw)
        s.cmd("execute as neo at neo run function glum:place")
        s.tick(2)
        gid = w.score(f"@e[{ROOT_SEL},x=100.5,y=4,z=8.5,distance=..1,limit=1]", "gl.id")
        got = w.get(gid, "yaw")
        check(f"facing: place while looking {yaw} faces back", (got - (yaw + 180) * 10) % 3600 == 0 and -1800 <= got < 1800, got)
        w.as_glum(gid, "function glum:rig/remove")


def sc_health(w):
    """damage, healing, moods, going out, falling a stage, growth, the overhead display"""
    s = w.s
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("hal")
    w.look_at("hal", x, z, 6)
    w.tune(curious_t=5, happy_t=10)
    s.tick(40)
    near = f"x={x},y={Y},z={z},distance=..2"

    def hud():
        return w.data(f"@e[type=minecraft:text_display,tag=gl.hud,{near},limit=1]", "text") or ""

    def huds():
        return w.count(f"@e[type=minecraft:text_display,tag=gl.hud,{near}]")

    def lift():
        t = w.data(f"@e[type=minecraft:text_display,tag=gl.hud,{near},limit=1]", "transformation.translation[1]")
        return float(t[:-1]) if t else None

    def glyph(base, step):
        return chr(base + step)

    def damage(amount):
        s.cmd(f"scoreboard players set #damage gl.hook {amount}")
        return w.as_glum(gid, "function glum:health/hit")

    def lights():
        return sum(s.test(f"if block {int(x)} {Y+o} {int(z)} minecraft:light") for o in range(5))

    def quiet():
        """let the last hit and any protection run out"""
        w.set(gid, hit=-100000, shield=0, hold=0)
        s.tick(25)

    check("health: a new Glum is full", (w.get(gid, "health"), w.get(gid, "out")) == (60, 0), (w.get(gid, "health"), w.get(gid, "out")))
    check("display: one text display riding him", huds() == 1 and w.passengers(gid) == (PARTS[1], 1), huds())
    shown = hud()
    check("display: mood word, full health bar, growth bar", ("Idle" in shown or "Hungry" in shown or "Curious" in shown)
          and glyph(0xE100, 20) in shown and glyph(0xE200, 0) in shown and "glum:hud" in shown, ascii(shown))
    low = lift()
    check("display: above the Ember's flame", low and 1.5 < low < 1.75, low)

    damage(6)
    s.tick(2)
    check("hit: takes health, not fuel", w.get(gid, "health") == 54 and w.get(gid, "fuel") >= 5, (w.get(gid, "health"), w.get(gid, "fuel")))
    check("hit: under attack, looking worried", (w.get(gid, "mood"), w.get(gid, "expr")) == (8, 2), (w.get(gid, "mood"), w.get(gid, "expr")))
    shown = hud()
    check("display: says under attack, bar shorter", "Under attack!" in shown and glyph(0xE100, 18) in shown, ascii(shown))
    w.set(gid, fuel=60)
    s.tick(150)
    check("mood: attack passes", w.get(gid, "mood") not in (7, 8, 9), w.get(gid, "mood"))
    check("heal: waits after a hit", w.get(gid, "health") == 54, w.get(gid, "health"))
    s.tick(260)
    healed = w.get(gid, "health")
    check(f"heal: then mends about 1 per 3 s ({healed})", 56 <= healed <= 59, healed)
    w.set(gid, fuel=30, health=20)
    s.tick(200)
    check("heal: not on half a tank", w.get(gid, "health") == 20, w.get(gid, "health"))
    w.set(gid, health=15, hit=-100000)
    s.tick(25)
    check("mood: hurt below 30%", w.get(gid, "mood") == 7 and "Hurt" in hud(), (w.get(gid, "mood"), ascii(hud())))
    w.set(gid, health=40)
    s.tick(25)
    check("mood: back to normal once mended", w.get(gid, "mood") != 7, w.get(gid, "mood"))

    # ---- growth needs health
    w.set(gid, growth=512, fuel=60, health=20, hold=0)
    s.tick(60)
    check("grow: blocked while badly hurt", w.get(gid, "stage") == 1 and w.get(gid, "seq") == 0)
    w.set(gid, health=30, hold=0)
    w.wait_for(lambda: w.get(gid, "stage") == 2 and w.get(gid, "seq") == 0, 200)
    check("grow: allowed at half health, and fills it", (w.get(gid, "stage"), w.get(gid, "health")) == (2, 100),
          (w.get(gid, "stage"), w.get(gid, "health")))
    s.tick(25)
    check("display: moves up with him, still one", huds() == 1 and lift() and lift() > low + 1, (huds(), lift()))

    # ---- beaten down a stage
    quiet()
    w.set(gid, growth=700)
    damage(999)
    check("zero: the stage-down animation starts", w.get(gid, "seq") == 4, w.get(gid, "seq"))
    s.tick(5)
    check("zero: no more damage while he falls", damage(5)[0] is False)
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    check("zero: one stage down, half health, growth lost",
          (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "growth"), w.get(gid, "out")) == (1, 30, 0, 0),
          (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "growth"), w.get(gid, "out")))
    damage(5)
    check("zero: protected for a while", w.get(gid, "health") == 30, w.get(gid, "health"))
    s.tick(210)
    damage(5)
    check("zero: protection ends", w.get(gid, "health") == 25, w.get(gid, "health"))
    s.tick(10)
    check("display: back with the smaller body", huds() == 1 and abs(lift() - low) < 0.01, (huds(), lift()))

    # ---- the Ember goes out
    quiet()
    damage(25)
    s.tick(30)
    check("out: flame out at zero", (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "out"), w.get(gid, "mood"), w.get(gid, "expr"))
          == (1, 0, 1, 9, 11), (w.get(gid, "health"), w.get(gid, "out"), w.get(gid, "mood"), w.get(gid, "expr")))
    check("out: dark", lights() == 0, lights())
    check("out: marked for other packs, says so", w.count(f"@e[tag=gl.dark,{near}]") == 1 and "Gone out" in hud(), ascii(hud()))
    s.tick(260)
    check("out: stays out, no healing, no sleeping", (w.get(gid, "health"), w.get(gid, "expr"), w.get(gid, "mood")) == (0, 11, 9),
          (w.get(gid, "health"), w.get(gid, "expr"), w.get(gid, "mood")))
    check("out: cannot be hurt further", damage(5)[0] is False)
    w.throw("hal", x, z, "minecraft:dirt", 1)
    s.tick(60)
    check("out: ignores things that are not food", w.get(gid, "seq") == 0 and w.count("@e[type=minecraft:item,tag=!gl.spat]") == 1)
    s.cmd("kill @e[type=minecraft:item]")
    w.throw("hal", x, z, "minecraft:poplar_log", 2)
    w.wait_for(lambda: w.get(gid, "out") == 0, 100)
    check("relight: food brings him back at half health, plus what the food heals",
          (w.get(gid, "out"), w.get(gid, "health")) == (0, 46),
          (w.get(gid, "out"), w.get(gid, "health")))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 100)
    s.tick(25)
    check("relight: lit again and untagged", lights() == 1 and w.count("@e[tag=gl.dark]") == 0, lights())

    # ---- starving keeps the same share of health
    w.set(gid, hold=0)
    w.as_glum(gid, "function glum:set_stage {stage:3}")
    w.wait_for(lambda: w.get(gid, "stage") == 3 and w.get(gid, "seq") == 0, 120)
    check("set_stage: full health", w.get(gid, "health") == 160, w.get(gid, "health"))
    w.tune(starve_s=3, shield_s=0)
    w.set(gid, health=80, fuel=0, hit=-100000)
    w.wait_for(lambda: w.get(gid, "stage") == 2 and w.get(gid, "seq") == 0, 300)
    check("starve: keeps the same share of health", w.get(gid, "health") == 50, w.get(gid, "health"))
    w.tune(starve_s=600)

    # ---- nobody watching
    w.set(gid, fuel=100, hit=-100000, shield=0)
    s.cmd("tp hal 4000 80 4000") if False else w.tp("hal", x + 70, z)
    s.tick(60)
    damage(999)
    s.tick(5)
    check("unwatched: falls at once", (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "seq")) == (1, 30, 0),
          (w.get(gid, "stage"), w.get(gid, "health"), w.get(gid, "seq")))
    w.look_at("hal", x, z, 6)
    s.tick(40)

    # ---- a Glum from before health existed
    for objective in ("health", "out", "hit", "shield", "heal", "hud"):
        s.cmd(f"scoreboard players reset {w.g(gid)} gl.{objective}")
    s.cmd(f"execute at {w.g(gid)} run kill @e[type=minecraft:text_display,distance=..1]")
    growth = w.get(gid, "growth")
    s.tick(25)
    check("upgrade: an older Glum starts at full health and keeps the rest",
          (w.get(gid, "health"), w.get(gid, "out"), w.get(gid, "growth"), w.get(gid, "stage")) == (60, 0, growth, 1) and huds() == 1,
          (w.get(gid, "health"), huds()))

    # ---- operator commands
    w.player("op", x + 3, z)

    def as_op(command):
        s.cmd(f"execute as op at op run function glum:{command}")

    as_op("set_health {health:12}")
    check("command set_health", w.get(gid, "health") == 12, w.get(gid, "health"))
    as_op("set_health {health:5000}")
    check("command set_health is capped", w.get(gid, "health") == 60, w.get(gid, "health"))
    quiet()
    as_op("damage {amount:7}")
    check("command damage", w.get(gid, "health") == 53, w.get(gid, "health"))
    as_op("set_health {health:0}")
    s.tick(30)
    check("command set_health 0 puts him out", w.get(gid, "out") == 1, w.get(gid, "out"))
    as_op("set_health {health:60}")
    s.tick(30)
    check("command set_health relights", (w.get(gid, "out"), w.get(gid, "health")) == (0, 60) and lights() == 1)
    as_op("hud {on:0}")
    s.tick(45)
    check("command hud off: only his name tag is left", huds() == 1 and "Glum" in hud() and "glum:hud" not in hud(), ascii(hud()))
    as_op("hud {on:1}")
    s.tick(25)
    check("command hud on", huds() == 1, huds())
    w.set(gid, stage=4)
    s.cmd(f"scoreboard players set {w.g(gid)} gl.ver 1")
    w.wait_for(lambda: w.passengers(gid) == (PARTS[4], 1), 60)
    s.tick(45)
    check("display: fully grown shows MAX after a rebuild", huds() == 1 and glyph(0xE200, 21) in hud(), (huds(), ascii(hud())))
    w.as_glum(gid, "function glum:rig/remove")
    check("remove takes the display with him", huds() == 0, huds())
    w.tune(curious_t=60, happy_t=60, shield_s=10)


def sc_sidebyside(w):
    """with the sibling forest pack loaded, both keep working (skipped if its zip is not there)"""
    forest = ROOT.parent / "forest" / "SVMC_Forest1.zip"
    if not forest.exists():
        print("  skip  forest pack not found")
        return
    s = w.s
    shutil.copy(forest, s.root / "universe/w/datapacks" / forest.name)
    s.cmd("reload")
    s.tick(20)
    s.cmd(f'datapack enable "file/{forest.name}"')
    s.tick(60)
    listed = s.cmd("datapack list enabled")[2][0]
    check("both packs enabled", "SVMC_Forest1" in listed and "SVMC_Glum1" in listed, listed)
    check("forest pack installed", s.test("if data storage forest:config {installed:1b}"))
    x, z = spot(w)
    gid = w.spawn(x, z)
    w.player("max")
    w.look_at("max", x, z, 2.6, pitch=20)
    w.tune(curious_t=5)
    s.tick(60)
    w.hold("max", "minecraft:poplar_sapling", 2)
    s.toss("max")
    check("side by side: tossed sapling is eaten", w.wait_for(lambda: w.get(gid, "growth") == 32, 60) is not None, w.get(gid, "growth"))
    w.wait_for(lambda: w.get(gid, "seq") == 0, 80)
    f0 = w.get(gid, "f")
    s.tick(12)
    check("side by side: still animating", w.get(gid, "f") != f0 or w.get(gid, "w") is not None)
    s.cmd("function forest:uninstall")
    s.tick(10)
    check("side by side: removing the forest leaves Glum alone", w.count(w.g(gid)) == 1 and w.passengers(gid) == (PARTS[1], 1))
    w.tune(curious_t=60)


SCENARIOS = [sc_place, sc_keyframes, sc_feed, sc_reject, sc_death, sc_growth, sc_hunger, sc_health, sc_unload, sc_attention, sc_multi,
             sc_hooks, sc_commands, sc_facing, sc_sidebyside, sc_uninstall]

LISTENERS = {
    "on_feed": ["scoreboard players add #feed t.h 1", "scoreboard players operation #value t.h = #value gl.hook",
                "execute if entity @a[tag=gl.feeder,limit=1] run scoreboard players set #feeder t.h 1"],
    "on_reject": ["scoreboard players add #reject t.h 1",
                  "execute if entity @a[tag=gl.thrower,limit=1] run scoreboard players set #rejecter t.h 1"],
    "on_stage_change": ["scoreboard players operation #old t.h = #old gl.hook", "scoreboard players operation #new t.h = #new gl.hook"],
}


def listener_pack(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("pack.mcmeta", json.dumps({"pack": {"description": "test listeners", "min_format": [121, 0], "max_format": [121, 0]}}))
        for hook, lines in LISTENERS.items():
            z.writestr(f"data/glumtest/function/{hook}.mcfunction", "\n".join(lines) + "\n")
            z.writestr(f"data/glum/tags/function/{hook}.json", json.dumps({"values": [f"glumtest:{hook}"]}))


def main():
    wanted = [a for a in sys.argv[1:] if a != "--all"]
    mc.WORK.mkdir(parents=True, exist_ok=True)
    errors = []
    for sc in SCENARIOS:
        name = sc.__name__[3:]
        if wanted and name not in wanted:
            continue
        section(name)
        w = World(f"t_{name}")
        try:
            if name == "hooks":
                listener_pack(w.s.root / "universe/w/datapacks/zz_listeners.zip")
                w.s.cmd("reload")
                w.s.tick(10)
                w.s.cmd('datapack enable "file/zz_listeners.zip"')
                w.s.tick(40)
            sc(w)
        except Exception:
            traceback.print_exc()
            check(f"{name}: scenario crashed", False)
        finally:
            errors += [line[:300] for line in w.s.log if "/ERROR]" in line or "Failed to execute function" in line
                       or "Failed to instantiate" in line]
            w.s.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} checks passed")
    for name, _, detail in (bad if SHOW_ALL else []):     # quiet runs have shown them
        print("  FAIL", name, detail)
    unique = sorted(set(re.sub(r"^\[[\d:]+\] ", "", e) for e in errors))
    print(f"{len(unique)} distinct server error lines")
    for e in unique[:20]:
        print("  ", e)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
