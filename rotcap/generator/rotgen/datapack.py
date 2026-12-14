"""The datapack.

A Rotcap is a hidden husk (walking, pathfinding, health, being hit) carrying item displays as
passengers (the visible body). The game moves the passengers with the husk, so the body never
lags behind; the pack only turns them and sends keyframes. The husk is scaled to each kind's
bulk.

To make the husk walk to Glum, an unseen villager stands inside him while Rotcaps are about,
and the pack "hurts" a Rotcap in that villager's name. The husk then chases it with the game's
own pathfinding, which walks around trees and walls.

Everything that differs between kinds comes from types.py. Shared behaviour is in mob/...;
a kind's own functions are in type/<kind>/... and its open ends are the function tags
#rotcap:hook/<kind>/<event> and #rotcap:hook/<kind>/move/<move>.
"""
import math

from . import anim
from . import types as T

NS = "rotcap"
PACK_FORMAT = 121
DESCRIPTION = "SVMC Rotcap 1 - toadstool creatures that smother Glum's flame"
HUSK_ATTACH = 2.075        # height of an unscaled husk's passengers above its feet (checked by the tests)

STATES = {"idle": 0, "walk": 1, "rise": 3}          # any other clip is a move: state 2
MOVING = 2

OBJECTIVES = ["cfg", "tmp", "state", "f", "w", "cd", "move", "px", "pz", "hp", "flash", "seen", "die", "hit", "drop",
              "best", "stuck", "type", "act", "id", "parent", "skill", "night", "prey"]
ROOT = "type=minecraft:husk,tag=rc.mob"
BAIT = "type=minecraft:villager,tag=rc.bait"
GLUM = "type=minecraft:item_display,tag=gl.root"
PART = "type=minecraft:item_display,tag=rc.part"

# what the pack it replaces left in a world
OLD_OBJECTIVES = ["cfg", "tmp", "state", "f", "w", "cd", "move", "px", "pz", "hp", "flash", "seen", "die", "hit", "drop",
                  "best", "stuck"]
OLD_KEYS = ["health", "speed", "damage", "cooldown", "dawn", "drain", "installed"]
# night settings from the raid/lull version (until 2026-12-02), removed from storage on load
OLD_NIGHT = ["night_waves", "night_grace", "night_raid", "night_lull", "night_quota"]


def runtime(kinds):
    """key: (default, help); changed in game with /function rotcap:tune"""
    out = {
        "speed": (19, "walking speed of a new Rotcap, hundredths (a husk has 23)"),
        "cooldown": (40, "ticks between two attacks"),
        "dawn": (1, "1 = Rotcaps that appeared at night wither away at daybreak"),
        "max_alive": (24, "a Rotcap cannot raise minions once this many are about"),
        "max_minions": (4, "most minions one Rotcap may have at once"),
        # the night raid: from night_start to night_end (time of day) Rotcaps keep rising
        "night_on": (1, "1 = Rotcaps rise by themselves at night (0 = only by command)"),
        "night_start": (14000, "time of day (0-23999) the night raid starts"),
        "night_end": (22000, "time of day the night raid ends; Rotcaps that rose at night wither then"),
        "night_max": (4, "most Rotcaps about at any time; fewer, and another rises (after night_gap)"),
        "night_gap": (6, "least seconds between two rising Rotcaps"),
        "night_cue": (1, "1 = a short message to the players near Glum when the raid starts and when it ends"),
        "night_range": (60, "Rotcaps rise only at a Glum with a player (not a spectator) this many blocks from him"),
        # rotten trees (Forest pack, rot.py)
        "crush": (20, "health a Rotcap loses under any toppling trunk (once per trunk)"),
        "prey_range": (24, "a Rotcap woken from a rotten tree keeps after its chopper while they are this close, then turns to Glum"),
    }
    for key, k in kinds.items():
        out[f"health_{key}"] = (k.health, f"health of a new {k.name}, half hearts")
        out[f"damage_{key}"] = (k.damage, f"health Glum loses per {k.name} hit")
    return out


def num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def floats(values):
    return "[" + ",".join(num(v) + "f" for v in values) + "]"


def attach(k):
    return HUSK_ATTACH * k.body


def transforms(key, k, pose):
    """{part: transformation SNBT}. Creature space -> display space is a half turn about y."""
    scale = k.size * pose["size"]
    out = {}
    for name, ((x, y, z), (qx, qy, qz, qw)) in anim.solve(key, pose).items():
        x, y, z = (c * scale / 16 for c in (x, y, z))
        out[name] = ("{translation:%s,left_rotation:%s,scale:%s,right_rotation:[0f,0f,0f,1f]}"
                     % (floats((-x, y - attach(k), -z)), floats((-qx, qy, -qz, qw)), floats((scale,) * 3)))
    return out


def merge(ticks, transformation):
    return ("data merge entity @s {start_interpolation:0,interpolation_duration:%d,transformation:%s}"
            % (ticks, transformation))


def impact_tick(key, move):
    return move.impact or sum(t for t, _ in anim.CLIPS[key][move.clip][1][:3])


def passengers(key, k):
    start = transforms(key, k, anim.CLIPS[key]["rise"][1][0][1])
    items = []
    for part in anim.PARTS[key]:
        n = part.name
        core = ',"rc.core"' if n == k.core else ""
        items.append(
            '{id:"minecraft:item_display",Tags:["rc.part","rc.t.%s","rc.p.%s"%s],teleport_duration:3,view_range:2.0f,'
            'item:{id:"minecraft:stick",count:1,components:{"minecraft:item_model":"%s:%s/%s",'
            '"minecraft:custom_model_data":{colors:[16777215]}}},transformation:%s}' % (key, n, core, NS, key, n, start[n]))
    return "[" + ",".join(items) + "]"


def each(kinds, line):
    """one line per kind, chosen by the mob's (or part's) rc.type; `line` gets (key, kind)"""
    return [f"execute if score @s rc.type matches {k.number} run {line(key, k)}" for key, k in kinds.items()]


