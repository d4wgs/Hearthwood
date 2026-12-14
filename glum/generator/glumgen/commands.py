"""Operator commands. Gameplay needs none of them."""
from . import config as C
from .pack import NS, ROOT_SEL, score, text

HELP = [
    ("help", "this list"),
    ("place", "a new Glum at your feet, facing you"),
    ("remove", "remove the nearest Glum"),
    ("stats", "the nearest Glum's stage, mood, fuel and growth"),
    ('tune {key:"food_log",value:8}', "change a number (whole numbers only)"),
    ("set_stage {stage:2}", "filming: transform to stage 1-4"),
    ('set_mood {mood:"happy"}', "filming: idle content hungry sad curious happy eating sleeping auto"),
    ("expressions", "filming: tour all six expressions"),
    ("freeze_hunger {on:1}", "filming: stop hunger"),
    ("fast {on:1}", "filming: fast drain and growth"),
    ("set_health {health:20}", "set the nearest Glum's health (0 = he falls)"),
    ("damage {amount:10}", "hurt the nearest Glum"),
    ("hud {on:0}", "show or hide the mood and bars (his name stays)"),
    ("uninstall", "remove everything this pack made"),
]
MOOD_WORDS = {"auto": -1, "idle": 0, "content": 1, "hungry": 2, "sad": 2, "curious": 3, "happy": 4, "eating": 5, "sleeping": 6}
NEAR = f"{ROOT_SEL},distance=..64,sort=nearest,limit=1"


def with_nearest(command):
    missing = text("[glum] No Glum within 64 blocks.", "red")
    return [f"execute unless entity @e[{NEAR}] run return run tellraw @s {missing}",
            f"execute as @e[{NEAR}] at @s run {command}"]


def said(message, color="green"):
    return f"tellraw @s {text('[glum] ' + message, color)}"


