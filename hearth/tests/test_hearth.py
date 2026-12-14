"""Quests, NPCs and buildings in the real 26.3 server engine, inside the combined pack.

    python hearth/generator/build.py && python combined/build.py
    python hearth/tests/test_hearth.py

One long story on a flat floor round a Glum, in the order a player meets things: the first
quest starts by itself, felling and feeding count, NPCs are clicked, quests accepted and handed
in through the dialog buttons' trigger, blueprints build and upgrade, a farm fills its barrel,
kills, stats, Glum's stage, a raid's end, a repeatable hand-in, then uninstall.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
for folder in (ROOT / "testlib", ROOT / "hearth" / "generator"):
    sys.path.insert(0, str(folder))

import mc  # noqa: E402
import world as worlds  # noqa: E402
from hwgen import buildings as B, content, quests as Q, schema  # noqa: E402

schema.validate(content.QUESTS, content.NPCS, content.BUILDINGS)
QS, NPCS, BS = content.QUESTS, content.NPCS, content.BUILDINGS
Y = worlds.Y
PACK = ROOT / "combined" / "SVMC_Hearthwood.zip"
X, Z = 40.5, 40.5
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


class T:
    def __init__(self):
        folder = mc.WORK / "hearth_pack"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SVMC_Glum1.zip").write_bytes(PACK.read_bytes())
        worlds.ROOT = folder
        self.w = worlds.World("hearth")
        self.s = self.w.s
        # not peaceful: the test husks (Rotcaps underneath) must live long enough to be killed
        for command in ("difficulty easy", "gamerule advance_time false", "time set 6000", "gamerule spawn_mobs false"):
            self.s.cmd(command)
        self.gid = self.w.spawn(X, Z)
        # the NPCs have fixed blocks in the played world (content.py `at`): a floor there
        spots = [n.at for n in NPCS.values() if n.at]
        if spots:
            xs, zs = [a[0] for a in spots], [a[2] for a in spots]
            self.s.load_area(min(xs) - 8, min(zs) - 8, max(xs) + 8, max(zs) + 8)
            y = spots[0][1]
            self.s.cmd(f"fill {min(xs) - 4} {y - 1} {min(zs) - 4} {max(xs) + 4} {y - 1} {max(zs) + 4} minecraft:grass_block")
            self.s.cmd(f"fill {min(xs) - 4} {y} {min(zs) - 4} {max(xs) + 4} {y + 3} {max(zs) + 4} minecraft:air")
        self.w.set(self.gid, hold=0)
        self.s.cmd('function glum:tune {key:"attack",value:0}')

    def q(self, key):
        return self.w.score("vi", f"hwq.{key}")

    def progress(self, key):
        return self.w.score("vi", f"hwp.{key}")

    def can(self, function):
        """does this function succeed as vi? (`execute if function` cannot end a command)"""
        self.s.cmd("scoreboard players set #probe hw.tmp 0")
        self.s.cmd(f"execute as vi at vi if function {function} run scoreboard players set #probe hw.tmp 1")
        return self.w.score("#probe", "hw.tmp") == 1

    def second(self, n=1):
        self.s.tick(20 * n + 1)

    def has(self, item, n=1):
        ok, count, _ = self.s.cmd(f"clear vi {item} 0")
        return ok and count >= n

    def count(self, item):
        ok, count, _ = self.s.cmd(f"clear vi {item} 0")
        return count if ok else 0

    def pick(self, key, action):
        return self.s.cmd(f"execute as vi at vi run trigger hw.pick set {Q.code(QS[key], action)}")

    def talk(self, key):
        """stand next to the NPC and right-click its box"""
        ok, _, msg = self.s.cmd(f"data get entity @e[type=minecraft:mannequin,tag=hw.n.{key},limit=1] Pos")
        x, y, z = [float(v.rstrip("d")) for v in msg[0].split("[")[1].split("]")[0].split(", ")]
        self.s.cmd(f"tp vi {x} {y} {z - 1.5} 0 0")
        self.s.cmd(f"tag @e[type=minecraft:interaction,tag=hw.n.{key}] add t.{key}")
        return self.s.interact("vi", f"t.{key}")

    def use_blueprint(self):
        self.s.cmd("advancement revoke vi only hearth:build/use")
        self.s.cmd("scoreboard players reset vi hw.cd")
        r = self.s.use_air("vi")
        self.s.tick(3)
        self.s.close_menu("vi")
        self.s.tick(1)
        return r

    def blocks(self, block, x1, y1, z1, x2, y2, z2):
        """how many of these blocks are in the box (swapped to bedrock and back)"""
        ok, n, _ = self.s.cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} minecraft:bedrock replace {block}")
        if ok and n:
            self.s.cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} {block} replace minecraft:bedrock")
        return n if ok else 0


def layout_count(b, level, ch):
    return sum(1 for *_, c in B.cells(b, b.levels[level - 1]) if c == ch)


def run():
    t = T()
    s, w = t.s, t.w
    check("load: no hearth errors in the log", not [l for l in s.log if "hearth" in l and ("ERROR" in l or "Whilst" in l)])
    check("load: hearth is installed", s.test("if data storage hearth:config {installed:1b}"))

    # ---------------------------------------------------------------- first quest, by itself
    w.player("vi", X, Z + 6, 180)
    t.second(2)
    check("player is numbered", (w.score("vi", "hw.pid") or 0) >= 1, w.score("vi", "hw.pid"))
    check("first_spark starts by itself on step 1", t.q("first_spark") == 1, t.q("first_spark"))
    check("meet_birch waits for first_spark", (t.q("meet_birch") or 0) == 0, t.q("meet_birch"))
    s.cmd("execute as vi at vi run function hearth:listen/fell")
    check("felling a tree finishes step 1", t.q("first_spark") == 2, t.q("first_spark"))
    s.cmd("clear vi")
    w.throw("vi", X, Z, "minecraft:stick", 1)
    w.wait_for(lambda: w.get(t.gid, "seq") == 1, 60)
    w.wait_for(lambda: w.get(t.gid, "seq") == 0, 120)
    check("feeding a stick does not count for logs", (t.progress("first_spark") or 0) == 0, t.progress("first_spark"))
    w.throw("vi", X, Z, "minecraft:poplar_log", 4)
    eaten = w.wait_for(lambda: w.get(t.gid, "seq") == 1, 60)
    s.tick(2)
    check("feeding 4 logs finishes first_spark", eaten is not None and t.q("first_spark") == Q.DONE, t.q("first_spark"))
    check("first_spark rewards: bread", t.has("minecraft:bread", 4))
    check("advancement granted", s.test("if entity @a[name=vi,advancements={hearth:quests/first_spark=true}]"))
    w.wait_for(lambda: w.get(t.gid, "seq") == 0, 120)
    t.second()
    check("meet_birch and meet_moss start after", (t.q("meet_birch"), t.q("meet_moss")) == (1, 1), (t.q("meet_birch"), t.q("meet_moss")))
    check("dawn_patrol starts after", t.q("dawn_patrol") == 1, t.q("dawn_patrol"))
    check("giver quests do not start by themselves", (t.q("shelf_life") or 0) == 0, t.q("shelf_life"))

    # ---------------------------------------------------------------- NPCs
    s.cmd(f"tp vi {X} {Y} {Z + 2}")
    s.cmd("execute as vi at vi run function hearth:setup")
    check("setup: two mannequins and two click boxes", (w.count("@e[type=minecraft:mannequin,tag=hw.npc]"),
                                                         w.count("@e[type=minecraft:interaction,tag=hw.click]")) == (2, 2))
    s.cmd("execute as vi at vi run function hearth:setup")
    check("setup twice adds nobody", w.count("@e[tag=hw.npc_part]") == 4)
    for key, n in NPCS.items():
        x0, y0, z0 = n.at
        check(f"{n.name} stands on their block {n.at}",
              s.test(f"if entity @e[type=minecraft:mannequin,tag=hw.n.{key},x={x0 + 0.5},y={y0},z={z0 + 0.5},distance=..0.3]"),
              s.cmd(f"data get entity @e[type=minecraft:mannequin,tag=hw.n.{key},limit=1] Pos"))
    x0, y0, z0 = NPCS["moss"].at
    s.cmd(f"tp @e[tag=hw.n.moss] {x0 + 3.5} {y0} {z0 + 0.5}")
    t.second()
    check("an NPC moved off its block is put back within a second",
          s.test(f"if entity @e[type=minecraft:mannequin,tag=hw.n.moss,x={x0 + 0.5},y={y0},z={z0 + 0.5},distance=..0.3]")
          and s.test(f"if entity @e[type=minecraft:interaction,tag=hw.n.moss,x={x0 + 0.5},y={y0},z={z0 + 0.5},distance=..0.3]"))
    s.cmd("gamemode survival vi")
    clicked = t.talk("birch")
    s.tick(2)
    check("right-clicking Old Birch counts as talking", t.q("meet_birch") == Q.DONE, (clicked, t.q("meet_birch")))
    ok, value, _ = s.cmd("execute as vi at vi run function hearth:npc/birch/dialog")
    check("Birch's dialog shows (function returns 1)", ok and value == 1, (ok, value))
    check("shelf_life is offered", t.can("hearth:quest/shelf_life/available"))
    s.cmd(f"tp vi {X} {Y} {Z - 20}")
    t.pick("shelf_life", Q.CODE_ACCEPT)
    s.tick(2)
    check("accepting far from the giver is refused", (t.q("shelf_life") or 0) == 0, t.q("shelf_life"))
    t.talk("birch")
    t.pick("shelf_life", Q.CODE_ACCEPT)
    s.tick(2)
    check("accepting shelf_life by the button", t.q("shelf_life") == 1, t.q("shelf_life"))
    t.pick("shelf_life", Q.CODE_ACCEPT)
    s.tick(2)
    check("accepting twice does nothing", t.q("shelf_life") == 1, t.q("shelf_life"))
    s.cmd(f"tp vi {X} {Y} {Z + 2}")
    w.throw("vi", X, Z, "minecraft:shelf_mushroom", 1)
    w.wait_for(lambda: w.get(t.gid, "seq") == 1, 60)
    s.tick(2)
    check("feeding a mushroom makes shelf_life ready", t.q("shelf_life") == Q.READY, t.q("shelf_life"))
    t.talk("birch")
    t.pick("shelf_life", Q.CODE_HANDIN)
    s.tick(2)
    check("handing in shelf_life", t.q("shelf_life") == Q.DONE, t.q("shelf_life"))
    check("reward: the woodshed blueprint", s.test("if items entity vi container.* minecraft:paper[minecraft:custom_data~{hearth_bp:{key:\"woodshed\",level:1}}]"))
    t.pick("shelf_life", Q.CODE_HANDIN)
    s.tick(2)
    check("handing in twice gives nothing more", t.count("minecraft:paper") == 1, t.count("minecraft:paper"))
    w.wait_for(lambda: w.get(t.gid, "seq") == 0, 120)

    # ---------------------------------------------------------------- buildings
    t.pick("raise_shed", Q.CODE_ACCEPT)
    s.tick(2)
    check("raise_shed accepted", t.q("raise_shed") == 1, t.q("raise_shed"))
    shed = BS["woodshed"]
    px, pz = 40, 60                      # the player's block; facing south (rotation 0)
    s.cmd("clear vi")
    s.cmd('execute as vi run function hearth:blueprint {key:"woodshed",level:1}')
    s.cmd(f"tp vi {px + 0.5} {Y} {pz + 0.5} 0 0")
    box = (px - 4, Y - 1, pz + 1, px + 4, Y + 5, pz + 8)
    t.use_blueprint()
    check("no logs: nothing is built", w.count("@e[type=minecraft:marker,tag=hw.site]") == 0 and t.blocks("minecraft:poplar_planks", *box) == 0)
    check("no logs: the blueprint is kept", t.count("minecraft:paper") == 1)
    s.cmd("give vi minecraft:poplar_log 20")
    s.cmd(f"setblock {px} {Y + 1} {pz + 4} minecraft:stone")
    t.use_blueprint()
    check("something in the way: nothing is built", w.count("@e[type=minecraft:marker,tag=hw.site]") == 0 and t.count("minecraft:poplar_log") == 20)
    s.cmd(f"setblock {px} {Y + 1} {pz + 4} minecraft:air")
    t.use_blueprint()
    planks = t.blocks("minecraft:poplar_planks", *box)
    check("the woodshed is built", planks == layout_count(shed, 1, "P"), (planks, layout_count(shed, 1, "P")))
    check("it cost 12 logs and the blueprint", (t.count("minecraft:poplar_log"), t.count("minecraft:paper")) == (8, 0),
          (t.count("minecraft:poplar_log"), t.count("minecraft:paper")))
    site = "@e[type=minecraft:marker,tag=hw.b.woodshed,limit=1]"
    check("a marker records it", w.score(site, "hw.lvl") == 1 and w.score(site, "hw.rot") == 0
          and w.score(site, "hw.owner") == w.score("vi", "hw.pid"))
    check("barrels face the player", s.test(f"if block {px - 1} {Y} {pz + 5} minecraft:barrel[facing=north]"))
    check("raise_shed ready after building", t.q("raise_shed") == Q.READY, t.q("raise_shed"))
    t.talk("birch")
    t.pick("raise_shed", Q.CODE_HANDIN)
    s.tick(2)
    check("raise_shed handed in: two blueprints", t.q("raise_shed") == Q.DONE and t.count("minecraft:paper") == 2, t.count("minecraft:paper"))
    # upgrade
    s.cmd("clear vi minecraft:paper")
    s.cmd('execute as vi run function hearth:blueprint {key:"woodshed",level:2}')
    s.cmd("give vi minecraft:poplar_planks 24")
    s.cmd("give vi minecraft:stick 8")
    s.cmd(f"tp vi {px + 0.5} {Y} {pz - 4.5} 90 0")
    s.cmd("item replace entity vi weapon.mainhand from entity vi container.0")
    t.use_blueprint()
    planks = t.blocks("minecraft:poplar_planks", *box)
    check("upgrade: level 2 layout", w.score(site, "hw.lvl") == 2 and planks == layout_count(shed, 2, "P"),
          (w.score(site, "hw.lvl"), planks, layout_count(shed, 2, "P")))
    check("upgrade: paid", t.count("minecraft:poplar_planks") == 0 and t.count("minecraft:stick") == 0)
    # producer
    farm = BS["mushroom_farm"]
    fx, fz = 64, 40
    s.cmd("clear vi")
    s.cmd('execute as vi run function hearth:blueprint {key:"mushroom_farm",level:1}')
    s.cmd(f"tp vi {fx + 0.5} {Y} {fz + 0.5} 0 0")
    s.cmd("gamemode creative vi")
    t.use_blueprint()
    s.cmd("gamemode survival vi")
    check("creative builds for free", w.count("@e[type=minecraft:marker,tag=hw.b.mushroom_farm]") == 1)
    dx, dy, dz = B.offset(farm, 0, *farm.levels[0].produce.at)
    barrel = (fx + dx, Y + dy, fz + dz)
    check("the farm's barrel is where the layout says", s.test("if block {} {} {} minecraft:barrel".format(*barrel)), barrel)
    s.cmd('function hearth:tune {key:"produce_pct",value:2}')       # 120 s -> 2 s
    t.second(5)
    has = s.test("if items block {} {} {} container.* minecraft:shelf_mushroom".format(*barrel))
    check("the farm grows mushrooms into the barrel", has)
    s.cmd(f"tp vi {fx} {Y} {fz + 100}")
    s.cmd("data modify block {} {} {} Items set value []".format(*barrel))
    t.second(4)
    check("no player near: the farm rests", not s.test("if items block {} {} {} container.* *".format(*barrel)))
    s.cmd('function hearth:tune {key:"produce_pct",value:100}')

    # ---------------------------------------------------------------- kills, stats, stage, events
    s.cmd(f"tp vi {X} {Y} {Z + 6}")
    for i in range(3):
        s.cmd(f'summon minecraft:husk {X + 3} {Y} {Z + 8} {{Tags:["fr.keep","t.h"],NoAI:1b}}')
        s.cmd("damage @e[tag=t.h,limit=1] 1000 minecraft:player_attack by vi")
        s.tick(1)
    t.second()
    check("killing 3 Rotcaps finishes dawn_patrol", t.q("dawn_patrol") == Q.DONE, (t.q("dawn_patrol"), t.progress("dawn_patrol")))
    check("reward: an iron axe", t.has("minecraft:iron_axe"))
    t.second()
    check("night_watch starts after dawn_patrol", t.q("night_watch") == 1, t.q("night_watch"))
    # by day the Rotcap pack resets its night scores every second, so drive the watch by hand:
    # raid (phase 0) then lull (phase 1) in session 0
    for phase in (0, 1):
        s.cmd("scoreboard players set #session rc.night 0")
        s.cmd(f"scoreboard players set #phase rc.night {phase}")
        s.cmd("function hearth:event/raid_watch")
    s.tick(2)
    check("a raid ending near Glum finishes night_watch", t.q("night_watch") == Q.DONE, t.q("night_watch"))
    s.cmd("scoreboard players reset #phase rc.night")
    check("growing_flame started", t.q("growing_flame") == 1, t.q("growing_flame"))
    w.as_glum(t.gid, "function glum:set_stage {stage:2}")
    w.wait_for(lambda: w.get(t.gid, "stage") == 2, 1200, 20)
    t.second(2)
    check("Glum at stage 2 finishes growing_flame", t.q("growing_flame") == Q.DONE, t.q("growing_flame"))
    # timber: a statistic counted from when it was accepted
    t.talk("moss")
    check("talking to Moss", t.q("meet_moss") == Q.DONE, t.q("meet_moss"))
    stat = Q.stats(QS)["minecraft.mined:minecraft.poplar_log"]
    s.cmd(f"scoreboard players set vi {stat} 500")
    t.pick("timber", Q.CODE_ACCEPT)
    t.second()
    check("timber accepted, earlier chopping does not count", t.q("timber") == 1 and (t.progress("timber") or 0) == 0,
          (t.q("timber"), t.progress("timber")))
    s.cmd(f"scoreboard players add vi {stat} 32")
    t.second()
    check("32 more chopped: timber ready", t.q("timber") == Q.READY, (t.q("timber"), t.progress("timber")))
    t.talk("moss")
    t.pick("timber", Q.CODE_HANDIN)
    s.tick(2)
    check("timber handed in", t.q("timber") == Q.DONE)
    # the repeatable trade
    s.cmd("clear vi")
    t.pick("log_trade", Q.CODE_ACCEPT)
    s.tick(2)
    check("log_trade accepted", t.q("log_trade") == 1, t.q("log_trade"))
    s.cmd("give vi minecraft:poplar_log 10")
    t.pick("log_trade", Q.CODE_HANDIN)
    s.tick(2)
    check("10 logs: hand-in refused, logs kept", t.q("log_trade") == 1 and t.count("minecraft:poplar_log") == 10)
    s.cmd("give vi minecraft:poplar_log 10")
    t.second()
    t.pick("log_trade", Q.CODE_HANDIN)
    s.tick(2)
    check("20 logs: 16 taken, a mushroom given", t.count("minecraft:poplar_log") == 4 and t.has("minecraft:shelf_mushroom"),
          (t.count("minecraft:poplar_log"), t.count("minecraft:shelf_mushroom")))
    check("repeatable: back to not started, counted once", (t.q("log_trade"), w.score("vi", "hwc.log_trade")) == (0, 1),
          (t.q("log_trade"), w.score("vi", "hwc.log_trade")))
    check("and can be taken again", t.can("hearth:quest/log_trade/available"))

    # ---------------------------------------------------------------- auto-pickup near Glum
    s.cmd("clear vi")
    s.cmd(f"tp vi {X + 6} {Y} {Z + 6}")
    bx, bz = int(X) + 10, int(Z)
    s.cmd(f"setblock {bx} {Y} {bz} minecraft:oak_planks")
    s.cmd(f"setblock {bx} {Y} {bz} minecraft:air destroy")
    s.tick(3)
    check("a block broken near Glum: the drop goes into the player's inventory", t.has("minecraft:oak_planks")
          and w.count("@e[type=minecraft:item]") == 0, (t.count("minecraft:oak_planks"), w.count("@e[type=minecraft:item]")))
    s.cmd(f'summon minecraft:item {X + 8} {Y} {Z + 8} {{Item:{{id:"minecraft:rotten_flesh",count:2}}}}')
    s.tick(3)
    check("a drop with no thrower (mob, farm) near Glum: into the inventory", t.has("minecraft:rotten_flesh", 2), t.count("minecraft:rotten_flesh"))
    w.throw("vi", X + 2, Z + 2, "minecraft:stick", 1)
    s.tick(3)
    check("an item a player throws stays where it lands", w.count("@e[type=minecraft:item,nbt={Item:{id:\"minecraft:stick\"}}]") == 1)
    s.cmd("kill @e[type=minecraft:item]")
    s.cmd(f"tp vi {X + 40} {Y} {Z}")
    s.cmd(f'summon minecraft:item {X + 40} {Y} {Z + 2} {{Item:{{id:"minecraft:apple",count:1}},PickupDelay:32767}}')
    s.tick(3)
    check("farther than 33 blocks from Glum: drops stay on the ground", w.count("@e[type=minecraft:item]") == 1)
    s.cmd("kill @e[type=minecraft:item]")

    # ---------------------------------------------------------------- commands
    s.cmd("scoreboard players set vi quests 1")
    s.tick(2)
    check("/trigger quests resets", w.score("vi", "quests") == 0)
    s.cmd('execute as vi run function hearth:tune {key:"produce_pct",value:5000}')
    check("tune refuses out-of-range values", s.test("if score #produce_pct hw.cfg matches 100"))
    s.cmd("execute as vi run function hearth:reset_quests")
    check("reset_quests forgets", (t.q("first_spark") or 0) == 0)
    s.cmd(f"tp vi {fx + 0.5} {Y} {fz + 0.5}")
    s.cmd("execute as vi at vi run function hearth:remove_building")
    check("remove_building forgets the farm", w.count("@e[type=minecraft:marker,tag=hw.b.mushroom_farm]") == 0)
    s.cmd(f"tp vi {X} {Y} {Z + 2}")
    s.cmd("execute as vi at vi run function hearth:uninstall")
    t.second()
    check("uninstall: NPCs and sites gone", w.count("@e[tag=hw.npc_part]") == 0 and w.count("@e[tag=hw.site]") == 0)
    check("uninstall: objectives gone", not s.cmd("scoreboard players get vi hw.pid")[0])
    check("uninstall: the woodshed's blocks stay", t.blocks("minecraft:poplar_planks", *box) > 0)
    check("Glum still fine", w.count("@e[type=minecraft:item_display,tag=gl.root]") == 1)
    errors = [l[:400] for l in s.log if "hearth" in l and ("ERROR" in l or "Whilst" in l or "Unknown" in l)]
    check("no hearth errors during the run", not errors, errors[:3])
    s.close()
    failed = [k for k, v in checks.items() if not v]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} passed")
    return not failed


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
