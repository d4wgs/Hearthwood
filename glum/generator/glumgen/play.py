"""Behaviour: what he decides to show, feeding, and the timed sequences (meal, refusal,
stage up, stage down, waking).

gl.seq: 0 none, 1 meal, 2 refusal, 3 rising, 4 falling, 5 waking. gl.st counts its ticks.
"""
from . import config as C
from . import model
from . import quat as Q
from .anim import transformation
from .pack import NS, floats, num

PROP = "type=minecraft:item_display,tag=gl.prop,distance=..24"
HELD = "type=minecraft:item,tag=gl.held,distance=..24"
BALL = "type=minecraft:block_display,tag=gl.ball,distance=..2"
CUR = "type=minecraft:item_display,tag=gl.cur,limit=1"
PLAYERS = "gamemode=!spectator"
BITES = (19, 31, 43)
MEAL_END = 50


def sound(name, volume=1.0, pitch=1.0):
    return f"playsound minecraft:{name} ambient @a ~ ~ ~ {volume} {pitch}"


def mine(selector, command):
    """run `command` as this Glum's own helper entity, keeping his position and facing"""
    return f"execute as @e[{selector}] if score @s gl.id = #id gl.tmp run {command}"


def per_stage(command):
    """command(stage, anatomy) -> text, one line for each stage"""
    return [f"execute if score @s gl.stage matches {s} run {command(s, model.anatomy(s))}" for s in C.STAGES]


def prop_scale(stage, factor=1.0):
    k = C.BUILD["item_scale"][stage] * factor
    return "transformation:{translation:[0f,0f,0f],left_rotation:[0f,0f,0f,1f],scale:%s,right_rotation:[0f,0f,0f,1f]}" % floats((k, k, k))


def prop_summon(stage, offset):
    return (f"summon minecraft:item_display {offset} {{Tags:[\"gl.prop\",\"gl.fresh\"],billboard:\"vertical\",item_display:\"none\","
            f"teleport_duration:5,brightness:{{sky:15,block:15}},{prop_scale(stage)}}}")


LOG_TURN = Q.mul(Q.ry(28), Q.rz(90))      # lying across his face, one ringed end toward the viewer


def log_scale(stage, factor=1.0):
    """a block item stretched along its own axis, then laid on its side"""
    k = C.BUILD["item_scale"][stage] * factor
    return "transformation:{translation:[0f,0f,0f],left_rotation:%s,scale:%s,right_rotation:[0f,0f,0f,1f]}" % (
        floats(LOG_TURN), floats((k * 0.46, k * 1.15, k * 0.46)))


# ------------------------------------------------------------ ember ball
BALL_TURNS = (Q.IDENTITY, Q.ry(45), Q.rx(45), Q.rz(45))


def ball_radius(stage):
    return model.anatomy(stage)["half"] * 1.15 + 0.08


def ball_transform(stage, n, factor):
    side = ball_radius(stage) * factor * (1.25 if n == 0 else 1.15)
    part = ("", "", "", (0.0, model.heart(stage), 0.0), (side,) * 3, BALL_TURNS[n], Q.IDENTITY)
    t, q, s, r = transformation(part)
    return "{translation:%s,left_rotation:%s,scale:%s,right_rotation:%s}" % (floats(t), floats(q), floats(s), floats(r))


def generate_balls(p):
    for stage in C.STAGES:
        summon = []
        for n in range(4):
            summon.append(f'summon minecraft:block_display ~ ~ ~ {{Tags:["gl.ball","gl.fresh","gl.b{n}"],'
                          f'block_state:{{id:"minecraft:shroomlight"}},brightness:{{sky:15,block:15}},width:10f,height:10f,'
                          f'transformation:{ball_transform(stage, n, 0.0)}}}')
        summon.append(f"scoreboard players operation @e[{BALL},tag=gl.fresh] gl.id = @s gl.id")
        summon.append(f"tag @e[{BALL}] remove gl.fresh")
        p.fn(f"ball/summon{stage}", "four crossed cubes that read as a ball of embers", summon)
    for name, factor, blocks, ticks in (("grow", 1.0, "shroomlight", 10), ("p1", 1.30, "ochre_froglight", 4),
                                        ("p2", 1.55, "ochre_froglight", 4), ("p3", 1.85, "ochre_froglight", 4),
                                        ("back", 1.0, "shroomlight", 4), ("brace", 0.6, "ochre_froglight", 3)):
        for stage in C.STAGES:
            p.fn(f"ball/{name}{stage}", f"ember ball: {name}", [
                mine(f"{BALL},tag=gl.b{n}",
                     'data merge entity @s {block_state:{id:"minecraft:%s"},start_interpolation:0,interpolation_duration:%d,transformation:%s}'
                     % (blocks, ticks, ball_transform(stage, n, factor))) for n in range(4)])
        p.fn(f"ball/{name}", f"ember ball: {name}",
             [f"scoreboard players operation #id gl.tmp = @s gl.id"]
             + [f"execute if score @s gl.stage matches {s} run function {NS}:ball/{name}{s}" for s in C.STAGES])


