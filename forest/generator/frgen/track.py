"""SYSTEM 2 - tree tracking: recognise natural trees and record the felled ones.

Rules
- A tree is a vertical log column whose lowest log stands on soil, with at least
  `min_trunk` vertical logs of its family and natural (persistent=false) leaves of that
  family touching the column. Fallen logs and player pillars without leaves fail this.
- Poplar branches are unbroken horizontal logs up to `branch_reach` blocks out, pointing away from the trunk.
  Aiming at a branch finds its trunk. A branch that could belong to a neighbouring trunk
  is left to the neighbour. Vanilla poplars have no diagonal branches.
- Only 1x1 trunks are supported (Dappled Forest has no 2x2 trees).
- The result is cached per player, so a tree stays recognised while its leaves decay.
- Felled = the bottom log became air. One marker per felled tree holds all of its state.
- Trees broken by anything other than a player (TNT, commands) are not tracked. Survival
  players are also covered by the mined statistic if the raycast missed the block.
"""
from . import config as C
from .pack import rel

B = C.BUILD
DIRS = {"px": (1, 0, "x"), "nx": (-1, 0, "x"), "pz": (0, 1, "z"), "nz": (0, -1, "z")}


def arms():
    """every place a branch can leave the trunk: (side, height, cells 1..reach+1, axis)"""
    for h in range(1, B["trunk_max"] + 1):
        for side, (dx, dz, axis) in DIRS.items():
            yield side, h, [(dx * d, h, dz * d) for d in range(1, B["branch_reach"] + 2)], axis


def own_branch(family, cells, axis, distance):
    """execute-condition prefix that is true if the branch log `distance` out is ours:
    unbroken from the trunk, and not running into another trunk"""
    tag = f"#forest:{family}_logs[axis={axis}]"
    chain = " ".join(f"if block {rel(*c)} {tag}" for c in cells[:distance])
    return f"{chain} unless block {rel(*cells[distance])} #forest:logs[axis=y]"


def arm_gate(family, cells, axis, function):
    """only look further along an arm whose first block is a branch log"""
    return f"execute if block {rel(*cells[0])} #forest:{family}_logs[axis={axis}] run function {function}"


