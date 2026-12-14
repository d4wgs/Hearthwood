"""SYSTEM 3b - animation: timber fall, canopy burst and growth stages.

Rules
- Every animation is timed on the tree's own marker (fr.kind, fr.t). Nothing global.
- Display entities exist only while an animation runs and share the marker's random id.
- anim/loop reschedules itself every tick only while some loaded tree is animating.
- If a chunk unloads mid-animation, the regrowth loop restarts it when it loads again.
- Timber fall: trunk logs become block displays that rotate about the bottom edge of the
  stump, away from the player. Branches burst into chips. All logs drop at the impact
  point (none if a creative player felled the tree).
- Canopy burst: only natural leaves that no longer reach any log (distance=7) are broken,
  so neighbouring canopies and player-placed leaves are never touched.
"""
import math

from . import config as C
from .pack import rel, block_state, transformation
from .track import arms, own_branch, arm_gate

B = C.BUILD
KINDS = {"topple": 1, "stump": 2, "sapling": 3, "small": 4, "full": 5}
DISPLAY = "minecraft:block_display"
SELECT = "@e[type=minecraft:block_display,tag=fr.%s,distance=..%s] if score @s fr.id = #id fr.tmp"


def fall_transform(height, degrees):
    """Rotate the block at `height` about the front-bottom edge of the stump (local +z)."""
    t = math.radians(degrees)
    translation = (-0.5, height * math.cos(t) + math.sin(t), 0.5 + height * math.sin(t) - math.cos(t))
    return transformation(translation, (math.sin(t / 2), 0, 0, math.cos(t / 2)))


def ghost_cells(family):
    g = C.GHOSTS[family]
    logs = [(0, y, 0) for y in range(g["trunk"])]
    leaves = []
    for y, r in g["radius"].items():
        n = 0
        for x in range(-r, r + 1):
            for z in range(-r, r + 1):
                d = x * x + z * z
                if (x, y, z) in logs or d > r * r + 1 or d < (r - 1) * (r - 1):
                    continue
                if (x + y * 2 + z * 3) % g["thin"] == 0 or r == 0:
                    leaves.append((x, y, z))
                    n += 1
    return logs, leaves


def generate(p):
    p.fn("anim/loop", "Scheduled every tick while anything animates or bursts.", """
        execute store result score #now fr.tmp run time query gametime
        execute as @e[type=minecraft:marker,tag=fr.anim] at @s run function forest:anim/step
        execute as @e[type=minecraft:marker,tag=fr.burst] at @s run function forest:anim/crumble/step
        execute if entity @e[type=minecraft:marker,tag=fr.anim,limit=1] run schedule function forest:anim/loop 1t replace
        execute if entity @e[type=minecraft:marker,tag=fr.burst,limit=1] run schedule function forest:anim/loop 1t replace
        """)
    p.fn("anim/step", "As the tree marker.", [
        "scoreboard players operation @s fr.beat = #now fr.tmp",
        "scoreboard players add @s fr.t 1",
        "scoreboard players operation #id fr.tmp = @s fr.id",
    ] + [f"execute if score @s fr.kind matches {n} run return run function forest:anim/{k}/step" for k, n in KINDS.items()])
    for kind, number in KINDS.items():
        p.fn(f"anim/{kind}/begin", f"Start the {kind} animation on this marker.", f"""
            tag @s add fr.anim
            scoreboard players set @s fr.kind {number}
            scoreboard players set @s fr.t 0
            execute store result score @s fr.beat run time query gametime
            schedule function forest:anim/loop 1t replace
            """)
    p.fn("anim/clear", "Remove this tree's displays (and a rotten tree's heartknot).", """
        scoreboard players operation #id fr.tmp = @s fr.id
        execute as %s run kill @s
        execute if entity @s[tag=fr.rotten] run function forest:rot/knot/clear
        """ % (SELECT % ("fx", 32)))

    topple(p)
    crumble(p)
    grow(p)

    p.fn("anim/on_felled", "Hook listener.", """
        execute if score #timber_fall fr.cfg matches 1 run function forest:anim/topple/start
        """)
    p.fn("anim/on_timber", """
        Hook listener: the last log is gone. A toppling tree bursts its canopy itself.""", """
        playsound minecraft:entity.generic.big_fall block @a ~ ~ ~ 2 0.5
        playsound minecraft:block.wood.break block @a ~ ~ ~ 2 0.5
        playsound minecraft:block.poplar_leaves.break block @a ~ ~6 ~ 2 0.7
        particle minecraft:dust_plume ~ ~0.5 ~ 0.8 0.2 0.8 0.05 60
        execute if entity @s[tag=fr.toppling] run return 0
        tag @s add fr.burst
        scoreboard players set @s fr.bt 0
        execute store result score @s fr.beat run time query gametime
        schedule function forest:anim/loop 1t replace
        """)
    p.fn("anim/on_stage", "Hook listener: a growth stage appeared.", """
        particle minecraft:happy_villager ~ ~1.5 ~ 0.8 1.2 0.8 0 20
        playsound minecraft:block.grass.place block @a ~ ~ ~ 0.8 1.2
        playsound minecraft:block.poplar_leaves.place block @a ~ ~2 ~ 0.8 1.0
        """)
    burst = ["playsound minecraft:block.poplar_leaves.place block @a ~ ~5 ~ 1.5 0.7",
             "playsound minecraft:block.wood.place block @a ~ ~ ~ 1 0.6",
             "particle minecraft:happy_villager ~ ~5 ~ 2.5 3 2.5 0 60"]
    for sid, s in C.SPECIES.items():
        particle = (f"minecraft:{s['name']}_leaves" if s["family"] == "poplar"
                    else 'minecraft:block{block_state:"%s"}' % s["leaves"])
        burst.append(f"execute if score @s fr.sp matches {sid} run particle {particle} ~ ~7 ~ 3 2.5 3 0 120")
    p.fn("anim/on_regrown", "Hook listener: the full tree is back.", burst)