# ================================================================ animation
def keyframes(p, key, k):
    here = f"{NS}:type/{key}/anim"
    names = [part.name for part in anim.PARTS[key]]
    moves = {m.clip for m in k.moves}
    for clip, (loops, keys) in anim.CLIPS[key].items():
        for i, (ticks, pose) in enumerate(keys):
            t = transforms(key, k, pose)
            p.fn(f"type/{key}/anim/{clip}/{i}", f"As one body part: keyframe {i} of {clip}.",
                 [f"execute if entity @s[tag=rc.p.{n}] run return run {merge(ticks, t[n])}" for n in names])
        if clip == "collapse":
            continue
        state = STATES.get(clip, MOVING)
        start = [f"scoreboard players set @s rc.state {state}",
                 f"scoreboard players set @s rc.f {0 if clip == 'rise' else -1}",
                 f"scoreboard players set @s rc.w {1 if clip == 'rise' else 0}"]       # a body is summoned in rise 0
        p.fn(f"type/{key}/anim/{clip}/start", f"As a {k.name}: begin {clip}.", start)
        step = ["scoreboard players add @s rc.f 1"]
        if loops:
            step.append(f"execute if score @s rc.f matches {len(keys)}.. run scoreboard players set @s rc.f 0")
        else:
            step.append(f"execute if score @s rc.f matches {len(keys)}.. run return run function {here}/{clip}/done")
        step += [f"execute if score @s rc.f matches {i} run scoreboard players set @s rc.w {t}" for i, (t, _) in enumerate(keys)]
        step += [f"execute if score @s rc.f matches {i} on passengers run function {here}/{clip}/{i}" for i in range(len(keys))]
        p.fn(f"type/{key}/anim/{clip}/step", f"As a {k.name}: next keyframe of {clip}.", step)
    for clip in sorted(moves):
        p.fn(f"type/{key}/anim/{clip}/done", "back to standing; wait before the next attack", f"""
            scoreboard players operation @s rc.cd = #cooldown rc.cfg
            function {here}/idle/start
            """)
    p.fn(f"type/{key}/anim/rise/done", "fully out of the ground: start thinking", f"""
        data merge entity @s {{NoAI:0b}}
        execute if entity @s[tag=rc.woken] run function {NS}:forest/hunt
        scoreboard players set @s rc.hit 8
        function {here}/idle/start
        """)


# ================================================================ one kind
def kind_functions(p, key, k):
    here = f"{NS}:type/{key}"
    keyframes(p, key, k)
    for event in T.EVENTS:
        p.json(f"data/{NS}/tags/function/hook/{key}/{event}.json", {"values": []})

    # ---- animation dispatch
    step = [f"execute if score @s rc.state matches {i} run return run function {here}/anim/{n}/step" for n, i in STATES.items()]
    step += [f"execute if score @s rc.state matches {MOVING} if score @s rc.act matches {i} run return run "
             f"function {here}/anim/{m.clip}/step" for i, m in enumerate(k.moves)]
    p.fn(f"type/{key}/step", "next keyframe of whatever is playing", step)

    # ---- moves
    choose = [f"execute {m.when} run return run function {here}/move/{m.name}/start" for m in k.moves[1:] if m.when]
    choose.append(f"function {here}/move/{k.moves[0].name}/start")
    p.fn(f"type/{key}/choose", f"As a {k.name} ready to attack: pick a move. The first one is the fallback.", choose)
    p.fn(f"type/{key}/strike", "As it attacks: each move lands part-way through its animation.",
         ["scoreboard players add @s rc.cd 1"] + [
             f"execute if score @s rc.act matches {i} if score @s rc.cd matches {impact_tick(key, m)} "
             f"run function {here}/move/{m.name}/impact" for i, m in enumerate(k.moves)])
    for i, m in enumerate(k.moves):
        p.fn(f"type/{key}/move/{m.name}/start", f"As a {k.name}: begin {m.name}.", f"""
            scoreboard players set @s rc.act {i}
            scoreboard players set @s rc.cd 0
            function {here}/anim/{m.clip}/start
            playsound {m.windup} hostile @a ~ ~1 ~ 1 {num(k.pitch)}
            """)
        impact = [f"playsound minecraft:block.fungus.place hostile @a ~ ~ ~ 1 {num(k.pitch * 0.7)}",
                  f"particle minecraft:item_slime ~ ~0.3 ~ 0.6 0.1 0.6 0.05 {6 + 4 * k.number}"]
        if m.effect == "strike":
            impact += [f"scoreboard players operation #damage gl.hook = #damage_{key} rc.cfg",
                       f"function {here}/move/{m.name}/strike"]
            p.fn(f"type/{key}/move/{m.name}/strike", "smother the flame if he is still in front of it", [
                f"execute as @e[{GLUM},tag=!gl.dark,distance=..{d + 0.8 + k.reach + m.reach:.1f},scores={{gl.stage={s}}},"
                f"sort=nearest,limit=1] at @s run return run function {NS}:glum/hit"
                for s, (d, _) in T.STAGES.items()])
        p.json(f"data/{NS}/tags/function/hook/{key}/move/{m.name}.json", {"values": []})
        impact += [f"function #{NS}:hook/{key}/move/{m.name}", f"function #{NS}:hook/{key}/on_impact"]
        p.fn(f"type/{key}/move/{m.name}/impact", f"As a {k.name}: {m.name} lands.", impact)

    # ---- where it stops
    p.fn(f"type/{key}/reach", "#near = 1 if a Glum is close enough to attack (one whose flame is out is left alone)", [
        f"execute if entity @e[{GLUM},tag=!gl.dark,distance=..{d + k.reach:.1f},scores={{gl.stage={s}}},limit=1] "
        f"run scoreboard players set #near rc.tmp 1" for s, (d, _) in T.STAGES.items()])

    # ---- room for its bulk
    tall = math.ceil(1.95 * k.body)
    p.fn(f"type/{key}/stand", f"1 if there is open ground here with room for a {k.name}", [
        f"execute unless block ~ ~{h or ''} ~ #minecraft:air run return fail" for h in range(tall)] + [
        f"execute if block ~ ~-1 ~ #{NS}:passable run return fail", "return 1"])
    p.fn(f"type/{key}/skip", "last resort: move a step and a half towards him, if there is room", f"""
        scoreboard players set @s rc.stuck 0
        execute facing entity @e[{BAIT},sort=nearest,limit=1] feet rotated ~ 0 positioned ^ ^1.1 ^1.5 """
         + " ".join(f"if block ~ ~{h or ''} ~ #{NS}:passable" for h in range(tall)) + " run tp @s ~ ~ ~\n")

    # ---- death
    clip = anim.CLIPS[key]["collapse"][1]
    ends = [sum(t for t, _ in clip[:i]) + 1 for i in range(len(clip) + 1)]
    p.fn(f"type/{key}/orphan", f"As a part of a dead {k.name}: fold up, then vanish.", [
        "scoreboard players add @s rc.die 1"] + [
        f"execute if score @s rc.die matches {ends[i]} run function {here}/anim/collapse/{i}" for i in range(len(clip))] + [
        f"execute if score @s rc.die matches 1 if entity @s[tag=rc.core] run function {here}/death",
        f"execute if score @s rc.die matches {ends[-1]}.. run function {NS}:part/vanish"])
    p.fn(f"type/{key}/death", f"Once for each dead {k.name}, as its main part.", f"""
        playsound minecraft:block.nether_wart.break hostile @a ~ ~ ~ 1.4 {num(k.pitch * 0.7)}
        execute positioned ~ ~-{num(attach(k))} ~ run function #{NS}:hook/{key}/on_death
        """)

    # ---- summoning
    p.fn(f"summon/{key}", f"A {k.name} rises here, facing the way this command is run.", f"""
        data modify storage {NS}:tmp new set value {{}}
        data modify storage {NS}:tmp new.health set from storage {NS}:config health_{key}
        execute store result storage {NS}:tmp new.speed double 0.01 run data get storage {NS}:config speed
        function {NS}:summon/at/{key} with storage {NS}:tmp new
        execute as @e[{ROOT},tag=rc.new,distance=..1] run function {here}/init
        """)
    p.fn(f"summon/at/{key}", "Macro.",
         '$summon minecraft:husk ~ ~ ~ {Tags:["rc.mob","rc.new","rc.t.%s","fr.keep","gl.foe"],NoAI:1b,Silent:1b,'
         'PersistenceRequired:1b,CanPickUpLoot:0b,IsBaby:0b,CanBreakDoors:0b,DeathLootTable:"minecraft:empty",'
         'Health:$(health)f,active_effects:[{id:"minecraft:invisibility",duration:-1,show_particles:0b}],'
         'attributes:[{id:"minecraft:max_health",base:$(health)},{id:"minecraft:movement_speed",base:$(speed)},'
         '{id:"minecraft:follow_range",base:64},{id:"minecraft:knockback_resistance",base:0.2},'
         '{id:"minecraft:scale",base:%s},{id:"minecraft:spawn_reinforcements",base:0}],Passengers:%s}'
         % (key, num(k.body), passengers(key, k)))
    p.fn(f"type/{key}/init", "as the new husk", f"""
        scoreboard players set @s rc.type {k.number}
        execute on passengers run scoreboard players set @s rc.type {k.number}
        function {NS}:summon/init
        function {here}/anim/rise/start
        particle minecraft:block{{block_state:"minecraft:rooted_dirt"}} ~ ~0.2 ~ {num(0.4 * k.body)} 0.1 {num(0.4 * k.body)} 0.05 {20 * k.number}
        particle minecraft:spore_blossom_air ~ ~0.6 ~ 0.5 0.4 0.5 0 {10 * k.number}
        playsound minecraft:entity.warden.dig hostile @a ~ ~ ~ 0.7 {num(1.2 * k.pitch)}
        function {NS}:bait/keep
        function #{NS}:hook/{key}/on_spawn
        """)

    # ---- appearing at the edge of the clearing, and as another's minion
    p.fn(f"ambush/{key}", f"A {k.name} rises at the edge of the clearing around the nearest Glum.", f"""
        scoreboard players set #want rc.tmp {k.number}
        function {NS}:ambush/start
        """)
    p.fn(f"minion/{key}", f"As a Rotcap: raise a {k.name} here as its minion. Fails if there are too many.", f"""
        execute unless function {NS}:minion/allowed run return fail
        function {NS}:summon/{key}
        execute as @e[{ROOT},tag=rc.fresh,limit=1] run function {NS}:minion/claim
        return 1
        """)