def generate(p):
    p.fn("track/identify", """
        As the player, at the aimed log. Sets fr.ok, fr.n, fr.sp and fr.bx/by/bz.""", """
        scoreboard players operation #px fr.tmp = @s fr.bx
        scoreboard players operation #py fr.tmp = @s fr.by
        scoreboard players operation #pz fr.tmp = @s fr.bz
        scoreboard players operation #pok fr.tmp = @s fr.ok
        scoreboard players operation #psp fr.tmp = @s fr.sp
        scoreboard players set @s fr.ok 0
        tag @s remove fr.rotaim
        scoreboard players set @s fr.n 1
        execute if block ~ ~ ~ #forest:poplar_logs run scoreboard players set @s fr.sp 2
        execute if block ~ ~ ~ #forest:spruce_logs run scoreboard players set @s fr.sp 4
        scoreboard players set #depth fr.tmp 0
        execute align xyz positioned ~0.5 ~ ~0.5 run function forest:track/find_trunk
        """)
    p.fn("track/find_trunk", "From the aimed log to the vertical column it belongs to.", """
        execute if block ~ ~ ~ #forest:logs[axis=y] run return run function forest:track/down
        execute if block ~ ~ ~ #forest:logs[axis=x] run return run function forest:track/branch_x
        execute if block ~ ~ ~ #forest:logs[axis=z] run return run function forest:track/branch_z
        """)
    for axis, a, b in (("x", (1, 0, 0), (-1, 0, 0)), ("z", (0, 0, 1), (0, 0, -1))):
        body = []
        for distance in range(1, B["branch_reach"] + 1):
            for v in (a, b):
                run = [tuple(d * n for n in v) for d in range(1, distance + 1)]
                chain = "".join(f"if block {rel(*c)} #forest:logs[axis={axis}] " for c in run[:-1])
                body.append(f"execute {chain}if block {rel(*run[-1])} #forest:logs[axis=y] positioned {rel(*run[-1])} run return run function forest:track/down")
        p.fn(f"track/branch_{axis}", f"Branch pointing along {axis}: find the trunk along it.", body)
    p.fn("track/down", "Walk down the column to the bottom log.", """
        scoreboard players add #depth fr.tmp 1
        execute if score #depth fr.tmp matches 25.. run return 0
        execute if block ~ ~-1 ~ #forest:logs[axis=y] positioned ~ ~-1 ~ run return run function forest:track/down
        execute unless block ~ ~-1 ~ #forest:soil run return 0
        function forest:track/at_base
        """)
    p.fn("track/at_base", """
        At the bottom log (block centre). A recorded stump or sapling is not a tree; a
        regrown small tree (stage 3) is.""", """
        execute if entity @e[type=minecraft:marker,tag=fr.tree,distance=..0.6,scores={fr.stage=..2}] run return 0
        execute summon minecraft:marker run function forest:chop/probe
        scoreboard players operation @s fr.bx = #x fr.tmp
        scoreboard players operation @s fr.by = #y fr.tmp
        scoreboard players operation @s fr.bz = #z fr.tmp
        scoreboard players set #cached fr.tmp 0
        execute if score #pok fr.tmp matches 1 if score @s fr.bx = #px fr.tmp if score @s fr.by = #py fr.tmp if score @s fr.bz = #pz fr.tmp run scoreboard players set #cached fr.tmp 1
        execute if block ~ ~ ~ #forest:poplar_logs run function forest:track/analyze/poplar
        execute if block ~ ~ ~ #forest:spruce_logs run function forest:track/analyze/spruce
        function forest:rot/check
        """)

    for name, fam in C.FAMILIES.items():
        top = B["trunk_max"]
        trunk = [f"execute if block {rel(0, h, 0)} #forest:{name}_logs[axis=y] run scoreboard players add #n fr.tmp 1"
                 for h in range(0, top + 1)]
        p.fn(f"track/count/{name}_trunk", "Vertical logs in the column, gaps included.", trunk)
        count = ["scoreboard players set #n fr.tmp 0",
                 f"function forest:track/count/{name}_trunk",
                 "scoreboard players operation #col fr.tmp = #n fr.tmp"]
        if fam["branches"]:
            gates = []
            for side, h, cells, axis in arms():
                function = f"track/arm/{name}_{side}{h}"
                gates.append(arm_gate(name, cells, axis, f"forest:{function}"))
                p.fn(function, "Logs of one branch that this trunk owns.",
                     [f"execute {own_branch(name, cells, axis, d)} run scoreboard players add #n fr.tmp 1"
                      for d in range(1, B["branch_reach"] + 1)])
            p.fn(f"track/count/{name}_branches", "Branch logs owned by this trunk.", gates)
            count.append(f"function forest:track/count/{name}_branches")
        p.fn(f"track/count/{name}", "At the base: #n = all logs of this tree, #col = trunk logs.", count)

        leaves = []
        for h in range(B["leaf_from"], top + 2):
            for c in ((1, h, 0), (-1, h, 0), (0, h, 1), (0, h, -1), (0, h, 0)):
                leaves.append(f"execute if block {rel(*c)} #forest:{name}_leaves[persistent=false] positioned {rel(*c)} run return run function forest:track/leaf_found")
        p.fn(f"track/leaves/{name}", "Look for natural leaves touching the column; stops at the first.", leaves)

        p.fn(f"track/analyze/{name}", "As the player, at the base: count logs and decide if natural.", f"""
            function forest:track/count/{name}
            scoreboard players set #leaf fr.tmp 0
            function forest:track/leaves/{name}
            execute if score #cached fr.tmp matches 1 run scoreboard players set @s fr.ok 1
            execute if score #cached fr.tmp matches 1 if score #leaf fr.tmp matches 0 run scoreboard players operation @s fr.sp = #psp fr.tmp
            execute if score #col fr.tmp matches {B['min_trunk']}.. if score #leaf fr.tmp matches 1 run scoreboard players set @s fr.ok 1
            execute if score #n fr.tmp matches 1.. run scoreboard players operation @s fr.n = #n fr.tmp
            """)
    p.fn("track/leaf_found", "At a natural leaf block: remember the colour.",
         [f"execute if block ~ ~ ~ {s['leaves']} run scoreboard players set @s fr.sp {sid}" for sid, s in C.SPECIES.items()]
         + ["scoreboard players set #leaf fr.tmp 1", "return 1"])

    # ---- felling
    p.fn("track/on_log_broken", "Hook listener (as the player, at the broken log).", """
        execute if score @s fr.ok matches 1 run function forest:track/check_base
        function forest:track/check_emptied
        """)
    p.fn("track/check_base", "Is the bottom log of the cached tree gone?", """
        execute store result storage forest:tmp base.x int 1 run scoreboard players get @s fr.bx
        execute store result storage forest:tmp base.y int 1 run scoreboard players get @s fr.by
        execute store result storage forest:tmp base.z int 1 run scoreboard players get @s fr.bz
        function forest:track/check_base_at with storage forest:tmp base
        """)
    p.fn("track/check_base_at", "Macro.", """
        $execute positioned $(x) $(y) $(z) if loaded ~ ~ ~ if block ~ ~ ~ #minecraft:air if block ~ ~-1 ~ #forest:soil run function forest:track/fell
        """)
    p.fn("track/fell", """
        As the player who felled it, at the base. Creates the tree record. A tree already
        recorded as felled or mid-animation is left alone (two players, one tree). A tree
        toppled by a Domino chain (#domino = 1) falls away from the one before it and starts
        no chain of its own. A rotten tree (rot.py) takes its first two chops in rot/chop, then
        falls toward the player, drops no logs and starts no chain.""", """
        scoreboard players set #rot fr.tmp 0
        execute if score #timber_fall fr.cfg matches 1 if entity @e[type=minecraft:marker,tag=fr.rot,distance=..0.6,limit=1] if function forest:rot/chop run return 0
        execute if entity @e[type=minecraft:marker,tag=fr.tree,distance=..0.6,scores={fr.stage=..2}] run return 0
        execute if entity @e[type=minecraft:marker,tag=fr.tree,tag=fr.anim,distance=..0.6] run return 0
        kill @e[type=minecraft:marker,tag=fr.tree,distance=..0.6]
        execute if score #rot fr.tmp matches 1 run function forest:rot/fell
        execute if score #timber_fall fr.cfg matches 1 unless score #demo fr.cfg matches 1 if entity @s[gamemode=!creative,gamemode=!spectator] run function forest:chop/wear
        scoreboard players operation #sp fr.tmp = @s fr.sp
        execute store result score #yaw fr.tmp run data get entity @s Rotation[0]
        execute if score #domino fr.tmp matches 1 run scoreboard players operation #yaw fr.tmp = #dyaw fr.tmp
        execute if score #rot fr.tmp matches 1 run scoreboard players add #yaw fr.tmp 180
        scoreboard players set #creative fr.tmp 0
        execute if entity @s[gamemode=creative] run scoreboard players set #creative fr.tmp 1
        scoreboard players set @s fr.ok 0
        summon minecraft:marker ~ ~ ~ {Tags:["fr.tree","fr.new"],data:{}}
        execute as @e[type=minecraft:marker,tag=fr.new,distance=..0.6,limit=1] at @s run function forest:track/init
        execute unless score #domino fr.tmp matches 1 unless entity @e[type=minecraft:marker,tag=fr.tree,tag=fr.rotten,distance=..0.6,limit=1] run function forest:domino/start
        """)
    p.fn("track/init", """
        As the new marker. It faces the way the player faced (snapped to 90 degrees) so the
        tree falls away from them.""", f"""
        tag @s remove fr.new
        scoreboard players operation @s fr.sp = #sp fr.tmp
        execute store result score @s fr.id run random value 1..{B['id_range']}
        scoreboard players set @s fr.stage 0
        execute if score #creative fr.tmp matches 1 run tag @s add fr.nodrop
        execute if score #rot fr.tmp matches 1 run function forest:rot/mark
        scoreboard players add #yaw fr.tmp 405
        scoreboard players operation #yaw fr.tmp %= #360 fr.tmp
        scoreboard players operation #yaw fr.tmp /= #90 fr.tmp
        execute if score #yaw fr.tmp matches 0 run data modify entity @s Rotation set value [0.0f,0.0f]
        execute if score #yaw fr.tmp matches 1 run data modify entity @s Rotation set value [90.0f,0.0f]
        execute if score #yaw fr.tmp matches 2 run data modify entity @s Rotation set value [180.0f,0.0f]
        execute if score #yaw fr.tmp matches 3 run data modify entity @s Rotation set value [-90.0f,0.0f]
        execute at @s run function #forest:hooks/tree_felled
        """)

    # ---- timber_fall 0: the timber moment is the last log
    p.fn("track/check_emptied", """
        With toppling off: did this break remove the last log of a recorded tree nearby?""", """
        execute if score #timber_fall fr.cfg matches 1 run return 0
        execute positioned ~-2.5 ~-15 ~-2.5 as @e[type=minecraft:marker,tag=fr.tree,tag=!fr.timbered,scores={fr.stage=..1},dx=4,dy=15,dz=4] at @s run function forest:track/test_emptied
        """)
    p.fn("track/test_emptied", "As the marker: count what is left above the base.", """
        execute if score @s fr.sp matches 1..3 run function forest:track/count/poplar
        execute if score @s fr.sp matches 4 run function forest:track/count/spruce
        execute if block ~ ~ ~ #forest:logs run scoreboard players remove #n fr.tmp 1
        execute if score #n fr.tmp matches ..0 run function forest:track/timber
        """)
    p.fn("track/timber", "As the marker, once per tree.", """
        tag @s add fr.timbered
        function #forest:hooks/tree_timber
        """)