def topple(p):
    top = B["trunk_max"]
    p.fn("anim/topple/start", "As the marker, facing the fall direction.", """
        function forest:anim/topple/begin
        tag @s add fr.toppling
        scoreboard players set @s fr.logs 0
        scoreboard players set @s fr.strip 0
        scoreboard players set @s fr.h 0
        execute if score @s fr.sp matches 1..3 run function forest:anim/topple/take/poplar
        execute if score @s fr.sp matches 4 run function forest:anim/topple/take/spruce
        scoreboard players operation #id fr.tmp = @s fr.id
        execute as @e[type=minecraft:block_display,tag=fr.new,distance=..0.6] run function forest:anim/topple/assign
        playsound minecraft:block.creaking_heart.break block @a ~ ~3 ~ 2 0.6
        playsound minecraft:block.wood.break block @a ~ ~1 ~ 2 0.6
        """)
    p.fn("anim/topple/assign", "As a new display; position and rotation come from the marker.", """
        tp @s ~ ~ ~ ~ ~
        scoreboard players operation @s fr.id = #id fr.tmp
        tag @s remove fr.new
        """)
    for name, fam in C.FAMILIES.items():
        take = []
        for h in range(1, top + 1):
            take.append(f"execute if block {rel(0, h, 0)} #forest:{name}_logs[axis=y] run function forest:anim/topple/log/{name}_{h}")
            body = []
            for block, score in ((fam["log"], "fr.logs"), (fam["stripped"], "fr.strip")):
                nbt = ('{Tags:["fr.fx","fr.new","fr.h%d"],block_state:%s,transformation:%s}'
                       % (h, block_state(block, axis="y"), transformation((-0.5, h, -0.5))))
                body.append(f"execute if block {rel(0, h, 0)} {block} run summon {DISPLAY} ~ ~ ~ {nbt}")
                body.append(f"execute if block {rel(0, h, 0)} {block} run scoreboard players add @s {score} 1")
            body += [f"scoreboard players set @s fr.h {h}", f"setblock {rel(0, h, 0)} minecraft:air"]
            p.fn(f"anim/topple/log/{name}_{h}", f"Trunk log at height {h} becomes a display.", body)
        if fam["branches"]:
            for side, h, cells, axis in arms():
                function = f"anim/topple/arm/{name}_{side}{h}"
                take.append(arm_gate(name, cells, axis, f"forest:{function}"))
                # far end first so the nearer logs still prove ownership
                p.fn(function, "Break one branch.",
                     [f"execute {own_branch(name, cells, axis, d)} positioned {rel(*cells[d - 1])} run function forest:anim/topple/branch/{name}"
                      for d in range(B["branch_reach"], 0, -1)])
            p.fn(f"anim/topple/branch/{name}", "At a branch log: count it and break it into chips.", f"""
                particle minecraft:block{{block_state:"{fam['log']}"}} ~ ~0.5 ~ 0.3 0.3 0.3 1 12
                execute if block ~ ~ ~ {fam['log']} run scoreboard players add @s fr.logs 1
                execute if block ~ ~ ~ {fam['stripped']} run scoreboard players add @s fr.strip 1
                setblock ~ ~ ~ minecraft:air
                """)
        p.fn(f"anim/topple/take/{name}", "Lift every log of this tree out of the world.", take)

        impact = [f'execute if score @s fr.h matches {d}.. run particle minecraft:block{{block_state:"{fam["log"]}"}} ^ ^0.4 ^{d} 0.35 0.2 0.35 1 10'
                  for d in range(1, top + 1)]
        impact += [f"execute if score @s fr.h matches {d}.. run particle minecraft:dust_plume ^ ^0.2 ^{d} 0.5 0.1 0.5 0.02 6"
                   for d in range(1, top + 1, 2)]
        p.fn(f"anim/topple/impact_fx/{name}", "Debris along the line where the trunk lands (local coordinates).", impact)
        for form in ("log", "stripped"):
            p.fn(f"anim/topple/drop/{name}_{form}", "Macro: the felled logs as one item stack.", f"""
                $summon minecraft:item ^ ^1 ^2 {{Item:{{id:"{fam[form]}",count:$(count)}},PickupDelay:10}}
                """)

    drop = ["execute if score @s fr.logs matches 65.. run scoreboard players set @s fr.logs 64",
            "execute if score @s fr.strip matches 65.. run scoreboard players set @s fr.strip 64"]
    for form, score in (("log", "fr.logs"), ("stripped", "fr.strip")):
        drop.append(f"execute store result storage forest:tmp drop.count int 1 run scoreboard players get @s {score}")
        for name, fam in C.FAMILIES.items():
            ids = "1..3" if name == "poplar" else "4"
            drop.append(f"execute if score @s {score} matches 1.. if score @s fr.sp matches {ids} run function forest:anim/topple/drop/{name}_{form} with storage forest:tmp drop")
    p.fn("anim/topple/drop_all", "Give the logs back.", drop)

    keys = B["fall_keys"]
    step = [f"execute if score @s fr.t matches {tick} run function forest:anim/topple/key{i}" for i, (tick, _, _) in enumerate(keys)]
    step.append(f"execute if score @s fr.t matches {B['fall_impact']} run function forest:anim/topple/impact")
    for i, _ in enumerate(B["crumble_slices"]):
        step.append(f"execute if score @s fr.t matches {B['fall_impact'] + 1 + i * B['crumble_gap']} run function forest:anim/crumble/slice{i}")
    step.append(f"execute if score @s fr.t matches {B['fall_end']}.. unless entity @s[tag=fr.rotten] run function forest:anim/topple/end")
    step.append("execute if entity @s[tag=fr.rotten] run function forest:rot/step")
    p.fn("anim/topple/step", "Timeline of the fall.", step)
    for i, (_, angle, duration) in enumerate(keys):
        body = []
        for h in range(1, top + 1):
            body.append("execute as %s run data merge entity @s {start_interpolation:0,interpolation_duration:%d,transformation:%s}"
                        % (SELECT % (f"h{h}", 0.6), duration, fall_transform(h, angle)))
        if i == 1:
            body.append("playsound minecraft:block.wood.break block @a ~ ~3 ~ 2 0.5")
        p.fn(f"anim/topple/key{i}", f"Keyframe: {angle} degrees over {duration} ticks.", body)
    p.fn("anim/topple/impact", "The trunk hits the ground: the timber moment. A rotten trunk stays lying.", """
        function #forest:hooks/trunk_impact
        execute if entity @s[tag=fr.rotten] run function forest:rot/impact
        execute unless entity @s[tag=fr.rotten] run function forest:anim/clear
        execute if score @s fr.sp matches 1..3 run function forest:anim/topple/impact_fx/poplar
        execute if score @s fr.sp matches 4 run function forest:anim/topple/impact_fx/spruce
        execute unless entity @s[tag=fr.nodrop] run function forest:anim/topple/drop_all
        function forest:track/timber
        """)
    p.fn("anim/topple/end", "Hand the tree over to regrowth.", """
        function forest:anim/clear
        tag @s remove fr.anim
        tag @s remove fr.toppling
        function forest:regrow/after_topple
        """)


