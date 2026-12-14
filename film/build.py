"""hw_film: one-command scene setups for filming Hearthwood (Java 26.3).

A separate datapack. It never edits the Forest, Glum, Rotcap or Hearth packs: it only calls
their public commands (glum:set_stage, glum:hud, rotcap:dispel, rotcap:summon/<kind>, the
tune commands) and the vanilla game rules. Remove it with /function hw_film:uninstall.

Rules
- The first hw_film command saves the world's settings (game rules advance_time,
  spawn_mobs, advance_weather; time of day; Glum's hud, freeze and attack; the Rotcap
  night_on) and switches to film settings: time and weather stopped, no natural mob spawns,
  Glum's hunger frozen, no automatic Rotcap raid. `restore` puts every saved value back.
- Weather cannot be read by a command in 26.3, so it is not restored (only its cycle is).
- Time moves only forward (`time add`), so the day count and moon keep going the right way.
- `shot6` (calm) holds every Rotcap's attack cooldown and switches Glum's strike off, so
  they stand at him without hitting while he turns. A swing already in the air lands no hit.

    python film/build.py          ->  film/hw_film.zip
    python film/test_film.py      ->  checks it in the real 26.3 engine
"""
import json
import textwrap
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NS = "hw_film"
PACK_FORMAT = 121
GLUM = "type=minecraft:item_display,tag=gl.root"
ROT = "type=minecraft:husk,tag=rc.mob"
MARK = "type=minecraft:marker,tag=hw_film.mark"
DAY_TIME = 11000       # late afternoon, before the sunset colours (12000)
NIGHT_TIME = 18000     # midnight, inside the Rotcap raid window (14000-22000)

FUNCTIONS = {}


def fn(path, body):
    FUNCTIONS[path] = textwrap.dedent(body).strip() + "\n"


def say(message, color="gold"):
    return 'tellraw @s {text:"[hw_film] %s",color:"%s"}' % (message.replace('"', '\\"'), color)


HELP = [
    ("reset", "Rotcaps gone, Glum back to a healthy Ember, dropped items cleared"),
    ("day", "late afternoon, clear weather, Glum's bars hidden"),
    ("shot1", "4 diamonds (toss one at Glum)"),
    ("shot2", "Glum holds the idle face"),
    ("shot3", "netherite axe with Efficiency V"),
    ("shot4", "4 shelf mushrooms (toss one at Glum)"),
    ("mark {n:1}", "mark where Sporeling 1 rises (n:2 for the second)"),
    ("shot5", "midnight, 2 Sporelings rise at the marks"),
    ("shot6", "Rotcaps and Glum hold their attacks"),
    ("shot6_off", "attacks back on"),
    ("status", "what film mode saved"),
    ("restore", "everything back to normal play"),
    ("uninstall", "restore, then remove this pack's data"),
]

fn("help", "\n".join([say("commands:")] + [
    'tellraw @s [{text:"/function hw_film:%s",color:"aqua"},{text:"  %s",color:"gray"}]' % (c.replace('"', '\\"'), d)
    for c, d in HELP]))

fn("load", """
    scoreboard objectives add hwf dummy
    scoreboard players set #24000 hwf 24000
    scoreboard players add #active hwf 0
    scoreboard players add #calm hwf 0
    """)
fn("tick", f"""
    execute if score #calm hwf matches 1 run scoreboard players set @e[{ROT}] rc.cd 100
    """)

# ---------------------------------------------------------------- film mode on / off
fn("begin", f"""
    # once: save what normal play uses, then switch to film settings
    execute if score #active hwf matches 1 run return 0
    execute store result score #s_time hwf run gamerule advance_time
    execute store result score #s_mobs hwf run gamerule spawn_mobs
    execute store result score #s_weather hwf run gamerule advance_weather
    execute store result score #tod hwf run time of minecraft:overworld query time
    scoreboard players operation #tod hwf %= #24000 hwf
    execute store result storage {NS}:saved time.t int 1 run scoreboard players get #tod hwf
    data modify storage {NS}:saved hud.on set from storage glum:config hud
    data modify storage {NS}:saved freeze.on set from storage glum:config freeze
    data modify storage {NS}:saved attack set value {{key:"attack"}}
    data modify storage {NS}:saved attack.value set from storage glum:config attack
    data modify storage {NS}:saved night set value {{key:"night_on"}}
    data modify storage {NS}:saved night.value set from storage rotcap:config night_on
    scoreboard players set #active hwf 1
    gamerule advance_time false
    gamerule spawn_mobs false
    gamerule advance_weather false
    function glum:freeze_hunger {{on:1}}
    function rotcap:tune {{key:"night_on",value:0}}
    {say("Film mode on: time, weather, mob spawns, Glum's hunger and night raids paused. /function hw_film:restore puts them back.")}
    """)

