"""Shelf mushrooms on poplar trunks, for players to collect.

- A tree that finishes regrowing has a mushroom_pct chance to sprout some.
- /function forest:mushrooms {radius:96} gives the same chance, once, to every poplar already
  standing around the caller. It searches one row of columns per tick.

A mushroom sits on the side of the trunk 1 to 3 blocks above its base, where it can be reached
from the ground. Half are fully grown and give two.
"""
from .pack import rel, text

TRUNK = "#minecraft:poplar_logs[axis=y]"
HEIGHTS = (1, 2, 3)
# (dx, dz, the way the mushroom faces: away from the trunk)
SIDES = ((0, -1, "north"), (0, 1, "south"), (-1, 0, "west"), (1, 0, "east"))
SPOTS = [(dx, y, dz, facing) for y in HEIGHTS for dx, dz, facing in SIDES]
EXTRA = 10                      # percent chance of each further spot
RADIUS = (8, 128)


def say(message, color="gold", who="@s"):
    return f"tellraw {who} " + text(message, color)


def generate(p):
    sprout(p)
    search(p)


def sprout(p):
    p.fn("mushroom/roll", "At a trunk's lowest log: maybe give this tree mushrooms.", """
        scoreboard players set #grown fr.tmp 0
        execute store result score #roll fr.tmp run random value 1..100
        execute if score #roll fr.tmp <= #mushroom_pct fr.cfg run function forest:mushroom/sprout
        """)
    lines = ["# one for certain, the others by chance",
             f"execute store result score #pick fr.tmp run random value 0..{len(SPOTS) - 1}"]
    lines += [f"execute if score #pick fr.tmp matches {i} run function forest:mushroom/spot/{i}" for i in range(len(SPOTS))]
    for i in range(len(SPOTS)):
        lines += ["execute store result score #roll fr.tmp run random value 1..100",
                  f"execute if score #roll fr.tmp matches ..{EXTRA} run function forest:mushroom/spot/{i}"]
    lines += ["# the certain one was taken by something: use the first free spot"]
    lines += [f"execute if score #grown fr.tmp matches 0 run function forest:mushroom/spot/{i}" for i in range(len(SPOTS))]
    p.fn("mushroom/sprout", "At a trunk's lowest log.", lines)
    for i, (dx, y, dz, facing) in enumerate(SPOTS):
        p.fn(f"mushroom/spot/{i}", "Only on an upright poplar log, only into air.",
             f"execute if block {rel(0, y, 0)} {TRUNK} if block {rel(dx, y, dz)} minecraft:air "
             f"run function forest:mushroom/put/{i}")
        p.fn(f"mushroom/put/{i}", "", f"""
            setblock {rel(dx, y, dz)} minecraft:shelf_mushroom[facing={facing},age=0]
            execute store result score #age fr.tmp run random value 0..1
            execute if score #age fr.tmp matches 1 run setblock {rel(dx, y, dz)} minecraft:shelf_mushroom[facing={facing},age=1]
            scoreboard players add #grown fr.tmp 1
            """)


def search(p):
    lo, hi = RADIUS
    p.fn("mushrooms", "Macro. Usage: /function forest:mushrooms {radius:96}", f"""
        $scoreboard players set #sradius fr.tmp $(radius)
        execute unless score #sradius fr.tmp matches {lo}..{hi} run return run {say(f"[forest] radius must be {lo}..{hi}", "red")}
        execute if score #sleft fr.tmp matches 1.. run return run {say("[forest] Already searching, wait a moment.", "red")}
        function forest:mushroom/begin
        """)
    p.fn("mushroom/begin", "The square around the caller. Nothing is summoned, so unloaded parts cannot stall it.", f"""
        # x of the west edge, z of the next row, rows still to do
        execute store result score #sx0 fr.tmp run data get entity @s Pos[0]
        execute store result score #sz fr.tmp run data get entity @s Pos[2]
        scoreboard players operation #sx0 fr.tmp -= #sradius fr.tmp
        scoreboard players operation #sz fr.tmp -= #sradius fr.tmp
        execute store result storage forest:tmp shroom.x int 1 run scoreboard players get #sx0 fr.tmp
        scoreboard players operation #swidth fr.tmp = #sradius fr.tmp
        scoreboard players operation #swidth fr.tmp += #sradius fr.tmp
        scoreboard players add #swidth fr.tmp 1
        scoreboard players operation #sleft fr.tmp = #swidth fr.tmp
        scoreboard players set #strees fr.tmp 0
        tag @s add fr.shroomer
        {say("[forest] Looking for poplars, this takes a few seconds...", "gray")}
        schedule function forest:mushroom/scan 1t replace
        """)
    p.fn("mushroom/scan", "One row each tick.", """
        execute store result storage forest:tmp shroom.z int 1 run scoreboard players get #sz fr.tmp
        function forest:mushroom/row with storage forest:tmp shroom
        scoreboard players add #sz fr.tmp 1
        scoreboard players remove #sleft fr.tmp 1
        execute if score #sleft fr.tmp matches 1.. run return run schedule function forest:mushroom/scan 1t replace
        function forest:mushroom/done
        """)
    p.fn("mushroom/row", "Macro. Whole numbers in x and z mean the middle of the block.", """
        scoreboard players set #sx fr.tmp 0
        $execute positioned $(x) 0 $(z) run function forest:mushroom/column
        """)
    p.fn("mushroom/column", "Is the top of this column a trunk? Then on to the next one.", f"""
        execute if loaded ~ ~ ~ positioned over motion_blocking_no_leaves if block ~ ~-1 ~ {TRUNK} positioned ~ ~-1 ~ run function forest:mushroom/down
        scoreboard players add #sx fr.tmp 1
        execute if score #sx fr.tmp < #swidth fr.tmp positioned ~1 ~ ~ run function forest:mushroom/column
        """)
    p.fn("mushroom/down", "Walk down to the lowest log; a tree stands on soil and is 4 or more high.", f"""
        execute if block ~ ~-1 ~ {TRUNK} positioned ~ ~-1 ~ run return run function forest:mushroom/down
        execute unless block ~ ~-1 ~ #minecraft:substrate_overworld run return 0
        execute unless block ~ ~3 ~ {TRUNK} run return 0
        execute if function forest:mushroom/has run return 0
        function forest:mushroom/roll
        execute if score #grown fr.tmp matches 1.. run scoreboard players add #strees fr.tmp 1
        """)
    p.fn("mushroom/has", "Does this trunk carry a mushroom already?",
         [f"execute if block {rel(dx, y, dz)} minecraft:shelf_mushroom run return 1" for dx, y, dz, _ in SPOTS]
         + ["return fail"])
    p.fn("mushroom/done", "", """
        tellraw @a[tag=fr.shroomer] [{text:"[forest] Mushrooms sprouted on ",color:"green"},{score:{name:"#strees",objective:"fr.tmp"}},{text:" trees.",color:"green"}]
        tag @a remove fr.shroomer
        """)