def generate(p):
    p.fn("help", "List commands and tune keys.",
         ["tellraw @s " + text("[glum] commands:", "gold")]
         + ["tellraw @s " + text(f"/function glum:{c}  -  {d}") for c, d in HELP]
         + ["tellraw @s " + text("tune keys:", "gold")]
         + ['tellraw @s [{text:"%s = ",color:"aqua"},%s,{text:"  (%d..%d) %s",color:"gray"}]'
            % (k, score(f"#{k}"), lo, hi, doc.replace('"', "'")) for k, (_, lo, hi, doc) in C.RUNTIME.items()])

    p.fn("place", "A new Ember at your feet, turned to look back at you.", f"""
        execute at @s align xz positioned ~0.5 ~ ~0.5 rotated ~180 0 run function {NS}:rig/spawn
        {said("An Ember flickers to life. Feed him from the poplars.")}
        """)
    p.fn("remove", "Remove the nearest Glum.", with_nearest(f"function {NS}:rig/remove"))

    stats = ["tag @s add gl.caller"] + with_nearest(f"function {NS}:stats/show") + ["tag @s remove gl.caller"]
    p.fn("stats", "Readable scores of the nearest Glum.", stats)
    show = ['data modify storage glum:tmp stats set value {stage:"",mood:""}']
    show += [f'execute if score @s gl.stage matches {s} run data modify storage glum:tmp stats.stage set value "{n}"' for s, n in C.STAGE_NAMES.items()]
    show += [f'execute if score @s gl.mood matches {m} run data modify storage glum:tmp stats.mood set value "{n}"' for m, n in C.MOODS.items()]
    show += [f"function {NS}:hunger/max", "scoreboard players set #need gl.tmp 0", f"function {NS}:grow/need",
             'tellraw @a[tag=gl.caller] [{text:"[glum] #",color:"gold"},{score:{name:"@s",objective:"gl.id"}},{text:" "},'
             '{nbt:"stats.stage",storage:"glum:tmp"},{text:" (stage "},{score:{name:"@s",objective:"gl.stage"}},{text:")  mood: "},'
             '{nbt:"stats.mood",storage:"glum:tmp"}]',
             'tellraw @a[tag=gl.caller] [{text:"  fuel "},{score:{name:"@s",objective:"gl.fuel"}},{text:" / "},'
             '{score:{name:"#max",objective:"gl.tmp"}},{text:"   growth "},{score:{name:"@s",objective:"gl.growth"}},'
             '{text:" / "},{score:{name:"#need",objective:"gl.tmp"}},{text:"  (0 = fully grown)",color:"gray"}]',
             f"function {NS}:health/ensure", f"function {NS}:health/max",
             'tellraw @a[tag=gl.caller] [{text:"  health "},{score:{name:"@s",objective:"gl.health"}},{text:" / "},'
             '{score:{name:"#hmax",objective:"gl.tmp"}}]']
    p.fn("stats/show", "as the Glum", show)

    tune = ["# value must be a whole number, or this line stops the whole command",
            "$scoreboard players set #v gl.tmp $(value)",
            '$data modify storage glum:tmp tune set value {key:"$(key)"}']
    for key, (_, lo, hi, _) in C.RUNTIME.items():
        tune.append(f'execute if data storage glum:tmp tune{{key:"{key}"}} run return run function {NS}:config/set/{key}')
        p.fn(f"config/set/{key}", f"Validate and store {key}.", f"""
            execute unless score #v gl.tmp matches {lo}..{hi} run return run {said(f"{key} must be {lo}..{hi}", "red")}
            execute store result storage glum:config {key} int 1 run scoreboard players get #v gl.tmp
            function {NS}:config/sync
            tellraw @s [{{text:"[glum] {key} = ",color:"green"}},{score(f"#{key}")}]
            """)
    tune.append(said("Unknown key. See /function glum:help", "red"))
    p.fn("tune", 'Macro. Usage: /function glum:tune {key:"food_log",value:10}', tune)

    p.fn("set_stage", "Macro. Usage: /function glum:set_stage {stage:3}", [
        "$scoreboard players set #v gl.tmp $(stage)",
        f"execute unless score #v gl.tmp matches 1..4 run return run {said('stage must be 1..4', 'red')}",
    ] + with_nearest(f"function {NS}:stage/filmed"))
    p.fn("stage/filmed", "as the Glum: transform to #v", f"""
        function {NS}:rig/cleanup
        scoreboard players set @s gl.demo 0
        scoreboard players set @s gl.fav 0
        scoreboard players operation @s gl.to = #v gl.tmp
        execute if score @s gl.to >= @s gl.stage run return run function {NS}:stage/rise
        function {NS}:stage/fall_start
        """)

    mood = ['$data modify storage glum:tmp mood set value {m:"$(mood)"}', "scoreboard players set #v gl.tmp -2"]
    mood += [f'execute if data storage glum:tmp mood{{m:"{w}"}} run scoreboard players set #v gl.tmp {i}' for w, i in MOOD_WORDS.items()]
    mood += [f"execute if score #v gl.tmp matches -2 run return run {said('mood: ' + ' '.join(MOOD_WORDS), 'red')}"]
    p.fn("set_mood", 'Macro. Usage: /function glum:set_mood {mood:"happy"}; "auto" ends it.', mood + with_nearest(f"function {NS}:mood/force"))
    p.fn("mood/force", "as the Glum", f"""
        function {NS}:rig/cleanup
        scoreboard players set @s gl.demo 0
        scoreboard players operation @s gl.force = #v gl.tmp
        scoreboard players set @s gl.near 1
        # sleeping on request starts now
        execute if score @s gl.force matches -1 run scoreboard players set @s gl.expr -1
        function {NS}:mind/decide
        """)

    p.fn("expressions", "Cycle all six expressions on the nearest Glum (24 s).", with_nearest(f"function {NS}:mood/tour"))
    p.fn("mood/tour", "as the Glum", f"""
        function {NS}:rig/cleanup
        scoreboard players set @s gl.force -1
        scoreboard players set @s gl.demo 480
        function {NS}:anim/play/idle
        """)

    for name, key in (("freeze_hunger", "freeze"), ("fast", "fast")):
        body = ["$scoreboard players set #v gl.tmp $(on)",
                f"execute unless score #v gl.tmp matches 0..1 run return run {said('on must be 0 or 1', 'red')}",
                f"execute store result storage glum:config {key} int 1 run scoreboard players get #v gl.tmp",
                f"function {NS}:config/sync"]
        if key == "freeze":
            body.append("execute if score #v gl.tmp matches 0 store result score #thaw gl.cfg run time query gametime")
        body.append(f'tellraw @s [{{text:"[glum] {name} = ",color:"green"}},{score(f"#{key}")}]')
        p.fn(name, f"Macro. Usage: /function glum:{name} {{on:1}}", body)

    p.fn("set_health", "Macro. Usage: /function glum:set_health {health:20}", [
        "$scoreboard players set #v gl.tmp $(health)",
        f"execute unless score #v gl.tmp matches 0.. run return run {said('health must be 0 or more', 'red')}",
    ] + with_nearest(f"function {NS}:health/set"))
    p.fn("damage", "Macro. Usage: /function glum:damage {amount:10}", [
        "$scoreboard players set #damage gl.hook $(amount)",
        f"execute unless score #damage gl.hook matches 1.. run return run {said('amount must be 1 or more', 'red')}",
    ] + with_nearest(f"function {NS}:health/hit"))
    p.fn("hud", "Macro. Usage: /function glum:hud {on:0}", [
        "$scoreboard players set #v gl.tmp $(on)",
        f"execute unless score #v gl.tmp matches 0..1 run return run {said('on must be 0 or 1', 'red')}",
        "execute store result storage glum:config hud int 1 run scoreboard players get #v gl.tmp",
        f"function {NS}:config/sync",
        f"execute as @e[{ROOT_SEL}] at @s run function {NS}:hud/refresh",
        f'tellraw @s [{{text:"[glum] hud = ",color:"green"}},{score("#hud")}]'])

    keys = [*C.RUNTIME, *[f"reach_{k}_{s}" for k in "mab" for s in C.STAGES], "atk_rev", "food_rev", "installed"]
    p.fn("uninstall", "Removes loaded Glums, their lights, objectives and storage.", f"""
        data modify storage glum:config installed set value 0b
        execute as @e[{ROOT_SEL}] at @s run function {NS}:rig/remove
        execute as @e[type=minecraft:item,tag=gl.held] run function {NS}:feed/release
        kill @e[type=minecraft:item_display,tag=gl.prop]
        kill @e[type=minecraft:item_display,tag=gl.carrier]
        kill @e[type=minecraft:block_display,tag=gl.ball]
        kill @e[type=minecraft:marker,tag=gl.aim]
        tag @e[type=minecraft:item,tag=gl.spat] remove gl.spat
        execute as @e[tag=gl.stagger] run attribute @s minecraft:movement_speed modifier remove glum:stagger
        execute as @e[tag=gl.stagger] run attribute @s minecraft:movement_speed modifier remove glum:charge
        tag @e[tag=gl.stagger] remove gl.stagger
        execute as @e[type=minecraft:chest_minecart,tag=gl.menu] at @s run function {NS}:ui/remove
        clear @a *[minecraft:custom_data~{{glum_ui:1b}}]
        tag @a remove gl.caller
        tag @a remove gl.feeder
        tag @a remove gl.thrower
        tag @a remove gl.aim
        """ + "".join(f"scoreboard objectives remove gl.{k}\n        " for k in C.OBJECTIVES)
        + "".join(f"data remove storage glum:config {k}\n        " for k in keys)
        + "".join(f"data remove storage glum:{n} {k}\n        " for n, ks in
                  (("tmp", ("tune", "mood", "stats", "light", "hud", "hit")), ("hook", ("feed", "reject", "stage")),
                   ("ui", ("title", "tcolor", "stage", "mood", "mcolor", "moodn", "tip1", "tip2"))) for k in ks)
        + "\n        " + "\n        ".join([
            said("Removed. Now run: /datapack disable \"file/SVMC_Glum1.zip\" (do not /reload first), then delete the zip.", "gold"),
            said("Glums in unloaded chunks remain. See the README to clear them.", "gray")]))

    # ------------------------------------------------------------ item tags
    for key, (items, _) in C.FOODS.items():
        p.json(f"data/{NS}/tags/item/food/{key}.json", {"values": items})
    p.json(f"data/{NS}/tags/item/food/any.json", {"values": [f"#{NS}:food/{k}" for k in C.FOODS]})
    p.json(f"data/{NS}/tags/item/favorite.json", {"values": C.FAVORITES})
    p.json(f"data/{NS}/tags/item/logs.json", {"values": [f"#{NS}:food/log"]})
    leaf_loot(p)


