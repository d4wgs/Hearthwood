"""Operator commands. Gameplay needs none of them."""
from . import config as C, mobs
from .pack import text
from .core import OBJECTIVES, MINED

HELP = [
    ("help", "this list"),
    ('tune {key:"chop_mult",value:3}', "change a number (whole numbers only)"),
    ("demo {on:1}", "filming mode: stumps regrow in seconds"),
    ("regrow_here", "instantly regrow the nearest stump within 64 blocks"),
    ("stats", "tracked stumps near loaded chunks and the next regrowth"),
    ("set_spawn", "centre the no-regrowth circle on where you stand"),
    ("mushrooms {radius:96}", "sprout shelf mushrooms on poplars already standing around you"),
    ("zone_add {radius:8}", "keep a circle around you clear of saplings and new trees"),
    ("zone_remove", "remove the clearing circles you are standing in"),
    ("zone_clear", "remove all clearing circles"),
    ("zone_show", "draw the clearing circles with particles"),
    ("reset", "default settings, forget loaded trees"),
    ("uninstall", "remove everything this pack stored"),
]
TMP_KEYS = ["rot", "shroom", "tune", "old", "base", "mod", "burst", "drop", "rand", "offset", "zq", "zr", "zs", "wear"]
PLAYER_TAGS = ["fr.rotaim", "fr.squashed", "fr.shroomer", "fr.aim", "fr.slow", "fr.me", "fr.caller", "fr.planter"]


def score(name, objective="fr.cfg"):
    return '{score:{name:"%s",objective:"%s"}}' % (name, objective)


