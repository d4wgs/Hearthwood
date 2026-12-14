"""THE tables: every quest, NPC and building in the game. Add or change things here and rebuild:

    python hearth/generator/build.py

What each field means is in schema.py. The build checks the tables and stops on mistakes
(unknown keys, a quest that requires itself, a layout that is not a rectangle, ...).
These are first examples to build on; change them freely.
"""
from .schema import Building, Goal, Level, Npc, Producer, Quest, Reward

LOGS = ["minecraft:poplar_log", "minecraft:poplar_wood", "minecraft:stripped_poplar_log", "minecraft:stripped_poplar_wood"]


# ================================================================ NPCs
NPCS = {n.key: n for n in [
    Npc("birch", "Old Birch", "Woodwarden", "entity/player/wide/noor", "#d9b26f",
        greetings=("The poplars remember every axe. Cut kindly.",
                   "Glum was a spark when I found him. Keep him burning.",
                   "Toadstools hate the light. Remember that when night falls."),
        idle="Nothing more for now. Keep the little flame fed.",
        at=(-698, 72, 291)),
    Npc("moss", "Moss", "Wandering Trader", "entity/player/wide/efe", "#8fc46a",
        greetings=("Logs for mushrooms, fair and square.",
                   "I walk these woods all year. The rot gets bolder every night.",
                   "Bring me timber and I'll make it worth your while."),
        idle="Come back when you've got wood to spare.",
        at=(-697, 72, 300)),
]}


# ================================================================ buildings
WOOD = {
    "P": "minecraft:poplar_planks",
    "L": "minecraft:poplar_log[axis=y]",
    "S": "minecraft:poplar_slab[type=bottom]",
    "B": "minecraft:barrel[facing={front}]",
    "U": "minecraft:barrel[facing=up]",
    "H": "minecraft:lantern[hanging=true]",
    "D": "minecraft:podzol",
    "M": "minecraft:moss_block",
    "_": "minecraft:air",
}

BUILDINGS = {b.key: b for b in [
    Building(
        "woodshed", "Woodshed", "A roof over your logs, with barrels to keep them in.", WOOD,
        icon="minecraft:barrel", zone=5,
        levels=[
            # rows go from the back (far from you) to the front (where you stand)
            Level(cost=(("minecraft:poplar_log", 12),), layers=[
                ["PPPPP", "PPPPP", "PPPPP", "PPPPP"],
                ["LB_BL", "_____", "_____", "L___L"],
                ["L___L", "_____", "_____", "L___L"],
                ["L___L", "__H__", "_____", "L___L"],
                ["SSSSS", "SSSSS", "SSSSS", "SSSSS"],
            ]),
            Level(cost=(("minecraft:poplar_planks", 24), ("minecraft:stick", 8)), layers=[
                ["PPPPP", "PPPPP", "PPPPP", "PPPPP"],
                ["LBBBL", "P___P", "P___P", "L___L"],
                ["LPPPL", "P___P", "P___P", "L___L"],
                ["LPPPL", "P_H_P", "P___P", "L___L"],
                ["SSSSS", "SSSSS", "SSSSS", "SSSSS"],
            ]),
        ]),
    Building(
        "mushroom_farm", "Mushroom Shelf Farm", "Damp logs that grow shelf mushrooms into a barrel.", WOOD,
        icon="minecraft:shelf_mushroom", zone=4,
        levels=[
            Level(cost=(("minecraft:poplar_log", 8), ("minecraft:shelf_mushroom", 1)),
                  produce=Producer(at=(1, 1, 1), item="minecraft:shelf_mushroom", every=120), layers=[
                ["DDD", "DMD", "DDD"],
                ["L_L", "_U_", "L_L"],
                ["L_L", "___", "L_L"],
                ["SSS", "SSS", "SSS"],
            ]),
            Level(cost=(("minecraft:poplar_log", 16), ("minecraft:shelf_mushroom", 4)),
                  produce=Producer(at=(1, 1, 1), item="minecraft:shelf_mushroom", every=60), layers=[
                ["MDM", "DMD", "MDM"],
                ["LLL", "LU_", "L_L"],
                ["L_L", "L__", "L_L"],
                ["SSS", "SSS", "SSS"],
            ]),
        ]),
]}


