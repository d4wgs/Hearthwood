"""Custom items: a datapack (recipes, drops, the venom hit) and a resource pack (looks).

    python items/build.py

To change an item's look, replace items/textures/<name>.png (square, a power-of-two size: 16,
32, 64...) and rebuild.

- Wooden axe: still the vanilla item underneath, so it keeps vanilla durability, enchantments
  and the forest pack's chopping speed. Only its picture differs.
- Poison Ball: dropped by Rotcaps and by nothing else. Underneath it is a command block
  minecart, an item survival never gives out, so nothing else can stand in for it in the
  dagger recipe.
- Poison Dagger: crafted from 4 Poison Balls around a wooden sword. Its hits run `venom/hit`
  through the enchantment svmc:venom. The game's own poison does nothing to undead (Rotcaps
  are husks underneath), so for those the poison is counted out here, as the game would.
- Axe upgrades 1-3 (AXE_TIERS): sneak-right-click a crafting table holding the SVMC wooden axe,
  with the logs in your inventory. A crafting recipe cannot do it in 26.3: an ingredient is only
  an item id or tag (it cannot ask for the SVMC axe or a tier) and takes one item per slot.
  While a player sneaks holding a wooden axe, wooden sword or stick and looks at a crafting
  table, an invisible click box (an interaction entity, like Hearth's NPCs) covers the table;
  sneaking with an item in hand never "uses" the table itself, so nothing else would notice.
  A plain right-click still opens the table. The same click makes the SVMC wooden axe (hold a
  stick) and the Poison Dagger (hold a wooden sword). Tiers carry custom_data {svmc_axe:N};
  #svmc:upgrade_axes is for enchantments' supported_items (see TIER_ENCHANTS).
  Each tier breaks forest logs faster (chop_pct, through the forest hook chop_bonus) and lasts
  longer (durability; the forest's tree wear reads it from the axe).
- Domino (svmc:domino, I-III): cutting the bottom log of a tree topples 1-3 more nearby trees,
  one after another (the forest pack does the felling; this pack answers its hook
  domino_level). Upgrades 1-3 come with Domino I-III. Anvils, books and /enchant put it on any
  #svmc:upgrade_axes; the enchanting table never offers it.
"""
import json
import struct
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NS = "svmc"
DATA_FORMAT = [121, 0]           # Java 26.3
RESOURCE_FORMAT = [97, 1]

# texture name: the vanilla item it dresses, and that item's vanilla recipe (copied from 26.3)
TOOLS = {
    "wooden_axe": {
        "item": "minecraft:wooden_axe",
        "recipe": {"type": "minecraft:crafting_shaped", "category": "equipment",
                   "key": {"#": "minecraft:stick", "X": "#minecraft:wooden_tool_materials"},
                   "pattern": ["XX", "X#", " #"]},
    },
}

# survival never gives it out, and right-clicking it uses nothing up (a knowledge book would be
# eaten); its only use is on rails
BALL_ITEM = "minecraft:command_block_minecart"

# Rotcap kind: (chance that a death drops anything, how many Poison Balls it drops then)
DROPS = {"sporeling": (0.15, 1), "capling": (0.20, 2), "shelfback": (0.30, 3), "mother_rot": (0.50, 4)}

DAGGER_DURABILITY = 100
DAGGER_DAMAGE = 5                # as the tooltip shows it: 1 for the hand + 4 for the dagger
DAGGER_SPEED = 1.6               # attacks per second, a sword's
VENOM_TICKS = 100                # 5 seconds of Poison I and Slowness I
POISON_BEAT = 25                 # Poison I takes half a heart every 25 ticks