fn("restore", f"""
    execute unless score #active hwf matches 1 run return run {say("Film mode is off: nothing to restore.", "gray")}
    scoreboard players set #calm hwf 0
    function rotcap:dispel
    function glum:set_mood {{mood:"auto"}}
    execute if score #s_time hwf matches 1 run gamerule advance_time true
    execute if score #s_time hwf matches 0 run gamerule advance_time false
    execute if score #s_mobs hwf matches 1 run gamerule spawn_mobs true
    execute if score #s_mobs hwf matches 0 run gamerule spawn_mobs false
    execute if score #s_weather hwf matches 1 run gamerule advance_weather true
    execute if score #s_weather hwf matches 0 run gamerule advance_weather false
    function {NS}:time/to with storage {NS}:saved time
    function glum:hud with storage {NS}:saved hud
    function glum:freeze_hunger with storage {NS}:saved freeze
    function glum:tune with storage {NS}:saved attack
    function rotcap:tune with storage {NS}:saved night
    scoreboard players set #active hwf 0
    {say("Normal play restored (game rules, time of day, Glum's bars, hunger and attack, night raids). The weather stays as it is now.")}
    """)

fn("status", f"""
    execute unless score #active hwf matches 1 run return run {say("Film mode is off.", "gray")}
    tellraw @s [{{text:"[hw_film] saved: advance_time ",color:"gold"}},{{score:{{name:"#s_time",objective:"hwf"}}}},{{text:", spawn_mobs "}},{{score:{{name:"#s_mobs",objective:"hwf"}}}},{{text:", advance_weather "}},{{score:{{name:"#s_weather",objective:"hwf"}}}},{{text:", time "}},{{nbt:"time.t",storage:"{NS}:saved"}}]
    tellraw @s [{{text:"[hw_film] saved: hud ",color:"gold"}},{{nbt:"hud.on",storage:"{NS}:saved"}},{{text:", freeze "}},{{nbt:"freeze.on",storage:"{NS}:saved"}},{{text:", attack "}},{{nbt:"attack.value",storage:"{NS}:saved"}},{{text:", night_on "}},{{nbt:"night.value",storage:"{NS}:saved"}},{{text:"   calm "}},{{score:{{name:"#calm",objective:"hwf"}}}}]
    """)

# ---------------------------------------------------------------- time of day, forward only
fn("time/to", f"""
    # Macro {{t}}: move the clock forward to this time of day
    $scoreboard players set #want hwf $(t)
    execute store result score #now hwf run time of minecraft:overworld query time
    scoreboard players operation #now hwf %= #24000 hwf
    scoreboard players operation #want hwf -= #now hwf
    scoreboard players add #want hwf 24000
    scoreboard players operation #want hwf %= #24000 hwf
    execute if score #want hwf matches 0 run return 0
    execute store result storage {NS}:tmp add.d int 1 run scoreboard players get #want hwf
    function {NS}:time/add with storage {NS}:tmp add
    """)
fn("time/add", "$time add $(d)")

# ---------------------------------------------------------------- scenes
fn("reset", f"""
    function {NS}:begin
    function {NS}:calm/stop
    function rotcap:dispel
    function glum:set_mood {{mood:"auto"}}
    function glum:set_stage {{stage:1}}
    kill @e[type=minecraft:item,distance=..64]
    {say("Reset: Rotcaps gone, items within 64 blocks cleared. Glum plays the Ember transformation (3 s) and ends at full health, 75% fuel.")}
    """)
fn("day", f"""
    function {NS}:begin
    function {NS}:time/to {{t:{DAY_TIME}}}
    weather clear
    function glum:hud {{on:0}}
    {say("Day: late afternoon, clear, bars hidden.")}
    """)
fn("shot1", f"""
    function {NS}:begin
    function glum:set_mood {{mood:"auto"}}
    give @s minecraft:diamond 4
    {say("Shot 1: stand within 8 blocks, face Glum, press Q once so the diamond lands within about 1.5 blocks of him.")}
    """)
fn("shot2", f"""
    function {NS}:begin
    function glum:set_mood {{mood:"idle"}}
    {say("Shot 2: idle face held. shot1, shot4 or reset release it.")}
    """)
fn("shot3", f"""
    function {NS}:begin
    give @s minecraft:netherite_axe[minecraft:enchantments={{"minecraft:efficiency":5}}]
    {say("Shot 3: aim at the BOTTOM log of a poplar, then hold attack.")}
    """)