def generate(p):
    generate_balls(p)
    generate_mind(p)
    generate_feeding(p)
    generate_sequences(p)


# ------------------------------------------------------------ mind
def generate_mind(p):
    p.fn("mind/think", "every 5 ticks while watched", f"""
        execute unless score @s gl.anim matches 1 run return 0
        execute if score @s gl.hold matches 1.. run scoreboard players remove @s gl.hold 5
        execute if score @s gl.demo matches 1.. run scoreboard players remove @s gl.demo 5
        function {NS}:mind/decide
        """)
    p.fn("mind/decide", "pick the expression: tour > forced > waking > reaction > asleep > food > fuel", f"""
        execute unless score @s gl.seq matches 0 run return 0
        execute if score @s gl.out matches 1 run return run function {NS}:mind/out
        execute if score @s gl.demo matches 1.. run return run function {NS}:mind/tour
        function {NS}:mind/look with storage glum:config
        execute if score @s gl.force matches 0.. run return run function {NS}:mind/forced
        execute if score @s gl.expr matches 6 if score #awake gl.tmp matches 1 run return run function {NS}:seq/wake/start
        execute if score #close gl.tmp matches 1 if score @s gl.near matches 0 run function {NS}:mind/arrive
        scoreboard players operation @s gl.near = #close gl.tmp
        function {NS}:mind/want
        function {NS}:mind/apply
        """)
    p.fn("mind/look", "Macro. Who is around, and are they holding food?", f"""
        scoreboard players set #close gl.tmp 0
        scoreboard players set #awake gl.tmp 0
        scoreboard players set #food gl.tmp 0
        $execute if entity @a[distance=..$(sleep_range),{PLAYERS}] run function {NS}:mind/seen
        $execute if entity @a[distance=..$(curious_range),{PLAYERS}] run scoreboard players set #close gl.tmp 1
        $execute as @a[distance=..$(curious_range),{PLAYERS}] if items entity @s weapon.* #{NS}:food/any run scoreboard players set #food gl.tmp 1
        """)
    p.fn("mind/seen", "someone is within sleep range", """
        scoreboard players set #awake gl.tmp 1
        execute store result score @s gl.seen run time query gametime
        """)
    p.fn("mind/arrive", "someone just walked up", f"""
        execute if score @s gl.hold matches 1.. unless score @s gl.hexpr matches 3 run return 0
        scoreboard players operation @s gl.hold = #curious_t gl.cfg
        scoreboard players set @s gl.hexpr 3
        {sound("entity.allay.ambient_with_item", 0.7, 0.8)}
        """)
    p.fn("mind/out", "his flame is out: nothing else shows", f"""
        scoreboard players set @s gl.near 0
        scoreboard players set #want gl.tmp 11
        function {NS}:mind/apply
        """)
    p.fn("mind/want", "#want = expression id", f"""
        execute if score @s gl.out matches 1 run return run scoreboard players set #want gl.tmp 11
        execute if score @s gl.hold matches 1.. run return run scoreboard players operation #want gl.tmp = @s gl.hexpr
        execute store result score #alone gl.tmp run time query gametime
        scoreboard players operation #alone gl.tmp -= @s gl.seen
        scoreboard players operation #need gl.tmp = #sleep_after_s gl.cfg
        scoreboard players operation #need gl.tmp *= #20 gl.tmp
        execute if score #awake gl.tmp matches 0 if score #alone gl.tmp >= #need gl.tmp run return run scoreboard players set #want gl.tmp 6
        execute if score #food gl.tmp matches 1 run return run scoreboard players set #want gl.tmp 3
        function {NS}:hunger/percent
        scoreboard players set #want gl.tmp 0
        execute if score #pct gl.tmp < #hungry_pct gl.cfg run scoreboard players set #want gl.tmp 2
        execute if score #pct gl.tmp > #happy_pct gl.cfg run scoreboard players set #want gl.tmp 1
        """)
    names = {0: "idle", 1: "content", 2: "hungry", 3: "curious", 4: "happy", 6: "sleeping", 10: "joy", 11: "gutter"}
    p.fn("mind/apply", "cross-fade if the wanted expression is not already showing",
         ["execute if score @s gl.expr = #want gl.tmp run return 0"]
         + [f"execute if score #want gl.tmp matches {i} run function {NS}:anim/play/{n}" for i, n in names.items()])
    p.fn("mind/forced", "/function glum:set_mood", f"""
        execute if score @s gl.force matches 5 run return run function {NS}:seq/meal/pretend
        scoreboard players operation #want gl.tmp = @s gl.force
        function {NS}:mind/apply
        """)
    p.fn("mind/tour", "/function glum:expressions: idle, hungry, curious, happy, eating, sleeping; 4 s each", f"""
        execute if score @s gl.demo matches 156..160 run return run function {NS}:seq/meal/pretend
        execute if score @s gl.demo matches 81..160 run return 0
        execute if score @s gl.demo matches 401.. run scoreboard players set #want gl.tmp 0
        execute if score @s gl.demo matches 321..400 run scoreboard players set #want gl.tmp 2
        execute if score @s gl.demo matches 241..320 run scoreboard players set #want gl.tmp 3
        execute if score @s gl.demo matches 161..240 run scoreboard players set #want gl.tmp 4
        execute if score @s gl.demo matches 1..80 run scoreboard players set #want gl.tmp 6
        function {NS}:mind/apply
        """)
    p.fn("mind/far", "nobody watching: keep the readable mood score right, leave the pose alone", f"""
        execute unless score @s gl.seq matches 0 run return 0
        scoreboard players set #awake gl.tmp 0
        scoreboard players set #food gl.tmp 0
        scoreboard players set @s gl.hold 0
        scoreboard players set @s gl.near 0
        function {NS}:mind/want
        execute if score #want gl.tmp matches 0 run scoreboard players set @s gl.mood 2
        execute if score #want gl.tmp matches 1 run scoreboard players set @s gl.mood 3
        execute if score #want gl.tmp matches 2 run scoreboard players set @s gl.mood 1
        execute if score #want gl.tmp matches 6 run scoreboard players set @s gl.mood 0
        execute if score #want gl.tmp matches 11 run scoreboard players set @s gl.mood 1
        """)


