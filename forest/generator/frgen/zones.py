"""Clearing zones: areas that stay open.

Rules
- A zone is a circle {x, z, r} in `storage forest:config zones`. Any number of circles
  combine into an irregular area. Zones are configuration: `reset` keeps them.
- No new sapling, young tree, trunk or stump appears within clearing_buffer blocks of a
  zone, so trunks and branches cannot grow into it. Leaves of trees outside may overhang.
- A player who plants any sapling inside that area gets it straight back.
- Saplings placed by commands or other packs are not policed.
"""
from . import config as C
from .pack import rel, text

B = C.BUILD
ZONES = "storage forest:config zones"


def generate(p):
    p.fn("zone/any", "Is column #qx/#qz within #pad blocks of any zone?", f"""
        execute unless data {ZONES}[0] run return fail
        data modify storage forest:tmp zq set from {ZONES}
        return run function forest:zone/next
        """)
    p.fn("zone/next", "Test the first queued circle, then the rest.", """
        execute unless data storage forest:tmp zq[0] run return fail
        execute store result score #zx fr.tmp run data get storage forest:tmp zq[0].x
        execute store result score #zz fr.tmp run data get storage forest:tmp zq[0].z
        execute store result score #zr fr.tmp run data get storage forest:tmp zq[0].r
        scoreboard players operation #zr fr.tmp += #pad fr.tmp
        execute if function forest:zone/inside run return 1
        data remove storage forest:tmp zq[0]
        return run function forest:zone/next
        """)
    p.fn("zone/inside", "Is #qx/#qz within #zr of #zx/#zz? Far values are rejected before squaring.", """
        scoreboard players operation #ex fr.tmp = #qx fr.tmp
        scoreboard players operation #ez fr.tmp = #qz fr.tmp
        scoreboard players operation #ex fr.tmp -= #zx fr.tmp
        scoreboard players operation #ez fr.tmp -= #zz fr.tmp
        scoreboard players operation #neg fr.tmp = #zr fr.tmp
        scoreboard players operation #neg fr.tmp *= #-1 fr.tmp
        execute if score #ex fr.tmp > #zr fr.tmp run return fail
        execute if score #ez fr.tmp > #zr fr.tmp run return fail
        execute if score #ex fr.tmp < #neg fr.tmp run return fail
        execute if score #ez fr.tmp < #neg fr.tmp run return fail
        scoreboard players operation #ex fr.tmp *= #ex fr.tmp
        scoreboard players operation #ez fr.tmp *= #ez fr.tmp
        scoreboard players operation #ex fr.tmp += #ez fr.tmp
        scoreboard players operation #r2 fr.tmp = #zr fr.tmp
        scoreboard players operation #r2 fr.tmp *= #zr fr.tmp
        execute if score #ex fr.tmp <= #r2 fr.tmp run return 1
        return fail
        """)

    # ---- sapling guard
    p.json("data/forest/advancement/placed_sapling.json", {
        "criteria": {"placed": {
            "trigger": "minecraft:placed_block",
            "conditions": {"location": {"type": "minecraft:match_block", "blocks": "#minecraft:saplings"}}}},
        "rewards": {"function": "forest:zone/placed"}})
    reach, low, high = B["plant_scan"]
    p.fn("zone/placed", "Reward: this player just placed a sapling.", f"""
        advancement revoke @s only forest:placed_sapling
        execute unless data storage forest:config {{installed:1b}} run return 0
        # cheap test first: is the player anywhere near a clearing?
        execute store result score #qx fr.tmp run data get entity @s Pos[0]
        execute store result score #qz fr.tmp run data get entity @s Pos[2]
        scoreboard players operation #pad fr.tmp = #clearing_buffer fr.cfg
        scoreboard players add #pad fr.tmp {reach + 3}
        execute unless function forest:zone/any run return 0
        tag @s add fr.planter
        execute at @s align xyz positioned ~0.5 ~ ~0.5 run function forest:zone/search
        tag @s remove fr.planter
        """)
    search = [f"execute positioned {rel(x, y, z)} if block ~ ~ ~ #minecraft:saplings run function forest:zone/check"
              for y in range(low, high + 1) for x in range(-reach, reach + 1) for z in range(-reach, reach + 1)]
    p.fn("zone/search", "Look at every block the player could have reached (runs once per placed sapling).", search)
    p.fn("zone/check", "At a sapling near the planter.", """
        execute summon minecraft:marker run function forest:zone/probe
        execute if function forest:regrow/zoned run function forest:zone/refuse
        """)
    p.fn("zone/probe", "Read the sapling's column.", """
        function forest:regrow/here
        kill @s
        """)
    p.fn("zone/refuse", "Give it back and clear the block.", [
        *[f"execute if block ~ ~ ~ minecraft:{s} run give @a[tag=fr.planter,gamemode=!creative,limit=1] minecraft:{s}" for s in C.SAPLINGS],
        "setblock ~ ~ ~ minecraft:air",
        'title @a[tag=fr.planter,limit=1] actionbar {text:"Saplings cannot be planted in the clearing.",color:"yellow"}',
        "playsound minecraft:block.grass.break block @a ~ ~ ~ 1 0.8",
    ])

    # ---- commands
    top = B["zone_max_radius"]
    p.fn("zone_add", "Macro. Stand somewhere and run: /function forest:zone_add {radius:8}", f"""
        $scoreboard players set #v fr.tmp $(radius)
        execute unless score #v fr.tmp matches 1..{top} run return run tellraw @s {text(f"[forest] radius must be 1..{top}", "red")}
        data modify {ZONES} append value {{x:0,z:0,r:1}}
        execute store result {ZONES}[-1].x int 1 run data get entity @s Pos[0]
        execute store result {ZONES}[-1].z int 1 run data get entity @s Pos[2]
        execute store result {ZONES}[-1].r int 1 run scoreboard players get #v fr.tmp
        tellraw @s {text("[forest] Clearing zone added.", "green")}
        """)
    p.fn("zone_remove", "Remove every zone circle that contains the caller.", f"""
        execute store result score #qx fr.tmp run data get entity @s Pos[0]
        execute store result score #qz fr.tmp run data get entity @s Pos[2]
        scoreboard players set #removed fr.tmp 0
        data modify storage forest:tmp zr set from {ZONES}
        data modify {ZONES} set value []
        function forest:zone/filter
        tellraw @s [{{text:"[forest] zone circles removed here: ",color:"green"}},{{score:{{name:"#removed",objective:"fr.tmp"}}}}]
        """)
    p.fn("zone/filter", "Keep the circles that do not contain #qx/#qz.", f"""
        execute unless data storage forest:tmp zr[0] run return 0
        execute store result score #zx fr.tmp run data get storage forest:tmp zr[0].x
        execute store result score #zz fr.tmp run data get storage forest:tmp zr[0].z
        execute store result score #zr fr.tmp run data get storage forest:tmp zr[0].r
        scoreboard players set #in fr.tmp 0
        execute if function forest:zone/inside run scoreboard players set #in fr.tmp 1
        execute if score #in fr.tmp matches 1 run scoreboard players add #removed fr.tmp 1
        execute if score #in fr.tmp matches 0 run data modify {ZONES} append from storage forest:tmp zr[0]
        data remove storage forest:tmp zr[0]
        function forest:zone/filter
        """)
    p.fn("zone_clear", "Remove all clearing zones.", [
        f"data modify {ZONES} set value []",
        "tellraw @s " + text("[forest] All clearing zones removed.", "green")])
    p.fn("zone_show", "Draw every zone circle once, at the caller's height.", f"""
        execute unless data {ZONES}[0] run return run tellraw @s {text("[forest] No clearing zones.", "yellow")}
        data modify storage forest:tmp zs set from {ZONES}
        function forest:zone/show_next
        """)
    p.fn("zone/show_next", "Draw the first queued circle, then the rest.", """
        execute unless data storage forest:tmp zs[0] run return 0
        function forest:zone/ring with storage forest:tmp zs[0]
        data remove storage forest:tmp zs[0]
        function forest:zone/show_next
        """)
    p.fn("zone/ring", "Macro: particles around one circle.",
         [f"$execute positioned $(x) ~1 $(z) rotated {a} 0 positioned ^ ^ ^$(r) run particle minecraft:happy_villager ~ ~ ~ 0.1 0.3 0.1 0 6 force"
          for a in range(0, 360, 10)])