def generate(p):
    p.fn("help", "List commands and tune keys.",
         ["tellraw @s " + text("[forest] commands:", "gold")]
         + ["tellraw @s " + text(f"/function forest:{c}  -  {d}", "white") for c, d in HELP]
         + ["tellraw @s " + text("tune keys:", "gold")]
         + ['tellraw @s [{text:"%s = ",color:"aqua"},%s,{text:"  (%d..%d) %s",color:"gray"}]'
            % (k, score(f"#{k}"), lo, hi, doc) for k, (_, lo, hi, doc) in C.RUNTIME.items()])

    tune = ['$data modify storage forest:tmp tune set value {key:"$(key)",value:$(value)}',
            "execute store result score #v fr.tmp run data get storage forest:tmp tune.value"]
    for key, (_, lo, hi, _) in C.RUNTIME.items():
        tune.append(f'execute if data storage forest:tmp tune{{key:"{key}"}} run return run function forest:config/set/{key}')
        p.fn(f"config/set/{key}", f"Validate and store {key}.", f"""
            execute unless score #v fr.tmp matches {lo}..{hi} run return run tellraw @s {text(f"[forest] {key} must be {lo}..{hi}", "red")}
            execute store result storage forest:config {key} int 1 run scoreboard players get #v fr.tmp
            function forest:config/sync
            execute if score #day_mobs_off fr.cfg matches 0 if score #night_mobs_off fr.cfg matches 0 run gamerule spawn_monsters true
            function forest:mobs/events
            # re-apply break speeds that depend on the old value
            scoreboard players set @a fr.mult -1
            tellraw @s [{{text:"[forest] {key} = ",color:"green"}},{score(f"#{key}")}]
            """)
    tune.append("tellraw @s " + text("[forest] Unknown key. See /function forest:help", "red"))
    p.fn("tune", 'Macro. Usage: /function forest:tune {key:"regrow_min",value:300}', tune)

    p.fn("demo", "Macro. Usage: /function forest:demo {on:1}", f"""
        $scoreboard players set #v fr.tmp $(on)
        execute unless score #v fr.tmp matches 0..1 run return run tellraw @s {text("[forest] on must be 0 or 1", "red")}
        execute store result storage forest:config demo int 1 run scoreboard players get #v fr.tmp
        function forest:config/sync
        # stumps that already exist switch to the new pace
        execute as @e[type=minecraft:marker,tag=fr.tree,tag=!fr.toppling] at @s run function forest:regrow/start_timers
        tellraw @s [{{text:"[forest] demo mode = ",color:"green"}},{score("#demo")}]
        """)

    p.fn("regrow_here", "Instantly regrow the nearest stump.", f"""
        execute unless entity @e[type=minecraft:marker,tag=fr.tree,tag=!fr.toppling,distance=..64] run return run tellraw @s {text("[forest] No tracked stump within 64 blocks.", "red")}
        tag @s add fr.caller
        execute as @e[type=minecraft:marker,tag=fr.tree,tag=!fr.toppling,distance=..64,sort=nearest,limit=1] at @s run function forest:regrow/force
        tag @s remove fr.caller
        """)

    p.fn("stats", "Counts cover loaded trees only: there is no global list to read.", f"""
        execute store result score #count fr.tmp if entity @e[type=minecraft:marker,tag=fr.tree]
        execute store result score #blocked fr.tmp if entity @e[type=minecraft:marker,tag=fr.tree,tag=fr.blocked]
        tellraw @s [{{text:"[forest] tracked stumps (loaded): ",color:"gold"}},{score("#count", "fr.tmp")},{{text:"   blocked: ",color:"gold"}},{score("#blocked", "fr.tmp")}]
        scoreboard players set #min fr.tmp 2147483647
        execute as @e[type=minecraft:marker,tag=fr.tree] if score @s fr.t4 < #min fr.tmp run scoreboard players operation #min fr.tmp = @s fr.t4
        execute if score #min fr.tmp matches 2147483647 run return 0
        execute store result score #now fr.tmp run time query gametime
        scoreboard players operation #min fr.tmp -= #now fr.tmp
        scoreboard players operation #min fr.tmp /= #20 fr.tmp
        execute if score #min fr.tmp matches ..-1 run scoreboard players set #min fr.tmp 0
        tellraw @s [{{text:"[forest] next full regrowth due in ",color:"gold"}},{score("#min", "fr.tmp")},{{text:" s",color:"gold"}}]
        """)

    p.fn("set_spawn", "Centre the exclusion circle on the caller.", f"""
        execute store result storage forest:config spawn_x int 1 run data get entity @s Pos[0]
        execute store result storage forest:config spawn_z int 1 run data get entity @s Pos[2]
        function forest:config/sync
        tellraw @s [{{text:"[forest] exclusion centre = ",color:"green"}},{score("#spawn_x")},{{text:", "}},{score("#spawn_z")}]
        """)

    wipe_entities = ["execute as @a run function forest:chop/clear",
                     "scoreboard players set @a fr.ok 0",
                     "kill @e[type=minecraft:block_display,tag=fr.fx]",
                     "kill @e[type=minecraft:block_display,tag=fr.sapling]",
                     "kill @e[type=minecraft:marker,tag=fr.tree]",
                     "kill @e[type=minecraft:marker,tag=fr.domino]",
                     "kill @e[type=minecraft:marker,tag=fr.rot]",
                     "kill @e[type=minecraft:block_display,tag=fr.reye]",
                     "kill @e[tag=fr.knot]"]
    keys = [*C.RUNTIME, *C.INTERNAL]
    p.fn("reset", "Default settings and no tracked trees (loaded chunks only). Blocks and clearing zones stay.",
         wipe_entities
         + [f"data remove storage forest:config {k}" for k in keys]
         + ["function forest:config/defaults", "function forest:config/sync", "function forest:mobs/events",
            "tellraw @s " + text("[forest] Reset to defaults.", "green")])

    p.fn("uninstall", "Remove entities, player modifiers, schedules, objectives and storage.",
         wipe_entities
         + [f"tag @a remove {t}" for t in PLAYER_TAGS]
         + ["schedule clear forest:regrow/loop", "schedule clear forest:anim/loop", "schedule clear forest:mobs/loop",
            "schedule clear forest:mushroom/scan", "schedule clear forest:domino/loop", "schedule clear forest:rot/loop",
            "gamerule spawn_monsters true"]
         + [f"gamerule {rule} true" for rule in mobs.EVENT_RULES]
         + [f"data remove storage forest:config {k}" for k in [*keys, "zones", "installed", "regrow_v"]]
         + [f"data remove storage forest:tmp {k}" for k in TMP_KEYS]
         + [f"scoreboard objectives remove fr.{k}" for k in [*OBJECTIVES, *MINED]]
         + ["tellraw @s " + text(line, color) for line, color in (
             ("[forest] Removed. Now do this by hand:", "gold"),
             ('1) /datapack disable "file/SVMC_Forest1.zip"  (do not /reload before this)', "white"),
             ("2) delete the zip from the world's datapacks folder", "white"),
             ("3) trees in unloaded chunks keep one marker each: visit them and run /kill @e[type=minecraft:marker,tag=fr.tree]", "white"),
             ("4) for any player who was offline while aiming at a log: /attribute <name> minecraft:block_break_speed modifier remove forest:slow_chop", "white"),
         )])