# ---- Axe upgrades: sneak-right-click a crafting table holding the SVMC wooden axe.
# Each upgrade is made from the one below it (base -> 1 -> 2 -> 3). logs_per_arm: the plus-sign
# recipe's 4 arms, so it takes 4x that many of any #minecraft:logs from your inventory.
# damage (as the tooltip shows it) and speed (attacks per second) are the vanilla wooden axe's,
# read from 26.3: 7, 0.8. The item stays a wooden axe underneath, so it keeps enchantability 15.
# Boosts over the base axe, added per tier (not compounded):
#   chop_pct: % faster on forest logs (bottom logs too), applied by the forest pack through its
#             hook #forest:hooks/chop_bonus (chop_files() below); other blocks are unchanged
#   durability: the vanilla 59 + 10% per tier; the forest's tree wear reads it from the axe
AXE_TIERS = {
    1: {"logs_per_arm": 16, "durability": 65, "chop_pct": 10, "damage": 7, "speed": 0.8, "rarity": "uncommon",
        "name": ("Splitwood Axe", "#F2D08A", "#B9853F"), "lore": "Bound with sixty-four logs."},
    2: {"logs_per_arm": 32, "durability": 71, "chop_pct": 20, "damage": 7, "speed": 0.8, "rarity": "rare",
        "name": ("Heartwood Axe", "#F7C26B", "#8F4E1F"), "lore": "Heavy, and it hums near trees."},
    3: {"logs_per_arm": 64, "durability": 77, "chop_pct": 30, "damage": 7, "speed": 0.8, "rarity": "epic",
        "name": ("Elderwood Axe", "#C8F08A", "#4E8A3A"), "lore": "The forest remembers it."},
}
BASE_AXE_MODEL = "svmc:wooden_axe"   # the SVMC wooden axe is told apart from a vanilla one by its look

# ---- Default enchantments per tier.
# Each upgrade puts these on the axe (setting that level, keeping any others it already has),
#   e.g. {1: {"svmc:domino": 1}, 2: {"svmc:domino": 2, "svmc:other": 1}, ...}
# How to add an enchantment that works on every tier:
#   1. Write data/svmc/enchantment/<name>.json (domino_files() and venom_files() below are worked
#      examples) with "supported_items": "#svmc:upgrade_axes" (and "primary_items" too, to offer
#      it at the enchanting table; also list it in #minecraft:in_enchanting_table for that.
#      Domino leaves both out on purpose, so it cannot skip the upgrade cost).
#   2. That tag can only hold item ids, so it also lets in a vanilla wooden axe. To limit an
#      effect to the SVMC axes, give it "requirements": {"type": "minecraft:match_tool",
#      "predicate": {"predicates": {"minecraft:custom_data": "{svmc_axe:2}"}}}  (an SNBT string,
#      see ARCHITECTURE section 7); the base axe is {"components": {"minecraft:item_model":
#      "svmc:wooden_axe"}} instead.
#   3. Anvils, books and /enchant then work through the tag; a default goes in TIER_ENCHANTS.
TIER_ENCHANTS = {1: {"svmc:domino": 1}, 2: {"svmc:domino": 2}, 3: {"svmc:domino": 3}}

# Domino: how many extra trees each level topples (the forest's domino_radius and domino_delay
# set how far apart and how quickly)
DOMINO_TREES = {1: 1, 2: 2, 3: 3}

# the same sneak-click crafting for the SVMC wooden axe (hold a stick) and the Poison Dagger
# (hold a wooden sword); their crafting-grid recipes stay as they were
BENCH_AXE = {"planks": 3, "sticks": 2}
BENCH_DAGGER_BALLS = 4


def text(value):
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def function(*lines):
    return ("\n".join(lines) + "\n").encode("utf-8")


def line(words, color, italic=False):
    return {"text": words, "color": color, "italic": italic}