# ================================================================ rotten trees
def forest(p):
    """Listeners of the Forest pack's hooks (its rot.py); the Forest pack never calls rotcap:.
    Both tags live in the forest namespace, so they do nothing without the Forest pack."""
    p.json("data/forest/tags/function/hooks/rotten_wake.json", {"values": [f"{NS}:forest/wake"]})
    p.json("data/forest/tags/function/hooks/trunk_impact.json", {"values": [f"{NS}:forest/crush"]})
    p.fn("forest/wake", """
        A rotten tree stands up here (as its tree marker, facing its chopper). #rot_size fr.tmp:
        1 three Sporelings, 2 a Capling, 3 a Shelfback; #rot_knot fr.tmp 1 = its heartknot was
        hit (half health); #rot_pid fr.tmp = the chopper's fr.pid.""", f"""
        scoreboard players operation #prey rc.tmp = #rot_pid fr.tmp
        scoreboard players operation #knot rc.tmp = #rot_knot fr.tmp
        execute if score #rot_size fr.tmp matches 1 positioned ^0.8 ^ ^-0.2 run function {NS}:forest/raise/sporeling
        execute if score #rot_size fr.tmp matches 1 positioned ^-0.8 ^ ^-0.2 run function {NS}:forest/raise/sporeling
        execute if score #rot_size fr.tmp matches 1 positioned ^ ^ ^0.7 run function {NS}:forest/raise/sporeling
        execute if score #rot_size fr.tmp matches 2 run function {NS}:forest/raise/capling
        execute if score #rot_size fr.tmp matches 3 run function {NS}:forest/raise/shelfback
        """)
    for key in ("sporeling", "capling", "shelfback"):
        p.fn(f"forest/raise/{key}", "", f"""
            function {NS}:summon/{key}
            execute as @e[{ROOT},tag=rc.fresh,limit=1] run function {NS}:forest/woken
            """)
    p.fn("forest/woken", "As a Rotcap that a rotten tree became.", """
        tag @s add rc.woken
        scoreboard players operation @s rc.prey = #prey rc.tmp
        execute if score #knot rc.tmp matches 1 store result entity @s Health float 0.5 run data get entity @s Health 1
        execute store result score @s rc.hp run data get entity @s Health 10
        """)
    p.fn("forest/hunt", "Fully risen: it goes for the player who chopped it (hurt in their name, as mob/seek does for the bait).", f"""
        scoreboard players operation #prey rc.tmp = @s rc.prey
        execute as @a[gamemode=!spectator] if score @s fr.pid = #prey rc.tmp run tag @s add rc.prey
        attribute @s minecraft:knockback_resistance base set 1
        execute if entity @a[tag=rc.prey,limit=1] run damage @s 0.01 minecraft:player_attack by @a[tag=rc.prey,limit=1]
        attribute @s minecraft:knockback_resistance base set 0.2
        tag @a remove rc.prey
        """)
    p.fn("forest/let_go", """
        Its chopper got away: drop them as mob/provoked drops the bait (a target out of range is
        lost), so the hurt in the bait's name takes.""", """
        tag @s remove rc.woken
        attribute @s minecraft:follow_range base set 0.5
        scoreboard players set @s rc.drop 5
        """)
    p.fn("forest/still_hunting", "As a woken Rotcap: #busy = 1 while the player it fights is within prey_range.", """
        function rotcap:forest/range with storage rotcap:config
        """)
    p.fn("forest/range", "Macro.", """
        $execute on target if entity @s[type=minecraft:player,distance=..$(prey_range)] run scoreboard players set #busy rc.tmp 1
        """)
    top = 14
    crush = [f"execute if score @s fr.h matches {d}.. positioned ^ ^0.5 ^{d + 1} as @e[{ROOT},distance=..1.2,tag=!rc.crushed] run function {NS}:forest/crushed"
             for d in range(1, top + 1)]
    p.fn("forest/crush", "Any toppling trunk lands (as its tree marker, facing the fall; fr.h = trunk height).",
         crush + [f"tag @e[{ROOT},tag=rc.crushed] remove rc.crushed"])
    p.fn("forest/crushed", "As a Rotcap under the trunk: once per trunk.", f"""
        tag @s add rc.crushed
        particle minecraft:block{{block_state:"minecraft:mushroom_stem"}} ~ ~0.6 ~ 0.4 0.3 0.4 1 20
        function {NS}:forest/crush_hit with storage {NS}:config
        """)
    p.fn("forest/crush_hit", "Macro. generic damage passes armour: the whole amount.", "$damage @s $(crush) minecraft:generic")


