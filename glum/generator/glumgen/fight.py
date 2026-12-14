"""Glum fights back: a slow melee sweep against anything tagged `gl.foe` that comes close.

Each blow does a little damage, sets the target alight and throws it back. All four numbers
(damage, burn time, knockback distance, reach) grow with his stage. Rotcaps carry the tag;
other packs can give it to their own mobs. Players are never targets.

The blow is one animation (expression "attack"); it lands IMPACT ticks in.
"""
from . import config as C
from .pack import NS

FOE = "tag=gl.foe,type=!minecraft:player"
FIGHTER = "type=minecraft:item_display,tag=gl.fighter,limit=1"
IMPACT = 12            # ticks into the strike when the blow lands
LENGTH = 24            # the whole strike
STAGGER = 14           # ticks a struck mob cannot walk, so that the knockback carries it
CHARGE = 50            # ticks it then runs faster, so that it is back before the next blow
LIFT = 0.45            # upward part of the push: enough to clear a one-block step


def sound(name, volume=1.0, pitch=1.0):
    return f"playsound minecraft:{name} ambient @a ~ ~ ~ {volume} {pitch}"


def generate(p, sequence):
    """sequence: play.sequence, to register the strike as gl.seq 6"""
    p.fn("fight/sense", "every 4 ticks while he is free: is anything to fight in reach?", f"""
        # gl.swing = game time from which he may strike again
        execute store result score #now gl.tmp run time query gametime
        execute if score @s gl.swing > #now gl.tmp run return 0
        execute if score #attack gl.cfg matches 0 run return 0
        execute if score @s gl.out matches 1 run return 0
        """ + "".join(f"execute if score @s gl.stage matches {s} run function {NS}:fight/look{s} with storage glum:config\n        "
                      for s in C.STAGES))
    for s in C.STAGES:
        p.fn(f"fight/look{s}", f"Macro. {C.STAGE_NAMES[s]}: turn on the nearest foe in reach.",
             f"$execute facing entity @e[{FOE},distance=..$(reach_a_{s}),sort=nearest,limit=1] feet rotated ~ 0 "
             f"run function {NS}:fight/start")
    p.fn("fight/start", "As Glum, context rotation = towards the foe: begin the strike.", f"""
        function {NS}:fight/face
        scoreboard players set @s gl.seq 6
        scoreboard players set @s gl.st 0
        scoreboard players set @s gl.hold 0
        execute store result score @s gl.seen run time query gametime
        execute store result score @s gl.swing run time query gametime
        """ + "".join(f"execute if score @s gl.stage matches {s} run scoreboard players operation @s gl.swing += #atk_wait_{s} gl.cfg\n        "
                      for s in C.STAGES) + f"""# the senses look every 4 ticks: aim a little early so the rhythm comes out right
        scoreboard players remove @s gl.swing 2
        function {NS}:anim/play/attack
        {sound("entity.blaze.ambient", 0.7, 0.6)}
        """)
    p.fn("fight/face", "turn at once to the context rotation", f"""
        rotate @s ~ 0
        execute store result score @s gl.yaw run data get entity @s Rotation[0] 10
        execute if score @s gl.yaw matches 1800.. run scoreboard players remove @s gl.yaw 3600
        execute if score @s gl.yaw matches ..-1801 run scoreboard players add @s gl.yaw 3600
        function {NS}:turn/keep
        execute rotated as @s on passengers unless entity @s[tag=gl.orbit] run rotate @s ~ 0
        """)
    sequence(p, "attack", "striking", {
        1: [sound("entity.player.attack.sweep", 0.8, 0.5)],
        IMPACT: [f"function {NS}:fight/impact"],
        LENGTH: ["scoreboard players set @s gl.seq 0", f"function {NS}:mind/decide"],
    })
    p.fn("fight/impact", "the blow: everything still within reach is hit", f"""
        tag @s add gl.fighter
        execute store result score #gx gl.tmp run data get entity @s Pos[0] 1000
        execute store result score #gz gl.tmp run data get entity @s Pos[2] 1000
        """ + "".join(f"execute if score @s gl.stage matches {s} run function {NS}:fight/sweep{s} with storage glum:config\n        "
                      for s in C.STAGES) + f"""tag @s remove gl.fighter
        {sound("item.firecharge.use", 1.0, 0.7)}
        """)
    for s in C.STAGES:
        p.fn(f"fight/sweep{s}", f"Macro. {C.STAGE_NAMES[s]}: reach plus a little, for a target stepping back.",
             f"$execute as @e[{FOE},distance=..$(reach_b_{s})] at @s run function {NS}:fight/hit{s}")
        p.fn(f"fight/hit{s}", f"As a foe struck by a {C.STAGE_NAMES[s]}.", f"""
            execute store result storage glum:tmp hit.damage int 1 run scoreboard players get #atk_damage_{s} gl.cfg
            scoreboard players operation #burn gl.tmp = #atk_burn_{s} gl.cfg
            scoreboard players operation #push gl.tmp = #atk_knock_{s} gl.cfg
            function {NS}:fight/struck
            """)
    p.fn("fight/struck", "As the foe, at it: damage, fire, knockback.", f"""
        scoreboard players add @e[{FIGHTER}] gl.hits 1
        particle minecraft:flame ~ ~1 ~ 0.3 0.5 0.3 0.08 24
        particle minecraft:lava ~ ~1 ~ 0.2 0.3 0.2 0 4
        {sound("entity.blaze.shoot", 0.8, 0.7)}
        # which way is away from him
        tag @s add gl.struck
        execute at @e[{FIGHTER}] facing entity @e[tag=gl.struck,limit=1] feet rotated ~ 0 positioned ^ ^ ^1 summon minecraft:marker run function {NS}:fight/aim
        tag @s remove gl.struck
        function {NS}:fight/damage with storage glum:tmp hit
        # burning: Fire counts in ticks
        execute store result entity @s Fire short 20 run scoreboard players get #burn gl.tmp
        function {NS}:fight/push
        """)
    p.fn("fight/aim", "As a marker one block from Glum towards the foe.", """
        execute store result score #vx gl.tmp run data get entity @s Pos[0] 1000
        execute store result score #vz gl.tmp run data get entity @s Pos[2] 1000
        scoreboard players operation #vx gl.tmp -= #gx gl.tmp
        scoreboard players operation #vz gl.tmp -= #gz gl.tmp
        kill @s
        """)
    p.fn("fight/damage", "Macro. Exact damage: through armour, and even just after a burn tick.", f"$damage @s $(damage) {NS}:blow")
    # his own damage type, so that burning does not eat part of the next blow
    p.json(f"data/{NS}/damage_type/blow.json", {"message_id": "onFire", "exhaustion": 0.0, "scaling": "never"})
    for tag in ("bypasses_cooldown", "bypasses_armor", "no_knockback"):
        p.json(f"data/minecraft/tags/damage_type/{tag}.json", {"values": [f"{NS}:blow"]})
    p.fn("fight/push", """
        Throw it back about #push tenths of a block: a hop away from him, and no walking until
        it lands.""", f"""
        scoreboard players operation #vx gl.tmp *= #push gl.tmp
        scoreboard players operation #vz gl.tmp *= #push gl.tmp
        scoreboard players operation #vx gl.tmp *= #knock_scale gl.cfg
        scoreboard players operation #vz gl.tmp *= #knock_scale gl.cfg
        scoreboard players operation #vx gl.tmp /= #10000 gl.tmp
        scoreboard players operation #vz gl.tmp /= #10000 gl.tmp
        data modify entity @s Motion set value [0.0d,{LIFT}d,0.0d]
        execute store result entity @s Motion[0] double 0.001 run scoreboard players get #vx gl.tmp
        execute store result entity @s Motion[2] double 0.001 run scoreboard players get #vz gl.tmp
        attribute @s minecraft:movement_speed modifier remove glum:charge
        attribute @s minecraft:movement_speed modifier add glum:stagger -1 add_multiplied_total
        scoreboard players set @s gl.stagger {STAGGER}
        tag @s add gl.stagger
        """)
    p.fn("fight/recover", "As a struck mob, every tick: stagger, then charge back, then normal.", f"""
        scoreboard players remove @s gl.stagger 1
        execute if score @s gl.stagger matches 0 run attribute @s minecraft:movement_speed modifier add glum:charge 0.55 add_multiplied_total
        execute if score @s gl.stagger matches 0 run attribute @s minecraft:movement_speed modifier remove glum:stagger
        execute if score @s gl.stagger matches {-CHARGE + 1}.. run return 0
        attribute @s minecraft:movement_speed modifier remove glum:charge
        tag @s remove gl.stagger
        """)