def gradient(words, start, end):
    """one colour per letter, from start to end"""
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (start, end))
    parts = [""]
    for i, letter in enumerate(words):
        t = i / (len(words) - 1)
        parts.append({"text": letter, "color": "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))})
    return parts


def ball_components():
    return {
        "minecraft:item_model": f"{NS}:poison_ball",
        "minecraft:item_name": {"text": "Poison Ball", "color": "#D6FF5C"},
        "minecraft:lore": [line("Still warm. Still breathing.", "#B06C8E", True),
                           line("☠ Rotcap venom", "#5FA83A")],
        "minecraft:max_stack_size": 64,
        "minecraft:rarity": "uncommon",
        "minecraft:enchantment_glint_override": False,
        "minecraft:custom_data": {"svmc_poison_ball": True},
    }


def dagger_components():
    return {
        "minecraft:item_model": f"{NS}:poison_dagger",
        "minecraft:item_name": gradient("Poison Dagger", "#E9FF7A", "#3FA34D"),
        "minecraft:lore": [line("The rot, turned on itself.", "#B06C8E", True),
                           line(f"Poison I + Slowness I ({VENOM_TICKS // 20}s)", "#8FD14F")],
        "minecraft:rarity": "rare",
        "minecraft:max_damage": DAGGER_DURABILITY,
        "minecraft:enchantments": {f"{NS}:venom": 1},
        "minecraft:enchantment_glint_override": False,
        # no repairing with planks: a dagger is not a plank sword
        "!minecraft:repairable": {},
        "minecraft:attribute_modifiers": [
            {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage",
             "amount": DAGGER_DAMAGE - 1, "operation": "add_value", "slot": "mainhand"},
            {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed",
             "amount": round(DAGGER_SPEED - 4, 2), "operation": "add_value", "slot": "mainhand"}],
        # a later, better dagger can be told apart by its tier
        "minecraft:custom_data": {"svmc_dagger": 1},
    }


def venom_files():
    cost = {"base": 25, "per_level_above_first": 0}
    run = f"data/{NS}/function/venom"
    return {
        f"data/{NS}/enchantment/venom.json": text({
            "description": {"text": "☠ Venom", "color": "#7ED957"},
            "supported_items": "minecraft:wooden_sword",
            "weight": 1, "max_level": 1, "min_cost": cost, "max_cost": cost, "anvil_cost": 4,
            "slots": ["mainhand"],
            "effects": {"minecraft:post_attack": [{
                "enchanted": "attacker", "affected": "victim",
                "requirements": {"type": "minecraft:damage_source_properties", "predicate": {"is_direct": True}},
                "effect": {"type": "minecraft:run_function", "function": f"{NS}:venom/hit"}}]},
        }),
        # a grindstone strips enchantments, but not curses
        "data/minecraft/tags/enchantment/curse.json": text({"values": [f"{NS}:venom"]}),
        "data/minecraft/tags/function/load.json": text({"values": [f"{NS}:load"]}),
        "data/minecraft/tags/function/tick.json": text({"values": [f"{NS}:tick"]}),
        f"data/{NS}/function/load.mcfunction": function("scoreboard objectives add svmc.venom dummy",
                                                        "scoreboard objectives add svmc.beat dummy",
                                                        "scoreboard objectives add svmc.bench dummy",
                                                        "scoreboard players set #5 svmc.venom 5",
                                                        f"data modify storage {NS}:config installed set value 1b"),
        f"data/{NS}/function/uninstall.mcfunction": function(
            "# Remove the click boxes, the undead poison count and the scoreboards. The items stay.",
            f"data modify storage {NS}:config installed set value 0b",
            "kill @e[type=minecraft:interaction,tag=svmc.bench]",
            "tag @e[tag=svmc.poisoned] remove svmc.poisoned",
            "scoreboard objectives remove svmc.venom",
            "scoreboard objectives remove svmc.beat",
            "scoreboard objectives remove svmc.bench",
            'tellraw @s {text:"[svmc] Removed. Disable the datapack before /reload, or it sets itself up again.",color:"gray"}'),
        f"data/{NS}/function/tick.mcfunction": function(
            f"execute unless data storage {NS}:config {{installed:1b}} run return 0",
            "execute as @e[tag=svmc.poisoned] at @s run function svmc:venom/tick",
            f"function {NS}:bench/tick"),
        f"{run}/hit.mcfunction": function(
            "# As whatever the dagger just hit.",
            f"effect give @s minecraft:slowness {VENOM_TICKS // 20} 0",
            f"effect give @s minecraft:poison {VENOM_TICKS // 20} 0",
            "particle minecraft:item_slime ~ ~0.9 ~ 0.3 0.4 0.3 0.05 14",
            "playsound minecraft:block.honey_block.hit player @a ~ ~ ~ 0.9 1.4",
            f"execute if entity @s[type=#minecraft:ignores_poison_and_regen] run function {NS}:venom/start"),
        f"{run}/start.mcfunction": function(
            "# Undead: count the poison out. Another hit lengthens it but does not restart the beat.",
            f"scoreboard players set @s[tag=!svmc.poisoned] svmc.beat {VENOM_TICKS % POISON_BEAT or POISON_BEAT}",
            f"scoreboard players set @s svmc.venom {VENOM_TICKS}",
            "tag @s add svmc.poisoned"),
        f"{run}/tick.mcfunction": function(
            "scoreboard players remove @s svmc.venom 1",
            "scoreboard players remove @s svmc.beat 1",
            "# the game's poison does not bite on the tick it runs out",
            f"execute if score @s svmc.beat matches ..0 if score @s svmc.venom matches 1.. run function {NS}:venom/bite",
            "scoreboard players operation #phase svmc.venom = @s svmc.venom",
            "scoreboard players operation #phase svmc.venom %= #5 svmc.venom",
            'execute if score #phase svmc.venom matches 0 run particle minecraft:dust{color:[0.45,0.8,0.15],scale:0.9} '
            "~ ~1 ~ 0.3 0.5 0.3 0 4",
            "execute if score @s svmc.venom matches ..0 run tag @s remove svmc.poisoned"),
        f"{run}/bite.mcfunction": function(
            f"scoreboard players set @s svmc.beat {POISON_BEAT}",
            "# like the game's poison, it never takes the last half heart",
            "execute store result score #health svmc.venom run data get entity @s Health 10",
            "execute if score #health svmc.venom matches 11.. run damage @s 1 minecraft:magic"),
    }


def domino_files():
    """svmc:domino and the answers to the forest's two hooks (asked as the player)"""
    cost = {"base": 20, "per_level_above_first": 10}
    run = f"data/{NS}/function/axe"
    hand = "execute if items entity @s weapon.mainhand"
    return {
        # no "primary_items" and not in #minecraft:in_enchanting_table: only upgrades, anvils,
        # books and /enchant give it; the effect itself is the forest's felling
        f"data/{NS}/enchantment/domino.json": text({
            "description": {"text": "Domino", "color": "#E3B45F"},
            "supported_items": f"#{NS}:upgrade_axes",
            "weight": 1, "max_level": max(DOMINO_TREES), "min_cost": cost, "max_cost": dict(cost, base=50),
            "anvil_cost": 4, "slots": ["mainhand"], "effects": {}}),
        "data/forest/tags/function/hooks/domino_level.json": text({"values": [f"{NS}:axe/domino_level"]}),
        f"{run}/domino_level.mcfunction": function(
            "# forest hook domino_level, as the player: extra trees for the held tool's Domino level",
            *[f'{hand} *[minecraft:enchantments~[{{enchantments:"{NS}:domino",levels:{{min:{lvl}}}}}]] '
              f"run return run scoreboard players set #domino_lvl fr.tmp {DOMINO_TREES[lvl]}"
              for lvl in sorted(DOMINO_TREES, reverse=True)]),
        "data/forest/tags/function/hooks/chop_bonus.json": text({"values": [f"{NS}:axe/chop_bonus"]}),
        f"{run}/chop_bonus.mcfunction": function(
            "# forest hook chop_bonus, as the player: the upgrades break forest logs faster",
            *[f"{hand} minecraft:wooden_axe[minecraft:custom_data~{{svmc_axe:{n}}}] "
              f"run return run scoreboard players add #bonus fr.tmp {t['chop_pct']}"
              for n, t in AXE_TIERS.items()]),
    }


def axe_components(tier):
    t = AXE_TIERS[tier]
    return {
        "minecraft:item_model": f"{NS}:axe_upgrade_{tier}",
        "minecraft:item_name": gradient(*t["name"]),
        "minecraft:lore": [line(t["lore"], "#B08A5C", True),
                           line(f"✦ Upgrade {tier} of {len(AXE_TIERS)}", "#E3B45F")],
        "minecraft:rarity": t["rarity"],
        "minecraft:max_damage": t["durability"],
        "minecraft:attribute_modifiers": [
            {"type": "minecraft:attack_damage", "id": "minecraft:base_attack_damage",
             "amount": t["damage"] - 1, "operation": "add_value", "slot": "mainhand"},
            {"type": "minecraft:attack_speed", "id": "minecraft:base_attack_speed",
             "amount": round(t["speed"] - 4, 2), "operation": "add_value", "slot": "mainhand"}],
        # what enchantments and later recipes go by; written as SNBT so it is stored as an int (a
        # JSON number becomes a byte, 1b, which {svmc_axe:1} does not match)
        "minecraft:custom_data": f"{{svmc_axe:{tier}}}",
    }


def score_text(name):
    return {"score": {"name": name, "objective": "svmc.bench"}, "color": "white"}


def bench_files():
    """sneak-right-click a crafting table: axe upgrades, the SVMC wooden axe, the Poison Dagger"""
    run = f"data/{NS}/function/bench"
    hand = "execute if items entity @s weapon.mainhand"
    box = "@e[type=minecraft:interaction,tag=svmc.bench"
    plank_tag, ball = "#minecraft:wooden_tool_materials", f'{BALL_ITEM}[minecraft:custom_data~{{svmc_poison_ball:true}}]'

    def refuse(*parts):
        return [f"title @s actionbar {json.dumps(['', *parts], ensure_ascii=False)}",
                "playsound minecraft:entity.villager.no player @s ~ ~ ~ 0.7 1.2", "return fail"]

    def done(title, pitch):
        return [f"execute at {box},distance=..8,sort=nearest,limit=1] positioned ~ ~1.05 ~ run function {NS}:bench/burst",
                f"playsound minecraft:entity.player.levelup player @s ~ ~ ~ 0.6 {pitch}",
                f"title @s actionbar {json.dumps(title, ensure_ascii=False)}"]

    files = {
        f"data/{NS}/predicate/sneaking.json": text({"type": "minecraft:entity_properties", "entity": "this",
                                                    "predicate": {"minecraft:flags": {"is_sneaking": True}}}),
        f"data/{NS}/tags/item/bench_tools.json": text(
            {"values": ["minecraft:wooden_axe", "minecraft:wooden_sword", "minecraft:stick"]}),
        # for enchantments' supported_items: the base axe and every upgrade (all wooden axes underneath)
        f"data/{NS}/tags/item/upgrade_axes.json": text({"values": ["minecraft:wooden_axe"]}),
        f"data/{NS}/advancement/bench/click.json": text({
            "criteria": {"click": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": {
                "type": "minecraft:entity_properties", "entity": "this",
                "predicate": {"minecraft:entity_type": "minecraft:interaction",
                              "minecraft:nbt": '{Tags:["svmc.bench"]}'}}}}},
            "requirements": [["click"]], "rewards": {"function": f"{NS}:bench/click"}}),
        f"{run}/tick.mcfunction": function(
            "# a click box lives 2 ticks unless the player is still sneaking at it",
            f"scoreboard players remove {box}] svmc.bench 1",
            f"kill {box},scores={{svmc.bench=..0}}]",
            f"execute as @a[gamemode=!spectator,predicate={NS}:sneaking] if items entity @s weapon.mainhand "
            f"#{NS}:bench_tools at @s anchored eyes positioned ^ ^ ^ run function {NS}:bench/look"),
        f"{run}/look.mcfunction": function("# up to 4.6 blocks, a survival player's reach",
                                           "scoreboard players set #ray svmc.bench 23",
                                           f"function {NS}:bench/ray"),
        f"{run}/ray.mcfunction": function(
            f"execute if block ~ ~ ~ minecraft:crafting_table align xyz positioned ~0.5 ~ ~0.5 run return run function {NS}:bench/at",
            "execute unless block ~ ~ ~ #minecraft:replaceable run return 0",
            "scoreboard players remove #ray svmc.bench 1",
            f"execute if score #ray svmc.bench matches 1.. positioned ^ ^ ^0.2 run function {NS}:bench/ray"),
        f"{run}/at.mcfunction": function(
            "# At the bottom centre of the crafting table: keep its click box, or make one a bit",
            "# bigger than the block so the click lands on the box and not on the table.",
            f"execute positioned ~ ~-0.01 ~ as {box},distance=..0.05,limit=1] run return run scoreboard players set @s svmc.bench 2",
            'summon minecraft:interaction ~ ~-0.01 ~ {Tags:["svmc.bench"],width:1.02f,height:1.02f,response:1b}',
            f"execute positioned ~ ~-0.01 ~ run scoreboard players set {box},distance=..0.05,limit=1] svmc.bench 2"),
        f"{run}/click.mcfunction": function(
            "# As a player who sneak-right-clicked a crafting table; what is in hand decides the craft.",
            f"advancement revoke @s only {NS}:bench/click",
            f"execute as {box},distance=..8] run data remove entity @s interaction",
            "# a box another player is sneaking at must not craft for someone who just wanted the table",
            f"execute unless predicate {NS}:sneaking run return 0",
            *[f"{hand} minecraft:wooden_axe[minecraft:custom_data~{{svmc_axe:{n - 1}}}] run return run function {NS}:bench/axe_{n}"
              for n in sorted(AXE_TIERS)[1:]],
            f"{hand} minecraft:wooden_axe[minecraft:custom_data~{{svmc_axe:{max(AXE_TIERS)}}}] run return run function {NS}:bench/top",
            f'{hand} minecraft:wooden_axe[minecraft:item_model="{BASE_AXE_MODEL}"] run return run function {NS}:bench/axe_1',
            f"{hand} minecraft:wooden_axe run return run function {NS}:bench/vanilla_axe",
            f'{hand} minecraft:wooden_sword[minecraft:item_model="minecraft:wooden_sword"] run return run function {NS}:bench/dagger',
            f"{hand} minecraft:stick run return run function {NS}:bench/wooden_axe"),
        f"{run}/burst.mcfunction": function(
            "particle minecraft:happy_villager ~ ~ ~ 0.35 0.15 0.35 0 16",
            "particle minecraft:composter ~ ~ ~ 0.3 0.1 0.3 0 10",
            "playsound minecraft:block.smithing_table.use player @a ~ ~ ~ 1 1"),
        f"{run}/top.mcfunction": function(*refuse(line("This axe is fully upgraded", "#E3B45F"))[:2]),
        f"{run}/vanilla_axe.mcfunction": function(*refuse(line("Only the SVMC wooden axe can be upgraded", "#E8C07A"))),
        f"{run}/wooden_axe.mcfunction": function(
            "# a stick in hand: the SVMC wooden axe, from the planks and sticks in the inventory",
            f"execute store result score #planks svmc.bench run clear @s {plank_tag} 0",
            "execute store result score #sticks svmc.bench run clear @s minecraft:stick 0",
            f"execute if score #planks svmc.bench matches ..{BENCH_AXE['planks'] - 1} run return run function {NS}:bench/no_wood",
            f"execute if score #sticks svmc.bench matches ..{BENCH_AXE['sticks'] - 1} run return run function {NS}:bench/no_wood",
            f"clear @s {plank_tag} {BENCH_AXE['planks']}",
            f"clear @s minecraft:stick {BENCH_AXE['sticks']}",
            f'give @s minecraft:wooden_axe[minecraft:item_model="{BASE_AXE_MODEL}"]',
            *done(line("Wooden Axe", "#E3B45F"), 1.0)),
        f"{run}/no_wood.mcfunction": function(*refuse(
            line(f"A wooden axe needs {BENCH_AXE['planks']} planks and {BENCH_AXE['sticks']} sticks", "#E8C07A"))),
        f"{run}/dagger.mcfunction": function(
            "# a plain wooden sword in hand: the Poison Dagger (the sword keeps its wear and enchantments)",
            f"execute store result score #have svmc.bench run clear @s {ball} 0",
            f"execute if score #have svmc.bench matches ..{BENCH_DAGGER_BALLS - 1} run return run function {NS}:bench/no_balls",
            f"clear @s {ball} {BENCH_DAGGER_BALLS}",
            f"item modify entity @s weapon.mainhand {NS}:dagger",
            *done(gradient("Poison Dagger", "#E9FF7A", "#3FA34D"), 0.8)),
        f"{run}/no_balls.mcfunction": function(*refuse(
            line(f"The Poison Dagger needs {BENCH_DAGGER_BALLS} Poison Balls, you have ", "#E8C07A"), score_text("#have"))),
        f"data/{NS}/item_modifier/dagger.json": text(
            {"type": "minecraft:set_components", "components": dagger_components()}),
    }
    for n, t in AXE_TIERS.items():
        need = 4 * t["logs_per_arm"]
        files[f"{run}/axe_{n}.mcfunction"] = function(
            f"# Upgrade {n}: {need} of any log from the inventory (the axe keeps its wear and enchantments)",
            f"execute store result score #have svmc.bench run clear @s #minecraft:logs 0",
            f"execute if score #have svmc.bench matches ..{need - 1} run return run function {NS}:bench/short_{n}",
            f"clear @s #minecraft:logs {need}",
            f"item modify entity @s weapon.mainhand {NS}:axe/upgrade_{n}",
            *done(["", gradient(*t["name"]), line(f"  Upgrade {n}", "#E3B45F")], round(0.8 + 0.2 * n, 2)))
        files[f"{run}/short_{n}.mcfunction"] = function(*refuse(
            line(f"Upgrade {n} needs {need} logs, you have ", "#E8C07A"), score_text("#have")))
        modifier = [{"type": "minecraft:set_components", "components": axe_components(n)}]
        if TIER_ENCHANTS.get(n):
            modifier.append({"type": "minecraft:set_enchantments", "enchantments": TIER_ENCHANTS[n], "add": False})
        # one modifier per file in 26.3 (a JSON list does not load); several go in a sequence
        files[f"data/{NS}/item_modifier/axe/upgrade_{n}.json"] = text(
            modifier[0] if len(modifier) == 1 else {"type": "minecraft:sequence", "functions": modifier})
    return files


