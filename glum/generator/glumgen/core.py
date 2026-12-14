"""Load, config storage, the per-Glum tick, hunger, light and turning.

All state is on each Glum's root entity (scores). Fake players in gl.tmp are scratch values,
consumed inside the same function chain.
"""
from . import config as C
from .pack import NS, ROOT_SEL

LIGHT_OFFSETS = {1: (0, 1, 2), 2: (1, 2, 0, 3), 3: (1, 2, 0, 3), 4: (1, 2, 0, 3)}


def generate(p, info):
    load = [f"# gl.{k}: {v}\nscoreboard objectives add gl.{k} dummy" for k, v in C.OBJECTIVES.items()]
    load += [f"scoreboard players set #{n} gl.tmp {n}" for n in (-1, 2, 3, 4, 10, 20, 100, 1200, 10000)]
    load += [
        f"function {NS}:config/defaults",
        f"function {NS}:config/sync",
        "# changes whenever the baked models change; Glums wearing an older build are redressed",
        f"scoreboard players set #ver gl.cfg {info['version']}",
        "execute unless score #next gl.id matches 0.. run scoreboard players set #next gl.id 0",
        "scoreboard players add #thaw gl.cfg 0",
        "data modify storage glum:config installed set value 1b",
    ]
    p.fn("load", "Runs on /reload and world load. Safe to run repeatedly.", load)
    p.json("data/minecraft/tags/function/load.json", {"values": [f"{NS}:load"]})
    p.json("data/minecraft/tags/function/tick.json", {"values": [f"{NS}:tick"]})
    p.fn("tick", "Everything else happens per Glum.", f"""
        execute unless data storage glum:config {{installed:1b}} run return 0
        execute as @e[{ROOT_SEL}] at @s run function {NS}:core/tick
        execute as @e[tag=gl.stagger] run function {NS}:fight/recover
        function {NS}:ui/tick
        """)

    # ------------------------------------------------------------ config
    defaults = []
    for key, (value, lo, hi, doc) in C.RUNTIME.items():
        defaults.append(f"# {key} ({lo}..{hi}): {doc}")
        defaults.append(f"execute unless data storage glum:config {key} run data modify storage glum:config {key} set value {value}")
    # new attack numbers replace stored ones once
    old = f"execute unless data storage glum:config {{atk_rev:{C.ATTACK_REVISION}}} run "
    defaults += [old + f"data remove storage glum:config {k}" for k in C.ATTACK_KEYS]
    defaults += [f"execute unless data storage glum:config {k} run data modify storage glum:config {k} set value {C.RUNTIME[k][0]}"
                 for k in C.ATTACK_KEYS]
    defaults += [f"data modify storage glum:config atk_rev set value {C.ATTACK_REVISION}"]
    # and the same for food, dropping the foods he no longer eats
    old = f"execute unless data storage glum:config {{food_rev:{C.FOOD_REVISION}}} run "
    defaults += [old + f"data remove storage glum:config {k}" for k in [*C.FOOD_KEYS, *C.OLD_FOOD_KEYS]]
    defaults += [f"execute unless data storage glum:config {k} run data modify storage glum:config {k} set value {C.RUNTIME[k][0]}"
                 for k in C.FOOD_KEYS]
    defaults += [f"data modify storage glum:config food_rev set value {C.FOOD_REVISION}"]
    p.fn("config/defaults", """
        THE data table as storage, generated from generator/glumgen/config.py.
        Only missing keys are written, so tuned values survive /reload.""", defaults)
    sync = [f"execute store result score #{k} gl.cfg run data get storage glum:config {k}" for k in C.RUNTIME]
    sync += ["# derived values"]
    sync += [f"execute store result storage glum:config reach_m_{s} double 0.1 run scoreboard players get #reach_{s} gl.cfg" for s in C.STAGES]
    sync += [f"execute store result storage glum:config reach_a_{s} double 0.1 run scoreboard players get #atk_reach_{s} gl.cfg" for s in C.STAGES]
    sync += [line for s in C.STAGES for line in (
        f"scoreboard players operation #v gl.tmp = #atk_reach_{s} gl.cfg", "scoreboard players add #v gl.tmp 6",
        f"execute store result storage glum:config reach_b_{s} double 0.1 run scoreboard players get #v gl.tmp")]
    sync += [
        "scoreboard players operation #turn_max gl.cfg = #turn_speed gl.cfg",
        "scoreboard players set #v gl.tmp 10",
        "scoreboard players operation #turn_max gl.cfg *= #v gl.tmp",
        "scoreboard players set #turn_min gl.cfg 0",
        "scoreboard players operation #turn_min gl.cfg -= #turn_max gl.cfg",
    ]
    p.fn("config/sync", "storage glum:config -> scoreboard mirror. Run this after editing storage by hand.", sync)

    # ------------------------------------------------------------ per Glum tick
    p.fn("core/tick", "As one Glum, at him. Staggered slots: gl.t counts 1..20.", f"""
        scoreboard players add @s gl.t 1
        execute if score @s gl.t matches 21.. run scoreboard players set @s gl.t 1
        # frozen pose unless a player is near
        execute unless score @s gl.anim matches 1 run return run function {NS}:core/frozen
        execute if score @s gl.t matches 1..10 run function {NS}:core/early
        execute if score @s gl.t matches 11..20 run function {NS}:core/late
        execute if score @s gl.seq matches 1.. run function {NS}:seq/tick
        scoreboard players remove @s gl.w 1
        execute if score @s gl.w matches ..0 run function {NS}:anim/step
        """)
    p.fn("core/frozen", "nobody near: only look for players, and keep the slow clock", f"""
        execute if score @s gl.t matches 1 run function {NS}:core/lod with storage glum:config
        execute if score @s gl.t matches 11 run function {NS}:core/lod with storage glum:config
        execute if score @s gl.t matches 7 run function {NS}:core/slow
        """)
    p.fn("core/early", "slots 1..10", f"""
        execute if score @s gl.t matches 1 run function {NS}:core/lod with storage glum:config
        execute if score @s gl.t matches 4 run function {NS}:core/senses
        execute if score @s gl.t matches 5 run function {NS}:mind/think
        execute if score @s gl.t matches 7 run function {NS}:core/slow
        execute if score @s gl.t matches 8 run function {NS}:core/senses
        execute if score @s gl.t matches 10 run function {NS}:mind/think
        """)
    p.fn("core/late", "slots 11..20", f"""
        execute if score @s gl.t matches 11 run function {NS}:core/lod with storage glum:config
        execute if score @s gl.t matches 12 run function {NS}:core/senses
        execute if score @s gl.t matches 15 run function {NS}:mind/think
        execute if score @s gl.t matches 16 run function {NS}:core/senses
        execute if score @s gl.t matches 20 run function {NS}:core/senses
        execute if score @s gl.t matches 20 run function {NS}:mind/think
        """)
    p.fn("core/lod", "Macro. Is anyone close enough to watch?", """
        scoreboard players set @s gl.anim 0
        $execute if entity @a[distance=..$(anim_range),limit=1] run scoreboard players set @s gl.anim 1
        """)
    p.fn("core/senses", "every 4 ticks: face the nearest player, look for tossed items", f"""
        execute unless score @s gl.seq matches 0 run return 0
        function {NS}:fight/sense
        execute unless score @s gl.seq matches 0 run return 0
        execute unless score @s gl.out matches 1 run function {NS}:turn/check with storage glum:config
        function {NS}:feed/sense
        """)
    p.fn("core/slow", "Once a second, even with nobody near: hunger, light, growth.", f"""
        function {NS}:hunger/update
        execute unless score @s gl.anim matches 1 run function {NS}:mind/far
        function {NS}:health/slow
        function {NS}:light/update
        execute if score @s gl.anim matches 1 run function {NS}:grow/check
        execute unless score @s gl.ver = #ver gl.cfg if score @s gl.seq matches 0 run function {NS}:stage/redress
        """)

    # ------------------------------------------------------------ turning
    p.fn("turn/check", "Macro. Turn toward the nearest player in curious range.", f"""
        execute if score @s gl.expr matches 6 run return 0
        $execute facing entity @a[distance=0.7..$(curious_range),gamemode=!spectator,sort=nearest,limit=1] feet rotated ~ 0 run function {NS}:turn/step
        """)
    p.fn("turn/step", "Context rotation = where he wants to face. Move at most turn_speed toward it.", f"""
        rotate @s ~ 0
        execute store result score #want gl.tmp run data get entity @s Rotation[0] 10
        scoreboard players operation #want gl.tmp -= @s gl.yaw
        execute if score #want gl.tmp matches 1800.. run scoreboard players remove #want gl.tmp 3600
        execute if score #want gl.tmp matches ..-1801 run scoreboard players add #want gl.tmp 3600
        execute if score #want gl.tmp > #turn_max gl.cfg run scoreboard players operation #want gl.tmp = #turn_max gl.cfg
        execute if score #want gl.tmp < #turn_min gl.cfg run scoreboard players operation #want gl.tmp = #turn_min gl.cfg
        execute if score #want gl.tmp matches -15..15 run return run function {NS}:turn/keep
        scoreboard players operation @s gl.yaw += #want gl.tmp
        execute if score @s gl.yaw matches 1800.. run scoreboard players remove @s gl.yaw 3600
        execute if score @s gl.yaw matches ..-1801 run scoreboard players add @s gl.yaw 3600
        function {NS}:turn/keep
        # parts follow; the client interpolates over their teleport_duration
        execute rotated as @s on passengers unless entity @s[tag=gl.orbit] run rotate @s ~ 0
        """)
    p.fn("turn/keep", "write the stored facing back to the root", """
        execute store result entity @s Rotation[0] float 0.1 run scoreboard players get @s gl.yaw
        """)

    # ------------------------------------------------------------ hunger
    p.fn("hunger/max", "#max = this Glum's fuel capacity", [
        f"execute if score @s gl.stage matches {s} run scoreboard players operation #max gl.tmp = #fuel_max_{s} gl.cfg" for s in C.STAGES])
    p.fn("hunger/cap", "never above capacity", f"""
        function {NS}:hunger/max
        execute if score @s gl.fuel > #max gl.tmp run scoreboard players operation @s gl.fuel = #max gl.tmp
        """)
    p.fn("hunger/percent", "#pct = fuel as a percentage of capacity", f"""
        function {NS}:hunger/max
        scoreboard players operation #pct gl.tmp = @s gl.fuel
        scoreboard players operation #pct gl.tmp *= #100 gl.tmp
        scoreboard players operation #pct gl.tmp /= #max gl.tmp
        """)
    p.fn("hunger/update", """
        Burns the fuel for all game time since the last update, so a Glum in an unloaded
        chunk catches up exactly when it loads again.""", f"""
        execute store result score #now gl.tmp run time query gametime
        scoreboard players operation #dt gl.tmp = #now gl.tmp
        scoreboard players operation #dt gl.tmp -= @s gl.last
        # time spent frozen for filming does not count
        execute if score @s gl.last < #thaw gl.cfg run scoreboard players operation #dt gl.tmp = #now gl.tmp
        execute if score @s gl.last < #thaw gl.cfg run scoreboard players operation #dt gl.tmp -= #thaw gl.cfg
        scoreboard players operation @s gl.last = #now gl.tmp
        execute if score #freeze gl.cfg matches 1 run return run function {NS}:hunger/frozen
        execute if score #dt gl.tmp matches ..0 run return 0
        function {NS}:hunger/burn
        execute if score @s gl.fuel matches ..0 run function {NS}:hunger/starve
        """)
    p.fn("hunger/frozen", "the starvation clock stands still too", """
        execute unless score @s gl.zero matches -1 run scoreboard players operation @s gl.zero += #dt gl.tmp
        """)
    p.fn("hunger/burn", "spend #dt ticks of fuel", f"""
        execute if score @s gl.fuel matches ..0 run return run function {NS}:hunger/empty
        function {NS}:hunger/period
        scoreboard players operation @s gl.acc += #dt gl.tmp
        scoreboard players operation #n gl.tmp = @s gl.acc
        scoreboard players operation #n gl.tmp /= #period gl.tmp
        scoreboard players operation @s gl.acc %= #period gl.tmp
        execute if score #n gl.tmp >= @s gl.fuel run return run function {NS}:hunger/out
        scoreboard players operation @s gl.fuel -= #n gl.tmp
        """)
    p.fn("hunger/period", "#period = ticks per fuel point", [
        f"execute if score @s gl.stage matches {s} run scoreboard players operation #period gl.tmp = #drain_{s} gl.cfg" for s in C.STAGES] + [
        "scoreboard players operation #period gl.tmp *= #20 gl.tmp",
        "execute if score #fast gl.cfg matches 1 run scoreboard players operation #period gl.tmp /= #fast_drain gl.cfg",
        "execute if score #period gl.tmp matches ..0 run scoreboard players set #period gl.tmp 1"])
    p.fn("hunger/out", "the fuel ran out part-way through: date the starvation from that moment", """
        scoreboard players operation #n gl.tmp -= @s gl.fuel
        scoreboard players operation #n gl.tmp *= #period gl.tmp
        scoreboard players operation #n gl.tmp += @s gl.acc
        scoreboard players operation @s gl.zero = #now gl.tmp
        scoreboard players operation @s gl.zero -= #n gl.tmp
        scoreboard players set @s gl.fuel 0
        scoreboard players set @s gl.acc 0
        """)
    p.fn("hunger/empty", "already empty", """
        execute if score @s gl.zero matches -1 run scoreboard players operation @s gl.zero = #now gl.tmp
        """)
    p.fn("hunger/starve", "Empty for starve_s: drop a stage (several after a long absence).", f"""
        execute if score @s gl.stage matches 1 run return 0
        execute unless score @s gl.seq matches 0 run return 0
        execute if score @s gl.zero matches -1 run return 0
        scoreboard players operation #limit gl.tmp = #starve_s gl.cfg
        execute if score #fast gl.cfg matches 1 run scoreboard players operation #limit gl.tmp = #fast_starve_s gl.cfg
        scoreboard players operation #limit gl.tmp *= #20 gl.tmp
        scoreboard players operation #gone gl.tmp = #now gl.tmp
        scoreboard players operation #gone gl.tmp -= @s gl.zero
        execute if score #gone gl.tmp < #limit gl.tmp run return 0
        scoreboard players operation @s gl.to = @s gl.stage
        function {NS}:hunger/drop
        function {NS}:stage/fall
        """)
    p.fn("hunger/drop", "one stage per full starvation period, never below Ember", f"""
        scoreboard players remove @s gl.to 1
        scoreboard players operation @s gl.zero += #limit gl.tmp
        scoreboard players operation #gone gl.tmp -= #limit gl.tmp
        execute if score @s gl.to matches 2.. if score #gone gl.tmp >= #limit gl.tmp run function {NS}:hunger/drop
        """)

    # ------------------------------------------------------------ light
    p.fn("light/update", "Keep one light block inside him at the right level.", f"""
        function {NS}:light/wanted
        execute if score @s gl.lvl matches 0.. run function {NS}:light/verify
        execute if score @s gl.lvl = #light gl.tmp run return 0
        execute if score #light gl.tmp matches ..0 run return run function {NS}:light/remove
        execute if score @s gl.lvl matches ..-1 run function {NS}:light/find
        execute if score @s gl.lvl matches 0.. run function {NS}:light/place
        """)
    wanted = [f"execute if score @s gl.stage matches {s} run scoreboard players operation #light gl.tmp = #light_{s} gl.cfg" for s in C.STAGES]
    for moods, op, key in ((("3", "5", "6"), "+=", "light_fed"), (("1",), "-=", "light_hungry"), (("0",), "-=", "light_sleep")):
        wanted += [f"execute if score @s gl.mood matches {m} run scoreboard players operation #light gl.tmp {op} #{key} gl.cfg" for m in moods]
    wanted += ["# asleep and hurt is still asleep",
               "execute if score @s gl.expr matches 6 if score @s gl.mood matches 7 run scoreboard players operation #light gl.tmp -= #light_sleep gl.cfg",
               "execute if score @s gl.out matches 1 run scoreboard players set #light gl.tmp 0"]
    wanted += ["execute if score #light gl.tmp matches 16.. run scoreboard players set #light gl.tmp 15",
               "execute if score #light gl.tmp matches ..-1 run scoreboard players set #light gl.tmp 0"]
    p.fn("light/wanted", "#light = level for his stage and mood", wanted)
    p.fn("light/verify", "somebody may have built into the light block", [
        f"execute if score @s gl.ly matches {o} unless block ~ ~{o} ~ minecraft:light run scoreboard players set @s gl.lvl -1" for o in range(4)])
    p.fn("light/find", "first free cell, preferred height first", [
        f"execute if score @s gl.lvl matches -1 if score @s gl.stage matches {s} if block ~ ~{o} ~ #minecraft:air run function {NS}:light/take/{o}"
        for s in C.STAGES for o in LIGHT_OFFSETS[s]])
    for o in range(4):
        p.fn(f"light/take/{o}", "claim a cell", f"""
            scoreboard players set @s gl.ly {o}
            scoreboard players set @s gl.lvl 0
            """)
    p.fn("light/place", "write #light into the claimed cell", f"""
        execute store result storage glum:tmp light.y int 1 run scoreboard players get @s gl.ly
        execute store result storage glum:tmp light.level int 1 run scoreboard players get #light gl.tmp
        function {NS}:light/set with storage glum:tmp light
        scoreboard players operation @s gl.lvl = #light gl.tmp
        """)
    p.fn("light/set", "Macro.", "$setblock ~ ~$(y) ~ minecraft:light[level=$(level)]")
    p.fn("light/flash", "full brightness for a transformation pulse; the next update restores it", f"""
        execute if score @s gl.lvl matches ..-1 run return 0
        scoreboard players set #light gl.tmp 15
        function {NS}:light/place
        """)
    p.fn("light/remove", "take back the light block, only the one he placed", [
        f"execute if score @s gl.lvl matches 0.. if score @s gl.ly matches {o} if block ~ ~{o} ~ minecraft:light run setblock ~ ~{o} ~ minecraft:air"
        for o in range(4)] + ["scoreboard players set @s gl.lvl -1"])

    # ------------------------------------------------------------ hooks for later packs
    for hook in ("on_feed", "on_stage_change", "on_reject"):
        p.json(f"data/{NS}/tags/function/{hook}.json", {"values": []})