# ------------------------------------------------------------ feeding
def generate_feeding(p):
    p.fn("feed/sense", "look for items inside this stage's reach", [
        f"execute if score @s gl.stage matches {s} run function {NS}:feed/scan{s} with storage glum:config" for s in C.STAGES])
    for s in C.STAGES:
        sel = f"type=minecraft:item,distance=..$(reach_m_{s}),tag=!gl.spat,tag=!gl.held"
        p.fn(f"feed/scan{s}", f"Macro. At most 4 items looked at, one acted on. {C.STAGE_NAMES[s]}.", f"""
            $execute positioned ~ ~0.5 ~ unless entity @e[{sel}] run return 0
            tag @s add gl.cur
            scoreboard players set #busy gl.tmp 0
            $execute positioned ~ ~0.5 ~ as @e[{sel},sort=nearest,limit=4] at @s run function {NS}:feed/consider
            tag @s remove gl.cur
            """)
    p.fn("feed/consider", "As an item in reach (the Glum is tagged gl.cur).", f"""
        execute if score #busy gl.tmp matches 1 run return 0
        # block drops and death drops have no thrower: leave them alone for good
        execute if score #thrown_only gl.cfg matches 1 unless data entity @s Thrower run return run tag @s add gl.spat
        scoreboard players set #busy gl.tmp 1
        function {NS}:feed/value
        # while he is out only food does anything
        execute if score #isfood gl.tmp matches 0 if score @e[{CUR}] gl.out matches 1 run return run scoreboard players set #busy gl.tmp 0
        execute if score #isfood gl.tmp matches 1 run return run function {NS}:feed/eat
        function {NS}:feed/refuse
        """)
    value = ["scoreboard players set #isfood gl.tmp 0", "scoreboard players set #fav gl.tmp 0",
             f"execute if items entity @s contents #{NS}:favorite run scoreboard players set #fav gl.tmp 1"]
    value += [f"execute if items entity @s contents #{NS}:food/{k} run return run function {NS}:feed/value/{k}" for k in C.FOODS]
    p.fn("feed/value", "#isfood, what one of it gives (#unit food, #uxp, #uhp), #fav = favorite", value)
    for k in C.FOODS:
        p.fn(f"feed/value/{k}", "", ["scoreboard players set #isfood gl.tmp 1"] + [
            f"scoreboard players operation #{to} gl.tmp = #{key}_{k} gl.cfg"
            for to, key in (("unit", "food"), ("uxp", "xp"), ("uhp", "hp"))])

    eat = [
        "execute store result score #have gl.tmp run data get entity @s Item.count",
        "scoreboard players operation #take gl.tmp = #have gl.tmp",
        "execute if score #take gl.tmp > #meal_cap gl.cfg run scoreboard players operation #take gl.tmp = #meal_cap gl.cfg",
        "scoreboard players operation #value gl.tmp = #unit gl.tmp",
        "scoreboard players operation #value gl.tmp *= #take gl.tmp",
        "scoreboard players operation #xp gl.tmp = #uxp gl.tmp",
        "scoreboard players operation #xp gl.tmp *= #take gl.tmp",
        "scoreboard players operation #heal gl.tmp = #uhp gl.tmp",
        "scoreboard players operation #heal gl.tmp *= #take gl.tmp",
        "data modify storage glum:hook feed set value {}",
        "data modify storage glum:hook feed.item set from entity @s Item",
        "execute store result storage glum:hook feed.item.count int 1 run scoreboard players get #take gl.tmp",
        "data modify storage glum:hook feed.feeder set from entity @s Thrower",
        "execute on origin run tag @s add gl.feeder",
        "# a stand-in that flies to his face; the real items are consumed now",
    ]
    eat += [f"execute if score @e[{CUR}] gl.stage matches {s} run {prop_summon(s, '~ ~0.25 ~')}" for s in C.STAGES]
    eat += [
        "data modify entity @e[type=minecraft:item_display,tag=gl.fresh,distance=..2,limit=1] item set from storage glum:hook feed.item",
        f"scoreboard players operation @e[type=minecraft:item_display,tag=gl.fresh,distance=..2] gl.id = @e[{CUR}] gl.id",
        f"execute if items entity @s contents #{NS}:logs as @e[{CUR}] at @s run function {NS}:seq/meal/lay_log",
        "tag @e[type=minecraft:item_display,tag=gl.fresh,distance=..2] remove gl.fresh",
        "scoreboard players operation #have gl.tmp -= #take gl.tmp",
        "execute if score #have gl.tmp matches 1.. store result entity @s Item.count int 1 run scoreboard players get #have gl.tmp",
        "execute if score #have gl.tmp matches ..0 run kill @s",
        f"execute as @e[{CUR}] at @s run function {NS}:feed/credit",
    ]
    p.fn("feed/eat", "As a food item in reach. Takes up to meal_cap from the stack.", eat)
    p.fn("feed/credit", "As the Glum: food, experience and health, then the meal.", f"""
        execute if score @s gl.out matches 1 run function {NS}:health/relight
        execute store result storage glum:hook feed.id int 1 run scoreboard players get @s gl.id
        execute store result storage glum:hook feed.value int 1 run scoreboard players get #value gl.tmp
        execute store result storage glum:hook feed.unit int 1 run scoreboard players get #unit gl.tmp
        execute store result storage glum:hook feed.xp int 1 run scoreboard players get #xp gl.tmp
        execute store result storage glum:hook feed.health int 1 run scoreboard players get #heal gl.tmp
        scoreboard players operation #value gl.hook = #value gl.tmp
        scoreboard players operation @s gl.fuel += #value gl.tmp
        scoreboard players add @s gl.meals 1
        function {NS}:hunger/cap
        scoreboard players operation #grow gl.tmp = #xp gl.tmp
        execute if score #fast gl.cfg matches 1 run scoreboard players operation #grow gl.tmp *= #fast_growth gl.cfg
        scoreboard players operation @s gl.growth += #grow gl.tmp
        scoreboard players set @s gl.zero -1
        scoreboard players operation @s gl.fav = #fav gl.tmp
        scoreboard players set @s gl.hold 0
        scoreboard players set @s gl.seq 1
        scoreboard players set @s gl.st 0
        function {NS}:health/eat
        function #{NS}:on_feed
        tag @a[tag=gl.feeder] remove gl.feeder
        """)

    p.fn("feed/refuse", "As a non-food item in reach: hold it, then spit it back. It is never destroyed.", f"""
        tag @s add gl.held
        scoreboard players operation @s gl.id = @e[{CUR}] gl.id
        data merge entity @s {{NoGravity:1b,PickupDelay:32767s,Motion:[0d,0d,0d]}}
        data modify storage glum:hook reject set value {{}}
        data modify storage glum:hook reject.item set from entity @s Item
        data modify storage glum:hook reject.thrower set from entity @s Thrower
        execute on origin run tag @s add gl.thrower
        execute as @e[{CUR}] at @s run function {NS}:feed/refused
        """)
    p.fn("feed/refused", "As the Glum.", f"""
        execute store result storage glum:hook reject.id int 1 run scoreboard players get @s gl.id
        scoreboard players set @s gl.hold 0
        scoreboard players set @s gl.seq 2
        scoreboard players set @s gl.st 0
        function #{NS}:on_reject
        tag @a[tag=gl.thrower] remove gl.thrower
        """)
    p.fn("feed/release", "As a held item: give it back its physics.", """
        data merge entity @s {NoGravity:0b,PickupDelay:10s}
        tag @s add gl.spat
        tag @s remove gl.held
        """)
    p.fn("feed/spit", "As the held item, at the Glum: throw it back toward the thrower.", f"""
        function {NS}:feed/release
        # long enough for the spit to be seen before anyone can catch it
        data modify entity @s PickupDelay set value 25s
        execute on origin run tag @s add gl.aim
        tag @a[tag=gl.aim,distance=32..] remove gl.aim
        execute unless entity @a[tag=gl.aim] run summon minecraft:marker ^ ^ ^3 {{Tags:["gl.aim"]}}
        execute store result score #dx gl.tmp run data get entity @e[tag=gl.aim,limit=1] Pos[0] 100
        execute store result score #dz gl.tmp run data get entity @e[tag=gl.aim,limit=1] Pos[2] 100
        execute store result score #ix gl.tmp run data get entity @s Pos[0] 100
        execute store result score #iz gl.tmp run data get entity @s Pos[2] 100
        scoreboard players operation #dx gl.tmp -= #ix gl.tmp
        scoreboard players operation #dz gl.tmp -= #iz gl.tmp
        execute if score #dx gl.tmp matches 700.. run scoreboard players set #dx gl.tmp 700
        execute if score #dx gl.tmp matches ..-700 run scoreboard players set #dx gl.tmp -700
        execute if score #dz gl.tmp matches 700.. run scoreboard players set #dz gl.tmp 700
        execute if score #dz gl.tmp matches ..-700 run scoreboard players set #dz gl.tmp -700
        data modify entity @s Motion set value [0.0d,0.38d,0.0d]
        execute store result entity @s Motion[0] double 0.00078 run scoreboard players get #dx gl.tmp
        execute store result entity @s Motion[2] double 0.00078 run scoreboard players get #dz gl.tmp
        tag @a[tag=gl.aim] remove gl.aim
        kill @e[type=minecraft:marker,tag=gl.aim]
        """)