def datapack():
    files = {"pack.mcmeta": text({"pack": {"description": "SVMC Items 1 - custom items",
                                           "min_format": DATA_FORMAT, "max_format": DATA_FORMAT}})}
    for name, tool in TOOLS.items():
        result = {"id": tool["item"], "components": {"minecraft:item_model": f"{NS}:{name}"}}
        # same file name as the vanilla recipe, so it replaces it
        files[f"data/minecraft/recipe/{tool['item'].split(':')[1]}.json"] = text(dict(tool["recipe"], result=result))

    files[f"data/{NS}/recipe/poison_dagger.json"] = text({
        "type": "minecraft:crafting_shaped", "category": "equipment",
        "key": {"P": BALL_ITEM, "S": "minecraft:wooden_sword"},
        "pattern": [" P ", "PSP", " P "],
        "result": {"id": "minecraft:wooden_sword", "components": dagger_components()}})
    # the recipe book learns it with the first Poison Ball
    files[f"data/{NS}/advancement/poison_dagger_recipe.json"] = text({
        "criteria": {"ball": {"trigger": "minecraft:inventory_changed",
                              "conditions": {"items": [{"items": BALL_ITEM}]}}},
        "rewards": {"recipes": [f"{NS}:poison_dagger"]}})

    files.update(venom_files())
    files.update(bench_files())
    files.update(domino_files())

    for kind, (chance, count) in DROPS.items():
        files[f"data/{NS}/loot_table/drops/{kind}.json"] = text({"type": "minecraft:generic", "pools": [{
            "rolls": 1, "condition": {"type": "minecraft:random_chance", "chance": chance},
            "entries": [{"type": "minecraft:item", "name": BALL_ITEM, "modifier": [
                {"type": "minecraft:set_components", "components": ball_components()},
                {"type": "minecraft:set_count", "count": count}]}]}]})
        # the Rotcap pack runs this hook once for each dead one; one that withers at dawn drops nothing
        files[f"data/{NS}/function/drop/{kind}.mcfunction"] = function(
            "execute if entity @s[tag=rc.withered] run return 0",
            f"execute if entity @s[tag=svmc.sure] run return run loot spawn ~ ~0.5 ~ loot {NS}:drops/sure",
            f"loot spawn ~ ~0.5 ~ loot {NS}:drops/{kind}")
        files[f"data/rotcap/tags/function/hook/{kind}/on_death.json"] = text({"values": [f"{NS}:drop/{kind}"]})
    files.update(film_files())
    return files