def crumble(p):
    r = B["crumble_radius"]
    slices = B["crumble_slices"]
    for i, (low, high) in enumerate(slices):
        p.fn(f"anim/crumble/slice{i}", f"Burst orphaned leaves {low}-{high} blocks above the base.",
             [f"fill {rel(-r, low, -r)} {rel(r, high, r)} minecraft:air replace #forest:natural_leaves[distance=7,persistent=false] destroy"])
    start = 20  # leaves need about a second to notice that their logs are gone
    step = ["scoreboard players operation @s fr.beat = #now fr.tmp", "scoreboard players add @s fr.bt 1"]
    step += [f"execute if score @s fr.bt matches {start + i * B['crumble_gap']} run function forest:anim/crumble/slice{i}" for i in range(len(slices))]
    step.append(f"execute if score @s fr.bt matches {start + len(slices) * B['crumble_gap']}.. run tag @s remove fr.burst")
    p.fn("anim/crumble/step", "Timber moment without a fall: canopy bursts top-down. Its own timer, "
         "so it can overlap a growth animation.", step)


def grow(p):
    def summon(cell, block, layer, origin_y, **props):
        x, y, z = cell
        nbt = ('{Tags:["fr.fx","fr.new","fr.l%d"],block_state:%s,transformation:%s}'
               % (layer, block_state(block, **props), transformation((0.5, origin_y, 0.5), scale=(0, 0, 0))))
        return f"summon {DISPLAY} {rel(x - 0.5, y, z - 0.5)} {nbt}"

    def layer_of(y, stage):
        if stage == "small":
            return 0 if y < 2 else 1 if y < 4 else 2
        if stage == "full":
            return 0 if y < 4 else 1 if y < 7 else 2
        return 0

    variants = {}
    for name, fam in C.FAMILIES.items():
        variants[f"stump_{name}"] = [summon((0, 0, 0), fam["stripped"], 0, 0, axis="y")]
        variants[f"sapling_{name}"] = [summon((0, 0, 0), fam["sapling"], 0, 0)]
    for sid, s in C.SPECIES.items():
        fam = C.FAMILIES[s["family"]]
        shapes = [(f"small_{sid}_{n}", "small", tree["logs"], tree["leaves"])
                  for n, tree in enumerate(C.YOUNG[s["family"]], start=1)]
        logs, leaves = ghost_cells(s["family"])
        shapes.append((f"full_{sid}", "full", [(*c, "y") for c in logs], leaves))
        for key, stage, logs, leaves in shapes:
            body = [summon((x, y, z), fam["log"], layer_of(y, stage), 0.5, axis=axis) for x, y, z, axis in logs]
            body += [summon(c, s["leaves"], layer_of(c[1], stage), 0.5, persistent="true") for c in leaves]
            variants[key] = body
    for key, body in variants.items():
        p.fn(f"anim/grow/spawn/{key}", "Displays at zero size.", body)

    for stage, (end, duration, gap) in B["grow"].items():
        layers = 3 if gap else 1
        start = []
        if stage in ("stump", "sapling"):
            for name in C.FAMILIES:
                ids = "1..3" if name == "poplar" else "4"
                start.append(f"execute if score @s fr.sp matches {ids} run function forest:anim/grow/spawn/{stage}_{name}")
        elif stage == "small":
            start += [f"execute if score @s fr.sp matches {sid} if score @s fr.var matches {n} run function forest:anim/grow/spawn/small_{sid}_{n}"
                      for sid, s in C.SPECIES.items() for n in range(1, C.YOUNG_VARIANTS[s["family"]] + 1)]
        else:
            start += [f"execute if score @s fr.sp matches {sid} run function forest:anim/grow/spawn/{stage}_{sid}" for sid in C.SPECIES]
        start += [
            "scoreboard players operation #id fr.tmp = @s fr.id",
            "execute as @e[type=minecraft:block_display,tag=fr.new,distance=..24] run function forest:anim/grow/assign",
            f"function forest:anim/{stage}/begin",
            "playsound minecraft:block.leaf_litter.place block @a ~ ~ ~ 1 0.8",
        ]
        p.fn(f"anim/grow/start/{stage}", f"Begin growing the {stage}.", start)
        step = [f"execute if score @s fr.t matches {2 + i * gap} run function forest:anim/grow/key/{stage}_{i}" for i in range(layers)]
        step.append(f"execute if score @s fr.t matches {end}.. run function forest:anim/grow/end/{stage}")
        p.fn(f"anim/{stage}/step", f"Timeline of the {stage} growth.", step)
        for i in range(layers):
            p.fn(f"anim/grow/key/{stage}_{i}", "Scale this layer up to full size.",
                 ["execute as %s run data merge entity @s {start_interpolation:0,interpolation_duration:%d,transformation:%s}"
                  % (SELECT % (f"l{i}", 24), duration, transformation()),
                  "particle minecraft:composter ~ %s ~ 0.6 0.6 0.6 0 8" % rel(0, 1 + i * 3, 0).split()[1]])
        p.fn(f"anim/grow/end/{stage}", "Swap the displays for real blocks.", f"""
            function forest:anim/clear
            tag @s remove fr.anim
            function forest:regrow/finish/{stage}
            """)
    p.fn("anim/grow/assign", "As a new display.", """
        scoreboard players operation @s fr.id = #id fr.tmp
        tag @s remove fr.new
        """)
