"""Builds the "Forest Regrowth (4)" save with the real 26.3 world generator.

    python tools/world/make_world.py <empty output folder>

1. new survival world (cheats on) with the datapack enabled
2. generate a 13 x 13 chunk square of Dappled Forest (seed and area found with
   FindSeed.java and survey.py)
3. remove spruce, fallen logs and every plant or mushroom, then plant many more poplars
4. cut an irregular clearing out of the middle, register it as clearing zones and tidy
   again: nothing but poplar trunks, branches, leaves and water stands above the ground
5. save, drop every other chunk and make the rest of the world void
6. reopen a copy and check it; a top-down map is written next to the output folder
"""
import math, random, shutil, struct, sys, zlib
from pathlib import Path

import server
import void_outside

ROOT = Path(__file__).resolve().parents[2]
NAME = "Forest Regrowth (4)"
SEED = 117836
CHUNKS = 13
CENTRE_CHUNK = (-44, 18)
CX, CZ = CENTRE_CHUNK[0] * 16 + 8, CENTRE_CHUNK[1] * 16 + 8      # exact middle of the square
MIN_CX, MIN_CZ = CENTRE_CHUNK[0] - CHUNKS // 2, CENTRE_CHUNK[1] - CHUNKS // 2
X1, Z1 = MIN_CX * 16, MIN_CZ * 16
X2, Z2 = X1 + CHUNKS * 16 - 1, Z1 + CHUNKS * 16 - 1
# irregular clearing: (offset x, offset z, radius)
CIRCLES = [(0, 0, 12), (9, -4, 8), (-9, 6, 8), (4, 10, 7), (-7, -8, 6), (12, 6, 5), (-14, -2, 5), (2, -12, 6)]
REMOVE_IN_CLEARING = ("_log", "_wood", "_leaves", "shelf_mushroom", "_sapling")

# density
TRUNK_GAP = 3.0            # planted trunks keep at least this distance from every trunk
SOIL = ("grass_block", "dirt", "coarse_dirt", "podzol")
TREES = [("red_poplar", 200), ("orange_poplar", 240), ("yellow_poplar", 90)]
# the only things allowed above the ground
POPLAR_LEAVES = tuple(f"{name}_leaves" for name, _ in TREES)
TERRAIN = SOIL + ("rooted_dirt", "mud", "stone", "andesite", "diorite", "granite", "gravel", "sand", "red_sand",
                  "clay", "sandstone", "deepslate", "tuff", "calcite", "moss_block", "coal_ore", "iron_ore", "copper_ore")


def inside(x, z, pad=0):
    return any((x - CX - ox) ** 2 + (z - CZ - oz) ** 2 <= (r + pad) ** 2 for ox, oz, r in CIRCLES)


def surface_blocks(w, y1, y2, box=None, axes=None):
    x1, z1, x2, z2 = box or (X1, Z1, X2, Z2)
    blocks = {}
    for y in range(y1, y2, 4):
        blocks.update(w.blocks(x1, y, z1, x2, y + 3, z2, axes))
    return blocks


