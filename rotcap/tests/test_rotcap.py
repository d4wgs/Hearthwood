"""The Rotcaps on a flat floor in the real 26.3 server engine, inside the combined pack.

    python combined/build.py
    python rotcap/tests/test_rotcap.py [core] [hooks]

core   every kind: body, rising, walking, attacking, ledges, being hurt, death, commands
hooks  that abilities can be added later: from another pack, and from the kinds table
"""
import copy
import json
import math
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
for folder in (ROOT / "testlib", ROOT / "rotcap" / "generator"):
    sys.path.insert(0, str(folder))

import mc  # noqa: E402
import world as worlds  # noqa: E402
from rotgen import anim, datapack, types as T  # noqa: E402
from rotgen.pack import Pack  # noqa: E402

Y = worlds.Y
COMBINED = ROOT / "combined" / "SVMC_Hearthwood.zip"
MOB = "type=minecraft:husk,tag=rc.mob"
PART = "type=minecraft:item_display,tag=rc.part"
BAIT = "type=minecraft:villager,tag=rc.bait"
X, Z = 40.5, 40.5
checks = {}
errors = []


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass
SECTION = ""


def section(name):
    global SECTION
    SECTION = name
    if SHOW_ALL:
        print(f"== {name}", flush=True)


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  " + (f"({SECTION}) " if SECTION else "")) + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


class Arena:
    """a Glum in the middle of a flat floor, with commands to measure things round him"""

    def __init__(self, name, pack, raids=False):
        folder = mc.WORK / f"{name}_pack"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SVMC_Glum1.zip").write_bytes(pack.read_bytes())
        worlds.ROOT = folder
        self.w = worlds.World(name)
        self.s = self.w.s
        # the night must last: daybreak would wither every Rotcap that came in the dark
        for command in ("difficulty normal", "gamerule spawn_mobs false", "gamerule advance_time false", "time set 15000"):
            self.s.cmd(command)
        self.gid = self.w.spawn(X, Z)
        self.w.player("vi", X, Z + 30)
        self.s.cmd("gamemode creative vi")
        self.s.cmd('function glum:tune {key:"attack",value:0}')
        if not raids:       # time 15000 is inside the night raid: keep the field to the test's own Rotcaps
            self.s.cmd('function rotcap:tune {key:"night_on",value:0}')
        self.w.set(self.gid, hold=0)

    def count(self, selector):
        return self.w.count(f"@e[{selector}]")

    def numbers(self, command):
        message = self.s.cmd(command)[2][0].split("data: ")[-1]
        return [float(v) for v in re.findall(r"-?\d+\.?\d*(?:E-?\d+)?(?=[dfbs]?\b)", message)]

    def pos(self, selector):
        return self.numbers(f"data get entity @e[{selector},limit=1] Pos")

    def score(self, selector, objective):
        return self.w.score(f"@e[{selector},limit=1]", objective)

    def away(self, selector=MOB):
        p = self.pos(selector)
        return math.hypot(p[0] - X, p[2] - Z)

    def stage(self, n):
        if self.w.get(self.gid, "stage") != n:
            self.w.as_glum(self.gid, f"function glum:set_stage {{stage:{n}}}")
            self.w.wait_for(lambda: self.w.get(self.gid, "seq") == 0 and self.w.get(self.gid, "stage") == n, 200)
        self.heal()

    def heal(self):
        self.w.as_glum(self.gid, "function glum:health/full")
        self.w.set(self.gid, shield=0, fuel=64 * 2 ** (self.w.get(self.gid, "stage") - 1))

    def summon(self, key, dist=9.0, dx=0.0):
        self.s.cmd(f"execute positioned {X + dx} {Y} {Z + dist} rotated 180 0 run function rotcap:summon/{key}")

    def clear(self):
        self.s.cmd("function rotcap:dispel")
        self.s.tick(40)
        self.s.cmd("kill @e[type=minecraft:item]")

    def watch_blows(self, ticks, every=100):
        """[(tick, health Glum lost, distance)], keeping him alive"""
        self.heal()
        blows, last = [], self.w.get(self.gid, "health")
        for t in range(ticks):
            self.s.tick(1)
            now = self.w.get(self.gid, "health")
            if last - now >= 2:
                blows.append((t, last - now, round(self.away(), 2) if self.count(MOB) else None))
                if now <= T.KINDS["mother_rot"].damage * 2:
                    self.heal()
                    now = self.w.get(self.gid, "health")
            last = now
        return blows

    def close(self):
        errors.extend(l[:300] for l in self.s.log if "/ERROR]" in l or "Failed to execute function" in l
                      or "Failed to load" in l or "Whilst parsing" in l or "Failed to instantiate" in l)
        self.s.close()