# ================================================================ the pack
def generate(p, kinds=None):
    kinds = kinds or T.KINDS
    keys = runtime(kinds)
    p.json("pack.mcmeta", {"pack": {"description": DESCRIPTION, "min_format": [PACK_FORMAT, 0],
                                    "max_format": [PACK_FORMAT, 0]}})
    p.json("data/minecraft/tags/function/load.json", {"values": [f"{NS}:load"]})
    p.json("data/minecraft/tags/function/tick.json", {"values": [f"{NS}:tick"]})
    p.json(f"data/{NS}/tags/block/passable.json", {"values": [
        "#minecraft:air", "#minecraft:leaves", "minecraft:light", "minecraft:water", "minecraft:shelf_mushroom"]})
    for key, k in kinds.items():
        kind_functions(p, key, k)

    load = [f"scoreboard objectives add rc.{o} dummy" for o in OBJECTIVES]
    load += [f"scoreboard players set #{n} rc.tmp {n}" for n in (-1, 20, 24000)]
    load += ["scoreboard players add #next rc.id 0",
             "scoreboard players add #spawned rc.night 0", "scoreboard players add #last rc.night 0",
             "scoreboard players add #phase rc.night 0",
             "execute unless score #session rc.night matches -1.. run scoreboard players set #session rc.night -1",
             f"schedule function {NS}:night/loop 20t replace"]
    load += [f"execute unless data storage {NS}:config {k} run data modify storage {NS}:config {k} set value {v}"
             for k, (v, _) in keys.items()]
    load += [f"data remove storage {NS}:config {k}" for k in OLD_NIGHT]
    load += [f"function {NS}:config/sync", f"execute if data storage snuffer:config installed run function {NS}:replace/old",
             f"data modify storage {NS}:config installed set value 1b"]
    p.fn("load", "Runs on /reload and world load. Safe to run repeatedly.", load)
    p.fn("config/sync", "storage rotcap:config -> scoreboard mirror",
         [f"execute store result score #{k} rc.cfg run data get storage {NS}:config {k}" for k in keys])

    # ------------------------------------------------------------ taking over from the Snuffer
    p.fn("replace/old", "A world that had the Snuffer: remove its creatures, scores and settings.", [
        f"data modify storage {NS}:config replaced set value 1b", f"function {NS}:replace/entities"]
        + [f"scoreboard objectives remove sn.{o}" for o in OLD_OBJECTIVES]
        + [f"data remove storage snuffer:config {k}" for k in OLD_KEYS]
        + ["data remove storage snuffer:tmp new", "data remove storage snuffer:tmp ambush"])
    p.fn("replace/entities", "Snuffers left behind, also ones whose chunks load later.", """
        execute as @e[type=minecraft:villager,tag=sn.bait] at @s run tp @s ~ -500 ~
        kill @e[type=minecraft:villager,tag=sn.bait]
        kill @e[type=minecraft:item_display,tag=sn.part]
        kill @e[type=minecraft:husk,tag=sn.mob]
        """)

    p.fn("tick", "Costs two entity searches when there is no Rotcap.", f"""
        execute unless data storage {NS}:config {{installed:1b}} run return 0
        scoreboard players add #now rc.tmp 1
        execute as @e[{ROOT}] at @s run function {NS}:mob/tick
        # body parts nobody claimed this tick have lost their Rotcap: it died
        execute as @e[{PART}] unless score @s rc.seen = #now rc.tmp at @s run function {NS}:part/orphan
        scoreboard players add #slow rc.tmp 1
        execute if score #slow rc.tmp matches 10.. run function {NS}:slow
        """)
    p.fn("slow", "Twice a second.", f"""
        scoreboard players set #slow rc.tmp 0
        execute if data storage {NS}:config {{replaced:1b}} run function {NS}:replace/entities
        execute if entity @e[{ROOT},limit=1] run return run function {NS}:bait/keep
        execute if entity @e[{BAIT},limit=1] run function {NS}:bait/clear
        """)

    # ------------------------------------------------------------ one Rotcap
    p.fn("mob/tick", "As one Rotcap, at it.", "\n".join([
        "execute on passengers run scoreboard players operation @s rc.seen = #now rc.tmp",
        "scoreboard players remove @s[scores={rc.skill=1..}] rc.skill 1",
        "scoreboard players add @s rc.hit 1",
        f"execute if score @s rc.hit matches 10.. run function {NS}:mob/think",
        f"function {NS}:mob/hurt",
        f"execute if score @s rc.drop matches 1.. run function {NS}:mob/refocus",
        f"execute if score @s rc.state matches 0..1 run function {NS}:mob/act",
        "# the attack lands part-way through its animation",
        *[f"execute if score @s rc.state matches {MOVING} if score @s rc.type matches {k.number} run function {NS}:type/{key}/strike"
          for key, k in kinds.items()],
        "scoreboard players remove @s rc.w 1",
        f"execute if score @s rc.w matches ..0 run function {NS}:mob/step",
        "# the body faces where the husk walks, and Glum while attacking",
        "scoreboard players set #aim rc.tmp 0",
        f"execute if score @s rc.state matches {MOVING} if entity @e[{BAIT},distance=..8] run scoreboard players set #aim rc.tmp 1",
        f"execute if score #aim rc.tmp matches 1 facing entity @e[{BAIT},distance=..8,sort=nearest,limit=1] feet rotated ~ 0 "
        "on passengers run rotate @s ~ 0",
        "execute if score #aim rc.tmp matches 0 rotated as @s rotated ~ 0 on passengers run rotate @s ~ 0",
        *[f"execute if score @s rc.type matches {k.number} run function #{NS}:hook/{key}/tick" for key, k in kinds.items()],
    ]))
    p.fn("mob/step", "next keyframe of whatever is playing", each(kinds, lambda key, k: f"function {NS}:type/{key}/step"))
    p.fn("mob/act", "standing or walking: attack if in reach, otherwise match the animation to the movement", f"""
        scoreboard players remove @s[scores={{rc.cd=1..}}] rc.cd 1
        function {NS}:mob/moving
        scoreboard players set #near rc.tmp 0
        function {NS}:mob/reach
        # stand still within reach instead of walking into him
        execute if score #near rc.tmp matches 1 run attribute @s minecraft:movement_speed modifier add rotcap:hold -1 add_multiplied_total
        execute if score #near rc.tmp matches 0 run attribute @s minecraft:movement_speed modifier remove rotcap:hold
        execute if score #near rc.tmp matches 1 if score @s rc.cd matches 0 run return run function {NS}:mob/attack
        # swing at a player it is fighting (the husk underneath does the damage)
        execute if score @s rc.cd matches 0 on target if entity @s[type=minecraft:player,distance=..2.6] run scoreboard players set #near rc.tmp 2
        execute if score #near rc.tmp matches 2 run return run function {NS}:mob/attack
        execute if score @s rc.move matches 1.. if score @s rc.state matches 0 run return run function {NS}:mob/walk
        execute if score @s rc.move matches ..0 if score @s rc.state matches 1 run function {NS}:mob/stop
        """)
    p.fn("mob/attack", "", each(kinds, lambda key, k: f"return run function {NS}:type/{key}/choose"))
    p.fn("mob/walk", "", each(kinds, lambda key, k: f"return run function {NS}:type/{key}/anim/walk/start"))
    p.fn("mob/stop", "", each(kinds, lambda key, k: f"return run function {NS}:type/{key}/anim/idle/start"))
    p.fn("mob/moving", "rc.move counts down from 6 after the last tick with movement", """
        data modify storage rotcap:tmp pos set from entity @s Pos
        execute store result score #x rc.tmp run data get storage rotcap:tmp pos[0] 100
        execute store result score #z rc.tmp run data get storage rotcap:tmp pos[2] 100
        scoreboard players operation #dx rc.tmp = #x rc.tmp
        scoreboard players operation #dx rc.tmp -= @s rc.px
        scoreboard players operation #dz rc.tmp = #z rc.tmp
        scoreboard players operation #dz rc.tmp -= @s rc.pz
        scoreboard players operation @s rc.px = #x rc.tmp
        scoreboard players operation @s rc.pz = #z rc.tmp
        scoreboard players operation #dx rc.tmp *= #dx rc.tmp
        scoreboard players operation #dz rc.tmp *= #dz rc.tmp
        scoreboard players operation #dx rc.tmp += #dz rc.tmp
        scoreboard players remove @s[scores={rc.move=1..}] rc.move 1
        execute if score #dx rc.tmp matches 4.. run scoreboard players set @s rc.move 6
        """)
    p.fn("mob/reach", "#near = 1 if it is where it attacks from",
         each(kinds, lambda key, k: f"function {NS}:type/{key}/reach") + [
             "# a step up or down is not \"close\": it must keep walking and climb rather than stand below",
             f"execute if score #near rc.tmp matches 1 run function {NS}:mob/level"])
    p.fn("mob/level", "#near stays 1 only on about the same height as the Glum", f"""
        execute store result score #sy rc.tmp run data get entity @s Pos[1] 100
        execute store result score #gy rc.tmp run data get entity @e[{GLUM},sort=nearest,limit=1] Pos[1] 100
        scoreboard players operation #sy rc.tmp -= #gy rc.tmp
        execute unless score #sy rc.tmp matches -60..60 run scoreboard players set #near rc.tmp 0
        """)

    # ---- getting unstuck
    p.fn("mob/progress", "Every half second while hunting: is it getting any nearer? If not, leap.", "\n".join([
        "execute unless score @s rc.state matches 0..1 run return run scoreboard players set @s rc.stuck 0",
        "execute if entity @s[tag=gl.stagger] run return run scoreboard players set @s rc.stuck 0",
        f"execute unless entity @e[{BAIT},distance=..60,limit=1] run return 0",
        "scoreboard players set #near rc.tmp 0",
        f"function {NS}:mob/reach",
        "execute if score #near rc.tmp matches 1 run return run scoreboard players set @s rc.stuck 0",
        "# squared distance to the villager inside him, in tenths of a block",
        "data modify storage rotcap:tmp pos set from entity @s Pos",
        "execute store result score #dx rc.tmp run data get storage rotcap:tmp pos[0] 10",
        "execute store result score #dz rc.tmp run data get storage rotcap:tmp pos[2] 10",
        f"execute store result score #bx rc.tmp run data get entity @e[{BAIT},sort=nearest,limit=1] Pos[0] 10",
        f"execute store result score #bz rc.tmp run data get entity @e[{BAIT},sort=nearest,limit=1] Pos[2] 10",
        "scoreboard players operation #dx rc.tmp -= #bx rc.tmp",
        "scoreboard players operation #dz rc.tmp -= #bz rc.tmp",
        "scoreboard players operation #dx rc.tmp *= #dx rc.tmp",
        "scoreboard players operation #dz rc.tmp *= #dz rc.tmp",
        "scoreboard players operation #dx rc.tmp += #dz rc.tmp",
        "# thrown far back: start measuring again from there",
        "scoreboard players operation #far rc.tmp = @s rc.best",
        "scoreboard players add #far rc.tmp 300",
        f"execute if score #dx rc.tmp > #far rc.tmp run return run function {NS}:mob/nearer",
        "scoreboard players operation #gain rc.tmp = @s rc.best",
        "scoreboard players remove #gain rc.tmp 15",
        f"execute if score #dx rc.tmp < #gain rc.tmp run return run function {NS}:mob/nearer",
        "scoreboard players add @s rc.stuck 1",
        "# 1.5 s with no gain: hop towards him; keeps hopping, and after 6 s steps over what holds it",
        f"execute if score @s rc.stuck matches 3 run function {NS}:mob/leap",
        f"execute if score @s rc.stuck matches 6 run function {NS}:mob/leap",
        f"execute if score @s rc.stuck matches 9 run function {NS}:mob/leap",
        *[f"execute if score @s rc.stuck matches 12.. if score @s rc.type matches {k.number} run function {NS}:type/{key}/skip"
          for key, k in kinds.items()],
    ]))
    p.fn("mob/nearer", "", """
        scoreboard players operation @s rc.best = #dx rc.tmp
        scoreboard players set @s rc.stuck 0
        """)
    p.fn("mob/leap", "a jump at him, high enough for a block", f"""
        execute unless data entity @s {{OnGround:1b}} run return 0
        data modify storage rotcap:tmp pos set from entity @s Pos
        execute store result score #ox rc.tmp run data get storage rotcap:tmp pos[0] 1000
        execute store result score #oz rc.tmp run data get storage rotcap:tmp pos[2] 1000
        execute facing entity @e[{BAIT},sort=nearest,limit=1] feet rotated ~ 0 positioned ^ ^ ^1 summon minecraft:marker run function {NS}:mob/aim
        data modify entity @s Motion set value [0.0d,0.5d,0.0d]
        execute store result entity @s Motion[0] double 0.00026 run scoreboard players get #ax rc.tmp
        execute store result entity @s Motion[2] double 0.00026 run scoreboard players get #az rc.tmp
        """)
    p.fn("mob/aim", "As a marker one block towards him.", """
        data modify storage rotcap:tmp pos set from entity @s Pos
        execute store result score #ax rc.tmp run data get storage rotcap:tmp pos[0] 1000
        execute store result score #az rc.tmp run data get storage rotcap:tmp pos[2] 1000
        scoreboard players operation #ax rc.tmp -= #ox rc.tmp
        scoreboard players operation #az rc.tmp -= #oz rc.tmp
        kill @s
        """)

    # optional entry: without the Glum pack the tag is simply empty
    p.json(f"data/{NS}/tags/function/hit_glum.json", {"values": [{"id": "glum:health/hit", "required": False}]})
    p.fn("glum/hit", "As Glum: take #damage gl.hook damage. His own pack decides what that does to him.", f"""
        function #{NS}:hit_glum
        particle minecraft:item_slime ~ ~0.9 ~ 0.35 0.3 0.35 0.05 18
        particle minecraft:large_smoke ~ ~0.9 ~ 0.35 0.3 0.35 0.02 14
        playsound minecraft:block.fire.extinguish hostile @a ~ ~ ~ 1 0.8
        """)
    p.fn("mob/hurt", "red flash when it loses health", f"""
        execute store result score #hp rc.tmp run data get entity @s Health 10
        scoreboard players operation #lost rc.tmp = @s rc.hp
        scoreboard players operation #lost rc.tmp -= #hp rc.tmp
        scoreboard players operation @s rc.hp = #hp rc.tmp
        execute if score #lost rc.tmp matches 5.. run function {NS}:mob/flash
        execute if score @s rc.flash matches 1.. run function {NS}:mob/fade
        """)
    p.fn("mob/flash", "", "\n".join([
        "scoreboard players set @s rc.flash 7",
        "scoreboard players set #player rc.tmp 0",
        "execute on attacker if entity @s[type=minecraft:player,gamemode=!creative,gamemode=!spectator] "
        "run scoreboard players set #player rc.tmp 1",
        f"execute if score #player rc.tmp matches 1 run function {NS}:mob/provoked",
        'execute on passengers run data modify entity @s item.components."minecraft:custom_model_data".colors set value [16737380]',
        *[f"execute if score @s rc.type matches {k.number} run playsound minecraft:block.fungus.break hostile @a ~ ~1 ~ 1.2 "
          f"{num(k.pitch)}" for k in kinds.values()],
        *[f"execute if score @s rc.type matches {k.number} run function #{NS}:hook/{key}/on_hurt" for key, k in kinds.items()],
    ]))
    p.fn("mob/provoked", "A player hit it while it was after Glum: make it let go.", f"""
        scoreboard players set #bait rc.tmp 0
        execute on target if entity @s[tag=rc.bait] run scoreboard players set #bait rc.tmp 1
        execute if score #bait rc.tmp matches 0 run return 0
        # a target out of range is dropped; the game then turns on whoever hit it
        attribute @s minecraft:follow_range base set 0.5
        scoreboard players set @s rc.drop 5
        """)
    p.fn("mob/refocus", "", """
        scoreboard players remove @s rc.drop 1
        execute if score @s rc.drop matches 0 run attribute @s minecraft:follow_range base set 64
        """)
    p.fn("mob/fade", "", """
        scoreboard players remove @s rc.flash 1
        execute if score @s rc.flash matches 0 on passengers run data modify entity @s item.components."minecraft:custom_model_data".colors set value [16777215]
        """)
    p.fn("mob/think", "Every half second: where to go, ambience, daybreak.", "\n".join([
        "scoreboard players set @s rc.hit 0",
        "# a husk under water would turn into a zombie and lose its body",
        "data modify entity @s InWaterTime set value -1",
        "particle minecraft:spore_blossom_air ~ ~0.9 ~ 0.4 0.4 0.4 0 3",
        *[f"execute if score @s rc.type matches {k.number} if predicate {NS}:sometimes run playsound minecraft:block.fungus.step "
          f"hostile @a ~ ~1 ~ 1.2 {num(k.pitch * 0.8)}" for k in kinds.values()],
        f"execute if score #dawn rc.cfg matches 1 if entity @s[tag=rc.nightborn] run function {NS}:mob/daybreak",
        "execute if score @s rc.state matches 3 run return 0",
        f"function {NS}:mob/seek",
        f"function {NS}:mob/progress",
        *[f"execute if score @s rc.type matches {k.number} run function #{NS}:hook/{key}/think" for key, k in kinds.items()],
    ]))
    p.json(f"data/{NS}/predicate/sometimes.json", {"type": "minecraft:random_chance", "chance": 0.12})
    p.fn("time", "#day = 0 from night_start to night_end (the raid), 1 otherwise", """
        execute store result score #tod rc.tmp run time of minecraft:overworld query time
        scoreboard players operation #tod rc.tmp %= #24000 rc.tmp
        scoreboard players set #day rc.tmp 1
        execute if score #tod rc.tmp >= #night_start rc.cfg if score #tod rc.tmp < #night_end rc.cfg run scoreboard players set #day rc.tmp 0
        """)
    # ------------------------------------------------------------ night raids
    # From night_start (14000) to night_end (22000), time of day, Rotcaps keep rising: whenever
    # fewer than night_max (4) are about and night_gap seconds have passed, one rises at the edge
    # of a lit Glum's clearing with a player within night_range (60) blocks. With several Glums,
    # one of those is picked at random. At night_end every Rotcap that rose at night withers (the
    # `dawn` setting). #session rc.night is 0 during the raid, -1 by day; #phase rc.night turns
    # from 0 to 1 for one second when the raid ends (the Hearth pack listens for that).
    p.fn("night/loop", "Once a second.", f"""
        schedule function {NS}:night/loop 20t replace
        execute unless score #night_on rc.cfg matches 1 run return 0
        function {NS}:time
        execute if score #day rc.tmp matches 1 run return run function {NS}:night/reset
        execute unless score #session rc.night matches 0 run function {NS}:night/begin
        function {NS}:night/raid
        """)
    p.fn("night/reset", "Outside the raid: the first second after it says so, then the night is forgotten.", f"""
        execute if score #session rc.night matches -1 run return 0
        execute if score #phase rc.night matches 0 run return run function {NS}:night/end
        scoreboard players set #session rc.night -1
        """)
    p.fn("night/begin", "The raid starts.", f"""
        scoreboard players set #session rc.night 0
        scoreboard players set #spawned rc.night 0
        scoreboard players set #phase rc.night 0
        execute if score #night_cue rc.cfg matches 1 run function {NS}:night/cue {{text:"The toadstools stir in the dark...",color:"dark_red"}}
        """)
    p.fn("night/end", "The raid is over.", f"""
        scoreboard players set #phase rc.night 1
        execute if score #night_cue rc.cfg matches 1 run function {NS}:night/cue {{text:"Dawn is near. The rot retreats.",color:"gold"}}
        """)
    p.fn("night/raid", "The raid is on: raise one more if fewer than night_max are about.", f"""
        execute store result score #alive rc.tmp if entity @e[{ROOT}]
        execute if score #alive rc.tmp >= #night_max rc.cfg run return 0
        execute store result score #clock rc.tmp run time query gametime
        scoreboard players operation #since rc.tmp = #clock rc.tmp
        scoreboard players operation #since rc.tmp -= #last rc.night
        scoreboard players operation #gap rc.tmp = #night_gap rc.cfg
        scoreboard players operation #gap rc.tmp *= #20 rc.tmp
        execute if score #since rc.tmp < #gap rc.tmp run return 0
        function {NS}:night/mark with storage {NS}:config
        execute as @e[{GLUM},tag=rc.cand,sort=random,limit=1] at @s run function {NS}:night/raise
        tag @e[{GLUM},tag=rc.cand] remove rc.cand
        """)
    p.fn("night/mark", "Macro: tag every lit Glum with a player within night_range as a place a Rotcap may rise.", f"""
        $execute as @a[gamemode=!spectator] at @s as @e[{GLUM},tag=!gl.dark,distance=..$(night_range)] run tag @s add rc.cand
        """)
    p.fn("night/cue", "Macro: the actionbar line for the players within night_range of a lit Glum.", f"""
        $data modify storage {NS}:tmp cue set value {{text:"$(text)",color:"$(color)"}}
        data modify storage {NS}:tmp cue.range set from storage {NS}:config night_range
        execute as @e[{GLUM},tag=!gl.dark] at @s run function {NS}:night/cue_at with storage {NS}:tmp cue
        """)
    p.fn("night/cue_at", "Macro, at a Glum.", """
        $title @a[distance=..$(range)] actionbar {text:"$(text)",color:"$(color)"}
        """)
    p.fn("night/raise", "As a Glum with a player near: one Rotcap rises at the edge of his clearing.", f"""
        scoreboard players set #found rc.tmp 0
        function {NS}:ambush
        execute unless score #found rc.tmp matches 1 run return 0
        scoreboard players add #spawned rc.night 1
        execute store result score #last rc.night run time query gametime
        """)

    p.fn("mob/daybreak", "", f"""
        function {NS}:time
        execute if score #day rc.tmp matches 0 run return 0
        particle minecraft:composter ~ ~1 ~ 0.4 0.6 0.4 0.1 40
        particle minecraft:poof ~ ~0.8 ~ 0.3 0.5 0.3 0.05 20
        # so that an on_death listener can tell this from being killed (no drops at dawn)
        execute on passengers run tag @s add rc.withered
        kill @s
        """)
    p.fn("mob/seek", "go for the nearest Glum, unless a player has just hit it", f"""
        # no Glum about: it behaves like any night monster
        execute unless entity @e[{BAIT},distance=..60,limit=1] run return 0
        scoreboard players set #busy rc.tmp 0
        execute on attacker if entity @s[type=minecraft:player] run scoreboard players set #busy rc.tmp 1
        execute if score #busy rc.tmp matches 1 run return 0
        execute on target if entity @s[tag=rc.bait] run scoreboard players set #busy rc.tmp 1
        execute if score #busy rc.tmp matches 1 run return 0
        # woken from a rotten tree: it stays after the player it is fighting while they are close
        execute if entity @s[tag=rc.woken] run function {NS}:forest/still_hunting
        execute if score #busy rc.tmp matches 1 run return 0
        execute if entity @s[tag=rc.woken] run function {NS}:forest/let_go
        # "hurt" it in the bait's name so it chases the bait; no knockback, no real damage
        attribute @s minecraft:knockback_resistance base set 1
        damage @s 0.01 minecraft:mob_attack by @e[{BAIT},sort=nearest,limit=1]
        attribute @s minecraft:knockback_resistance base set 0.2
        """)
    forest(p)

    # ------------------------------------------------------------ death
    p.fn("part/orphan", "As a body part whose husk is gone.",
         each(kinds, lambda key, k: f"function {NS}:type/{key}/orphan"))
    p.fn("part/vanish", "", """
        execute if entity @s[tag=rc.core] run particle minecraft:poof ~ ~-1.2 ~ 0.5 0.3 0.5 0.04 30
        execute if entity @s[tag=rc.core] run particle minecraft:spore_blossom_air ~ ~-0.8 ~ 0.8 0.5 0.8 0 40
        kill @s
        """)

    # ------------------------------------------------------------ the bait inside Glum
    p.fn("bait/keep", "One unseen villager inside every Glum that has a Rotcap nearby.", f"""
        # a burning husk can set its target alight: keep the flames off the unseen villager
        execute as @e[{BAIT}] run data merge entity @s {{Fire:-20s}}
        execute as @e[{BAIT}] at @s unless entity @e[{GLUM},tag=!gl.dark,distance=..0.3,limit=1] run function {NS}:bait/remove
        execute as @e[{GLUM},tag=!gl.dark] at @s if entity @e[{ROOT},distance=..60,limit=1] run function {NS}:bait/ensure
        """)
    p.fn("bait/ensure", "as Glum", [
        f"execute unless entity @e[{BAIT},distance=..0.3,limit=1] run function {NS}:bait/summon"]
        + [f"execute if score @s gl.stage matches {s} run attribute @e[{BAIT},distance=..0.3,limit=1] minecraft:scale base set {size}"
           for s, (_, size) in T.STAGES.items()])
    p.fn("bait/summon", "invisible, silent, immovable, takes no damage", """
        summon minecraft:villager ~ ~ ~ {Tags:["rc.bait","fr.keep"],NoAI:1b,Silent:1b,PersistenceRequired:1b,CanPickUpLoot:0b,active_effects:[{id:"minecraft:invisibility",duration:-1,show_particles:0b},{id:"minecraft:resistance",amplifier:4,duration:-1,show_particles:0b}]}
        """)
    p.fn("bait/remove", "gone without a death animation", """
        tp @s ~ -500 ~
        kill @s
        """)
    p.fn("bait/clear", "", f"execute as @e[{BAIT}] at @s run function {NS}:bait/remove")

    # ------------------------------------------------------------ summoning
    p.fn("summon", "The Rotcap that matches the nearest Glum's stage rises here.", [
        "scoreboard players set #stage rc.tmp 1",
        f"execute as @e[{GLUM},distance=..64,sort=nearest,limit=1] run scoreboard players operation #stage rc.tmp = @s gl.stage"]
        + [f"execute if score #stage rc.tmp matches {k.stage} run return run function {NS}:summon/{key}"
           for key, k in kinds.items()])
    p.fn("summon/init", "as any new husk", f"""
        tag @s remove rc.new
        tag @e[{ROOT},tag=rc.fresh] remove rc.fresh
        tag @s add rc.fresh
        scoreboard players add #next rc.id 1
        scoreboard players operation @s rc.id = #next rc.id
        scoreboard players set @s rc.parent 0
        scoreboard players set @s rc.skill 0
        scoreboard players set @s rc.act 0
        rotate @s ~ 0
        execute on passengers run rotate @s ~ 0
        scoreboard players set @s rc.cd 0
        scoreboard players set @s rc.move 0
        scoreboard players set @s rc.flash 0
        scoreboard players set @s rc.hit 0
        scoreboard players set @s rc.drop 0
        scoreboard players set @s rc.stuck 0
        scoreboard players set @s rc.best 0
        execute store result score @s rc.hp run data get entity @s Health 10
        data modify storage rotcap:tmp pos set from entity @s Pos
        execute store result score @s rc.px run data get storage rotcap:tmp pos[0] 100
        execute store result score @s rc.pz run data get storage rotcap:tmp pos[2] 100
        function {NS}:time
        execute if score #day rc.tmp matches 0 run tag @s add rc.nightborn
        """)
    p.fn("spawn", "A Rotcap matching the nearest Glum rises four blocks in front of you.",
         f"execute at @s rotated ~ 0 positioned ^ ^ ^4 rotated ~180 0 run function {NS}:summon")
    p.fn("spawn_kind", 'Macro. Usage: /function rotcap:spawn_kind {kind:"capling"}',
         f"$execute at @s rotated ~ 0 positioned ^ ^ ^4 rotated ~180 0 run function {NS}:summon/$(kind)")
    p.fn("ambush", "The Rotcap matching the nearest Glum rises at the edge of his clearing.", [
        "scoreboard players set #want rc.tmp 1"]
        + [f"execute as @e[{GLUM},distance=..64,sort=nearest,limit=1] if score @s gl.stage matches {k.stage} "
           f"run scoreboard players set #want rc.tmp {k.number}" for k in kinds.values()]
        + [f"function {NS}:ambush/start"])
    p.fn("ambush_kind", 'Macro. Usage: /function rotcap:ambush_kind {kind:"shelfback"}',
         f"$function {NS}:ambush/$(kind)")
    p.fn("ambush/start", "#want = the kind", f"""
        execute unless entity @e[{GLUM},distance=..64] run return run tellraw @s {{text:"[rotcap] No Glum within 64 blocks.",color:"red"}}
        scoreboard players set #tries rc.tmp 24
        scoreboard players set #found rc.tmp 0
        execute as @e[{GLUM},distance=..64,sort=nearest,limit=1] at @s run function {NS}:ambush/try
        execute if score #found rc.tmp matches 0 run tellraw @s {{text:"[rotcap] Found no open spot, try again.",color:"red"}}
        """)
    p.fn("ambush/try", "as Glum: a random direction and distance", f"""
        execute store result storage {NS}:tmp ambush.a int 1 run random value 0..359
        execute store result storage {NS}:tmp ambush.d int 1 run random value 13..18
        function {NS}:ambush/pick with storage {NS}:tmp ambush
        scoreboard players remove #tries rc.tmp 1
        execute if score #found rc.tmp matches 0 if score #tries rc.tmp matches 1.. run function {NS}:ambush/try
        """)
    p.fn("ambush/pick", "Macro.",
         f"$execute positioned ~ ~ ~ rotated $(a) 0 positioned ^ ^ ^$(d) align xyz positioned ~0.5 ~6 ~0.5 facing entity @s feet rotated ~ 0 run function {NS}:ambush/down")
    p.fn("ambush/down", "walk down to open ground with room to stand", [
        f"execute if score #want rc.tmp matches {k.number} if function {NS}:type/{key}/stand run return run function {NS}:ambush/here/{key}"
        for key, k in kinds.items()] + [
        f"execute positioned ~ ~-1 ~ if entity @s[distance=..32] run function {NS}:ambush/down"])
    for key in kinds:
        p.fn(f"ambush/here/{key}", "", f"""
            scoreboard players set #found rc.tmp 1
            function {NS}:summon/{key}
            """)

    # ------------------------------------------------------------ minions, for abilities to come
    p.fn("minion", 'Macro, as a Rotcap, where the minion should rise: /function rotcap:minion {kind:"sporeling"}',
         f"$return run function {NS}:minion/$(kind)")
    p.fn("minion/allowed", "1 if this Rotcap may raise another", f"""
        execute unless entity @s[tag=rc.mob] run return fail
        execute store result score #alive rc.tmp if entity @e[{ROOT}]
        execute if score #alive rc.tmp >= #max_alive rc.cfg run return fail
        scoreboard players operation #parent rc.tmp = @s rc.id
        scoreboard players set #own rc.tmp 0
        execute as @e[{ROOT}] if score @s rc.parent = #parent rc.tmp run scoreboard players add #own rc.tmp 1
        execute if score #own rc.tmp >= #max_minions rc.cfg run return fail
        return 1
        """)
    p.fn("minion/claim", "As the new minion.", """
        scoreboard players operation @s rc.parent = #parent rc.tmp
        tag @s add rc.minion
        tag @s remove rc.fresh
        """)

    # ------------------------------------------------------------ commands
    p.fn("dispel", "Every loaded Rotcap collapses.", f"kill @e[{ROOT}]")
    p.fn("tune", 'Macro. Usage: /function rotcap:tune {key:"damage_capling",value:10}', f"""
        $data modify storage {NS}:config $(key) set value $(value)
        function {NS}:config/sync
        """)
    kinds_list = ", ".join(kinds)
    p.fn("help", "", [f'tellraw @s {{text:"/function rotcap:{c}",color:"aqua",extra:[{{text:"  {d}",color:"white"}}]}}'
                      for c, d in (("spawn", "the one matching Glum's stage rises in front of you"),
                                   ("ambush", "the one matching Glum's stage rises at the edge of his clearing"),
                                   ('spawn_kind {kind:\\"capling\\"}', "a chosen one in front of you"),
                                   ('ambush_kind {kind:\\"capling\\"}', "a chosen one at the edge of the clearing"),
                                   ("dispel", "all Rotcaps collapse"),
                                   ('tune {key:\\"damage_capling\\",value:10}', "health_*, damage_*, speed, cooldown, dawn, night_* (night raids)"),
                                   ("uninstall", "remove everything"))]
         + [f'tellraw @s {{text:"kinds: {kinds_list}",color:"gray"}}'])
    p.fn("uninstall", "Removes loaded Rotcaps, objectives and storage.", "\n".join([
        f"data modify storage {NS}:config installed set value 0b",
        f"schedule clear {NS}:night/loop",
        f"execute as @e[{ROOT}] at @s run function {NS}:bait/remove",
        f"kill @e[{PART}]",
        f"function {NS}:bait/clear",
        f"data remove storage {NS}:tmp cue",
        *[f"scoreboard objectives remove rc.{o}" for o in OBJECTIVES],
        *[f"data remove storage {NS}:config {k}" for k in [*keys, "replaced", "installed"]],
        'tellraw @s {text:"[rotcap] Removed. Now run: /datapack disable \\"file/SVMC_Rotcap1.zip\\"",color:"gold"}']))