def film_files():
    """for recording: a Sporeling at the edge of Glum's clearing that is sure to drop one ball"""
    return {
        f"data/{NS}/loot_table/drops/sure.json": text({"type": "minecraft:generic", "pools": [{
            "rolls": 1, "entries": [{"type": "minecraft:item", "name": BALL_ITEM, "modifier": [
                {"type": "minecraft:set_components", "components": ball_components()}]}]}]}),
        f"data/{NS}/function/film/sporeling.mcfunction": function(
            "scoreboard players set #found rc.tmp 0",
            "function rotcap:ambush/sporeling",
            "# no Glum near, or no open spot: rotcap:ambush has said so",
            "execute unless score #found rc.tmp matches 1 run return fail",
            "execute as @e[type=minecraft:husk,tag=rc.fresh,limit=1] on passengers run tag @s add svmc.sure"),
    }


def resources():
    files = {"pack.mcmeta": text({"pack": {"description": "SVMC Items 1 - textures",
                                           "min_format": RESOURCE_FORMAT, "max_format": RESOURCE_FORMAT}})}
    looks = {name: "handheld" for name in TOOLS}
    looks.update(poison_ball="generated", poison_dagger="handheld")
    looks.update({f"axe_upgrade_{n}": "handheld" for n in AXE_TIERS})
    for name, parent in looks.items():
        png = (HERE / "textures" / f"{name}.png").read_bytes()
        width, height = struct.unpack(">II", png[16:24])
        if width != height or width & (width - 1):
            sys.exit(f"{name}.png must be square with a power-of-two size, not {width}x{height}")
        files[f"assets/{NS}/textures/item/{name}.png"] = png
        files[f"assets/{NS}/models/item/{name}.json"] = text(
            {"parent": f"minecraft:item/{parent}", "textures": {"layer0": f"{NS}:item/{name}"}})
        files[f"assets/{NS}/items/{name}.json"] = text(
            {"model": {"type": "minecraft:model", "model": f"{NS}:item/{name}"}})
    return files


def main():
    for file_name, files in (("SVMC_Items1.zip", datapack()), ("SVMC_Items1_resources.zip", resources())):
        with zipfile.ZipFile(HERE / file_name, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(files):
                info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, files[path])
        print(f"built {file_name}: {len(files)} files")


if __name__ == "__main__":
    main()
