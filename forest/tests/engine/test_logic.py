"""Gameplay tests in the real 26.3 server engine with simulated players (no game client).

    python forest/tests/engine/test_logic.py            all scenarios
    python forest/tests/engine/test_logic.py fell unload
    python forest/tests/engine/test_logic.py --all      also print the checks that pass
"""
import math, re, sys, time, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
Y = 4                     # first air block above the test floor
X0, Z0, COLS, ROWS = 320, 320, 12, 5
SPACING = 24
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
        print(("  ok    " if condition else "  FAIL  " + (f"({SECTION}) " if SECTION else "")) + name + (f"   [{detail}]" if detail else ""))


class World:
    def __init__(self, name="logic"):
        self.s = mc.Server(datapack=ROOT / "SVMC_Forest1.zip", name=name)
        s = self.s
        s.cmd("difficulty peaceful")
        x1, z1 = X0 - 16, Z0 - 16
        x2, z2 = X0 + COLS * SPACING + 15, Z0 + ROWS * SPACING + 15
        s.load_area(x1, z1, x2, z2)
        for x in range(x1, x2, 16):
            for z in range(z1, z2, 16):
                s.cmd(f"fill {x} {Y} {z} {x+15} {Y+27} {z+15} minecraft:air")
                s.cmd(f"fill {x} {Y-1} {z} {x+15} {Y-1} {z+15} minecraft:grass_block")
                s.cmd(f"fillbiome {x} {Y-8} {z} {x+15} {Y+31} {z+15} minecraft:dappled_forest")
        s.tick(5)
        self.slot = 0
        # most scenarios need the tree to come back on its own block, quickly in demo mode
        self.tune(spawn_exclusion=0, scatter=0, demo_min=5, demo_max=5, stage_jitter=0,
                  chop_mult=3, hand_mult=2, stump=1, regrow_min=1800, regrow_max=3600)
        # rotten trees depend on where a tree stands: none, unless a scenario asks (sc_rot)
        self.tune(rot_pct=0)

    # ---------- helpers
    def tune(self, **values):
        for k, v in values.items():
            self.s.cmd(f'function forest:tune {{key:"{k}",value:{v}}}')

    def demo(self, on):
        self.s.cmd(f"function forest:demo {{on:{on}}}")

    def wipe(self):
        """flatten the whole test area again and start over with the first plot"""
        self.clean()
        for x in range(X0 - 16, X0 + COLS * SPACING + 15, 16):
            for z in range(Z0 - 16, Z0 + ROWS * SPACING + 15, 16):
                self.s.cmd(f"fill {x} {Y} {z} {x+15} {Y+27} {z+15} minecraft:air")
                self.s.cmd(f"fill {x} {Y-1} {z} {x+15} {Y-1} {z+15} minecraft:grass_block")
        self.slot = 0

    def spot(self):
        i = self.slot
        self.slot += 1
        assert i < COLS * ROWS, "out of test plots"
        return X0 + (i % COLS) * SPACING + 8, Z0 + (i // COLS) * SPACING + 8

    def player(self, name, mode="survival", tool="minecraft:netherite_axe"):
        self.s.player(name)
        self.s.cmd(f"gamemode {mode} {name}")
        # the engine ticks these players; with no client, keep them where a test puts them
        self.s.cmd(f"attribute {name} minecraft:gravity base set 0")
        if tool:
            self.s.cmd(f"item replace entity {name} weapon.mainhand with {tool}")

    def tree(self, feature="minecraft:orange_poplar", at=None):
        x, z = at or self.spot()
        self.last = (x, z)
        for _ in range(8):
            if self.s.cmd(f"place feature {feature} {x} {Y} {z}")[0]:
                self.s.tick(3)
                return x, z
        raise RuntimeError("could not place " + feature)

    def count(self, x, z, what="#forest:logs", r=6, y0=0, y1=18):
        """non-destructive block count: clone only the matching blocks to a scratch area"""
        sx, sz = X0 - 16, Z0 - 16
        self.s.cmd(f"fill {sx} 200 {sz} {sx+2*r} {200+y1-y0} {sz+2*r} minecraft:air")
        ok, n, _ = self.s.cmd(f"clone {x-r} {Y+y0} {z-r} {x+r} {Y+y1} {z+r} {sx} 200 {sz} filtered {what} force")
        return n if ok else 0

    def aim(self, name, x, z, h=0, side=(3, 0), eye_target=0.5, ticks=3):
        """stand beside the trunk and look at the log at height h"""
        self.last = (x, z)
        px, pz = x + 0.5 + side[0], z + 0.5 + side[1]
        dx, dy, dz = x + 0.5 - px, (Y + h + eye_target) - (Y + 1.62), z + 0.5 - pz
        yaw = math.degrees(math.atan2(-dx, dz))
        pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        self.s.cmd(f"tp {name} {px} {Y} {pz} {yaw:.3f} {pitch:.3f}")
        self.s.tick(ticks)

    def aim_any(self, name, x, z, h=0):
        """try each side until the crosshair is on the bottom log of a verified tree.
        Leaves in the way are broken first, as a player would."""
        for attempt in range(2):
            for side in ((3, 0), (-3, 0), (0, 3), (0, -3), (2, 0), (-2, 0), (0, 2), (0, -2)):
                if attempt:
                    xs = sorted((x + side[0], x + (side[0] > 0) - (side[0] < 0)))
                    zs = sorted((z + side[1], z + (side[1] > 0) - (side[1] < 0)))
                    self.s.cmd(f"fill {xs[0]} {Y} {zs[0]} {xs[1]} {Y+1} {zs[1]} minecraft:air replace #forest:natural_leaves")
                self.aim(name, x, z, h, side)
                got = tuple(self.score(name, k) for k in ("fr.ok", "fr.tx", "fr.ty", "fr.tz", "fr.bx", "fr.by", "fr.bz"))
                if got == (1, x, Y + h, z, x, Y, z):
                    return True
        return False

    def score(self, who, objective):
        ok, v, _ = self.s.cmd(f"scoreboard players get {who} {objective}")
        return v if ok else None

    def speed(self, name):
        return self.s.cmd(f"attribute {name} minecraft:block_break_speed get 1000000")[1] / 1e6

    def entities(self, selector):
        ok, n, _ = self.s.cmd(f"execute if entity {selector}")
        return n if ok else 0

    def marker(self, x, z, extra=""):
        return f"@e[type=minecraft:marker,tag=fr.tree,x={x+0.5},y={Y},z={z+0.5},distance=..0.3{extra}]"

    def stage(self, x, z):
        ok, v, _ = self.s.cmd(f"scoreboard players get {self.marker(x, z, ',limit=1')} fr.stage")
        return v if ok else None

    def block(self, x, y, z, what):
        return self.s.test(f"if block {x} {y} {z} {what}")

    def item_total(self, x, z, item="minecraft:poplar_log"):
        self.s.cmd("scoreboard objectives add t.items dummy")
        self.s.cmd("scoreboard players set #sum t.items 0")
        sel = f"@e[type=minecraft:item,x={x-16},y={Y-2},z={z-16},dx=32,dy=30,dz=32,nbt={{Item:{{id:\"{item}\"}}}}]"
        self.s.cmd(f"execute as {sel} store result score @s t.items run data get entity @s Item.count")
        self.s.cmd(f"scoreboard players operation #sum t.items += {sel} t.items")
        return self.score("#sum", "t.items")

    def fell(self, name, x, z):
        ok = self.s.brk(name, x, Y, z)
        self.s.tick(2)
        return ok

    def park(self, name):
        """look at the sky from high above the last tree: not interacting, but still near"""
        x, z = self.last
        self.s.cmd(f"tp {name} {x+0.5} {Y+50} {z+0.5} 0 -90")
        self.s.tick(2)

    def park_far(self, name):
        self.s.cmd(f"tp {name} {X0-10} {Y} {Z0-10} 0 -90")
        self.s.tick(2)

    def aim_close(self, name, x, z, h):
        """hover next to a log (clearing the leaf in front of it) and look straight at it"""
        self.s.cmd(f"setblock {x+1} {Y+h} {z} minecraft:air")
        self.s.cmd(f"tp {name} {x+1.5} {Y+h+0.5-1.62:.3f} {z+0.5} 90 0")
        self.s.tick(3)

    def clean(self):
        self.s.cmd("kill @e[type=minecraft:item]")
        self.s.cmd("kill @e[type=minecraft:marker,tag=fr.tree]")
        self.s.cmd("kill @e[type=minecraft:block_display]")
        self.s.cmd("kill @e[type=minecraft:marker,tag=fr.rot]")
        self.s.cmd("kill @e[type=minecraft:interaction,tag=fr.knot]")


# ================================================================ scenarios
def sc_fell(w):
    """detection, size scaling, topple, drops, canopy burst, regrowth stages"""
    w.demo(1)
    w.player("bob")
    for feature, item in (("minecraft:orange_poplar", "minecraft:poplar_log"),
                          ("minecraft:red_poplar_leaf_litter", "minecraft:poplar_log"),
                          ("minecraft:spruce", "minecraft:spruce_log")):
        short = feature.split(":")[1]
        x, z = w.tree(feature)
        logs = w.count(x, z)
        check(f"{short}: recognised from its base", w.aim_any("bob", x, z), f"{logs} logs")
        n = w.score("bob", "fr.n")
        check(f"{short}: counts every log", n == logs, f"pack {n}, world {logs}")
        expect = 3 * (100 + 25 * (n - 1))
        check(f"{short}: multiplier percent", w.score("bob", "fr.mult") == expect, f"{w.score('bob','fr.mult')} expected {expect}")
        speed = w.speed("bob")
        check(f"{short}: attribute applied", abs(speed - 100 / expect) < 1e-4, f"{speed:.6f}")
        ticks = 1 / w.s.progress("bob", x, Y, z)
        vanilla = 2 * 30 / 9
        check(f"{short}: engine break time scaled", abs(ticks / vanilla - expect / 100) < 0.05,
              f"netherite {ticks:.1f} ticks = {ticks/20:.2f}s")
        w.s.cmd("kill @e[type=minecraft:item]")
        w.fell("bob", x, z)
        check(f"{short}: one record, toppling", w.entities(w.marker(x, z, ",tag=fr.toppling")) == 1)
        displays = w.entities("@e[type=minecraft:block_display,tag=fr.fx]")
        check(f"{short}: falling displays exist", displays > 0, f"{displays}")
        check(f"{short}: every log lifted", w.count(x, z) == 0, f"{w.count(x, z)} left")
        w.park("bob")
        check(f"{short}: modifier removed after looking away", w.speed("bob") == 1.0)
        w.s.tick(21)
        got = w.item_total(x, z, item)
        check(f"{short}: all logs dropped (base drop + stack)", got == logs, f"items {got}, logs {logs}")
        w.s.tick(12)
        leaves = w.count(x, z, "#forest:natural_leaves", r=7)
        check(f"{short}: canopy burst", leaves == 0, f"{leaves} leaves left")
        seen = []
        small_logs = None
        for _ in range(200):
            w.s.tick(2)
            st = w.stage(x, z)
            if st is None:
                break
            if not seen or seen[-1] != st:
                seen.append(st)
            if st == 3 and small_logs is None and w.entities(w.marker(x, z, ",tag=!fr.anim")):
                small_logs = w.count(x, z)
        check(f"{short}: stages in order", seen[-3:] == [1, 2, 3] or seen[-2:] == [2, 3], f"{seen}")
        check(f"{short}: young tree had 4-7 logs", small_logs and 4 <= small_logs <= 7, f"{small_logs}")
        w.s.tick(5)
        check(f"{short}: full tree back, record gone", w.entities(w.marker(x, z)) == 0 and w.block(x, Y, z, "#forest:logs") and w.count(x, z) >= 5, f"{w.count(x, z)} logs")
        check(f"{short}: no displays left", w.entities("@e[type=minecraft:block_display,tag=fr.fx]") == 0)
    w.demo(0)
    w.clean()


def sc_many(w):
    """random natural trees: recognised, counted exactly, fully lifted"""
    w.player("max")
    bad = []
    total = 0
    features = ["minecraft:red_poplar", "minecraft:orange_poplar_leaf_litter", "minecraft:yellow_poplar", "minecraft:spruce"]
    for i in range(16):
        x, z = w.tree(features[i % 4])
        logs = w.count(x, z)
        if not w.aim_any("max", x, z):
            bad.append((features[i % 4], "not recognised", logs))
            continue
        n = w.score("max", "fr.n")
        w.fell("max", x, z)
        w.park("max")
        left = w.count(x, z)
        total += 1
        if n != logs or left:
            bad.append((features[i % 4], f"n={n} world={logs} left={left}"))
        w.s.tick(35)
        w.clean()
    check("16 random trees: exact count and nothing left standing", not bad, f"{total} felled; problems {bad}")


def sc_branch(w):
    """aiming at a branch finds the trunk; branches get no size scaling"""
    w.player("bea")
    for _ in range(12):
        x, z = w.tree("minecraft:orange_poplar")
        found = None
        for h in range(2, 12):
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if w.block(x + dx, Y + h, z + dz, "#forest:logs"):
                    found = (dx, dz, h)
                    break
            if found:
                break
        if found:
            break
    dx, dz, h = found
    bx, bz = x + dx, z + dz
    # look at the branch from directly below it, with leaves cleared out of the line of sight
    for yy in range(Y, Y + h):
        w.s.cmd(f"setblock {bx} {yy} {bz} minecraft:air")
    w.s.cmd(f"tp bea {bx+0.5} {Y + h - 3} {bz+0.5} 0 -90")
    w.s.tick(3)
    check("branch: aim resolves to the trunk base", (w.score("bea", "fr.bx"), w.score("bea", "fr.bz"), w.score("bea", "fr.ok")) == (x, z, 1),
          f"branch at {found}, base {(w.score('bea','fr.bx'), w.score('bea','fr.bz'))}")
    check("branch: plain 3x, no size scaling", w.score("bea", "fr.mult") == 300, f"{w.score('bea','fr.mult')}")
    w.s.brk("bea", bx, Y + h, bz)
    w.s.tick(3)
    check("branch break does not fell the tree", w.entities(w.marker(x, z)) == 0)
    w.park("bea")
    w.clean()


def sc_partial(w):
    """upper logs first, base last; a partly chopped tree does nothing"""
    w.player("pat")
    x, z = w.tree()
    logs = w.count(x, z)
    w.aim_any("pat", x, z)
    w.aim("pat", x, z, 1)
    w.s.brk("pat", x, Y + 1, z)
    w.s.tick(3)
    check("mid-trunk break: no record", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0)
    check("mid-trunk break: tree still there", w.count(x, z) == logs - 1)
    ok = w.aim_any("pat", x, z)
    check("after a gap the base is still a tree", ok and w.score("pat", "fr.n") == logs - 1, f"n={w.score('pat','fr.n')} expect {logs-1}")
    w.fell("pat", x, z)
    w.park("pat")
    check("base last: topples everything above the gap too", w.count(x, z) == 0 and w.entities(w.marker(x, z)) == 1)
    w.s.tick(40)
    w.clean()


def sc_notatree(w):
    """fallen logs, player pillars and stripped trunks"""
    w.player("ned")
    x, z = w.spot()
    for y in range(6):
        w.s.cmd(f"setblock {x} {Y+y} {z} minecraft:poplar_log")
    w.aim("ned", x, z, 0)
    check("player pillar: slowed 3x only", w.score("ned", "fr.mult") == 300 and w.score("ned", "fr.ok") == 0)
    w.fell("ned", x, z)
    w.park("ned")
    check("player pillar: no record, logs untouched", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0 and w.count(x, z) == 5)

    x, z = w.tree("minecraft:fallen_poplar_tree")
    logs = w.count(x, z, r=10)
    check("fallen tree placed", logs >= 2, f"{logs}")
    w.aim("ned", x, z, 0)
    w.fell("ned", x, z)
    w.park("ned")
    check("fallen tree stump: not tracked", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0)

    x, z = w.tree()
    w.s.cmd(f"setblock {x} {Y} {z} minecraft:stripped_poplar_log")
    ok = w.aim_any("ned", x, z)
    check("stripped base still counts", ok and w.score("ned", "fr.mult") > 300)
    w.fell("ned", x, z)
    w.park("ned")
    check("stripped base: still topples", w.entities(w.marker(x, z)) == 1)
    w.s.tick(40)

    x, z = w.tree()
    w.s.cmd(f"fill {x+1} {Y} {z-2} {x+4} {Y+2} {z+2} minecraft:air")
    ok = w.aim_any("ned", x, z)
    w.s.cmd("clear ned")
    w.s.tick(2)
    w.s.cmd(f"setblock {x} {Y} {z} minecraft:stone")
    w.s.cmd("item replace entity ned weapon.mainhand with minecraft:netherite_axe")
    w.park("ned")
    check("base replaced by another block: not felled", w.entities(w.marker(x, z)) == 0)
    w.clean()


def sc_neighbors(w):
    """two trees close together: felling one leaves the other alone"""
    w.player("nia")
    trials = bad = 0
    detail = []
    for gap in (2, 3, 4, 5, 3, 4):
        x, z = w.spot()
        w.tree("minecraft:spruce" if gap == 5 else "minecraft:red_poplar", at=(x, z))
        x2 = x + gap
        if not w.s.cmd(f"place feature minecraft:yellow_poplar {x2} {Y} {z}")[0]:
            continue
        w.s.tick(3)
        trunk2 = [h for h in range(0, 14) if w.block(x2, Y + h, z, "#forest:logs[axis=y]")]
        trunk1 = [h for h in range(0, 14) if w.block(x, Y + h, z, "#forest:logs[axis=y]")]
        if not trunk2 or not trunk1:
            continue
        if not w.aim_any("nia", x, z):
            continue
        trials += 1
        w.fell("nia", x, z)
        w.park("nia")
        after2 = [h for h in range(0, 14) if w.block(x2, Y + h, z, "#forest:logs[axis=y]")]
        after1 = [h for h in range(0, 14) if w.block(x, Y + h, z, "#forest:logs[axis=y]")]
        w.s.tick(40)
        later = w.count(x2, z, "minecraft:yellow_poplar_leaves", r=7)
        if after2 != trunk2 or after1:
            bad += 1
        detail.append((gap, len(trunk2), len(after2), len(after1), later))
        w.clean()
    check("neighbouring trunk survives, felled trunk fully lifted", trials >= 3 and bad == 0,
          f"{trials} pairs (gap, n trunk, n after, own left, neighbour leaves) {detail}")


def sc_multi(w):
    """two players chopping different trees at the same moment"""
    w.demo(1)
    w.player("ann")
    w.player("ben", tool="minecraft:iron_axe")
    a = w.tree("minecraft:orange_poplar")
    b = w.tree("minecraft:spruce")
    la, lb = w.count(*a), w.count(*b)
    w.aim_any("ann", *a)
    w.aim_any("ben", *b)
    check("multi: independent multipliers", (w.score("ann", "fr.n"), w.score("ben", "fr.n")) == (la, lb)
          and abs(w.speed("ann") - 100 / (3 * (100 + 25 * (la - 1)))) < 1e-4
          and abs(w.speed("ben") - 100 / (3 * (100 + 25 * (lb - 1)))) < 1e-4, f"{la} and {lb} logs")
    w.s.brk("ann", a[0], Y, a[1])
    w.s.brk("ben", b[0], Y, b[1])
    w.s.tick(2)
    check("multi: two records", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 2)
    w.park("ann")
    w.park("ben")
    w.s.tick(260)
    check("multi: both regrow", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0 and w.count(*a) >= 5 and w.count(*b) >= 4)

    # two players on one tree: one record only
    c = w.tree("minecraft:red_poplar")
    w.aim_any("ann", *c)
    w.aim("ben", c[0], c[1], 1, (-3, 0))
    w.fell("ann", *c)
    w.s.tick(3)
    check("multi: shared tree gives one record", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 1)
    w.park("ann")
    w.park("ben")
    w.s.tick(40)
    w.demo(0)
    w.clean()


def sc_creative(w):
    w.player("cat", mode="creative")
    x, z = w.tree()
    w.aim_any("cat", x, z)
    w.s.cmd("kill @e[type=minecraft:item]")
    w.fell("cat", x, z)
    w.park("cat")
    w.s.tick(50)
    check("creative: topples, no log drops", w.item_total(x, z) == 0 and w.stage(x, z) == 1 and w.count(x, z, y0=1) == 0)
    w.clean()


def sc_nofall(w):
    """timber_fall 0: timber on the last log; remnants wither when regrowth starts"""
    w.tune(timber_fall=0)
    w.player("noa")
    x, z = w.tree("minecraft:spruce")
    logs = w.count(x, z)
    w.aim_any("noa", x, z)
    check("no-fall: base not size scaled", w.score("noa", "fr.mult") == 300)
    w.fell("noa", x, z)
    w.park("noa")
    check("no-fall: rest of the trunk stays", w.count(x, z, y0=1) == logs - 1 and w.entities(w.marker(x, z)) == 1)
    leaves = w.count(x, z, "#forest:natural_leaves")
    for h in range(1, logs):
        w.aim_close("noa", x, z, h)
        w.s.brk("noa", x, Y + h, z)
        w.s.tick(2)
        w.park("noa")
    check("no-fall: all logs gone", w.count(x, z, y0=1) == 0)
    check("no-fall: timber moment recorded", w.entities(w.marker(x, z, ",tag=fr.timbered")) == 1)
    w.s.tick(40)
    left = w.count(x, z, "#forest:natural_leaves")
    check("no-fall: canopy burst after last log", left == 0, f"had {leaves}, left {left}")
    w.demo(1)
    w.s.tick(260)
    check("no-fall: regrew", w.entities(w.marker(x, z)) == 0 and w.count(x, z) >= 4)
    w.clean()

    x, z = w.tree("minecraft:orange_poplar")
    logs = w.count(x, z)
    w.aim_any("noa", x, z)
    w.s.cmd("kill @e[type=minecraft:item]")
    w.fell("noa", x, z)
    w.park("noa")
    check("remnants: floating top left standing", w.count(x, z, y0=1) == logs - 1)
    w.s.tick(300)
    got = w.item_total(x, z)
    check("remnants: dropped as items when regrowth starts", got == logs, f"items {got} logs {logs}")
    check("remnants: tree regrew", w.entities(w.marker(x, z)) == 0 and w.count(x, z) >= 5)
    w.demo(0)
    w.tune(timber_fall=1)
    w.clean()


def sc_blocked(w):
    """player blocks are never replaced; growth waits and resumes"""
    w.demo(1)
    w.player("bud")
    for where, block in (((2, 3, 0), "minecraft:cobblestone"), ((0, 7, 0), "minecraft:oak_planks"), ((1, 0, 0), "minecraft:chest")):
        x, z = w.tree()
        w.aim_any("bud", x, z)
        w.fell("bud", x, z)
        w.park("bud")
        w.s.tick(32)
        bx, by, bz = x + where[0], Y + where[1], z + where[2]
        w.s.cmd(f"setblock {bx} {by} {bz} {block}")
        w.s.tick(300)
        name = block.split(":")[1]
        check(f"blocked by {name}: tree still waiting", w.entities(w.marker(x, z, ",tag=fr.blocked")) == 1, f"stage {w.stage(x, z)}")
        check(f"blocked by {name}: block untouched", w.block(bx, by, bz, block))
        w.s.cmd(f"setblock {bx} {by} {bz} minecraft:air")
        w.s.tick(200)
        check(f"blocked by {name}: grows once cleared", w.entities(w.marker(x, z)) == 0 and w.count(x, z) >= 5)
        w.clean()
    # a player standing in the trunk column delays growth
    x, z = w.tree()
    w.aim_any("bud", x, z)
    w.fell("bud", x, z)
    w.s.tick(32)
    w.s.cmd(f"tp bud {x+0.5} {Y+1} {z+0.5} 0 -90")
    w.s.tick(260)
    check("player on the stump: waits", w.entities(w.marker(x, z)) == 1)
    w.park("bud")
    w.s.tick(200)
    check("player left: grows", w.entities(w.marker(x, z)) == 0)
    w.demo(0)
    w.clean()


def sc_sapling(w):
    """the sapling is a display: nothing to break, nothing to grow by itself"""
    w.tune(regrow_min=200, regrow_max=200, stage_jitter=0)
    w.player("sam")
    x, z = w.tree()
    w.aim_any("sam", x, z)
    w.fell("sam", x, z)
    w.park("sam")
    w.s.cmd("gamerule random_tick_speed 400")
    w.s.tick(1500)
    display = f"@e[type=minecraft:block_display,tag=fr.sapling,x={x},y={Y},z={z},distance=..1.5]"
    check("sapling stage: no block, exactly one display", w.stage(x, z) == 2 and w.block(x, Y, z, "minecraft:air")
          and w.entities(display) == 1, f"stage {w.stage(x, z)} displays {w.entities(display)}")
    w.aim("sam", x, z, 0)
    check("sapling is not a block: nothing to target", w.speed("sam") == 1.0 and w.block(x, Y, z, "minecraft:air"))
    w.s.brk("sam", x, Y, z)
    w.s.tick(2)
    check("sapling survives a break attempt", w.entities(display) == 1)
    w.s.cmd("gamerule random_tick_speed 3")
    w.s.cmd(f"tp sam {x+6} {Y} {z} 0 -90")
    w.s.tick(2)
    w.s.cmd("execute as sam at sam run function forest:regrow_here")
    w.s.tick(2)
    check("sapling display removed when the tree grows",
          w.entities("@e[type=minecraft:block_display,tag=fr.sapling]") == 0 and w.block(x, Y, z, "#forest:logs"))
    w.tune(regrow_min=1800, regrow_max=3600, stage_jitter=15)
    w.clean()


def sc_quick(w):
    """the defaults since 2026-12-02: no stump, a sapling on the same block at once, a full tree within a minute;
    a tree felled under the old, slow timers switches over"""
    def wait_for(condition, limit, step=5):
        for _ in range(0, limit, step):
            if condition():
                return True
            w.s.tick(step)
        return condition()

    w.tune(stump=0, regrow_min=30, regrow_max=60, stage_jitter=15, scatter=0)
    w.player("qu")
    x, z = w.tree()
    w.aim_any("qu", x, z)
    w.fell("qu", x, z)
    w.park("qu")
    start = w.s.cmd("time query gametime")[1]
    stages, stump = [], False
    display = f"@e[type=minecraft:block_display,tag=fr.sapling,x={x},y={Y},z={z},distance=..1.5]"
    sapling_at = None
    for _ in range(80):                         # 80 x 20 ticks = 80 s
        w.s.tick(20)
        stump = stump or w.block(x, Y, z, "#forest:logs") and w.stage(x, z) == 1
        stages.append(w.stage(x, z))
        if sapling_at is None and w.entities(display) == 1:
            sapling_at = w.s.cmd("time query gametime")[1] - start
        if w.entities(w.marker(x, z)) == 0:
            break
    grown = w.s.cmd("time query gametime")[1] - start
    check("quick: no stripped-log stump", not stump, stages[:6])
    check("quick: the sapling appears on the same block within seconds", sapling_at is not None and sapling_at <= 200,
          f"after {sapling_at} ticks (topple included)")
    check("quick: a full tree stands within a minute and a half of felling (topple and animation included)",
          w.entities(w.marker(x, z)) == 0 and w.block(x, Y, z, "#forest:logs") and grown <= 1800, f"{grown} ticks")
    # an old tree: slow timers from before, with its stump standing
    w.tune(stump=1, regrow_min=1800, regrow_max=3600)
    x, z = w.tree()
    display = f"@e[type=minecraft:block_display,tag=fr.sapling,x={x},y={Y},z={z},distance=..1.5]"
    w.aim_any("qu", x, z)
    w.fell("qu", x, z)
    w.park("qu")
    wait_for(lambda: w.stage(x, z) == 1 and w.block(x, Y, z, "#forest:logs"), 400)
    check("old setting: the stump stands", w.block(x, Y, z, "#forest:logs") and w.stage(x, z) == 1)
    w.tune(stump=0, regrow_min=30, regrow_max=60)
    w.s.tick(40)
    check("new setting: the slow tree gets new timers", w.score(w.marker(x, z, ",limit=1"), "fr.dur") <= 1200,
          w.score(w.marker(x, z, ",limit=1"), "fr.dur"))
    wait_for(lambda: w.entities(display) == 1, 400, 10)
    check("new setting: its stump is replaced by a sapling", w.entities(display) == 1 and not w.block(x, Y, z, "#forest:logs"))
    w.tune(stump=1, regrow_min=1800, regrow_max=3600, stage_jitter=0)
    w.clean()


def sc_timers(w):
    """randomised delay range"""
    w.player("tim")
    durs = []
    for _ in range(5):
        x, z = w.tree()
        w.aim_any("tim", x, z)
        w.fell("tim", x, z)
        w.park("tim")
        w.s.tick(32)
        durs.append(w.score(w.marker(x, z, ",limit=1"), "fr.dur"))
        w.s.cmd("kill @e[type=minecraft:marker,tag=fr.tree]")
    check("delay randomised within 30-60 minutes", all(d and 36000 <= d <= 72000 for d in durs) and len(set(durs)) > 1, f"{durs}")
    w.clean()


def sc_exclusion(w):
    w.player("eve")
    x, z = w.tree()
    w.tune(spawn_exclusion=20, spawn_x=x + 5, spawn_z=z - 5)
    w.aim_any("eve", x, z)
    w.fell("eve", x, z)
    w.park("eve")
    w.s.tick(45)
    check("inside exclusion: felled, no record, no stump", w.entities(w.marker(x, z)) == 0 and w.block(x, Y, z, "minecraft:air"))
    x2, z2 = w.tree()
    w.tune(spawn_exclusion=20, spawn_x=x2 + 21, spawn_z=z2)
    w.aim_any("eve", x2, z2)
    w.fell("eve", x2, z2)
    w.park("eve")
    w.s.tick(45)
    check("just outside exclusion: tracked", w.stage(x2, z2) == 1)
    w.tune(spawn_exclusion=0, spawn_x=0, spawn_z=0)
    w.clean()


def sc_scope(w):
    w.player("sky")
    x, z = w.tree()
    w.aim_any("sky", x, z)
    check("in biome: slowed", w.speed("sky") < 1)
    w.s.cmd(f"fillbiome {x-8} {Y-4} {z-8} {x+8} {Y+20} {z+8} minecraft:plains")
    w.s.tick(3)
    check("outside biome: normal speed", w.speed("sky") == 1.0)
    w.tune(biome_scope=2)
    w.s.tick(3)
    check("scope 2: any biome", w.speed("sky") < 1)
    w.tune(biome_scope=0)
    w.s.cmd(f"fillbiome {x-8} {Y-4} {z-8} {x+8} {Y+20} {z+8} minecraft:dappled_forest")
    w.s.tick(2)
    w.s.cmd(f"setblock {x} {Y} {z} minecraft:oak_log")
    w.aim("sky", x, z, 0)
    check("other logs: normal speed", w.speed("sky") == 1.0)
    w.park("sky")
    w.clean()


def sc_unload(w):
    """stored time stamps: an unloaded tree catches up when it loads"""
    w.tune(regrow_min=40, regrow_max=40)
    w.player("uma")
    far = (4000, 4000)
    s = w.s
    s.load_area(far[0], far[1], far[0] + 15, far[1] + 15)
    for dx in (-16, 0):
        for dz in (-16, 0):
            s.cmd(f"fill {far[0]+dx} {Y} {far[1]+dz} {far[0]+dx+15} {Y+27} {far[1]+dz+15} minecraft:air")
    s.load_area(far[0] - 32, far[1] - 32, far[0] + 47, far[1] + 47)
    for x in range(far[0] - 16, far[0] + 32, 16):
        for z in range(far[1] - 16, far[1] + 32, 16):
            s.cmd(f"fill {x} {Y} {z} {x+15} {Y+27} {z+15} minecraft:air")
            s.cmd(f"fill {x} {Y-1} {z} {x+15} {Y-1} {z+15} minecraft:grass_block")
            s.cmd(f"fillbiome {x} {Y-8} {z} {x+15} {Y+31} {z+15} minecraft:dappled_forest")
    x, z = w.tree(at=(far[0] + 8, far[1] + 8))
    w.aim_any("uma", x, z)
    w.fell("uma", x, z)
    s.tick(60)
    check("unload: stump before leaving", w.stage(x, z) == 1)
    w.park_far("uma")
    s.cmd(f"forceload remove {far[0]-32} {far[1]-32} {far[0]+47} {far[1]+47}")
    for _ in range(60):
        s.tick(20)
        if not s.test(f"if loaded {x} {Y} {z}"):
            break
        time.sleep(0.05)
    check("unload: chunk really unloaded", not s.test(f"if loaded {x} {Y} {z}") and w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0)
    s.tick(900)
    s.load_area(far[0] - 32, far[1] - 32, far[0] + 47, far[1] + 47)
    check("unload: record survived", w.entities(w.marker(x, z)) == 1)
    s.tick(100)
    check("unload: not processed without a player near", w.stage(x, z) == 1)
    s.cmd(f"tp uma {x+20} {Y} {z} 0 -90")
    stages = []
    for _ in range(80):
        s.tick(1)
        st = w.stage(x, z)
        if st is None:
            break
        if st not in stages:
            stages.append(st)
    check("unload: jumps straight to the full tree", w.entities(w.marker(x, z)) == 0 and not {2, 3} & set(stages) and w.block(x, Y, z, "#forest:logs"), f"stages seen {stages}")

    # unload in the middle of the fall
    x, z = w.tree(at=(far[0] - 4, far[1] + 20))
    w.aim_any("uma", x, z)
    s.cmd("kill @e[type=minecraft:item]")
    w.fell("uma", x, z)
    s.tick(6)
    w.park_far("uma")
    s.cmd(f"forceload remove {far[0]-32} {far[1]-32} {far[0]+47} {far[1]+47}")
    for _ in range(60):
        s.tick(20)
        if not s.test(f"if loaded {x} {Y} {z}"):
            break
        time.sleep(0.05)
    s.tick(100)
    s.load_area(far[0] - 32, far[1] - 32, far[0] + 47, far[1] + 47)
    s.cmd(f"tp uma {x+20} {Y} {z} 0 -90")
    s.tick(80)
    got = s.cmd(f"execute if entity @e[type=minecraft:item,x={x},y={Y},z={z},distance=..20]")[0]
    check("mid-fall unload: animation resumes and finishes", w.stage(x, z) == 1 and got
          and w.entities("@e[type=minecraft:block_display,tag=fr.fx]") == 0, f"stage {w.stage(x, z)}")
    s.cmd(f"forceload remove {far[0]-32} {far[1]-32} {far[0]+47} {far[1]+47}")
    w.tune(regrow_min=600, regrow_max=1200)
    w.clean()


def sc_effects(w):
    """nothing plays while only looking; fist and axe speeds; edge-aim fallback"""
    w.player("fx", tool=None)
    x, z = w.tree()
    for tool in ("air", "netherite_axe"):
        w.s.cmd(f"item replace entity fx weapon.mainhand with minecraft:{tool}")
        w.aim_any("fx", x, z)
        w.s.tick(2)
        noisy, traced = [], 0
        for _ in range(30):
            messages = " ".join(w.s.cmd("debug function forest:tick")[2])
            name = re.search(r"output file (\S+\.txt)", messages).group(1)
            trace = next((w.s.root / "debug").rglob(name))
            lines = trace.read_text(errors="replace").splitlines()
            trace.unlink()
            traced += sum("forest:chop/hold" in l for l in lines)
            noisy += [l for l in lines if "[C]" in l and ("playsound" in l or "particle" in l)]
            w.s.tick(1)
        check(f"only looking ({tool}): no sounds or particles", traced and not noisy, f"{len(noisy)} {noisy[:1]}")
    n = w.score("fx", "fr.n")
    times = {}
    for tool in ("air", "wooden_axe", "stone_axe", "copper_axe", "iron_axe", "diamond_axe", "netherite_axe", "golden_axe", "diamond_pickaxe"):
        w.s.cmd(f"item replace entity fx weapon.mainhand with minecraft:{tool}")
        w.s.tick(3)
        times[tool] = round(1 / w.s.progress("fx", x, Y, z) / 20, 2)
    hand = 3.0 * 2 * (1 + 0.08 * (n - 1))
    check("fists: bottom log is much faster than before", abs(times["air"] - hand) < 0.2,
          f"{n} logs: {times['air']}s, expected {hand:.2f}s, before {3*3*(1+.25*(n-1)):.1f}s")
    axes = ["wooden_axe", "stone_axe", "copper_axe", "iron_axe", "diamond_axe", "netherite_axe", "golden_axe"]
    check("every axe beats fists", all(times[a] < times["air"] for a in axes), f"{times}")
    order = [times[a] for a in axes[:6]]
    check("better axes are not slower", all(a >= b - 0.06 for a, b in zip(order, order[1:])), f"{order}")
    netherite = 60 / 9 * 3 * (1 + 0.25 * (n - 1)) / 20
    check("netherite axe unchanged", abs(times["netherite_axe"] - netherite) < 0.15, f"{times['netherite_axe']}s")
    w.s.cmd("item replace entity fx weapon.mainhand with minecraft:netherite_axe")
    w.s.tick(3)
    # raycast misses the block that gets broken: the mined statistic still fells the tree
    w.park("fx")
    check("fallback: aim released", w.speed("fx") == 1.0 and w.score("fx", "fr.ok") == 1)
    w.s.cmd(f"tp fx {x+3.5} {Y} {z+0.5} 0 -90")
    w.s.tick(2)
    w.fell("fx", x, z)
    check("fallback: base broken without being aimed at still fells", w.entities(w.marker(x, z)) == 1)
    w.s.tick(40)
    check("fallback: single record", w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 1)
    w.clean()


def sc_forest(w):
    """natural tree density: how many felled trees can actually regrow among their neighbours?"""
    import random
    w.tune(scatter=6)
    w.demo(1)
    w.player("fo")
    rng = random.Random(7)
    ox, oz, size = X0, Z0 + 3 * SPACING - 8, 64
    for cx in range(ox, ox + size, 16):
        for cz in range(oz, oz + size, 16):
            for _ in range(6):
                x, z = cx + rng.randrange(16), cz + rng.randrange(16)
                if w.block(x, Y, z, "minecraft:air"):
                    w.s.cmd(f"place feature minecraft:trees_dappled_forest {x} {Y} {z}")
            for _ in range(20):
                x, z = cx + rng.randrange(16), cz + rng.randrange(16)
                if w.block(x, Y, z, "minecraft:air"):
                    w.s.cmd(f"setblock {x} {Y} {z} minecraft:{rng.choice(['short_grass', 'red_shrub', 'brown_mushroom'])}")
    w.s.tick(40)
    bases = [(x, z) for x in range(ox + 8, ox + size - 8) for z in range(oz + 8, oz + size - 8)
             if w.block(x, Y, z, "#forest:logs[axis=y]") and w.block(x, Y + 3, z, "#forest:logs[axis=y]")]
    rng.shuffle(bases)
    felled = []
    for x, z in bases:
        if len(felled) == 12:
            break
        if not w.block(x, Y, z, "#forest:logs[axis=y]"):
            continue
        if w.aim_any("fo", x, z):
            w.fell("fo", x, z)
            w.park("fo")
            felled.append((x, z))
            w.s.tick(40)
    w.s.cmd(f"tp fo {ox+size//2} {Y+45} {oz+size//2} 0 -90")
    w.s.tick(1200)
    waiting = w.entities("@e[type=minecraft:marker,tag=fr.tree]")
    on_stump = [(x, z) for x, z in felled if w.block(x, Y, z, "#forest:logs")]
    for line in w.s.cmd("execute as @e[type=minecraft:marker,tag=fr.tree] run data get entity @s Pos")[2]:
        if SHOW_ALL:
            print("    waiting:", line[-60:])
    if SHOW_ALL:
        print(f"    natural density with scatter: felled {len(felled)}, regrown {len(felled) - waiting}, on the same block {len(on_stump)}")
    check("natural forest: most felled trees regrow", len(felled) >= 8 and waiting <= len(felled) // 4,
          f"{len(felled) - waiting}/{len(felled)} regrown")
    check("natural forest: most come back somewhere else", len(on_stump) <= len(felled) // 3, f"{len(on_stump)} on the stump block")
    w.demo(0)
    w.clean()


def sc_direction(w):
    """the trunk's displays face the way the player faced, so it falls away from them"""
    w.player("dee")
    seen = []
    for side, yaw in (((-3, 0), -90), ((3, 0), 90), ((0, -3), 0), ((0, 3), 180)):
        for _ in range(6):
            x, z = w.tree()
            w.s.cmd(f"fill {x-3} {Y} {z-3} {x+3} {Y+1} {z+3} minecraft:air replace #forest:natural_leaves")
            w.aim("dee", x, z, 0, side)
            if (w.score("dee", "fr.tx"), w.score("dee", "fr.ty"), w.score("dee", "fr.tz"), w.score("dee", "fr.ok")) == (x, Y, z, 1):
                break
        w.s.cmd("kill @e[type=minecraft:item]")
        w.fell("dee", x, z)
        got = w.s.cmd("data get entity @e[type=minecraft:block_display,tag=fr.fx,limit=1] Rotation[0]")[2]
        w.park("dee")
        w.s.tick(24)
        # the dropped stack must land on the far side of the stump
        far = (x - side[0] // 3 * 2, z - side[1] // 3 * 2)
        landed = w.entities(f"@e[type=minecraft:item,x={far[0]+0.5},y={Y+1},z={far[1]+0.5},distance=..2.2,nbt={{Item:{{id:\"minecraft:poplar_log\"}}}}]")
        seen.append((yaw, got[0].split(": ")[-1] if got else None, landed > 0))
        w.s.tick(10)
        w.clean()
    check("fall direction: displays and drops point away from the player",
          all(g is not None and abs((float(g.rstrip("f")) - y + 180) % 360 - 180) < 0.1 and l for y, g, l in seen), f"{seen}")


def sc_scatter(w):
    """new trees appear on random blocks, as random species and shapes"""
    w.tune(scatter=6, regrow_min=600, regrow_max=600, stage_jitter=0)
    w.player("sca")
    offsets, species, shapes, problems = [], [], [], []
    m = "@e[type=minecraft:marker,tag=fr.tree,limit=1]"

    def hurry(stamp):
        w.s.cmd(f"scoreboard players set {m} {stamp} 0")
        w.s.cmd(f"scoreboard players set {m} fr.next 0")

    def stage():
        ok, v, _ = w.s.cmd(f"scoreboard players get {m} fr.stage")
        return v if ok else None

    for i in range(10):
        w.slot += 1          # keep plots well apart
        x, z = w.tree()
        w.aim_any("sca", x, z)
        w.fell("sca", x, z)
        w.park("sca")
        w.s.tick(60)
        hurry("fr.t2")
        for _ in range(100):
            w.s.tick(5)
            if stage() == 2:
                break
        nx = w.s.cmd(f"data get entity {m} Pos[0] 1")[1]
        nz = w.s.cmd(f"data get entity {m} Pos[2] 1")[1]
        dx, dz = nx - x, nz - z
        offsets.append((dx, dz))
        species.append(w.score(m, "fr.sp"))
        shapes.append((species[-1], w.score(m, "fr.var")))
        if stage() != 2 or not (3 <= max(abs(dx), abs(dz)) <= 6):
            problems.append(("sapling", stage(), dx, dz))
        if not w.block(x, Y, z, "minecraft:air"):
            problems.append(("stump left", x, z))
        hurry("fr.t3")
        w.s.tick(60)
        family = "spruce" if species[-1] == 4 else "poplar"
        if stage() != 3 or not w.block(nx, Y, nz, f"minecraft:{family}_log"):
            problems.append(("no young tree", dx, dz, stage()))
        elif w.aim_any("sca", nx, nz):
            logs = w.count(nx, nz, r=2, y1=8)
            if w.score("sca", "fr.n") != logs:
                problems.append(("young count", w.score("sca", "fr.n"), logs, shapes[-1]))
        else:
            problems.append(("young not recognised", shapes[-1]))
        w.park("sca")
        hurry("fr.t4")
        w.s.tick(60)
        if w.entities("@e[type=minecraft:marker,tag=fr.tree]") or not w.block(nx, Y, nz, f"minecraft:{family}_log"):
            problems.append(("full tree missing", dx, dz, stage()))
        w.clean()
    check("scatter: stump removed, sapling 3-6 away, young tree recognised, full tree grows", not problems, f"{problems}")
    check("scatter: positions differ", len(set(offsets)) >= 7, f"{offsets}")
    check("scatter: species and shapes vary", len(set(species)) >= 2 and len(set(shapes)) >= 5, f"{shapes}")
    check("scatter: only poplars grow back", set(species) <= {1, 2, 3}, f"{species}")
    w.tune(scatter=0, regrow_min=1800, regrow_max=3600, stage_jitter=15)
    w.clean()


def sc_zones(w):
    """clearing zones stay clear, even irregular ones; saplings are refused and returned"""
    w.slot = COLS + 2
    w.tune(scatter=6, demo_min=3, demo_max=3, clearing_buffer=3)
    w.player("zed")
    cx, cz = X0 + 4 * SPACING, Z0 + 2 * SPACING
    circles = [(cx, cz, 7), (cx + 8, cz + 3, 5), (cx - 4, cz + 7, 4)]
    for x, z, r in circles:
        w.s.cmd(f"tp zed {x+0.5} {Y} {z+0.5}")
        w.s.cmd(f"execute as zed at zed run function forest:zone_add {{radius:{r}}}")
    stored = " ".join(w.s.cmd("data get storage forest:config zones")[2])
    check("zones: three circles stored", stored.count("r:") == 3, stored[-160:])

    def inside(x, z, pad):
        return any((x - a) ** 2 + (z - b) ** 2 <= (r + pad) ** 2 for a, b, r in circles)

    ring = [(cx - 12, cz), (cx, cz - 12), (cx + 17, cz + 4), (cx - 5, cz + 16), (cx + 3, cz + 14),
            (cx - 11, cz - 8), (cx + 9, cz - 9), (cx + 15, cz - 4)]
    ring = [p for p in ring if not inside(*p, 3)]
    xs, zs = range(cx - 24, cx + 28), range(cz - 22, cz + 28)

    def trunk_columns():
        return [(x, z) for x in xs for z in zs
                if w.block(x, Y, z, "#forest:logs[axis=y]") and w.block(x, Y + 3, z, "#forest:logs[axis=y]")]

    for x, z in ring:
        w.tree("minecraft:orange_poplar", at=(x, z))
    w.demo(1)
    cycles = 0
    for _ in range(3):
        for x, z in trunk_columns():
            if w.block(x, Y, z, "#forest:logs[axis=y]") and w.aim_any("zed", x, z):
                w.fell("zed", x, z)
                cycles += 1
                w.park("zed")
                w.s.tick(36)
        w.s.cmd(f"tp zed {cx} {Y+45} {cz} 0 -90")
        w.s.tick(500)
    columns = [(x, z) for x in xs for z in zs if inside(x, z, 3)]
    bad_logs = [(x, z, h) for x, z in columns if inside(x, z, 0) for h in range(0, 14)
                if w.block(x, Y + h, z, "#forest:logs")]
    near = [(x, z) for x, z in columns if w.block(x, Y, z, "#forest:logs")]
    saplings = []
    for line in w.s.cmd("execute as @e[type=minecraft:block_display,tag=fr.sapling] run data get entity @s Pos")[2]:
        v = [float(a.rstrip("d")) for a in line.split("[")[-1].rstrip("]").split(", ")]
        if inside(round(v[0]), round(v[2]), 3):
            saplings.append(v)
    check("zones: felled and regrew repeatedly around the clearing", cycles >= 12, f"{cycles} fellings")
    check("zones: not one log inside the clearing", not bad_logs, f"{bad_logs[:6]}")
    check("zones: no trunk or sapling within the buffer", not near and not saplings, f"{near[:6]} {saplings[:3]}")
    w.demo(0)
    w.s.cmd("kill @e[type=minecraft:item]")

    # sapling placement (the planter joins now: an idle fake player goes stale)
    w.player("zoe")
    w.s.cmd(f"tp zed {cx+20} {Y+45} {cz} 0 -90")
    for mode in ("survival", "creative"):
        w.s.cmd(f"gamemode {mode} zoe")
        w.s.cmd("clear zoe")
        w.s.cmd("item replace entity zoe weapon.mainhand with minecraft:oak_sapling 5")
        w.s.cmd(f"tp zoe {cx+0.5} {Y} {cz+2.5} 180 45")
        w.s.tick(2)
        used = w.s.use("zoe", cx, Y - 1, cz)
        w.s.tick(3)
        holding = w.s.cmd("clear zoe minecraft:oak_sapling 0")[1]
        check(f"zones: {mode} sapling refused and kept", used and w.block(cx, Y, cz, "minecraft:air") and holding == 5,
              f"used {used}, holding {holding}")
    w.s.cmd("gamemode survival zoe")
    ex = cx - 9      # 2 blocks outside the circle: inside the buffer
    w.s.cmd(f"fill {ex} {Y} {cz} {ex} {Y+1} {cz} minecraft:air")
    w.s.cmd(f"tp zoe {ex+0.5} {Y} {cz+2.5} 180 45")
    w.s.tick(2)
    w.s.use("zoe", ex, Y - 1, cz)
    w.s.tick(3)
    check("zones: refused inside the buffer too", w.block(ex, Y, cz, "minecraft:air"))
    far = (cx - 40, cz - 20)
    w.s.cmd(f"fill {far[0]-2} {Y} {far[1]-2} {far[0]+2} {Y+6} {far[1]+2} minecraft:air")
    w.s.cmd("item replace entity zoe weapon.mainhand with minecraft:poplar_sapling 2")
    w.s.cmd(f"tp zoe {far[0]+0.5} {Y} {far[1]+2.5} 180 45")
    w.s.tick(2)
    w.s.use("zoe", far[0], Y - 1, far[1])
    w.s.tick(3)
    check("zones: saplings still allowed outside", w.block(far[0], Y, far[1], "minecraft:poplar_sapling"))
    w.s.cmd(f"setblock {far[0]} {Y} {far[1]} minecraft:air")
    w.s.cmd(f"tp zed {cx+0.5} {Y} {cz+0.5}")
    w.s.cmd("execute as zed at zed run function forest:zone_remove")
    stored = " ".join(w.s.cmd("data get storage forest:config zones")[2])
    check("zones: zone_remove drops only circles containing the caller", stored.count("r:") == 2, stored[-120:])
    shown = w.s.cmd("execute as zed at zed run function forest:zone_show")
    w.s.cmd("function forest:zone_clear")
    stored = " ".join(w.s.cmd("data get storage forest:config zones")[2])
    check("zones: zone_clear", stored.count("r:") == 0)
    w.tune(scatter=0, demo_min=5, demo_max=5, clearing_buffer=5)
    w.clean()


def sc_mobs(w):
    """no monsters, only farm animals; pets, named and kept entities stay"""
    s = w.s
    x, z = w.spot()
    w.player("moe")
    s.cmd(f"tp moe {x} {Y+30} {z} 0 -90")
    s.cmd("difficulty normal")
    s.cmd("kill @e[type=!minecraft:player]")

    def summon(kind, extra=""):
        s.cmd(f"summon minecraft:{kind} {x} {Y} {z} {{NoAI:1b{extra}}}")

    def count(kind):
        return w.entities(f"@e[type=minecraft:{kind},x={x},y={Y},z={z},distance=..8]")

    def rule(name):
        return s.cmd(f"gamerule {name}")[1]

    events = ("spawn_phantoms", "spawn_patrols", "spawn_wardens", "spawn_wandering_traders")
    monsters = ("zombie", "skeleton", "spider", "slime", "enderman", "witch")
    others = ("pig", "rabbit", "fox", "wolf", "horse", "bat", "squid", "mooshroom")
    farm = ("sheep", "cow", "chicken")
    for when, label in ((1000, "day"), (14000, "night")):
        s.cmd(f"time set {when}")
        s.tick(12)
        check(f"{label}: spawn_monsters is off", rule("spawn_monsters") == 0)
        for kind in (*monsters, "creeper", *others, *farm):
            summon(kind)
        s.tick(25)
        left = {k: count(k) for k in (*monsters, "creeper", *others) if count(k)}
        check(f"{label}: monsters and other animals removed", not left, f"{left}")
        kept = {k: count(k) for k in farm}
        check(f"{label}: sheep, cows and chickens stay", all(v == 1 for v in kept.values()), f"{kept}")
        s.cmd("kill @e[type=!minecraft:player]")
        s.tick(25)
    check("phantoms, patrols, wardens and traders are off", not any(rule(r) for r in events))
    for kind in ("villager", "armor_stand", "iron_golem"):
        summon(kind)
    summon("zombie_villager", ",CustomName:\"Bob\"")
    summon("pig", ",Tags:[\"fr.keep\"]")
    summon("wolf", ",Owner:[I;1,2,3,4]")
    summon("creeper", ",Tags:[\"fr.keep\"]")
    s.tick(25)
    kept = {k: count(k) for k in ("villager", "armor_stand", "iron_golem", "zombie_villager", "pig", "wolf", "creeper")}
    check("villagers, golems, named, kept and tamed ones stay", all(v == 1 for v in kept.values()), f"{kept}")
    s.cmd("kill @e[type=!minecraft:player]")
    w.tune(night_mobs_off=0)
    s.tick(25)
    summon("zombie")
    summon("creeper")
    s.tick(25)
    check("night_mobs_off 0: monsters allowed at night, creepers still not",
          count("zombie") == 1 and count("creeper") == 0 and rule("spawn_monsters") == 1 and rule("spawn_phantoms") == 1,
          f"{count('zombie')} {count('creeper')}")
    w.tune(no_creepers=0)
    summon("creeper")
    s.tick(25)
    check("no_creepers 0: creepers allowed at night", count("creeper") == 1)
    w.tune(no_creepers=1)
    s.tick(2)
    check("no_creepers 1 again: removed", count("creeper") == 0)
    s.cmd("time set 23600")
    s.tick(25)
    check("morning: the night's monsters are removed", count("zombie") == 0 and rule("spawn_monsters") == 0)
    w.tune(day_mobs_off=0)
    s.tick(12)
    summon("zombie")
    s.tick(25)
    check("day_mobs_off 0: monsters allowed by day", count("zombie") == 1 and rule("spawn_monsters") == 1)
    w.tune(day_mobs_off=1, night_mobs_off=1, passive_off=0)
    s.tick(12)
    summon("pig")
    s.tick(25)
    check("passive_off 0: other animals and traders allowed", count("pig") == 1 and rule("spawn_wandering_traders") == 1)
    w.tune(passive_off=1)
    s.tick(25)
    s.cmd("function forest:uninstall")
    s.tick(2)
    check("uninstall: spawn rules restored", rule("spawn_monsters") == 1 and all(rule(r) == 1 for r in events))


def sc_slow(w):
    """default break times are twice the previous ones, for fists and every axe"""
    w.tune(chop_mult=6, hand_mult=4)
    w.player("slo", tool=None)
    x, z = w.tree()
    w.aim_any("slo", x, z)
    n = w.score("slo", "fr.n")
    bad, times = [], {}
    for tool, speed in (("air", 1), ("wooden_axe", 2), ("stone_axe", 4), ("copper_axe", 5), ("iron_axe", 6),
                        ("diamond_axe", 8), ("netherite_axe", 9), ("golden_axe", 12)):
        w.s.cmd(f"item replace entity slo weapon.mainhand with minecraft:{tool}")
        for label, h in (("base", 0), ("upper", 1)):
            w.aim_any("slo", x, z, 0) if h == 0 else w.aim_close("slo", x, z, 1)
            w.s.tick(2)
            now = 1 / w.s.progress("slo", x, Y + h, z) / 20
            before = {}
            w.tune(chop_mult=3, hand_mult=2)
            w.s.tick(25)
            then = 1 / w.s.progress("slo", x, Y + h, z) / 20
            w.tune(chop_mult=6, hand_mult=4)
            w.s.tick(25)
            times[f"{tool} {label}"] = (round(then, 2), round(now, 2))
            if abs(now / then - 2) > 0.06:
                bad.append((tool, label, then, now))
    check("every tool takes twice as long as before", not bad, f"{n} logs {bad or times}")
    w.tune(chop_mult=3, hand_mult=2)
    w.clean()


GROUND_STUFF = ("leaf_litter", "shelf_mushroom", "brown_mushroom", "red_mushroom", "short_grass", "tall_grass",
                "fern", "large_fern", "bush", "red_shrub")


def sc_clean(w):
    """regrown trees leave nothing on the ground; spruce comes back as poplar"""
    w.wipe()
    w.demo(1)
    w.tune(scatter=6, mushroom_pct=0)
    w.player("cle")
    found, regrown, spruce = {}, 0, 0
    for i in range(18):
        w.slot += 1
        x, z = w.tree("minecraft:spruce" if i % 6 == 0 else "minecraft:orange_poplar")
        w.s.cmd(f"fill {x-9} {Y} {z-9} {x+9} {Y+18} {z+9} minecraft:air replace minecraft:shelf_mushroom")
        if not w.aim_any("cle", x, z):
            continue
        w.fell("cle", x, z)
        w.s.cmd(f"tp cle {x+10} {Y} {z} 0 -90")
        w.s.tick(40)
        w.s.cmd("execute as cle at cle run function forest:regrow_here")
        w.s.tick(5)
        if w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0:
            regrown += 1
        for what in GROUND_STUFF:
            n = w.count(x, z, f"minecraft:{what}", r=11, y1=18)
            if n:
                found[what] = found.get(what, 0) + n
        spruce += w.count(x, z, "#forest:spruce_logs", r=11)
        w.clean()
    check("clean: trees regrow", regrown >= 15, f"{regrown}/18")
    check("clean: no litter, mushrooms or plants after regrowth", not found, f"{found}")
    check("clean: no spruce grows back", spruce == 0, f"{spruce} spruce logs")
    # a shelf mushroom somebody already had next to the spot is left alone
    w.tune(scatter=0)
    x, z = w.tree()
    w.aim_any("cle", x, z)
    w.fell("cle", x, z)
    w.park("cle")
    w.s.tick(45)
    w.s.cmd(f"setblock {x+5} {Y} {z+4} minecraft:oak_log")
    w.s.cmd(f"setblock {x+4} {Y} {z+4} minecraft:shelf_mushroom[facing=west]")
    placed = w.block(x + 4, Y, z + 4, "minecraft:shelf_mushroom")
    w.s.cmd(f"tp cle {x+10} {Y} {z} 0 -90")
    w.s.cmd("execute as cle at cle run function forest:regrow_here")
    w.s.tick(5)
    check("clean: an existing shelf mushroom survives regrowth", placed and w.block(x + 4, Y, z + 4, "minecraft:shelf_mushroom")
          and w.block(x, Y, z, "#forest:logs"), f"placed {placed}")
    w.demo(0)
    w.tune(mushroom_pct=15)
    w.clean()


def sc_shrooms(w):
    """shelf mushrooms: on regrown trunks, and sprouted by command on standing trees"""
    w.wipe()
    w.demo(1)
    w.tune(scatter=0, mushroom_pct=100)
    w.player("shr")
    shroom = "minecraft:shelf_mushroom"

    def regrow():
        x, z = w.tree()
        if not w.aim_any("shr", x, z):
            return None
        w.fell("shr", x, z)
        w.park("shr")
        w.s.tick(40)
        w.s.cmd(f"tp shr {x+10} {Y} {z} 0 -90")
        w.s.cmd("execute as shr at shr run function forest:regrow_here")
        w.s.tick(30)
        w.s.cmd("kill @e[type=minecraft:item]")
        return x, z

    grown = [r for r in (regrow() for _ in range(8)) if r]
    counts = [w.count(x, z, shroom, r=2) for x, z in grown]
    check("shrooms: every regrown tree carries some at 100%", len(grown) >= 6 and all(n >= 1 for n in counts), counts)
    low = [w.count(x, z, shroom, r=2, y0=1, y1=3) for x, z in grown]
    check("shrooms: all within reach of the ground", low == counts, (low, counts))
    sides = [sum(w.block(x + dx, Y + h, z + dz, f"{shroom}[facing={facing}]") for h in (1, 2, 3)
                 for dx, dz, facing in ((0, -1, "north"), (0, 1, "south"), (-1, 0, "west"), (1, 0, "east"))) for x, z in grown]
    check("shrooms: on the trunk's sides, facing away, and they stay", sides == counts, (sides, counts))
    x, z = grown[-1]
    n = counts[-1]
    w.aim_any("shr", x, z)
    w.fell("shr", x, z)
    w.s.tick(80)
    got = w.item_total(x, z, shroom)
    check("shrooms: felling the tree drops them", got and got >= n, (n, got))
    w.clean()

    w.wipe()
    w.tune(mushroom_pct=0)
    grown = [r for r in (regrow() for _ in range(4)) if r]
    counts = [w.count(x, z, shroom, r=2) for x, z in grown]
    check("shrooms: none at 0%", len(grown) >= 3 and not any(counts), counts)

    # standing trees, by command
    w.wipe()
    w.demo(0)
    trees = []
    for i in range(6):
        x, z = w.tree()
        w.s.cmd(f"fill {x-9} {Y} {z-9} {x+9} {Y+18} {z+9} minecraft:air replace {shroom}")
        trees.append((x, z))
    x, z = trees[0]
    w.s.cmd(f"fill {x+6} {Y} {z+6} {x+6} {Y+6} {z+6} minecraft:oak_log")
    w.s.cmd(f"fill {x+6} {Y+8} {z-6} {x+6} {Y+14} {z-6} minecraft:poplar_log")
    w.s.cmd(f"tp shr {X0+68} {Y} {Z0+8} 0 -90")      # trees from x 328 to 448
    w.tune(mushroom_pct=100)

    def run():
        w.s.cmd("execute as shr at shr run function forest:mushrooms {radius:70}")
        w.s.tick(160)

    run()
    counts = [w.count(x, z, shroom, r=2) for x, z in trees]
    check("shrooms: the command reaches every standing poplar", all(n >= 1 for n in counts), counts)
    check("shrooms: not on other logs or floating pillars", w.count(x + 6, z + 6, shroom, r=1) == 0
          and w.count(x + 6, z - 6, shroom, r=1) == 0)
    check("shrooms: the search finishes", w.score("#sleft", "fr.tmp") == 0 and w.entities("@a[tag=fr.shroomer]") == 0,
          w.score("#sleft", "fr.tmp"))
    run()
    again = [w.count(x, z, shroom, r=2) for x, z in trees]
    check("shrooms: running it again adds nothing", again == counts, (counts, again))
    w.tune(mushroom_pct=15)
    w.clean()


def sc_edge(w):
    """felling beside a clearing: a stump appears in the buffer, none inside the circle itself"""
    w.wipe()
    w.slot = COLS + 1
    w.player("edg")
    w.tune(scatter=6, clearing_buffer=5, regrow_min=600, regrow_max=600, stage_jitter=0)
    x, z = w.tree()
    cx = x + 10          # circle radius 7: the trunk is 3 blocks outside it, inside the buffer
    w.s.cmd(f'data modify storage forest:config zones set value [{{x:{cx},z:{z},r:7}}]')
    w.aim_any("edg", x, z, 0)
    w.fell("edg", x, z)
    w.park("edg")
    w.s.tick(60)
    check("edge: stump appears for a tree in the buffer", w.block(x, Y, z, "#forest:logs") and w.stage(x, z) == 1,
          f"stage {w.stage(x, z)}")
    # this tree's marker, not any marker: other scenarios can leave some in a reused world
    m = f"@e[type=minecraft:marker,tag=fr.tree,x={x + 0.5},y={Y},z={z + 0.5},distance=..14,sort=nearest,limit=1]"
    w.s.cmd(f"scoreboard players set {m} fr.t2 0")
    w.s.cmd(f"scoreboard players set {m} fr.next 0")
    w.s.tick(200)
    nx = w.s.cmd(f"data get entity {m} Pos[0] 1")[1]
    nz = w.s.cmd(f"data get entity {m} Pos[2] 1")[1]
    gap = math.hypot(nx - cx, nz - z) - 7
    check("edge: it then moves outside the buffer", w.stage(x, z) is None and w.block(x, Y, z, "minecraft:air") and gap > 5,
          f"new spot {nx},{nz}, {gap:.1f} from the circle")
    w.clean()
    x, z = w.tree()
    w.s.cmd(f'data modify storage forest:config zones set value [{{x:{x+2},z:{z},r:7}}]')
    w.aim_any("edg", x, z)
    w.fell("edg", x, z)
    w.park("edg")
    w.s.tick(60)
    check("edge: no stump inside the circle", w.block(x, Y, z, "minecraft:air") and w.stage(x, z) == 1)
    w.s.cmd("data modify storage forest:config zones set value []")
    w.tune(scatter=0, regrow_min=1800, regrow_max=3600, stage_jitter=15)
    w.clean()


def stumps(w, who, n):
    spots = []
    for _ in range(n):
        x, z = w.tree()
        w.aim_any(who, x, z)
        w.fell(who, x, z)
        w.park(who)
        spots.append((x, z))
    w.s.tick(45)
    return spots


def sc_batch(w):
    """batch cap, entity budget, stats and regrow_here"""
    w.player("bo")
    spots = stumps(w, "bo", 30)
    w.s.cmd("kill @e[type=minecraft:item]")
    markers = w.entities("@e[type=minecraft:marker,tag=fr.tree]")
    displays = w.entities("@e[type=minecraft:block_display]")
    all_markers = w.entities("@e[type=minecraft:marker]")
    check("30 felled trees: 30 markers, 0 displays, 0 stray markers", (markers, displays, all_markers) == (30, 0, 30), f"{(markers, displays, all_markers)}")
    msgs = w.s.cmd("execute as bo run function forest:stats")
    cx = sum(x for x, _ in spots) // 30
    cz = sum(z for _, z in spots) // 30
    w.s.cmd(f"tp bo {cx} {Y+40} {cz} 0 -90")
    w.tune(near_range=256)
    w.demo(1)
    peak_start, peak_displays, prev = 0, 0, 0
    started = set()
    for tick in range(400):
        w.s.tick(1)
        now_anim = w.entities("@e[type=minecraft:marker,tag=fr.anim]")
        peak_start = max(peak_start, now_anim - prev)
        prev = now_anim
        peak_displays = max(peak_displays, w.entities("@e[type=minecraft:block_display]"))
        if w.entities("@e[type=minecraft:marker,tag=fr.tree]") == 0:
            break
    check("batch: never more than batch_size new animations in a tick", 0 < peak_start <= 2, f"peak {peak_start}, peak displays {peak_displays}")
    left = w.entities("@e[type=minecraft:marker,tag=fr.tree]")
    for _ in range(12):
        if not left:
            break
        w.s.tick(100)
        left = w.entities("@e[type=minecraft:marker,tag=fr.tree]")
    blocked = w.entities("@e[type=minecraft:marker,tag=fr.blocked]")
    check("batch: all 30 regrow", left == 0, f"{left} left, {blocked} blocked, finished tick ~{tick}")
    w.demo(0)
    w.tune(near_range=96)
    w.clean()

    x, z = stumps(w, "bo", 1)[0]
    w.s.cmd(f"tp bo {x+6} {Y} {z} 0 -90")
    w.s.tick(2)
    w.s.cmd("execute as bo at bo run function forest:regrow_here")
    w.s.tick(2)
    check("regrow_here: instant full tree", w.entities(w.marker(x, z)) == 0 and w.block(x, Y, z, "#forest:logs"))
    w.clean()


def sc_admin(w):
    w.player("adm")
    s = w.s
    cfg = lambda k: s.cmd(f"data get storage forest:config {k}")[1]
    w.tune(chop_mult=5)
    check("tune: applies", cfg("chop_mult") == 5 and w.score("#chop_mult", "fr.cfg") == 5)
    w.tune(chop_mult=99)
    check("tune: out of range refused", cfg("chop_mult") == 5)
    s.cmd('function forest:tune {key:"nonsense",value:1}')
    x, z = w.tree()
    w.aim_any("adm", x, z)
    n = w.score("adm", "fr.n")
    check("tune: live players pick it up", w.score("adm", "fr.mult") == 5 * (100 + 25 * (n - 1)))
    w.tune(chop_mult=2)
    s.tick(25)
    check("tune: modifier refreshed", w.score("adm", "fr.mult") == 2 * (100 + 25 * (n - 1)), f"{w.score('adm','fr.mult')}")
    s.cmd("reload")
    s.tick(20)
    check("reload keeps tuned values", cfg("chop_mult") == 2)
    for command in ("function forest:help", "execute as adm run function forest:help", "execute as adm at adm run function forest:set_spawn", "function forest:stats"):
        r = s.cmd(command)
        check(f"runs: {command}", not any("rror" in m or "nknown" in m for m in r[2]))
    s.cmd("execute as adm at adm run function forest:zone_add {radius:9}")
    s.cmd("function forest:reset")
    check("reset: defaults", cfg("chop_mult") == 6 and cfg("hand_mult") == 4 and cfg("spawn_exclusion") == 0 and cfg("scatter") == 0
          and cfg("stump") == 0 and cfg("regrow_max") == 60)
    zones = " ".join(s.cmd("data get storage forest:config zones")[2])
    check("reset: keeps clearing zones", "r: 9" in zones, zones[-80:])
    s.cmd("function forest:zone_clear")
    w.tune(scatter=0, stump=1, regrow_min=1800, regrow_max=3600)
    w.aim_any("adm", x, z)
    w.fell("adm", x, z)
    s.tick(6)
    y2, z2 = w.tree()
    w.aim_any("adm", y2, z2)
    s.cmd("function forest:uninstall")
    s.tick(10)
    check("uninstall: no entities", w.entities("@e[type=minecraft:marker]") == 0 and w.entities("@e[type=minecraft:block_display]") == 0)
    objectives = " ".join(s.cmd("scoreboard objectives list")[2])
    check("uninstall: no objectives", "fr." not in objectives, objectives[:200])
    check("uninstall: player speed restored", w.speed("adm") == 1.0)
    data = " ".join(s.cmd("data get storage forest:config")[2] + s.cmd("data get storage forest:tmp")[2])
    check("uninstall: storage empty", data.count("{}") == 2, data)
    s.tick(20)
    check("uninstall: tick stays silent", w.speed("adm") == 1.0 and w.entities("@e[type=minecraft:marker]") == 0)


def sc_wear(w):
    """wear_per_log: a toppled tree costs the axe (logs - 1) x wear_per_log on top of vanilla's 1"""
    s = w.s
    damage = lambda who: (lambda r: r[1] if r[0] else 0)(s.cmd(f'data get entity {who} SelectedItem.components."minecraft:damage"'))
    held = lambda who, item: s.test(f"if items entity {who} weapon.mainhand {item}")
    w.demo(0)
    w.tune(wear_per_log=1, timber_fall=1)

    state = {"joined": False}

    def fell_one(who, mode="survival", tool="minecraft:iron_axe"):
        """fresh player, fresh tree: returns (logs in the tree, damage after the fell)"""
        if not state["joined"]:
            w.player(who)
            state["joined"] = True
        s.cmd(f"gamemode {mode} {who}")
        s.cmd(f"item replace entity {who} weapon.mainhand with {tool}")
        x, z = w.tree()
        assert w.aim_any(who, x, z), "could not aim at the base"
        n = w.score(who, "fr.n")
        w.fell(who, x, z)
        w.park(who)
        s.tick(3)
        return n, damage(who)

    # --- through the real fell
    n, d = fell_one("wea")
    check("wear: iron axe pays logs-1 on top of vanilla's 1", d == 1 + (min(n, 30) - 1), f"{n} logs, damage {d}")
    w.tune(wear_per_log=0)
    n, d = fell_one("wea")
    check("wear: wear_per_log 0 = vanilla only", d == 1, f"{n} logs, damage {d}")
    w.tune(wear_per_log=3)
    n, d = fell_one("wea")
    check("wear: wear_per_log 3 scales", d == 1 + 3 * (min(n, 30) - 1), f"{n} logs, damage {d}")
    w.tune(wear_per_log=1)
    n, d = fell_one("wea", mode="creative")
    check("wear: creative pays nothing", d == 0, f"{n} logs, damage {d}")
    n, d = fell_one("wea", tool="minecraft:stick")
    check("wear: fists and other tools pay nothing", d == 0 and held("wea", "minecraft:stick"), f"{n} logs, damage {d}")
    w.demo(1)
    n, d = fell_one("wea")
    check("wear: demo mode pays vanilla only", d == 1, f"{n} logs, damage {d}")
    w.demo(0)
    w.clean()

    # --- the function itself, on a player holding known items (fr.n set by hand)
    s.cmd("gamemode survival wea")

    def run(item, logs):
        s.cmd(f"item replace entity wea weapon.mainhand with {item}")
        s.cmd(f"scoreboard players set wea fr.n {logs}")
        s.cmd("execute as wea at wea run function forest:chop/wear")
        s.tick(1)

    run("minecraft:wooden_axe[minecraft:damage=40]", 10)
    check("wear: wooden axe 40 + 9 = 49", damage("wea") == 49 and held("wea", "minecraft:wooden_axe"), f"{damage('wea')}")
    run("minecraft:wooden_axe[minecraft:damage=49]", 10)
    check("wear: one short of the end (58 of 59) survives", damage("wea") == 58 and held("wea", "minecraft:wooden_axe"), f"{damage('wea')}")
    run("minecraft:wooden_axe[minecraft:damage=50]", 10)
    check("wear: reaching the maximum breaks the axe", not s.test("if items entity wea weapon.mainhand *"))
    run("minecraft:wooden_axe[minecraft:damage=58]", 30)
    check("wear: passing the maximum breaks it too", not s.test("if items entity wea weapon.mainhand *"))
    run("minecraft:netherite_axe", 60)
    check("wear: logs are capped at 30 (29 lost)", damage("wea") == 29, f"{damage('wea')}")
    run("minecraft:iron_axe[minecraft:unbreakable={}]", 20)
    check("wear: unbreakable axe untouched", damage("wea") == 0 and held("wea", "minecraft:iron_axe"))
    run("minecraft:golden_axe", 2)
    check("wear: two-log tree costs 1", damage("wea") == 1 and held("wea", "minecraft:golden_axe"), f"{damage('wea')}")
    run("minecraft:golden_axe", 1)
    check("wear: a single log costs nothing extra", damage("wea") == 0)
    run("minecraft:oak_log", 20)
    check("wear: a non-tool is left alone", held("wea", "minecraft:oak_log") and damage("wea") == 0)
    for axe, top in (("wooden_axe", 59), ("stone_axe", 131), ("copper_axe", 190), ("iron_axe", 250),
                     ("diamond_axe", 1561), ("netherite_axe", 2031), ("golden_axe", 32)):
        run(f"minecraft:{axe}[minecraft:damage={top - 6}]", 5)
        check(f"wear: {axe} lasts to {top - 1}, 4 wear still fits", damage("wea") == top - 2 and held("wea", f"minecraft:{axe}"), f"{damage('wea')}")
        run(f"minecraft:{axe}[minecraft:damage={top - 4}]", 5)
        check(f"wear: {axe} breaks at exactly {top}", not s.test("if items entity wea weapon.mainhand *"))
    w.clean()


def sc_rot(w):
    """rotten trees: which ones, tells, three chops, the fall toward the player, the heartknot, the wake hook, the ring"""
    sys.path.insert(0, str(ROOT / "generator"))
    from frgen import rot as R
    # ---- real poplars come in all three sizes, and the game's hash is the generator's
    w.player("rot")
    w.tune(rot_pct=50)
    sizes, agree = [], []
    for i in range(36):     # about 1 in 6 has 19+ logs (48 measured: 15 small, 25 medium, 8 large)
        x, z = w.tree(("minecraft:red_poplar", "minecraft:orange_poplar", "minecraft:yellow_poplar")[i % 3])
        sizes.append(w.count(x, z))
        if i < 12 and w.aim_any("rot", x, z):
            got = w.entities(f"@e[type=minecraft:marker,tag=fr.rot,x={x+0.5},y={Y},z={z+0.5},distance=..0.3]") == 1
            agree.append(got == (R.rot_hash(x, z) < 50))
    kinds = {R.size_of(n) for n in sizes}
    check("rot: real poplars give all three sizes", kinds == {1, 2, 3}, f"logs {sorted(sizes)}")
    check("rot: rotten in game exactly where rot_hash says", agree and all(agree), f"{agree}")
    w.wipe()

    # ---- a rotten tree
    w.tune(rot_pct=100)
    x, z = w.tree("minecraft:orange_poplar")
    w.s.cmd(f"fill {x-3} {Y} {z-3} {x+3} {Y+1} {z+3} minecraft:air replace #forest:natural_leaves")
    w.aim("rot", x, z, 0, (3, 0))
    n = w.score("rot", "fr.n")
    rot = f"@e[type=minecraft:marker,tag=fr.rot,x={x+0.5},y={Y},z={z+0.5},distance=..0.3]"
    one = rot[:-1] + ",limit=1]"
    check("rot: aiming at it marks it (one marker, not a tree record)", w.entities(rot) == 1 and w.entities(w.marker(x, z)) == 0)
    sides = [w.count(x + dx, z + dz, "minecraft:shelf_mushroom", r=0, y0=1, y1=5) for dx, dz, _ in R.SIDES]
    # (the poplar feature itself may have put an odd one on another side)
    check("rot: 3+ shelf mushrooms climbing one side", max(sides) >= 3, f"{sides}")
    expect = 3 * (100 + 25 * (n - 1)) * 34 // 100
    check("rot: each bottom-log chop takes rot_chop_pct of a felling chop", w.score("rot", "fr.mult") == expect,
          f"{w.score('rot', 'fr.mult')} expected {expect}")
    w.s.cmd("kill @e[type=minecraft:item]")
    w.fell("rot", x, z)
    check("rot: chop 1 puts the log back, takes the item, counts", w.block(x, Y, z, "minecraft:poplar_log[axis=y]")
          and w.item_total(x, z) == 0 and w.score(one, "fr.chops") == 1 and w.entities(w.marker(x, z)) == 0,
          f"chops {w.score(one, 'fr.chops')} items {w.item_total(x, z)}")
    w.s.tick(2)
    w.fell("rot", x, z)
    check("rot: a re-break within 10 ticks is put back but not counted", w.block(x, Y, z, "minecraft:poplar_log[axis=y]")
          and w.score(one, "fr.chops") == 1)
    w.s.tick(12)
    w.s.cmd(f"setblock {x} {Y} {z} minecraft:stripped_poplar_log[axis=y]")
    w.s.tick(22)
    w.fell("rot", x, z)
    eyes = "@e[type=minecraft:block_display,tag=fr.reye]"
    near = w.entities(f"@e[type=minecraft:block_display,tag=fr.reye,x={x+1.03},y={Y+1.42},z={z+0.5},distance=..0.3]")
    check("rot: chop 2 opens two eyes on the side facing the player", w.score(one, "fr.chops") == 2 and w.entities(eyes) == 2 and near == 2,
          f"chops {w.score(one, 'fr.chops')} eyes {w.entities(eyes)} on the face {near}")
    check("rot: a stripped log comes back stripped", w.block(x, Y, z, "minecraft:stripped_poplar_log[axis=y]") and w.item_total(x, z, "minecraft:stripped_poplar_log") == 0)
    w.s.tick(260)
    check("rot: the eyes close after 10 s, the count stays", w.entities(eyes) == 0 and w.score(one, "fr.chops") == 2)
    w.s.cmd("data merge entity rot {Health:20f}")
    w.aim("rot", x, z, 0, (3, 0))
    w.s.tick(12)
    w.fell("rot", x, z)
    check("rot: chop 3 fells it (rotten record, rot marker gone)", w.entities(w.marker(x, z, ",tag=fr.rotten,tag=fr.toppling")) == 1
          and w.entities(rot) == 0)
    check("rot: its tell mushrooms are gone, not dropped", w.count(x, z, "minecraft:shelf_mushroom", r=1) == 0
          and w.item_total(x, z, "minecraft:shelf_mushroom") == 0)
    yaw = w.s.cmd("data get entity @e[type=minecraft:block_display,tag=fr.fx,limit=1] Rotation[0]")[2]
    yaw = float(yaw[0].split(": ")[-1].rstrip("f")) if yaw else None
    check("rot: it falls toward the player", yaw is not None and abs((yaw + 90 + 180) % 360 - 180) < 0.1, f"yaw {yaw}")
    health, ticks = 20, 0
    while ticks < 40 and not w.entities("@e[type=minecraft:interaction,tag=fr.knot]"):
        w.s.tick(1)
        ticks += 1
        health = min(health, w.s.cmd("data get entity rot Health")[1])
    check("rot: the player under the trunk loses 4 health", health == 16, f"health {health}, impact after {ticks} ticks")
    lying = w.entities("@e[type=minecraft:block_display,tag=fr.fx]")
    check("rot: the trunk lies still with a heartknot on it", lying > 3 and w.entities("@e[type=minecraft:interaction,tag=fr.knot]") == 1
          and w.entities("@e[type=minecraft:block_display,tag=fr.knot]") == 1, f"displays {lying}")
    hit = w.s.attack("rot", "fr.knot")
    w.s.tick(2)
    check("rot: hitting the heartknot marks the tree and removes it", hit and w.entities(w.marker(x, z, ",tag=fr.knotted")) == 1
          and w.entities("@e[tag=fr.knot]") == 0)
    w.s.tick(10)
    check("rot: no trunk logs drop", w.item_total(x, z) == 0, f"{w.item_total(x, z)} logs")
    check("rot: still lying during the silence", w.entities("@e[type=minecraft:block_display,tag=fr.fx]") == lying)
    w.s.cmd("scoreboard players set #rot_size fr.tmp -1")
    w.s.tick(30)
    check("rot: it wakes once: the wake hook ran with its size, the knot and the chopper",
          (w.score("#rot_size", "fr.tmp"), w.score("#rot_knot", "fr.tmp"), w.score("#rot_pid", "fr.tmp"))
          == (R.size_of(n), 1, w.score("rot", "fr.pid")) and w.entities(w.marker(x, z, ",tag=fr.woke,tag=!fr.anim")) == 1,
          f"{n} logs: {w.score('#rot_size', 'fr.tmp')}, {w.score('#rot_knot', 'fr.tmp')}, {w.score('#rot_pid', 'fr.tmp')}")
    check("rot: the heap is gone", w.entities("@e[type=minecraft:block_display,tag=fr.fx]") == 0)
    ring = w.count(x, z, "minecraft:brown_mushroom", r=2, y0=0, y1=0) + w.count(x, z, "minecraft:red_mushroom", r=2, y0=0, y1=0)
    podzol = w.count(x, z, "minecraft:podzol", r=2, y0=-1, y1=-1)
    check("rot: a ring of mushrooms on podzol around the stump", ring >= 10 and podzol >= ring, f"{ring} mushrooms, {podzol} podzol")
    check("rot: then it regrows as usual", w.stage(x, z) in (1, 2), f"stage {w.stage(x, z)}")

    # ---- healthy trees are untouched
    w.tune(rot_pct=0)
    x, z = w.tree("minecraft:orange_poplar")
    logs = w.count(x, z)
    w.s.cmd(f"fill {x-3} {Y} {z-3} {x+3} {Y+1} {z+3} minecraft:air replace #forest:natural_leaves")
    w.aim("rot", x, z, 0, (3, 0))
    check("rot: rot_pct 0 marks nothing", w.entities("@e[type=minecraft:marker,tag=fr.rot]") == 0 and not w.entities("@a[tag=fr.rotaim]"))
    w.s.cmd("kill @e[type=minecraft:item]")
    w.fell("rot", x, z)
    w.s.tick(30)
    check("rot: a healthy tree falls at the first chop and drops its logs", w.item_total(x, z) == logs, f"{w.item_total(x, z)} of {logs}")
    w.clean()


SCENARIOS = {n[3:]: f for n, f in list(globals().items()) if n.startswith("sc_")}


def main(names):
    mc.compile_harness()
    names = names or list(SCENARIOS)
    w = None
    for i, name in enumerate(names):
        section(name)
        try:
            if w is None or w.slot > COLS * ROWS - 18 or name in ("batch", "admin", "zones", "scatter", "forest", "mobs", "slow", "wear"):
                if w:
                    w.s.close()
                w = World(f"logic{i}")
            SCENARIOS[name](w)
            for p in ("bob", "max", "bea", "pat", "ned", "nia", "ann", "ben", "cat", "noa", "bud", "sam", "tim", "eve", "sky", "uma", "bo", "adm", "fx", "fo", "dee", "sca", "zed", "zoe", "moe", "slo", "ula", "wea", "rot"):
                w.s.cmd(f"kick {p}")
            w.s.tick(2)
        except Exception as e:
            check(f"{name}: scenario crashed", False, str(e)[:800])
            traceback.print_exc()
            w = None
    if w:
        errors = [l for l in w.s.log if "/ERROR]" in l]
        check("no server errors in last world", not errors, str(errors[:3]))
        w.s.close()
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main([a for a in sys.argv[1:] if a != "--all"]))