def sight(w, ground, seed=3):
    """median distance a player can see horizontally at eye level inside the forest.
    Returns (counting only logs, leaves and terrain; also counting two-tall plants)."""
    box = (CX + 30, CZ - 40, CX + 94, CZ + 40)
    ys = [ground[(x, z)][0] for x in range(box[0], box[2] + 1) for z in range(box[1], box[3] + 1)]
    blocks = surface_blocks(w, min(ys) + 1, max(ys) + 4, box)

    def level(x, z):
        return blocks.get((x, ground[(x, z)][0] + 2, z))

    def solid(block):
        return block is not None and (block.endswith("_log") or block.endswith("_leaves") or block in SOIL + ("stone",))

    rng = random.Random(seed)
    results = ([], [])
    while len(results[0]) < 1600:
        px, pz = rng.uniform(box[0] + 4, box[2] - 4), rng.uniform(box[1] + 4, box[3] - 4)
        here = level(int(px // 1), int(pz // 1))
        if solid(here):
            continue
        angle = rng.uniform(0, 2 * math.pi)
        found = [None, None]
        distance = 0.6
        while distance < 48 and found[0] is None:
            x, z = int((px + math.cos(angle) * distance) // 1), int((pz + math.sin(angle) * distance) // 1)
            if not (box[0] <= x <= box[2] and box[1] <= z <= box[3]):
                break
            block = level(x, z)
            if found[1] is None and distance > 1.2 and (solid(block) or block in ("large_fern", "tall_grass")):
                found[1] = distance
            if solid(block):
                found[0] = distance
            distance += 0.4
        for i in (0, 1):
            results[i].append(found[i] if found[i] is not None else distance)
    return tuple(sorted(r)[len(r) // 2] for r in results)


def plant_trees(w, ground):
    rng = random.Random(11)
    names = [n for n, _ in TREES]
    weights = [v for _, v in TREES]
    trunks = {at: "orange_poplar" for at, v in ground.items() if v[4]}
    columns = [at for at, v in ground.items() if v[1] in SOIL and not v[2]]
    rng.shuffle(columns)
    reach = int(math.ceil(TRUNK_GAP))
    planted = 0
    for x, z in columns:
        if inside(x, z, 4):
            continue
        if any((x + dx, z + dz) in trunks and dx * dx + dz * dz < TRUNK_GAP ** 2
               for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1)):
            continue
        kind = rng.choices(names, weights)[0]
        if w.cmd(f"place feature minecraft:{kind} {x} {ground[(x, z)][0] + 1} {z}")[0]:
            trunks[(x, z)] = kind
            planted += 1
            if planted % 500 == 0:
                print(f"  planted {planted}", flush=True)
                w.tick(2)
                w.log.clear()
    print(f"planted {planted} extra trees; {len(trunks)} trunks in all", flush=True)
    return trunks


def heights(ground):
    ys = [v[0] for v in ground.values()]
    return min(ys) - 6, max(ys) + 34


def survey_square(w, ground):
    """(every block above the surface, log axes) across the whole square"""
    axes = {}
    low, high = heights(ground)
    blocks = surface_blocks(w, low, high, axes=axes)
    top = {}
    for (x, y, z), block in blocks.items():
        if block in TERRAIN and y > top.get((x, z), low - 1):
            top[(x, z)] = y
    above = {p: b for p, b in blocks.items() if p[1] > top.get((p[0], p[2]), low - 1)}
    return blocks, above, axes


def standing_logs(blocks, axes):
    """poplar trunks (4+ upright logs on soil) and the branches that hang on them"""
    def log(p):
        return blocks.get(p) == "poplar_log"
    keep, bases = set(), []
    for p in blocks:
        x, y, z = p
        if not (log(p) and axes.get(p) == "y" and blocks.get((x, y - 1, z)) in SOIL):
            continue
        column = [p]
        while log((x, column[-1][1] + 1, z)) and axes.get((x, column[-1][1] + 1, z)) == "y":
            column.append((x, column[-1][1] + 1, z))
        if len(column) < 4:
            continue
        bases.append(p)
        keep.update(column)
        for cx, cy, cz in column[2:]:
            for dx, dz, axis in ((1, 0, "x"), (-1, 0, "x"), (0, 1, "z"), (0, -1, "z")):
                for k in range(1, 5):
                    q = (cx + k * dx, cy, cz + k * dz)
                    if not (log(q) and axes.get(q) == axis):
                        break
                    keep.add(q)
    return keep, bases


def unwanted(blocks, above, axes):
    keep, _ = standing_logs(blocks, axes)
    return {p: b for p, b in above.items()
            if not (b == "water" or b in POPLAR_LEAVES or (b == "poplar_log" and p in keep))}


def tidy(w, ground, label):
    """removes spruce, fallen logs, plants, mushrooms and litter, then the leaves left without a log"""
    blocks, above, axes = survey_square(w, ground)
    doomed = unwanted(blocks, above, axes)
    for index, (x, y, z) in enumerate(sorted(doomed, key=lambda p: -p[1])):
        if index % 4000 == 0:
            w.log.clear()
        w.cmd(f"setblock {x} {y} {z} minecraft:air")
    w.tick(200)   # leaves notice that their logs are gone
    low, high = heights(ground)
    for x in range(X1, X2 + 1, 24):
        for z in range(Z1, Z2 + 1, 24):
            for y in range(low, high, 32):
                w.cmd(f"fill {x} {y} {z} {min(x+23, X2)} {y+31} {min(z+23, Z2)} minecraft:air replace "
                      "#forest:natural_leaves[distance=7,persistent=false]")
        w.log.clear()
    w.tick(40)
    w.cmd("kill @e[type=minecraft:item]")
    print(f"tidy ({label}): removed {len(doomed)} blocks", flush=True)


def carve(w, ground):
    box = (CX - 34, CZ - 34, CX + 34, CZ + 34)
    ys = [ground[(x, z)][0] for x in range(CX - 20, CX + 21) for z in range(CZ - 20, CZ + 21)]
    low = min(ys)
    axes = {}
    blocks = surface_blocks(w, low - 2, low + 40, box, axes)
    logs = {p for p, b in blocks.items() if b.endswith("_log")}
    # trunks and fallen logs that stand in or right beside the clearing
    doomed = {p for p in logs if inside(p[0], p[2], 2)}
    # branches that lost their trunk to the line above
    for p in logs - doomed:
        axis = axes.get(p)
        if axis not in ("x", "z") or not inside(p[0], p[2], 6):
            continue
        step = (1, 0, 0) if axis == "x" else (0, 0, 1)
        held = lost = False
        for sign in (1, -1):
            for k in range(1, 5):
                q = tuple(p[i] + sign * k * step[i] for i in range(3))
                if q not in logs:
                    break
                if axes.get(q) == "y":
                    held |= q not in doomed
                    lost |= q in doomed
                    break
        if lost and not held:
            doomed.add(p)
    for (x, y, z), block in blocks.items():
        if inside(x, z) and y > ground[(x, z)][0] and block.endswith(REMOVE_IN_CLEARING):
            doomed.add((x, y, z))
    for x, y, z in sorted(doomed, key=lambda p: -p[1]):
        w.cmd(f"setblock {x} {y} {z} minecraft:air")
    for (x, y, z) in doomed:
        if blocks.get((x, y - 1, z)) == "dirt" and inside(x, z, 4):
            w.cmd(f"setblock {x} {y-1} {z} minecraft:grass_block")
    w.tick(200)   # leaves notice that their logs are gone
    for x in range(box[0], box[2] + 1, 24):
        for z in range(box[1], box[3] + 1, 24):
            w.cmd(f"fill {x} {low-2} {z} {x+23} {low+37} {z+23} minecraft:air replace "
                  "#forest:natural_leaves[distance=7,persistent=false]")
    w.tick(40)
    print(f"clearing: removed {len(doomed)} blocks", flush=True)


def render(w, path, ground):
    """top-down picture of the whole square, 4 pixels per block"""
    middle = ground[(CX, CZ)][0]
    top = {}
    for (x, y, z), block in surface_blocks(w, middle - 16, middle + 40).items():
        if y >= top.get((x, z), (-999, ""))[0]:
            top[(x, z)] = (y, block)
    colours = {"red_poplar_leaves": (150, 44, 34), "orange_poplar_leaves": (205, 105, 28), "yellow_poplar_leaves": (214, 168, 40),
               "spruce_leaves": (52, 88, 52), "grass_block": (190, 108, 50), "coarse_dirt": (120, 85, 55), "dirt": (134, 96, 67),
               "water": (55, 80, 100), "short_grass": (214, 128, 55), "fern": (170, 105, 45), "large_fern": (150, 95, 40),
               "bush": (160, 100, 45), "red_shrub": (160, 60, 35), "leaf_litter": (150, 90, 40), "poplar_log": (95, 80, 70),
               "spruce_log": (60, 45, 30), "brown_mushroom": (150, 115, 85), "stone": (125, 125, 125),
               "gravel": (135, 128, 124), "sand": (200, 185, 140), "clay": (140, 145, 155)}
    size, scale = X2 - X1 + 1, 4
    rows = []
    for pz in range(size):
        row = bytearray()
        for px in range(size):
            x, z = X1 + px, Z1 + pz
            y, block = top.get((x, z), (middle, "stone"))
            shade = max(0.65, min(1.25, 1 + (y - middle - 4) * 0.012))
            pixel = [min(255, int(c * shade)) for c in colours.get(block, (110, 90, 70))]
            if abs(x - CX) <= 0 and abs(z - CZ) <= 0:
                pixel = [255, 255, 255]
            row += bytes(pixel) * scale
        rows += [b"\0" + bytes(row)] * scale

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size * scale, size * scale, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def clearing_blocks(w, y):
    return surface_blocks(w, y - 6, y + 34, (CX - 24, CZ - 24, CX + 24, CZ + 24))


def build(out):
    target = out / NAME
    (target / "datapacks").mkdir(parents=True)
    shutil.copy(ROOT / "forest" / "SVMC_Forest1.zip", target / "datapacks")
    w = server.World(out, NAME, SEED)
    w.load(X1 - 16, Z1 - 16, X2 + 16, Z2 + 16, timeout=900)
    w.tick(40)
    print("generated", flush=True)
    ground = w.ground(X1, Z1, X2, Z2, 1)
    # make sure the whole square counts as Dappled Forest
    foreign = {(x // 16, z // 16) for (x, z), v in ground.items() if v[3] != "dappled_forest"}
    for cx, cz in sorted(foreign):
        for y in (-64, 64, 192):
            w.cmd(f"fillbiome {cx*16} {y} {cz*16} {cx*16+15} {y+127} {cz*16+15} minecraft:dappled_forest")
    tidy(w, ground, "generated terrain")
    ground = w.ground(X1, Z1, X2, Z2, 1)
    plant_trees(w, ground)
    w.tick(60)
    carve(w, ground)
    tidy(w, ground, "after planting")
    ground = w.ground(X1, Z1, X2, Z2, 1)
    view = sight(w, ground)
    for ox, oz, r in CIRCLES:
        w.ok(f"data modify storage forest:config zones append value {{x:{CX+ox},z:{CZ+oz},r:{r}}}")
    w.ok(f"data modify storage forest:config spawn_x set value {CX}")
    w.ok(f"data modify storage forest:config spawn_z set value {CZ}")
    w.cmd("function forest:config/sync")
    y = w.ground(CX, CZ, CX, CZ)[(CX, CZ)][0] + 1
    w.ok(f"setworldspawn {CX} {y} {CZ}")
    w.ok("gamerule respawn_radius 0")
    w.cmd(f"setblock {CX} {y} {CZ} minecraft:air")
    w.cmd(f"setblock {CX} {y+1} {CZ} minecraft:air")
    w.cmd("time set 1000")
    w.cmd("weather clear")
    w.tick(40)
    w.cmd("kill @e[type=minecraft:item]")
    blocks = clearing_blocks(w, y)
    columns = w.ground(X1, Z1, X2, Z2, 4)
    share = sum(v[3] == "dappled_forest" for v in columns.values()) / len(columns)
    checks = {
        "no logs, leaves or saplings above the clearing floor": not [
            p for p, b in blocks.items() if inside(p[0], p[2]) and p[1] >= y and b.endswith(REMOVE_IN_CLEARING)],
        f"median sight distance at eye level: {view[0]:.1f} blocks": view[0] > 0,
        "spawn is in Dappled Forest": w.test(f"if biome {CX} {y} {CZ} minecraft:dappled_forest"),
        "spawn has room to stand": w.test(f"if block {CX} {y+1} {CZ} minecraft:air")
        and not w.test(f"if block {CX} {y-1} {CZ} minecraft:air"),
        "clearing zones stored": " ".join(w.cmd("data get storage forest:config zones")[2]).count("r:") == len(CIRCLES),
        "datapack enabled": "SVMC_Forest1" in " ".join(w.cmd("datapack list enabled")[2]),
        "daytime: monster spawning off": w.cmd("gamerule spawn_monsters")[1] == 0,
        f"square is Dappled Forest ({share:.0%})": share > 0.99,
    }
    render(w, out / "spawn_map.png", ground)
    w.cmd("forceload remove all")
    w.tick(20)
    checks["no forced chunks left"] = "No force loaded" in " ".join(w.cmd("forceload query")[2])
    checks["no server errors while building"] = not [line for line in w.log if "/ERROR]" in line]
    print("saved:", w.save_and_close(), flush=True)
    kept, removed = void_outside.keep_only(target, MIN_CX, MIN_CZ, CHUNKS)
    void_outside.empty_overworld_generator(target)
    checks[f"exactly {CHUNKS*CHUNKS} chunks kept ({kept} kept, {removed} removed)"] = kept == CHUNKS * CHUNKS
    return y, checks


def clean_checks(w, ground, when):
    """what stands above the ground now, apart from our own stumps"""
    blocks, above, _ = survey_square(w, ground)
    extra = {}
    for b in above.values():
        if b != "water" and b not in POPLAR_LEAVES and b not in ("poplar_log", "stripped_poplar_log"):
            extra[b] = extra.get(b, 0) + 1
    spruce = sum("spruce" in b for b in blocks.values())
    return {f"{when}: only poplars and water above the ground {extra or ''}": not extra,
            f"{when}: no spruce ({spruce} blocks)": not spruce}


def verify(out, y):
    """reopen a throwaway copy, join as a new player and play in it"""
    copy = out / "verify"
    shutil.copytree(out / NAME, copy / NAME)
    w = server.World(copy, NAME)
    checks = {}
    checks["opens without the experimental-world warning"] = any(
        line.startswith("@@LIFE") and "Stable" in line for line in w.log)
    # the built-in test server swaps in default game rules on load; the game loads the saved ones
    rules = void_outside.read_nbt(copy / NAME / "data" / "minecraft" / "game_rules.dat")["data"][1]
    checks["saved rule: new players spawn exactly at the spawn point"] = rules["minecraft:respawn_radius"][1] == 0
    w.ok("gamerule respawn_radius 0")
    px, py, pz = w.join("tester")
    w.cmd("attribute tester minecraft:gravity base set 0")
    w.tick(40)
    checks[f"new player spawns at the centre ({px:.0f} {py:.0f} {pz:.0f})"] = (
        max(abs(px - CX - 0.5), abs(pz - CZ - 0.5)) <= 1.5 and abs(py - y) <= 2)
    w.load(X1 - 32, Z1 - 32, X2 + 32, Z2 + 32, timeout=900)
    ground = w.ground(X1, Z1, X2, Z2, 1)
    checks.update(clean_checks(w, ground, "on opening"))
    _, bases = standing_logs(*survey_square(w, ground)[::2])
    unknown = []
    for index, (x, by, z) in enumerate(bases):
        if index % 500 == 0:
            w.log.clear()
        w.cmd("scoreboard players set tester fr.ok 0")
        w.cmd(f"execute as tester positioned {x + 0.5} {by} {z + 0.5} run function forest:track/identify")
        if w.cmd("scoreboard players get tester fr.ok")[1] != 1:
            unknown.append((x, by, z))
    checks[f"all {len(bases)} standing trees are recognised ({len(unknown)} not: {unknown[:5]})"] = bases and not unknown
    outside = w.blocks(X2 + 8, 40, CZ - 8, X2 + 23, 90, CZ + 8)
    outside.update(w.blocks(CX - 8, -64, Z1 - 24, CX + 8, -60, Z1 - 9))
    checks["void outside the square"] = not outside
    w.tick(200)
    # caves keep spawning bats between sweeps: whatever is there now must be gone half a second later
    seen = {kind: w.cmd(f"tag @e[type=#forest:{kind}] add t.seen")[1] or 0 for kind in ("passive", "hostile")}
    w.tick(12)
    checks[f"daytime: no animal or monster outlives half a second ({seen} seen)"] = not w.cmd(
        "execute if entity @e[tag=t.seen]")[0]
    w.cmd("function forest:demo {on:1}")
    for command in ("gamemode survival tester",
                    "item replace entity tester weapon.mainhand with minecraft:netherite_axe"):
        w.ok(command)
    box = (CX - 40, CZ - 40, CX + 40, CZ + 40)
    axes = {}
    blocks = surface_blocks(w, y - 8, y + 12, box, axes)
    soil = ("dirt", "grass_block", "coarse_dirt")
    bases = sorted((p for p, b in blocks.items() if b.endswith("_log") and blocks.get((p[0], p[1] - 1, p[2])) in soil
                    and blocks.get((p[0], p[1] + 3, p[2]), "").endswith("_log") and axes.get(p) == "y"),
                   key=lambda p: (p[0] - CX) ** 2 + (p[2] - CZ) ** 2)
    felled, stumps = [], 0
    for x, by, z in bases:
        if len(felled) == 16:
            break
        if not w.test(f"if block {x} {by} {z} #forest:logs"):
            continue
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if w.test(f"if block {x+dx} {by} {z+dz} #forest:logs"):
                continue
            # break the plants and leaves in the way, as a player would
            xs, zs = sorted((x + dx, x + 2 * dx)), sorted((z + dz, z + 2 * dz))
            for what in ("#forest:natural_leaves", "#forest:space_free"):
                w.cmd(f"fill {xs[0]} {by} {zs[0]} {xs[1]} {by+1} {zs[1]} minecraft:air replace {what}")
            ex, ez = x + 0.5 + 1.4 * dx, z + 0.5 + 1.4 * dz
            ldx, ldy, ldz = x + 0.5 - ex, (by + 0.5) - (by + 1.62), z + 0.5 - ez
            yaw = math.degrees(math.atan2(-ldx, ldz))
            pitch = -math.degrees(math.atan2(ldy, math.hypot(ldx, ldz)))
            w.cmd(f"tp tester {ex} {by} {ez} {yaw:.2f} {pitch:.2f}")
            w.tick(3)
            got = [w.cmd(f"scoreboard players get tester fr.{k}")[1] for k in ("ok", "tx", "ty", "tz")]
            if got == [1, x, by, z]:
                w.brk("tester", x, by, z)
                w.tick(48)
                stumps += w.test(f"if block {x} {by} {z} minecraft:stripped_poplar_log")
                felled.append((x, by, z))
                break
    w.cmd(f"tp tester {CX} {y+40} {CZ} 0 -90")
    w.tick(2400)
    ok, count, _ = w.cmd("execute if entity @e[type=minecraft:marker,tag=fr.tree]")
    waiting = count if ok else 0
    checks[f"beside the clearing: {stumps} of {len(felled)} felled trees showed a stump"] = (
        len(felled) >= 10 and stumps == len(felled))
    checks[f"dense forest: felled {len(felled)} trees, {len(felled) - waiting} regrew"] = (
        len(felled) >= 10 and waiting <= len(felled) // 3)
    after = clearing_blocks(w, y)
    inside_now = [b for p, b in after.items() if inside(p[0], p[2]) and p[1] >= y]
    overhang = sum(b.endswith("_leaves") for b in inside_now)
    checks[f"no wood or saplings in the clearing after regrowth ({overhang} overhanging leaf blocks)"] = not [
        b for b in inside_now if b.endswith(("_log", "_sapling"))]
    w.cmd("function forest:demo {on:0}")
    w.cmd("time set 14000")
    w.cmd(f"summon minecraft:creeper {CX} {y} {CZ + 3}")
    # caves keep trying to spawn more: each one seen must be gone within two ticks
    seen = outlived = 0
    for _ in range(100):
        seen += w.cmd("tag @e[type=minecraft:creeper] add t.creeper")[1] or 0
        w.tick(2)
        outlived += w.cmd("execute if entity @e[tag=t.creeper]")[1] or 0
        w.tick(3)
    checks[f"night: no creeper outlives two ticks ({seen} seen, {outlived} outlived)"] = seen >= 1 and not outlived
    w.cmd("time set 1000")
    w.cmd(f"tp tester {CX} {y+40} {CZ} 0 -90")
    w.cmd("gamerule random_tick_speed 200")
    w.tick(1200)
    w.cmd("gamerule random_tick_speed 3")
    checks.update(clean_checks(w, ground, "after regrowth and fast random ticks"))
    w.p.stdin.write("W\n")
    w.p.stdin.flush()
    w.p.wait(180)
    checks["no server errors on reopen"] = not [line for line in w.log if "/ERROR]" in line]
    return checks


def main():
    out = Path(sys.argv[1]).resolve()
    if (out / NAME).exists():
        sys.exit(f"{out / NAME} already exists; not overwriting")
    server.compile_server()
    y, checks = build(out)
    for name, passed in checks.items():
        print(("  ok    " if passed else "  FAIL  ") + name, flush=True)
    more = verify(out, y)
    for name, passed in more.items():
        print(("  ok    " if passed else "  FAIL  ") + name)
    print(f"spawn {CX} {y} {CZ}; square x {X1}..{X2}, z {Z1}..{Z2}; world folder {out / NAME}")
    sys.exit(0 if all(checks.values()) and all(more.values()) else 1)


if __name__ == "__main__":
    main()
