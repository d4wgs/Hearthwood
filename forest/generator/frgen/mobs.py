"""Mob rules: no monsters, no creepers, and no animals except sheep, cows and chickens.

Rules
- The game rule spawn_monsters is switched off, day and night, so nothing hostile spawns
  whatever the light level, and monsters that are already there are removed (overworld).
  Day and night can be switched separately (`day_mobs_off`, `night_mobs_off`).
- Phantoms, patrols and wardens (night rule) and wandering traders (animal rule) have
  their own game rules, switched off with them.
- The Dappled Forest's natural spawn list is replaced so that sheep, cows and chickens are
  the only animals the game tries to spawn there. This override is read when a world is
  opened, not on /reload.
- Any other animal (bats and fish included) that still appears is removed shortly after.
- Creepers are removed every tick, day and night, in every dimension, so none is on screen
  for more than a moment.
- Never removed: named entities, tamed or leashed ones, anything tagged `fr.keep`, bosses,
  and everything that is not a monster or animal (players, villagers, displays, golems).
- Removal is silent and drops nothing reachable: the mob is moved far below the world first.
- The rules are tunable: day_mobs_off, night_mobs_off, passive_off, no_creepers.
"""
import json
from pathlib import Path

from . import config as C

B = C.BUILD
BIOME = Path(__file__).with_name("vanilla") / "dappled_forest.json"
# game rules for spawns that spawn_monsters does not cover: rule -> the setting that owns it
EVENT_RULES = {"spawn_phantoms": "night_mobs_off", "spawn_patrols": "night_mobs_off",
               "spawn_wardens": "night_mobs_off", "spawn_wandering_traders": "passive_off"}


def farm_biome():
    """the vanilla biome with only farm animals left on its natural spawn list (monsters stay
    listed: the game rule decides about them)"""
    biome = json.loads(BIOME.read_text(encoding="utf-8"))
    spawns = biome["attributes"]["minecraft:gameplay/natural_mob_spawns"]["argument"]["spawns_by_category"]
    for category in spawns:
        if category == "creature":
            spawns[category] = [s for s in spawns[category] if s["type"].split(":")[1] in C.FARM]
        elif category != "monster":
            spawns[category] = []
    assert sorted(s["type"].split(":")[1] for s in spawns["creature"]) == sorted(C.FARM)
    return biome


def generate(p):
    p.json("data/forest/tags/entity_type/hostile.json", {"values": [f"minecraft:{n}" for n in C.HOSTILE]})
    p.json("data/forest/tags/entity_type/passive.json",
           {"values": [f"minecraft:{n}" for n in C.PASSIVE if n not in C.FARM]})
    p.json("data/minecraft/worldgen/biome/dappled_forest.json", farm_biome())
    everywhere = "execute in minecraft:overworld positioned 0 0 0 as @e[type=#forest:%s,tag=!fr.keep,distance=0..] run function forest:mobs/remove"
    p.fn("mobs/loop", f"Every {B['mob_ticks']} ticks.", f"""
        schedule function forest:mobs/loop {B['mob_ticks']}t replace
        function forest:mobs/monsters
        execute if score #passive_off fr.cfg matches 1 run function forest:mobs/passive
        """)
    p.fn("mobs/monsters", "Switch monster spawning for this time of day, and clear monsters while it is off.", """
        execute if score #day_mobs_off fr.cfg matches 0 if score #night_mobs_off fr.cfg matches 0 run return 0
        execute store result score #tod fr.tmp run time of minecraft:overworld query time
        scoreboard players operation #tod fr.tmp %= #24000 fr.tmp
        scoreboard players set #day fr.tmp 0
        execute if score #tod fr.tmp < #night_start fr.cfg run scoreboard players set #day fr.tmp 1
        execute if score #tod fr.tmp >= #day_start fr.cfg run scoreboard players set #day fr.tmp 1
        scoreboard players set #off fr.tmp 0
        execute if score #day fr.tmp matches 1 if score #day_mobs_off fr.cfg matches 1 run scoreboard players set #off fr.tmp 1
        execute if score #day fr.tmp matches 0 if score #night_mobs_off fr.cfg matches 1 run scoreboard players set #off fr.tmp 1
        execute store result score #rule fr.tmp run gamerule spawn_monsters
        execute if score #off fr.tmp matches 1 if score #rule fr.tmp matches 1 run gamerule spawn_monsters false
        execute if score #off fr.tmp matches 0 if score #rule fr.tmp matches 0 run gamerule spawn_monsters true
        execute if score #off fr.tmp matches 1 run function forest:mobs/hostile
        """)
    p.fn("mobs/events", "Spawns with their own game rule. Runs on load and when a setting changes.", [
        f"execute if score #{key} fr.cfg matches {value} run gamerule {rule} {'false' if value else 'true'}"
        for rule, key in EVENT_RULES.items() for value in (1, 0)])
    p.fn("mobs/hostile", "Remove monsters in the overworld.", [everywhere % "hostile"])
    p.fn("mobs/passive", "Remove animals in the overworld.", [everywhere % "passive"])
    p.fn("mobs/creepers", "Every tick: creepers never stay.",
         ["execute as @e[type=minecraft:creeper,tag=!fr.keep] run function forest:mobs/remove"])
    p.fn("mobs/remove", "As the mob. Pets and named mobs stay.", """
        execute if data entity @s CustomName run return 0
        execute if data entity @s Owner run return 0
        execute if data entity @s leash run return 0
        execute at @s run tp @s ~ -400 ~
        kill @s
        """)