def leaf_loot(p):
    """Poplar leaves also drop the odd shelf mushroom: the game's own loot table, plus one pool."""
    sheared = {"type": "minecraft:any_of", "terms": ["minecraft:tool/can_shear", "minecraft:tool/can_silk_touch"]}
    uncut = {"type": "minecraft:inverted", "term": sheared}

    def by_fortune(chances):
        return {"type": "minecraft:table_bonus", "chances": list(chances), "enchantment": "minecraft:fortune"}

    survives = {"type": "minecraft:survives_explosion"}
    for colour in ("red", "orange", "yellow"):
        name = f"{colour}_poplar_leaves"
        p.json(f"data/minecraft/loot_table/blocks/{name}.json", {"type": "minecraft:block", "pools": [
            {"rolls": 1, "entries": [{"type": "minecraft:alternatives", "children": [
                {"type": "minecraft:item", "name": f"minecraft:{name}", "condition": sheared},
                {"type": "minecraft:item", "name": "minecraft:poplar_sapling", "condition": {"type": "minecraft:all_of", "terms": [
                    survives, by_fortune((0.05, 0.0625, 0.083333336, 0.1))]}}]}]},
            {"rolls": 1, "condition": uncut, "entries": [{
                "type": "minecraft:item", "name": "minecraft:stick",
                "condition": by_fortune((0.02, 0.022222223, 0.025, 0.033333335, 0.1)), "modifier": [
                    {"type": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": 1, "max": 2}},
                    {"type": "minecraft:explosion_decay"}]}]},
            {"rolls": 1, "condition": uncut, "entries": [{
                "type": "minecraft:item", "name": "minecraft:shelf_mushroom",
                "condition": {"type": "minecraft:all_of", "terms": [survives, by_fortune(C.BUILD["mushroom_drop"])]}}]}],
            "random_sequence": f"minecraft:blocks/{name}"})
