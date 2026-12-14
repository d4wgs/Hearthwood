"""Load, tick, settings, triggers, help and uninstall.

Rules:
- Settings live in storage hearth:config (RUNTIME below) and are mirrored to hw.cfg as #key;
  /function hearth:tune {key:"...",value:N} changes one. Missing keys are added on load.
- Every tick: dialog buttons (trigger hw.pick) and the quest log (trigger quests). Every 4 ticks
  NPC heads, every 5 the blueprint outline. Once a second: each player's quests, the triggers
  re-enabled, buildings at work, the raid watch.
- A player is numbered once (hw.pid) when first seen; that is when their quests begin.
- Auto-pickup: every new item on the ground within pickup_range (33) of a Glum is sent to the
  nearest player (not a spectator) within 48 blocks of it, ready to be picked up at once: block
  drops, mob drops, a toppled tree's logs, anything a farm or another pack drops. Items a
  player throws (they carry a Thrower: food for Glum, gifts) and food Glum is eating stay put.
  Each item is looked at once (tag hw.seen); with a full inventory it stays at the player's feet.
- The open ends are function tags: #hearth:quest/on_start, on_step, on_complete (storage
  hearth:hook quest {key, step}), #hearth:npc/on_talk (hook npc {key}),
  #hearth:building/on_built, on_upgrade (hook building {key, level}) and
  #hearth:building/<key>/tick (as the building's marker, once a second).
"""
from .pack import NS, say
from . import quests as Q

RUNTIME = {
    # key: (default, min, max, help)
    "npc_look": (1, 0, 1, "1 = NPCs turn their heads to a player within 6 blocks"),
    "preview": (1, 0, 1, "1 = holding a blueprint shows where the building would go"),
    "produce_pct": (100, 1, 1000, "time buildings take to produce, percent (50 = twice as fast)"),
    "site_range": (48, 8, 256, "buildings work only with a player this many blocks away or closer"),
    "quest_sounds": (1, 0, 1, "1 = sounds when a quest starts, a step is done, a quest is finished"),
    "pickup_range": (33, 0, 128, "drops within this many blocks of Glum go straight to the nearest player (0 = off)"),
}
OBJECTIVES = ["tmp", "cfg", "pid", "npc", "site", "lvl", "rot", "owner", "t", "cd", "done"]