# ================================================================ quests
def feed(n, text, items=None):
    return Goal("feed", n, items, text)


QUESTS = {q.key: q for q in [
    Quest("first_spark", "First Spark", "Fell a poplar and feed Glum his first logs.", icon="minecraft:poplar_log",
          steps=[Goal("fell", 1, text="Fell a poplar (cut its bottom log)"),
                 feed(4, "Feed Glum 4 poplar logs", LOGS)],
          rewards=[Reward("xp", count=30), Reward("item", "minecraft:bread", 4)]),
    Quest("meet_birch", "The Woodwarden", "Someone is watching over the clearing.", icon="minecraft:poplar_sapling",
          requires=("first_spark",), steps=[Goal("talk", 1, "birch", "Talk to Old Birch")],
          rewards=[Reward("xp", count=10)]),
    Quest("shelf_life", "Shelf Life", "Glum's favorite food grows on the poplar trunks.", icon="minecraft:shelf_mushroom",
          giver="birch", requires=("meet_birch",),
          steps=[feed(1, "Feed Glum a shelf mushroom", ["minecraft:shelf_mushroom"])],
          rewards=[Reward("blueprint", "woodshed"), Reward("xp", count=20)]),
    Quest("raise_shed", "A Roof for the Logs", "Use the Woodshed blueprint: hold it and right-click.", icon="minecraft:barrel",
          giver="birch", requires=("shelf_life",), frame="goal",
          steps=[Goal("build", 1, "woodshed", "Build the Woodshed")],
          rewards=[Reward("blueprint", "mushroom_farm"), Reward("blueprint", "woodshed", 2), Reward("xp", count=40)]),
    Quest("dawn_patrol", "Dawn Patrol", "The toadstools come at night. Meet them.", icon="minecraft:iron_axe",
          requires=("first_spark",), steps=[Goal("kill", 3, text="Kill 3 Rotcaps")],
          rewards=[Reward("item", "minecraft:iron_axe", 1)]),
    Quest("night_watch", "Hold the Line", "Stay by Glum through a whole raid.", icon="minecraft:shield",
          requires=("dawn_patrol",), frame="challenge",
          steps=[Goal("event", 1, "raid_over", "Be near Glum when the night raid ends")],
          rewards=[Reward("xp", count=60)]),
    Quest("growing_flame", "Hearthling", "Feed Glum until he grows.", icon="minecraft:campfire",
          requires=("raise_shed",), frame="goal",
          steps=[Goal("stage", 1, 2, "Help Glum grow into a Hearthling")],
          rewards=[Reward("xp", count=50)]),
    Quest("meet_moss", "A Traveller", "A trader has set up near the clearing.", icon="minecraft:bundle",
          requires=("first_spark",), steps=[Goal("talk", 1, "moss", "Talk to Moss")]),
    Quest("timber", "Timber!", "Moss needs a steady hand with an axe.", icon="minecraft:stone_axe",
          giver="moss", requires=("meet_moss",),
          steps=[Goal("stat", 32, "minecraft.mined:minecraft.poplar_log", "Chop 32 poplar logs")],
          rewards=[Reward("item", "minecraft:shelf_mushroom", 2), Reward("xp", count=20)]),
    Quest("log_trade", "Logs for Mushrooms", "A trade you can make again and again.", icon="minecraft:shelf_mushroom",
          giver="moss", requires=("meet_moss",), repeatable=True,
          steps=[Goal("have", 16, "minecraft:poplar_log", "Bring Moss 16 poplar logs", take=True)],
          rewards=[Reward("item", "minecraft:shelf_mushroom", 1)]),
]}