def core():
    a = Arena("rotcap_core", COMBINED)
    s = a.s
    check("the pack loaded, with settings for every kind",
          all(s.cmd(f"scoreboard players get #damage_{k} rc.cfg")[0] for k in T.KINDS))
    for key, k in T.KINDS.items():
        section(key)
        a.stage(k.stage)
        a.clear()
        s.cmd(f"execute positioned {X} {Y} {Z + 9} rotated 180 0 run function rotcap:summon")
        s.tick(1)
        parts = len(anim.PARTS[key])
        riding = s.cmd(f"execute as @e[{MOB}] on passengers run scoreboard players add #riding_{key} rc.tmp 1")[0]
        check(f"{key}: summon matches Glum's stage {k.stage}, one husk carrying {parts} parts",
              a.count(f"{MOB},tag=rc.t.{key}") == 1 and a.count(PART) == parts and riding
              and s.cmd(f"scoreboard players get #riding_{key} rc.tmp")[1] == parts, (a.count(MOB), a.count(PART)))
        lift = a.pos("tag=rc.core")[1] - a.pos(MOB)[1]
        check(f"{key}: passengers sit where the generator thinks ({lift:.4f})", abs(lift - datapack.attach(k)) < 0.003,
              datapack.attach(k))
        health = a.numbers(f"data get entity @e[{MOB},limit=1] Health")[0]
        check(f"{key}: {k.health} health, sized {k.body}", health == k.health
              and str(k.body) in s.cmd(f"attribute @e[{MOB},limit=1] minecraft:scale get")[2][0], health)
        check(f"{key}: holds still while rising", a.score(MOB, "rc.state") == 3
              and s.cmd(f"data get entity @e[{MOB},limit=1] NoAI")[2][0].endswith("1b"))
        s.tick(30)
        check(f"{key}: then wakes, and a villager waits inside Glum",
              not s.cmd(f"data get entity @e[{MOB},limit=1] NoAI")[2][0].endswith("1b") and a.count(BAIT) == 1)
        # walking
        a.clear()
        a.summon(key, 20)
        s.tick(50)
        start = a.away()
        moving = f"@e[{PART},tag=rc.p.{'roots_r' if key == 'mother_rot' else 'leg_r'},limit=1]"
        seen, states = set(), set()
        for _ in range(10):
            s.tick(3)
            seen.add(s.cmd(f"data get entity {moving} transformation.left_rotation")[2][0])
            states.add(a.score(MOB, "rc.state"))
        check(f"{key}: walks to him ({start:.1f} -> {a.away():.1f}) with a walk cycle ({len(seen)} poses)",
              a.away() < start - 0.8 and 1 in states and len(seen) >= 4, states)
        yaw = (a.numbers(f"data get entity @e[{MOB},limit=1] Rotation")[0],
               a.numbers("data get entity @e[tag=rc.core,limit=1] Rotation")[0])
        check(f"{key}: the body turns with it", abs((yaw[0] - yaw[1] + 180) % 360 - 180) < 30, yaw)
        # attacking
        w_ticks = 460
        s.tick(80)
        blows = a.watch_blows(w_ticks)
        gaps = [b[0] - c[0] for c, b in zip(blows, blows[1:])]
        check(f"{key}: strikes him ({len(blows)} hits)", len(blows) >= 3, blows[:4])
        check(f"{key}: each takes {k.damage} health", blows and all(b[1] == k.damage for b in blows), [b[1] for b in blows])
        check(f"{key}: hits are spaced like the Snuffer's", gaps and min(gaps) >= 55 and sorted(gaps)[len(gaps) // 2] <= 90, gaps)
        reach = T.STAGES[k.stage][0] + k.reach
        check(f"{key}: stops short of his middle", blows and 0.5 <= blows[-1][2] <= reach + 0.9, (blows[-1][2] if blows else None, reach))
        # a ledge
        ix, iz = int(X), int(Z)
        a.clear()
        s.cmd(f"fill {ix-2} {Y} {iz-2} {ix+2} {Y} {iz+2} minecraft:grass_block")
        s.cmd(f"execute as @e[type=minecraft:item_display,tag=gl.root] at @s run tp @s {X} {Y + 1} {Z}")
        a.w.set(a.gid, lvl=-1)
        s.tick(5)
        a.summon(key, 7, 1.3)
        hits = a.watch_blows(700)
        check(f"{key}: climbs a one-block ledge to him ({len(hits)} hits)", len(hits) >= 3, [h[0] for h in hits])
        a.clear()
        s.cmd(f"fill {ix-2} {Y} {iz-2} {ix+2} {Y} {iz+2} minecraft:air")
        s.cmd(f"execute as @e[type=minecraft:item_display,tag=gl.root] at @s run tp @s {X} {Y} {Z}")
        a.w.set(a.gid, lvl=-1)
        s.tick(5)
        # Glum fights it
        s.cmd('function glum:tune {key:"attack",value:1}')
        a.heal()
        a.w.set(a.gid, swing=0, hits=0)
        a.summon(key, 5)
        struck = a.w.wait_for(lambda: a.w.get(a.gid, "hits") >= 2, 700, 5)
        check(f"{key}: Glum strikes it back", struck is not None
              and (a.count(MOB) == 0 or a.numbers(f"data get entity @e[{MOB},limit=1] Health")[0] < k.health))
        s.cmd('function glum:tune {key:"attack",value:0}')
        a.clear()
        # hurt, provoked, death
        s.cmd("gamemode survival vi")
        s.cmd("effect give vi minecraft:resistance infinite 4 true")
        a.summon(key, 10)
        s.cmd(f"tp vi {X + 3} {Y} {Z + 10}")
        s.tick(60)
        on = f"execute as @e[{MOB}] on target if entity @s"
        check(f"{key}: ignores a player who leaves it alone", s.cmd(on + "[tag=rc.bait]")[0])
        s.cmd(f"damage @e[{MOB},limit=1] 4 minecraft:player_attack by vi")
        s.tick(1)
        tint = 'data get entity @e[tag=rc.core,limit=1] item.components."minecraft:custom_model_data".colors[0]'
        red = "16737380" in s.cmd(tint)[2][0]
        s.tick(20)
        check(f"{key}: flashes red when hurt, then back", red and "16777215" in s.cmd(tint)[2][0])
        turned = False                      # the game's retaliation comes and goes: watch for it
        for _ in range(30):
            s.tick(1)
            turned = turned or s.cmd(on + "[type=minecraft:player]")[0]
        check(f"{key}: turns on the player who hit it", turned)
        s.cmd(f"tp vi {X} {Y} {Z + 40}")
        s.tick(220)
        check(f"{key}: goes back to Glum", s.cmd(on + "[tag=rc.bait]")[0])
        s.cmd("gamemode creative vi")
        s.cmd("kill @e[type=minecraft:item]")
        s.cmd(f"damage @e[{MOB},limit=1] 500 minecraft:player_attack by vi")
        s.tick(2)
        folding = (a.count(MOB), a.count(PART))
        s.tick(30)
        check(f"{key}: killed, folds up and leaves nothing", folding == (0, parts) and a.count(PART) == 0
              and a.count("type=minecraft:item") == 0, (folding, a.count(PART), a.count("type=minecraft:item")))
    rotten(a)
    shared(a)
    a.close()


def rotten_only():
    a = Arena("rotcap_rotten", COMBINED)
    rotten(a)
    a.close()


def rotten(a):
    """the Forest pack's hooks: a rotten tree wakes as Rotcaps that hunt its chopper, a trunk crushes them"""
    section("rotten")
    s = a.s
    a.clear()
    a.stage(1)
    on = f"execute as @e[{MOB},tag=rc.woken] on target if entity @s"
    a.w.player("ch", X + 12, Z - 14, 0.0)
    s.cmd("effect give ch minecraft:resistance infinite 4 true")
    s.cmd("scoreboard players set ch fr.pid 77")
    s.cmd("scoreboard players set #rot_pid fr.tmp 77")

    def wake(size, knot):
        s.cmd(f"scoreboard players set #rot_size fr.tmp {size}")
        s.cmd(f"scoreboard players set #rot_knot fr.tmp {knot}")
        s.cmd(f"execute positioned {X + 12} {Y} {Z - 9} rotated 180 0 run function #forest:hooks/rotten_wake")
        s.tick(1)

    wake(2, 1)
    hp = a.numbers(f"data get entity @e[{MOB},tag=rc.woken,limit=1] Health")
    check("rotten_wake size 2: one Capling, woken, knowing its chopper",
          a.count(f"{MOB},tag=rc.woken,tag=rc.t.capling") == 1 and a.count(MOB) == 1
          and a.score(f"{MOB},tag=rc.woken", "rc.prey") == 77, a.count(MOB))
    check("a hit heartknot halves its health (and rc.hp matches, so no flash)",
          hp and hp[0] == T.KINDS["capling"].health / 2 and a.score(MOB, "rc.hp") == T.KINDS["capling"].health * 5, hp)
    hunted = False
    for _ in range(60):
        s.tick(5)
        hunted = hunted or s.cmd(on + "[name=ch]")[0]
    check("it rises, then goes for its chopper, not Glum", hunted)
    s.tick(160)
    check("and keeps after them while they stay near", s.cmd(on + "[name=ch]")[0])
    a.w.tp("ch", X + 12, Z - 50)
    turned = None
    for t in range(0, 300, 10):
        s.tick(10)
        if s.cmd(f"execute as @e[{MOB}] on target if entity @s[tag=rc.bait]")[0]:
            turned = t + 10
            break
    check("they get away: it turns to Glum", turned and a.count(f"{MOB},tag=rc.woken") == 0,
          (turned, a.count(f"{MOB},tag=rc.woken"), s.cmd(f"execute as @e[{MOB}] on target if entity @s[name=ch]")[0]))
    a.clear()
    wake(1, 0)
    check("rotten_wake size 1: three Sporelings at full health",
          a.count(f"{MOB},tag=rc.woken,tag=rc.t.sporeling") == 3 and a.count(MOB) == 3
          and a.numbers(f"data get entity @e[{MOB},limit=1] Health")[0] == T.KINDS["sporeling"].health)
    a.clear()
    wake(3, 0)
    check("rotten_wake size 3: a Shelfback", a.count(f"{MOB},tag=rc.t.shelfback,tag=rc.woken") == 1)
    a.clear()
    # a trunk falls east from x+12 over a Capling 4 blocks out; another stands off the line
    a.stage(2)
    for tag, dz in (("t.under", 20), ("t.beside", 26)):
        s.cmd(f"execute positioned {X + 16} {Y} {Z - dz} rotated 90 0 run function rotcap:summon/capling")
        s.cmd(f"tag @e[{MOB},tag=rc.fresh] add {tag}")
    s.tick(80)
    for tag, dz in (("t.under", 20), ("t.beside", 26)):
        s.cmd(f"data merge entity @e[{MOB},tag={tag},limit=1] {{NoAI:1b}}")
        s.cmd(f"tp @e[{MOB},tag={tag},limit=1] {X + 16} {Y} {Z - dz}")
    s.cmd(f"summon minecraft:marker {X + 12} {Y} {Z - 20} {{Tags:[\"t.trunk\"],Rotation:[-90f,0f]}}")
    s.cmd("scoreboard players set @e[tag=t.trunk] fr.h 8")
    before = sorted(a.numbers(f"data get entity @e[{MOB},tag=t.under,limit=1] Health"))
    s.cmd("execute as @e[tag=t.trunk] at @s run function #forest:hooks/trunk_impact")
    s.tick(2)
    near = a.numbers(f"data get entity @e[{MOB},tag=t.under,limit=1] Health")
    far = a.numbers(f"data get entity @e[{MOB},tag=t.beside,limit=1] Health")
    cap = T.KINDS["capling"].health
    check("a toppling trunk deals 20 to the Rotcap under it, once, and spares the one beside it",
          before and near and far and abs(before[0] - near[0] - 20) < 0.05 and far[0] == before[0], (before, near, far))
    s.cmd("kill @e[tag=t.trunk]")
    s.cmd("kick ch")
    a.clear()


def shared(a=None):
    s = None
    if a is None:
        a = Arena("rotcap_shared", COMBINED)
    s = a.s
    section("shared")
    for n in (1, 2, 3, 4):
        a.stage(n)
        a.clear()
        s.cmd(f"execute positioned {X} {Y} {Z} run function rotcap:ambush")
        s.tick(2)
        want = next(key for key, k in T.KINDS.items() if k.stage == n)
        check(f"ambush at stage {n} raises a {want} at the edge", a.count(f"{MOB},tag=rc.t.{want}") == 1 and 11 <= a.away() <= 20,
              a.count(MOB))
    a.clear()
    s.cmd("execute as vi at vi run function rotcap:spawn_kind {kind:\"shelfback\"}")
    s.tick(2)
    check("spawn_kind raises the chosen one", a.count(f"{MOB},tag=rc.t.shelfback") == 1)
    a.clear()
    check("dispel removes husk, body and villager", a.count(MOB) == 0 and a.count(PART) == 0 and a.count(BAIT) == 0)
    s.cmd('function rotcap:tune {key:"damage_sporeling",value:11}')
    a.stage(1)
    a.summon("sporeling", 5)
    got = a.watch_blows(200)
    check("tune changes what a hit takes", got and got[0][1] == 11, got[:2])
    s.cmd('function rotcap:tune {key:"damage_sporeling",value:3}')
    a.clear()
    a.summon("capling", 8)
    s.tick(40)
    s.cmd("time set 1000")
    s.tick(60)
    check("one that came at night withers at daybreak", a.count(MOB) == 0 and a.count(PART) == 0, (a.count(MOB), a.count(PART)))
    a.summon("capling", 8)
    s.tick(200)
    check("one summoned by day stays, forest mob rules included", a.count(MOB) == 1, a.count(MOB))
    a.clear()
    s.cmd("time set 15000")
    a.w.set(a.gid, health=0, out=1)
    a.w.as_glum(a.gid, "function glum:health/go_out")
    a.summon("capling", 8)
    s.tick(100)
    check("a Glum whose flame is out is left alone", a.count(BAIT) == 0 and a.score(MOB, "rc.state") != 2)
    a.heal()
    a.clear()
    # a world that had the Snuffer
    s.cmd("scoreboard objectives add sn.cfg dummy")
    s.cmd("data modify storage snuffer:config installed set value 1b")
    s.cmd(f'summon minecraft:husk {X} {Y} {Z + 20} {{NoAI:1b,Tags:["sn.mob","fr.keep"]}}')
    s.cmd(f'summon minecraft:item_display {X} {Y} {Z + 20} {{Tags:["sn.part"]}}')
    s.cmd("reload")
    s.tick(30)
    check("an old Snuffer, its scores and settings are cleared away",
          a.count("tag=sn.mob") + a.count("tag=sn.part") == 0 and not s.cmd("scoreboard players get #x sn.cfg")[0]
          and not s.cmd("scoreboard players add #x sn.cfg 1")[0] and not s.cmd("data get storage snuffer:config installed")[0])
    s.cmd(f'summon minecraft:husk {X} {Y} {Z + 20} {{NoAI:1b,Tags:["sn.mob","fr.keep"]}}')
    s.tick(20)
    check("also one that loads later", a.count("tag=sn.mob") == 0)
    for i, key in enumerate(T.KINDS):
        a.summon(key, 10, i * 4 - 6)
    s.tick(100)
    check("one of each at once", a.count(MOB) == 4 and a.count(PART) == sum(len(p) for p in anim.PARTS.values()))
    s.cmd("function rotcap:uninstall")
    s.tick(40)
    check("uninstall removes everything", a.count(MOB) + a.count(PART) + a.count(BAIT) == 0
          and not s.cmd("scoreboard players get #speed rc.cfg")[0])
    if "shared" in sys.argv[1:]:
        a.close()


def variant(target):
    """the combined pack with a second move added to the Sporeling through the kinds table"""
    kinds = copy.deepcopy(T.KINDS)
    kinds["sporeling"].moves.append(T.Move("spit", effect="", reach=4.0, when="if score #spit t.h matches 1"))
    kinds["sporeling"].reach = 3.0
    pack = Pack()
    datapack.generate(pack, kinds)
    with zipfile.ZipFile(COMBINED) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            if not (name.startswith("data/rotcap/")):
                new.writestr(name, old.read(name))
        for name, data in pack.files.items():
            if name.startswith("data/rotcap/"):
                new.writestr(name, data)


def addon(path):
    """another datapack that gives kinds abilities, without touching the Rotcap pack"""
    functions = {
        "brood": ['function rotcap:minion {kind:"sporeling"}'],
        "impact": ["scoreboard players add #impact t.h 1", "particle minecraft:explosion ~ ~1 ~"],
        "spawned": ["scoreboard players add #spawned t.h 1"],
        "died": ["scoreboard players add #died t.h 1", "summon minecraft:marker ~ ~ ~ {Tags:[\"t.grave\"]}"],
        "hurt": ["scoreboard players add #hurt t.h 1"],
        "ticking": ["execute if score @s rc.skill matches 0 run function test:skill"],
        "skill": ["scoreboard players add #skill t.h 1", "scoreboard players set @s rc.skill 40"],
        "spit": ["scoreboard players add #spits t.h 1"],
        "slam": ["scoreboard players add #slams t.h 1"],
    }
    tags = {"mother_rot/think": "brood", "capling/on_impact": "impact", "capling/on_spawn": "spawned",
            "capling/on_death": "died", "capling/on_hurt": "hurt", "shelfback/tick": "ticking",
            "sporeling/move/spit": "spit", "sporeling/move/slam": "slam"}
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("pack.mcmeta", json.dumps({"pack": {"description": "test abilities", "min_format": [121, 0],
                                                       "max_format": [121, 0]}}))
        for name, lines in functions.items():
            z.writestr(f"data/test/function/{name}.mcfunction", "\n".join(lines) + "\n")
        for hook, name in tags.items():
            z.writestr(f"data/rotcap/tags/function/hook/{hook}.json", json.dumps({"values": [f"test:{name}"]}))


def hooks():
    target = mc.WORK / "rotcap_variant.zip"
    mc.WORK.mkdir(parents=True, exist_ok=True)
    variant(target)
    a = Arena("rotcap_hooks", target)
    s = a.s
    packs = s.root / "universe/w/datapacks"
    addon(packs / "zz_abilities.zip")
    s.cmd("reload")
    s.tick(10)
    s.cmd('datapack enable "file/zz_abilities.zip"')
    s.tick(40)
    s.cmd("scoreboard objectives add t.h dummy")
    for name in ("impact", "spawned", "died", "hurt", "skill", "spits", "slams", "spit"):
        s.cmd(f"scoreboard players set #{name} t.h 0")
    get = lambda name: a.w.score(f"#{name}", "t.h")
    check("another pack can be added beside it", "zz_abilities" in s.cmd("datapack list enabled")[2][0])
    # events
    a.stage(2)
    a.summon("capling", 6)
    s.tick(2)
    check("on_spawn runs once for each", get("spawned") == 1, get("spawned"))
    blows = a.watch_blows(260)
    check("on_impact runs with every attack", blows and get("impact") >= len(blows), (len(blows), get("impact")))
    s.cmd(f"damage @e[{MOB},limit=1] 3 minecraft:generic")
    s.tick(3)
    check("on_hurt runs when it is hurt", get("hurt") == 1, get("hurt"))
    s.cmd(f"kill @e[{MOB}]")
    s.tick(40)
    grave = a.pos("tag=t.grave") if a.count("tag=t.grave") else None
    check("on_death runs once, where it died", get("died") == 1 and grave and abs(grave[1] - Y) < 0.6, (get("died"), grave))
    a.summon("shelfback", 14)
    s.tick(125)
    check("a tick hook with its own cooldown (rc.skill)", get("skill") in (3, 4), get("skill"))
    a.clear()
    # a new move from the table: where it stops, what it does
    a.stage(1)
    s.cmd("scoreboard players set #spit t.h 1")
    a.summon("sporeling", 12)
    s.tick(200)
    far = a.away()
    blows = a.watch_blows(200)
    check(f"a move added in the table is chosen and runs its own effect, from {far:.1f} blocks",
          get("spits") >= 2 and get("slams") == 0 and not blows and far > 3.2, (get("spits"), get("slams"), len(blows)))
    s.cmd("scoreboard players set #spit t.h 0")
    before = get("spits")
    s.tick(200)
    check("and the first move returns when its condition ends", get("slams") >= 1 and get("spits") - before <= 1,
          (get("slams"), get("spits") - before))
    a.clear()
    # minions
    a.stage(4)
    a.summon("mother_rot", 12)
    s.tick(160)
    mother = a.score(f"{MOB},tag=rc.t.mother_rot", "rc.id")
    owned = a.w.count(f"@e[{MOB},tag=rc.minion,scores={{rc.parent={mother}}}]")
    check(f"a hook can raise minions, up to the limit of 4 ({owned})", owned == 4 and a.count(f"{MOB},tag=rc.t.sporeling") == 4,
          (owned, a.count(MOB)))
    a.heal()
    s.cmd(f"kill @e[{MOB},tag=rc.minion,limit=2]")
    s.tick(60)
    check("fallen minions are replaced, never beyond the limit",
          a.w.count(f"@e[{MOB},tag=rc.minion,scores={{rc.parent={mother}}}]") == 4)
    a.clear()
    s.cmd('function rotcap:tune {key:"max_alive",value:3}')
    a.summon("mother_rot", 12)
    s.tick(120)
    check("and never beyond max_alive in all", a.count(MOB) == 3, a.count(MOB))
    check("only a Rotcap may raise one", not s.cmd('function rotcap:minion {kind:"sporeling"}')[1] and a.count(MOB) == 3)
    a.close()


def night():
    """the automatic night raid: from 14000 to 22000 the field is kept at night_max (4) Rotcaps"""
    a = Arena("rotcap_night", COMBINED, raids=True)
    s = a.s
    section("night")
    tune = lambda key, value: s.cmd(f'function rotcap:tune {{key:"{key}",value:{value}}}')
    score = lambda name, obj="rc.night": a.w.score(f"#{name}", obj)
    for key, value in (("night_start", 14000), ("night_end", 22000), ("night_max", 4), ("night_gap", 6),
                       ("night_on", 1), ("night_range", 60)):
        check(f"night setting {key} defaults to {value}", s.cmd(f"scoreboard players get #{key} rc.cfg")[1] == value,
              s.cmd(f"scoreboard players get #{key} rc.cfg")[1])
    check("the raid/lull settings are gone", not s.test("data storage rotcap:config night_quota")
          and not s.test("data storage rotcap:config night_waves"))
    tune("night_gap", 1)                      # rise quickly: the time of day stays frozen in the test
    a.stage(1)
    peak = [0]

    def hold(seconds, heal=True):
        """run, keeping Glum healthy (that also clears gl.dark, so not when testing it); the most
        Rotcaps seen at once, sampled every half second"""
        top = 0
        for _ in range(seconds * 2):
            s.tick(10)
            if heal:
                a.heal()
            top = max(top, a.count(MOB))
        peak[0] = max(peak[0], top)
        return top

    def fresh(time, on=True):
        """clear the field and set the time of day; raids are off while clearing so none rise meanwhile"""
        tune("night_on", 0)
        a.clear()
        s.cmd(f"time set {time}")
        if on:
            tune("night_on", 1)
        s.tick(25)

    fresh(6000)
    check("by day nothing rises and the night is forgotten", hold(8) == 0 and score("session") == -1, score("session"))
    fresh(13500)
    check("dusk before 14000: nothing rises yet", hold(8) == 0, score("session"))
    fresh(14100)
    top = hold(15)
    check("from 14000: Rotcaps rise on their own, up to 4 at once, never more", top == 4, top)
    check("the raid is on", score("session") == 0 and score("phase") == 0, (score("session"), score("phase")))
    for _ in range(3):
        s.cmd(f"kill @e[{MOB},limit=2]")
        s.tick(20)
        hold(8)
    check("killed ones keep being replaced: back to 4, no quota", a.count(MOB) == 4 and score("spawned") >= 10,
          (a.count(MOB), score("spawned")))
    fresh(21800)
    check("late in the night it still keeps 4", hold(12) == 4, a.count(MOB))

    # conditions
    fresh(15000, on=False)
    s.cmd(f'execute as @e[type=minecraft:item_display,tag=gl.root] run tag @s add gl.dark')
    tune("night_on", 1)
    check("a Glum that is out is not raided", hold(10, heal=False) == 0)
    s.cmd(f'execute as @e[type=minecraft:item_display,tag=gl.root] run tag @s remove gl.dark')
    s.cmd(f"tp vi {X} {Y} {Z + 150}")
    s.tick(40)
    a.clear()
    check("no player near him: no raid", hold(10) == 0)
    # night_range 60: measured from the player's feet to Glum
    for far, rises in ((55, True), (65, False)):
        tune("night_on", 0)
        s.cmd(f"tp vi {X} {Y} {Z + far}")
        s.tick(20)
        a.clear()
        tune("night_on", 1)
        top = hold(12)
        check(f"a player {far} blocks from Glum: Rotcaps {'rise' if rises else 'stay away'}", (top >= 1) == rises, top)
    s.cmd(f"tp vi {X} {Y} {Z + 150}")
    s.tick(40)
    a.clear()
    s.cmd(f"tp vi {X} {Y} {Z + 30}")
    tune("night_on", 0)
    s.tick(40)
    check("night_on 0 switches the raids off", hold(10) == 0)
    tune("night_on", 1)
    tune("night_max", 2)
    check("night_max 2 holds at 2", hold(15) == 2, a.count(MOB))
    tune("night_max", 4)
    hold(10)

    # 22000: the raid ends and the night's Rotcaps wither
    s.cmd("time set 22000")
    s.tick(21)
    check("at 22000 the raid ends (Hearth sees phase 1 for a second)", score("phase") == 1, (score("phase"), score("session")))
    s.tick(60)
    check("at 22000 every night Rotcap withers", a.count(MOB) == 0, a.count(MOB))
    check("then the night is forgotten", score("session") == -1, score("session"))
    check("nothing rises after 22000", hold(8) == 0)
    check("at no time more than 4 Rotcaps were about", peak[0] <= 4, peak[0])
    a.clear()
    a.close()


def main():
    wanted = [a for a in sys.argv[1:] if a != "--all"] or ["core", "hooks", "night"]
    sys.argv = [sys.argv[0]] + wanted
    for name in wanted:
        {"core": core, "hooks": hooks, "shared": shared, "night": night, "rotten": rotten_only}[name]()
    global SECTION
    SECTION = ""
    check("no server errors", not errors, sorted(set(errors))[:6])
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