def generate(p, quests, npcs, buildings):
    stat_obj = Q.stats(quests)
    per_quest = Q.objectives(quests)
    for hook in ("quest/on_start", "quest/on_step", "quest/on_complete", "npc/on_talk", "building/on_built",
                 "building/on_upgrade"):
        p.tag("function", hook, [])
    p.json("pack.mcmeta", {"pack": {"description": "SVMC Hearth 1 - quests, NPCs and buildings",
                                    "min_format": [121, 0], "max_format": [121, 0]}})
    p.tag("function", "load", [f"{NS}:load"], ns="minecraft")
    p.tag("function", "tick", [f"{NS}:tick"], ns="minecraft")

    load = [f"scoreboard objectives add hw.{o} dummy" for o in OBJECTIVES]
    load += ["scoreboard objectives add hw.pick trigger", 'scoreboard objectives add quests trigger "Quests"']
    load += [f"scoreboard objectives add {o} dummy" for o in per_quest]
    load += [f'scoreboard objectives add {obj} {crit}' for crit, obj in stat_obj.items()]
    load += [f"scoreboard players set #{n} hw.tmp {n}" for n in (4, 5, 90, 100, 360)]
    load += ["execute unless score #players hw.pid matches 0.. run scoreboard players set #players hw.pid 0",
             f"execute unless score #raid hw.tmp matches -1.. run scoreboard players set #raid hw.tmp -1"]
    load += [f"execute unless data storage {NS}:config {k} run data modify storage {NS}:config {k} set value {v}"
             for k, (v, _, _, _) in RUNTIME.items()]
    load += [f"function {NS}:config/sync", f"data modify storage {NS}:config installed set value 1b",
             f"schedule function {NS}:second 20t replace"]
    p.fn("load", "Runs on /reload and world load. Safe to run repeatedly.", load)
    p.fn("config/sync", "storage hearth:config -> scoreboard hw.cfg",
         [f"execute store result score #{k} hw.cfg run data get storage {NS}:config {k}" for k in RUNTIME])
    tune = [f"$data modify storage {NS}:tmp tune set value {{key:\"$(key)\",value:$(value)}}"]
    for k, (_, lo, hi, _) in RUNTIME.items():
        tune.append(f'execute if data storage {NS}:tmp tune{{key:"{k}"}} run return run function {NS}:config/set '
                    f'{{key:"{k}",lo:{lo},hi:{hi}}}')
    tune.append(say(("[hearth] Unknown key. ", "red"), ("/function hearth:help lists them.", "gray")))
    p.fn("tune", 'Macro. Usage: /function hearth:tune {key:"produce_pct",value:50}', tune)
    p.fn("config/set", "Macro: the value in storage hearth:tmp tune, if it is in range.", f"""
        execute store result score #v hw.tmp run data get storage {NS}:tmp tune.value
        $execute unless score #v hw.tmp matches $(lo)..$(hi) run return run tellraw @s {{text:"[hearth] $(key) must be $(lo)..$(hi)",color:"red"}}
        $data modify storage {NS}:config $(key) set from storage {NS}:tmp tune.value
        function {NS}:config/sync
        $tellraw @s [{{text:"[hearth] $(key) = ",color:"gold"}},{{storage:"{NS}:config",nbt:"$(key)",color:"white"}}]
        """)

    p.fn("tick", "Every tick.", f"""
        execute unless data storage {NS}:config {{installed:1b}} run return 0
        execute as @a[scores={{hw.pick=1..}}] at @s run function {NS}:ui/pick
        execute as @a[scores={{quests=1..}}] run function {NS}:quest/log
        execute if score #pickup_range hw.cfg matches 1.. as @e[type=minecraft:item,tag=!hw.seen] run function {NS}:pickup/new
        scoreboard players add #t hw.tmp 1
        scoreboard players operation #q hw.tmp = #t hw.tmp
        scoreboard players operation #q hw.tmp %= #4 hw.tmp
        execute if score #npc_look hw.cfg matches 1 if score #q hw.tmp matches 0 run function {NS}:npc/look
        scoreboard players operation #q hw.tmp = #t hw.tmp
        scoreboard players operation #q hw.tmp %= #5 hw.tmp
        execute if score #preview hw.cfg matches 1 if score #q hw.tmp matches 0 as @a[gamemode=!spectator] if items entity @s weapon.mainhand *[minecraft:custom_data~{{hearth_bp:{{}}}}] at @s run function {NS}:build/preview
        """)
    p.fn("second", "Once a second.", f"""
        schedule function {NS}:second 20t replace
        execute unless data storage {NS}:config {{installed:1b}} run return 0
        execute as @a unless score @s hw.pid matches 1.. run function {NS}:player/new
        scoreboard players enable @a hw.pick
        scoreboard players enable @a quests
        execute as @a[gamemode=!spectator] at @s run function {NS}:quest/second
        function {NS}:build/sites with storage {NS}:config
        function {NS}:event/raid_watch
        function {NS}:npc/keep
        """)
    p.fn("pickup/new", "As an item seen for the first time.", f"""
        tag @s add hw.seen
        # thrown by a player (food for Glum, a gift): it stays where it lands
        execute if data entity @s Thrower run return 0
        execute if entity @s[tag=gl.held] run return 0
        function {NS}:pickup/near with storage {NS}:config
        """)
    p.fn("pickup/near", "Macro, as the item: within pickup_range of a Glum?", f"""
        $execute at @s if entity @e[{Q.GLUM},distance=..$(pickup_range)] run function {NS}:pickup/give
        """)
    p.fn("pickup/give", "As the item, at it: to the nearest player.", f"""
        execute unless entity @p[gamemode=!spectator,distance=..48] run return 0
        data modify entity @s PickupDelay set value 0s
        data modify entity @s Motion set value [0d,0d,0d]
        tp @s @p[gamemode=!spectator,distance=..48]
        """)
    p.fn("player/new", "A player seen for the first time.", f"""
        scoreboard players add #players hw.pid 1
        scoreboard players operation @s hw.pid = #players hw.pid
        scoreboard players add @s hw.done 0
        {say(("✦ Welcome to Hearthwood. ", "gold"), ("Keep Glum's flame alive. ", "white"), ("/trigger quests", "aqua"), (" shows your quests.", "gray"))}
        """)
    branches = []
    for q in quests.values():
        if q.giver:              # quests without a giver start and finish by themselves: no buttons
            branches.append((Q.code(q, Q.CODE_ACCEPT), f"function {NS}:quest/{q.key}/accept"))
            branches.append((Q.code(q, Q.CODE_HANDIN), f"function {NS}:quest/{q.key}/handin"))
    branches.sort()
    p.fn("ui/pick", "As a player who pressed a dialog button (trigger hw.pick).", [
        "scoreboard players operation #pick hw.tmp = @s hw.pick",
        "scoreboard players set @s hw.pick 0",
        "scoreboard players enable @s hw.pick"]
        + p.tree("ui/pick", "#pick hw.tmp", branches, "Pick the button."))

    keys = [
        ("setup", "near Glum: put the NPCs around him"),
        ('place_npc {key:\\"birch\\"}', "an NPC where you stand: " + ", ".join(npcs)),
        ("remove_npc", "the NPC nearest you"),
        ('blueprint {key:\\"woodshed\\",level:1}', "a blueprint: " + ", ".join(buildings)),
        ("remove_building", "forget the nearest building (its blocks stay)"),
        ('start_quest {key:\\"first_spark\\"}', "start a quest for yourself"),
        ('finish_quest {key:\\"first_spark\\"}', "hand a quest in for yourself"),
        ("reset_quests", "forget all your quests"),
        ('tune {key:\\"produce_pct\\",value:50}', ", ".join(RUNTIME)),
        ("uninstall", "remove everything"),
    ]
    p.fn("help", "Lists the commands.", [say(("Players: ", "gold"), ("/trigger quests", "aqua"), (" lists your quests.", "white"))]
         + [f'tellraw @s {{text:"/function hearth:{c}",color:"aqua",extra:[{{text:"  {d}",color:"white"}}]}}' for c, d in keys])

    removes = [f"scoreboard objectives remove hw.{o}" for o in OBJECTIVES]
    removes += ["scoreboard objectives remove hw.pick", "scoreboard objectives remove quests"]
    removes += [f"scoreboard objectives remove {o}" for o in per_quest + list(stat_obj.values())]
    p.fn("uninstall", "Removes NPCs, building records (not their blocks), objectives, storage and advancements.", [
        f"data modify storage {NS}:config installed set value 0b",
        f"schedule clear {NS}:second",
        "kill @e[tag=hw.npc_part]",
        "kill @e[type=minecraft:marker,tag=hw.site]",
        f"advancement revoke @a from {NS}:quests/root",
        *removes,
        f"data remove storage {NS}:config installed",
        *[f"data remove storage {NS}:config {k}" for k in RUNTIME],
        f"data remove storage {NS}:tmp tune", f"data remove storage {NS}:ui d", f"data remove storage {NS}:ui a",
        f"data remove storage {NS}:hook quest", f"data remove storage {NS}:hook npc", f"data remove storage {NS}:hook building",
        'tellraw @s {text:"[hearth] Removed. Now run: /datapack disable \\"file/SVMC_Hearth1.zip\\" (do not /reload first). '
        'NPCs and building records in unloaded chunks stay; buildings keep their blocks.",color:"gold"}'])