fn("shot4", f"""
    function {NS}:begin
    function glum:set_mood {{mood:"auto"}}
    give @s minecraft:shelf_mushroom 4
    {say("Shot 4: press Q once near Glum. Each mushroom adds growth: run reset after about 10 so he does not grow.")}
    """)

# ---------------------------------------------------------------- Sporelings
fn("mark", f"""
    # Macro {{n}}: 1 or 2
    $scoreboard players set #n hwf $(n)
    execute unless score #n hwf matches 1..2 run return run {say("n must be 1 or 2", "red")}
    $kill @e[type=minecraft:marker,tag=hw_film.m$(n)]
    $execute at @s align xz positioned ~0.5 ~ ~0.5 run summon minecraft:marker ~ ~ ~ {{Tags:["hw_film.mark","hw_film.m$(n)"]}}
    $execute at @e[type=minecraft:marker,tag=hw_film.m$(n),limit=1] run particle minecraft:happy_villager ~ ~0.5 ~ 0.3 0.5 0.3 0 20
    $tellraw @s [{{text:"[hw_film] mark $(n) at ",color:"gold"}},{{nbt:"Pos",entity:"@e[type=minecraft:marker,tag=hw_film.m$(n),limit=1]"}}]
    """)
fn("shot5", f"""
    execute unless entity @e[type=minecraft:marker,tag=hw_film.m1] run return run {say("Mark 1 is missing: stand there and run /function hw_film:mark {n:1}", "red")}
    execute unless entity @e[type=minecraft:marker,tag=hw_film.m2] run return run {say("Mark 2 is missing: stand there and run /function hw_film:mark {n:2}", "red")}
    execute unless entity @e[{GLUM},distance=..64] run return run {say("No Glum within 64 blocks.", "red")}
    function {NS}:begin
    function {NS}:calm/stop
    function rotcap:dispel
    function {NS}:time/to {{t:{NIGHT_TIME}}}
    execute at @e[type=minecraft:marker,tag=hw_film.m1,limit=1] facing entity @e[{GLUM},sort=nearest,limit=1] feet rotated ~ 0 run function rotcap:summon/sporeling
    execute at @e[type=minecraft:marker,tag=hw_film.m2,limit=1] facing entity @e[{GLUM},sort=nearest,limit=1] feet rotated ~ 0 run function rotcap:summon/sporeling
    {say("Shot 5: midnight, two Sporelings rising at the marks. Automatic raids stay off while filming.")}
    """)

# ---------------------------------------------------------------- calm: nobody strikes
fn("shot6", f"""
    function {NS}:begin
    scoreboard players set #calm hwf 1
    scoreboard players set @e[{ROT}] rc.cd 100
    function glum:tune {{key:"attack",value:0}}
    {say("Shot 6: Rotcaps and Glum hold their attacks (wait 1 s: a swing already started still lands). /function hw_film:shot6_off ends it.")}
    """)
fn("shot6_off", f"""
    function {NS}:calm/stop
    {say("Attacks back on.")}
    """)
fn("calm/stop", f"""
    execute unless score #calm hwf matches 1 run return 0
    scoreboard players set #calm hwf 0
    scoreboard players set @e[{ROT}] rc.cd 20
    function glum:tune with storage {NS}:saved attack
    """)

# ---------------------------------------------------------------- removal
fn("uninstall", f"""
    execute if score #active hwf matches 1 run function {NS}:restore
    kill @e[{MARK}]
    scoreboard objectives remove hwf
    data remove storage {NS}:saved time
    data remove storage {NS}:saved hud
    data remove storage {NS}:saved freeze
    data remove storage {NS}:saved attack
    data remove storage {NS}:saved night
    data remove storage {NS}:tmp add
    {say('Removed. Now run /datapack disable "file/hw_film.zip" (do not /reload first), then delete the zip.')}
    """)


def build(out=HERE / "hw_film.zip"):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pack.mcmeta", json.dumps({"pack": {
            "description": "hw_film - Hearthwood filming helpers (removable)",
            "min_format": [PACK_FORMAT, 0], "max_format": [PACK_FORMAT, 0]}}, indent=2))
        z.writestr("data/minecraft/tags/function/load.json", json.dumps({"values": [f"{NS}:load"]}))
        z.writestr("data/minecraft/tags/function/tick.json", json.dumps({"values": [f"{NS}:tick"]}))
        for path, body in FUNCTIONS.items():
            z.writestr(f"data/{NS}/function/{path}.mcfunction", body)
    print(f"{out}  ({len(FUNCTIONS)} functions)")
    return out


if __name__ == "__main__":
    build()