# ------------------------------------------------------------ sequences
def sequence(p, name, doc, steps):
    """steps: {tick: [lines]} -> seq/<name>/run plus one function per busy tick"""
    for tick, lines in steps.items():
        p.fn(f"seq/{name}/t{tick}", f"{doc}, tick {tick}", lines)
    p.fn(f"seq/{name}/run", doc,
         p.tree(f"seq/{name}/at", "@s gl.st", [(t, f"function {NS}:seq/{name}/t{t}") for t in sorted(steps)], doc))


def generate_sequences(p):
    p.fn("seq/tick", "advance whatever is running", ["scoreboard players add @s gl.st 1"] + [
        f"execute if score @s gl.seq matches {i} run function {NS}:seq/{n}/run"
        for i, n in enumerate(("meal", "refusal", "rise", "fall", "wake", "attack"), 1)])
    find = "scoreboard players operation #id gl.tmp = @s gl.id"

    # ---- meal
    def fly(y, z):
        return [find] + per_stage(lambda s, a: mine(PROP, f"tp @s ^ ^{num(y(a))} ^{num(z(s, a))}"))

    meal = {
        1: fly(lambda a: a["top"] * 1.05, lambda s, a: a["face"] + 0.25 + 0.1 * s) + [sound("entity.item.pickup", 0.8, 0.7)],
        6: fly(lambda a: a["top"] * 1.12, lambda s, a: a["face"] * 0.5) + [sound("item.firecharge.use", 0.35, 1.7)],
        11: fly(lambda a: a["mouth"] - 0.055 * a["top"], lambda s, a: a["face"] + C.BUILD["item_scale"][s] * 0.45)
        + [f"function {NS}:anim/play/eating"],
        MEAL_END: [f"function {NS}:seq/meal/done"],
    }
    for n, tick in enumerate(BITES):
        left = (0.72, 0.45, 0.0)[n]
        meal[tick] = ([find]
                      + per_stage(lambda s, a: mine(PROP + ",tag=!gl.log", "data merge entity @s {start_interpolation:0,interpolation_duration:3,%s}" % prop_scale(s, left)))
                      + per_stage(lambda s, a: mine(PROP + ",tag=gl.log", "data merge entity @s {start_interpolation:0,interpolation_duration:3,%s}" % log_scale(s, left)))
                      + [f"execute as @e[{PROP}] if score @s gl.id = #id gl.tmp at @s run function {NS}:seq/meal/crumbs with entity @s item",
                         sound("entity.generic.eat", 1.0, (0.7, 0.85, 1.0)[n]), sound("block.campfire.crackle", 1.0, 1.3)])
    sequence(p, "meal", "eating", meal)
    p.fn("seq/meal/crumbs", "Macro (the eaten item's id).",
         '$particle minecraft:item{item:"$(id)"} ~ ~ ~ 0.15 0.1 0.15 0.08 8')
    p.fn("seq/meal/done", "swallowed", [
        find, mine(PROP, "kill @s"), "scoreboard players set @s gl.seq 0",
        f"execute if score @s gl.fav matches 0 run function {NS}:seq/meal/happy",
        f"execute if score @s gl.fav matches 1 run function {NS}:seq/meal/joy",
        f"function {NS}:mind/decide"])
    p.fn("seq/meal/happy", "reaction", f"""
        scoreboard players operation @s gl.hold = #happy_t gl.cfg
        scoreboard players set @s gl.hexpr 4
        {sound("entity.allay.item_taken", 1.0, 0.9)}
        """)
    p.fn("seq/meal/joy", "favorite food", f"""
        scoreboard players operation @s gl.hold = #joy_t gl.cfg
        scoreboard players set @s gl.hexpr 10
        {sound("entity.allay.item_given", 1.0, 1.2)}
        {sound("entity.player.levelup", 0.5, 1.5)}
        """)
    fresh = "type=minecraft:item_display,tag=gl.fresh,distance=..24,limit=1"
    p.fn("seq/meal/lay_log", "As the Glum: hold the new stand-in like a log in his arms.", per_stage(
        lambda s, a: 'data merge entity @e[%s] {billboard:"fixed",%s}' % (fresh, log_scale(s))) + [
        f"rotate @e[{fresh}] ~ 0",
        f"tag @e[{fresh}] add gl.log"])
    pretend = ["# a log that is worth nothing, for set_mood eating and the expression tour"]
    pretend += per_stage(lambda s, a: prop_summon(s, f"^ ^{num(a['top'] * 0.6)} ^{num(a['face'] + 1.4)}"))
    pretend += [
        'data modify entity @e[type=minecraft:item_display,tag=gl.fresh,distance=..16,limit=1] item set value {id:"minecraft:poplar_log",count:1}',
        f"function {NS}:seq/meal/lay_log",
        "scoreboard players operation @e[type=minecraft:item_display,tag=gl.fresh,distance=..16] gl.id = @s gl.id",
        "tag @e[type=minecraft:item_display,tag=gl.fresh,distance=..16] remove gl.fresh",
        "scoreboard players set @s gl.fav -1",
        "scoreboard players set @s gl.seq 1",
        "scoreboard players set @s gl.st 0",
    ]
    p.fn("seq/meal/pretend", "filming meal, no fuel", pretend)

    # ---- refusal
    at_mouth = [find] + per_stage(lambda s, a: mine(HELD, f"tp @s ^ ^{num(max(0.05, a['mouth'] - 0.15))} ^{num(a['face'] + 0.22)}"))

    def puff(kind, spread, speed, count):
        return per_stage(lambda s, a: f"particle {kind} ^ ^{num(a['mouth'] + 0.1)} ^{num(a['face'] + 0.35)} "
                                      f"{num(spread * a['half'])} {num(spread * a['half'])} {num(spread * a['half'])} {num(speed)} {count * s}")

    sequence(p, "refusal", "that is not food", {
        1: at_mouth + [f"function {NS}:anim/play/yuck", sound("entity.fox.sniff", 1.0, 0.6)],
        8: at_mouth,
        16: [f"function {NS}:anim/play/cough", sound("entity.panda.pre_sneeze", 1.0, 0.8)],
        21: puff("minecraft:large_smoke", 0.5, 0.06, 8) + puff("minecraft:campfire_cosy_smoke", 0.3, 0.02, 2)
        + [sound("entity.panda.sneeze", 1.2, 0.75), sound("entity.llama.spit", 1.0, 0.9),
           find, mine(HELD, f"function {NS}:feed/spit")],
        38: ["scoreboard players set @s gl.seq 0", f"function {NS}:mind/decide"],
    })

    # ---- stage up
    def burst_at(kind, spread, speed, count):
        return per_stage(lambda s, a: f"particle {kind} ~ ~{num(model.heart(s))} ~ {num(spread * s)} {num(spread * s)} {num(spread * s)} "
                                      f"{num(speed)} {count * s} force")

    def pulse(n, pitch):
        return [f"function {NS}:ball/p{n}", f"function {NS}:light/flash", sound("block.respawn_anchor.charge", 1.4, pitch)] \
            + burst_at("minecraft:flame", 0.12, 0.05, 8)

    settle_light = [f"function {NS}:light/update"]
    sequence(p, "rise", "growing a stage", {
        1: [f"function {NS}:anim/collapse"] + [f"execute if score @s gl.stage matches {s} run function {NS}:ball/summon{s}" for s in C.STAGES]
        + [sound("block.beacon.activate", 1.2, 0.8), sound("item.firecharge.use", 0.8, 0.6)],
        3: [f"function {NS}:ball/grow"] + burst_at("minecraft:small_flame", 0.35, 0.0, 12),
        13: pulse(1, 0.8), 17: [f"function {NS}:ball/back"] + settle_light,
        23: pulse(2, 1.05), 27: [f"function {NS}:ball/back"] + settle_light,
        33: pulse(3, 1.35), 37: [f"function {NS}:ball/back"],
        40: [f"function {NS}:ball/brace"],
        43: ['particle minecraft:flash{color:[1.0,0.72,0.25,1.0]} ~ ~1 ~ 0 0 0 0 1 force']
        + burst_at("minecraft:flame", 0.1, 0.22, 40) + burst_at("minecraft:lava", 0.25, 0.0, 12)
        + burst_at("minecraft:end_rod", 0.1, 0.14, 12)
        + [find, mine(BALL, "kill @s"), f"function {NS}:stage/apply", f"function {NS}:light/flash",
           sound("entity.generic.explode", 0.5, 1.5), sound("ui.toast.challenge_complete", 1.0, 1.0)],
        45: [f"function {NS}:anim/grow", sound("entity.firework_rocket.twinkle", 1.0, 0.9)],
        58: ["scoreboard players set @s gl.seq 0", f"function {NS}:seq/meal/happy", f"function {NS}:light/update",
             f"function {NS}:mind/decide"],
    })

    # ---- stage down
    smoke = per_stage(lambda s, a: f"particle minecraft:large_smoke ~ ~{num(a['body_top'] * 0.8)} ~ {num(a['half'])} {num(0.2 * s)} {num(a['half'])} 0.04 {18 * s} force")
    sequence(p, "fall", "starving: losing a stage", {
        1: [f"function {NS}:anim/play/gutter", sound("block.fire.extinguish", 1.2, 0.7)] + smoke,
        14: [f"function {NS}:anim/collapse", sound("block.beacon.deactivate", 1.0, 0.7)] + smoke,
        26: [f"function {NS}:stage/apply"] + smoke,
        28: [f"function {NS}:anim/settle"],
        32: [sound("entity.allay.hurt", 1.0, 0.5)],
        40: ["scoreboard players set @s gl.seq 0", f"function {NS}:light/update", f"function {NS}:mind/decide"],
    })
    # ---- waking
    sequence(p, "wake", "waking with a stretch", {
        1: [f"function {NS}:anim/play/stretch", sound("entity.sniffer.scenting", 0.8, 1.3)],
        20: ["scoreboard players set @s gl.mood 4", f"function {NS}:light/update"],
        36: ["scoreboard players set @s gl.seq 0", "scoreboard players operation @s gl.hold = #curious_t gl.cfg",
             "scoreboard players set @s gl.hexpr 3", "scoreboard players set @s gl.near 1", f"function {NS}:mind/decide"],
    })
    p.fn("seq/wake/start", "someone approached a sleeping Glum", """
        scoreboard players set @s gl.seq 5
        scoreboard players set @s gl.st 0
        """)

    # ---- stage changes
    p.fn("grow/need", "#need = growth to leave this stage", [
        f"execute if score @s gl.stage matches {s} run scoreboard players operation #need gl.tmp = #grow_{s} gl.cfg" for s in C.STAGES[:3]])
    p.fn("grow/check", "Grow when fed enough, above grow_min_pct fuel, and not busy.", f"""
        execute unless score @s gl.seq matches 0 run return 0
        execute if score @s gl.stage matches 4 run return 0
        execute if score @s gl.demo matches 1.. run return 0
        execute if score @s gl.hold matches 1.. unless score @s gl.hexpr matches 3 run return 0
        function {NS}:grow/need
        execute if score @s gl.growth < #need gl.tmp run return 0
        function {NS}:hunger/percent
        execute if score #pct gl.tmp <= #grow_min_pct gl.cfg run return 0
        execute if score @s gl.out matches 1 run return 0
        function {NS}:health/percent
        execute if score #hpct gl.tmp < #grow_health_pct gl.cfg run return 0
        scoreboard players operation @s gl.to = @s gl.stage
        scoreboard players add @s gl.to 1
        scoreboard players set @s gl.fav 1
        function {NS}:stage/rise
        """)
    p.fn("stage/rise", "start the transformation to gl.to", """
        scoreboard players set @s gl.seq 3
        scoreboard players set @s gl.st 0
        scoreboard players set @s gl.hold 0
        """)
    p.fn("stage/fall", "starvation: animate if watched, otherwise just change", f"""
        scoreboard players set @s gl.fav 1
        execute if score @s gl.anim matches 1 run return run function {NS}:stage/fall_start
        function {NS}:stage/apply
        function {NS}:anim/settle
        """)
    p.fn("stage/fall_start", "start the shrinking animation", """
        scoreboard players set @s gl.seq 4
        scoreboard players set @s gl.st 0
        scoreboard players set @s gl.hold 0
        """)
    p.fn("stage/apply", """
        Become stage gl.to: model, fuel, growth, light, hook.
        gl.fav 1 = earned in play, 0 = set_stage for filming.""", f"""
        scoreboard players operation #old gl.hook = @s gl.stage
        scoreboard players operation #new gl.hook = @s gl.to
        function {NS}:grow/need
        function {NS}:hunger/max
        scoreboard players operation #oldmax gl.tmp = #max gl.tmp
        function {NS}:health/ensure
        function {NS}:health/max
        scoreboard players operation #oldhmax gl.tmp = #hmax gl.tmp
        function {NS}:light/remove
        tag @s add gl.cur
        {chr(10).join(f"execute if score #new gl.hook matches {s} run function {NS}:rig/swap/{s}" for s in C.STAGES).replace(chr(10), chr(10) + "        ")}
        tag @s remove gl.cur
        function {NS}:hunger/max
        # earned growth: keep the surplus and the same fill level
        execute if score @s gl.fav matches 1 if score #new gl.hook > #old gl.hook run function {NS}:stage/reward
        execute if score @s gl.fav matches 1 if score #new gl.hook < #old gl.hook run scoreboard players set @s gl.growth 0
        execute if score @s gl.fav matches 0 run function {NS}:stage/staged
        function {NS}:hunger/cap
        function {NS}:health/after_stage
        data modify storage glum:hook stage set value {{}}
        execute store result storage glum:hook stage.id int 1 run scoreboard players get @s gl.id
        execute store result storage glum:hook stage.old int 1 run scoreboard players get #old gl.hook
        execute store result storage glum:hook stage.new int 1 run scoreboard players get #new gl.hook
        function #{NS}:on_stage_change
        function {NS}:light/update
        function {NS}:health/mood
        """)
    p.fn("stage/reward", "after growing", """
        scoreboard players operation @s gl.growth -= #need gl.tmp
        scoreboard players operation @s gl.fuel *= #max gl.tmp
        scoreboard players operation @s gl.fuel /= #oldmax gl.tmp
        """)
    p.fn("stage/staged", "set_stage: three quarters full, no growth", """
        scoreboard players set @s gl.growth 0
        scoreboard players operation @s gl.fuel = #max gl.tmp
        scoreboard players operation @s gl.fuel *= #3 gl.tmp
        scoreboard players operation @s gl.fuel /= #4 gl.tmp
        scoreboard players set @s gl.zero -1
        scoreboard players set @s gl.acc 0
        """)
    p.fn("stage/redress", "the pack was rebuilt (resized): wear the new model of the same stage", f"""
        function {NS}:light/remove
        tag @s add gl.cur
        {chr(10).join(f"execute if score @s gl.stage matches {s} run function {NS}:rig/swap/{s}" for s in C.STAGES).replace(chr(10), chr(10) + "        ")}
        tag @s remove gl.cur
        function {NS}:anim/settle
        scoreboard players set @s gl.hud -1
        function {NS}:health/mood
        """)

    # ---- lifecycle
    p.fn("rig/init", "As a freshly spawned root: he starts weak and sad.", f"""
        tag @s remove gl.fresh
        scoreboard players add #next gl.id 1
        scoreboard players operation @s gl.id = #next gl.id
        scoreboard players set @s gl.stage 1
        scoreboard players set @s gl.mood 1
        scoreboard players set @s gl.expr 2
        scoreboard players set @s gl.ver 0
        scoreboard players operation @s gl.ver = #ver gl.cfg
        scoreboard players set @s gl.anim 1
        scoreboard players set @s gl.w 5
        scoreboard players set @s gl.f 0
        scoreboard players set @s gl.blink 0
        scoreboard players set @s gl.seq 0
        scoreboard players set @s gl.st 0
        scoreboard players set @s gl.hold 0
        scoreboard players set @s gl.hexpr 0
        scoreboard players set @s gl.force -1
        scoreboard players set @s gl.demo 0
        scoreboard players set @s gl.near 0
        scoreboard players set @s gl.fav 0
        scoreboard players set @s gl.to 1
        scoreboard players set @s gl.growth 0
        scoreboard players set @s gl.acc 0
        scoreboard players set @s gl.zero -1
        scoreboard players set @s gl.lvl -1
        scoreboard players set @s gl.ly 0
        scoreboard players operation @s gl.lag = @s gl.id
        scoreboard players set #v gl.tmp 5
        scoreboard players operation @s gl.lag %= #v gl.tmp
        # spread the slots of different Glums across the second
        scoreboard players operation @s gl.t = @s gl.id
        scoreboard players set #v gl.tmp 7
        scoreboard players operation @s gl.t *= #v gl.tmp
        scoreboard players operation @s gl.t %= #20 gl.tmp
        execute store result score @s gl.yaw run data get entity @s Rotation[0] 10
        # keep the facing in -180..180, which the turning code relies on
        execute if score @s gl.yaw matches 1800.. run scoreboard players remove @s gl.yaw 3600
        execute if score @s gl.yaw matches ..-1801 run scoreboard players add @s gl.yaw 3600
        function {NS}:turn/keep
        execute store result score @s gl.last run time query gametime
        scoreboard players operation @s gl.seen = @s gl.last
        # a little fuel: below the hungry line by default
        scoreboard players operation @s gl.fuel = #fuel_max_1 gl.cfg
        scoreboard players operation @s gl.fuel *= #start_fuel_pct gl.cfg
        scoreboard players operation @s gl.fuel /= #100 gl.tmp
        execute rotated as @s on passengers run rotate @s ~ 0
        function {NS}:health/init
        function {NS}:light/update
        function {NS}:hud/refresh
        {sound("item.flintandsteel.use", 1.0, 0.8)}
        {sound("block.campfire.crackle", 1.0, 0.8)}
        particle minecraft:flame ~ ~0.7 ~ 0.2 0.2 0.2 0.03 20
        particle minecraft:large_smoke ~ ~0.4 ~ 0.3 0.2 0.3 0.01 8
        """)
    p.fn("rig/cleanup", "stop any sequence and take care of its helper entities", [
        find, mine(PROP, "kill @s"), mine(BALL, "kill @s"), mine(HELD, f"function {NS}:feed/release"),
        "scoreboard players set @s gl.seq 0", "scoreboard players set @s gl.hold 0"])
    p.fn("rig/remove", "delete this Glum", f"""
        function {NS}:rig/cleanup
        function {NS}:light/remove
        execute on passengers run kill @s
        kill @s
        """)
