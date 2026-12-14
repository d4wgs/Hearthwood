"""THE data table. Every tunable number in the pack lives in this file.

RUNTIME values are copied into `storage forest:config` and can be changed in game with
`/function forest:tune {key:"...",value:N}`. When this becomes a Paper plugin, RUNTIME
is the config.yml.

BUILD values shape the generated commands (scan sizes, animation timing, tree shapes).
Changing one means re-running `python forest/generator/build.py`.
"""

import random

NAMESPACE = "forest"
PREFIX = "fr"
PACK_NAME = "SVMC_Forest1"
PACK_FORMAT = 121  # Java 26.3: data_pack_version 121.0
DESCRIPTION = "SVMC Forest 1 - slow chopping and a regrowing Dappled Forest"

# key: (default, minimum, maximum, help)
RUNTIME = {
    "chop_mult":       (6,    1, 20,       "axes: forest logs take this many times longer to break"),
    "size_pct":        (25,   0, 100,      "axes, bottom log: extra % of break time per additional log"),
    "hand_mult":       (4,    1, 20,       "fists and other tools: forest logs take this many times longer"),
    "hand_size_pct":   (8,    0, 100,      "fists, bottom log: extra % of break time per additional log"),
    "regrow_min":      (30,   1, 86400,    "shortest regrowth, seconds of game time"),
    "regrow_max":      (60,   1, 86400,    "longest regrowth, seconds of game time (trees already waiting longer are shortened to it)"),
    "stump":           (0,    0, 1,        "1 = a stripped-log stump stands until the sapling appears; 0 = the sapling appears at once"),
    "sapling_at":      (30,   1, 98,       "with a stump: sapling appears around this % of the regrowth time"),
    "small_at":        (65,   2, 99,       "young tree appears around this % of the regrowth time"),
    "stage_jitter":    (15,   0, 40,       "each tree moves those two points randomly by up to this much"),
    "scatter":         (0,    0, 16,       "the new tree appears up to this far from the stump (0 = same block)"),
    "clearing_buffer": (5,    0, 32,       "no saplings or new trunks this close to a clearing zone"),
    "retry":           (60,   1, 3600,     "seconds to wait after a blocked growth attempt"),
    "spawn_exclusion": (0,    0, 30000,    "no regrowth within this many blocks of spawn_x/spawn_z (0 = off)"),
    "spawn_x":         (0,    -30000000, 30000000, "centre of the exclusion circle (see set_spawn)"),
    "spawn_z":         (0,    -30000000, 30000000, "centre of the exclusion circle (see set_spawn)"),
    "batch_size":      (2,    1, 50,       "most trees processed per regrowth pass (one pass every 5 ticks)"),
    "near_range":      (96,   16, 256,     "stumps only grow while a player is within this many blocks"),
    "biome_scope":     (0,    0, 2,        "0 = Dappled Forest, 1 = also taiga/snowy taiga/grove, 2 = every biome"),
    "timber_fall":     (1,    0, 1,        "1 = cutting the bottom log topples the whole tree"),
    "trunk_spacing":   (1,    1, 2,        "free blocks kept between a new trunk and its neighbours"),
    "day_mobs_off":    (1,    0, 1,        "1 = no monsters in the daytime"),
    "night_mobs_off":  (1,    0, 1,        "1 = no monsters at night either"),
    "passive_off":     (1,    0, 1,        "1 = no animals except sheep, cows and chickens"),
    "no_creepers":     (1,    0, 1,        "1 = no creepers at any time of day"),
    "night_start":     (12500, 0, 23999,   "time of day when monsters are allowed again"),
    "day_start":       (23500, 0, 23999,   "time of day when monsters are removed again"),
    "wear_per_log":    (1,    0, 10,       "axes: extra durability lost per additional log when a whole tree topples (0 = off)"),
    "domino_radius":   (6,    1, 10,       "Domino enchantment: the next tree stands at most this far from the one that just fell (up to domino_reach)"),
    "domino_delay":    (12,   1, 100,      "Domino enchantment: ticks between one tree falling and the next"),
    "rot_pct":         (5,    0, 100,      "chance in % that a natural poplar is rotten inside (decided by where it stands; 0 = none)"),
    "rot_chop_pct":    (34,   1, 100,      "rotten tree: each of the three bottom-log chops takes this % of a normal felling chop"),
    "rot_capling":     (12,   1, 200,      "rotten tree with at least this many logs wakes as a Capling (fewer: three Sporelings)"),
    "rot_shelfback":   (19,   1, 200,      "rotten tree with at least this many logs wakes as a Shelfback"),
    "rot_squash":      (4,    0, 20,       "rotten tree: damage to a player under the falling trunk (half hearts)"),
    "mushroom_pct":    (15,   0, 100,      "chance a poplar sprouts shelf mushrooms on its trunk when it has regrown"),
    "demo_min":        (8,    1, 600,      "demo mode: shortest regrowth in seconds"),
    "demo_max":        (16,   1, 600,      "demo mode: longest regrowth in seconds"),
    "demo_retry":      (1,    1, 60,       "demo mode: retry time in seconds"),
}
# `demo` is stored beside the others but is switched with /function forest:demo {on:1}
INTERNAL = {"demo": 0}

BUILD = {
    # chopping
    "ray_step": 0.2,
    "ray_steps": 25,          # 25 x 0.2 = 5 blocks of reach
    "refresh_ticks": 20,      # re-count the aimed tree this often
    "log_cap": 30,            # more attached logs than this add no more break time
    "chips_base": 20,         # chip burst when a log breaks: base + per attached log
    "chips_per_log": 3,
    # vanilla mining speed of each axe on logs; used so no axe is ever slower than fists
    "axes": {"wooden_axe": 2, "stone_axe": 4, "copper_axe": 5, "iron_axe": 6,
             "diamond_axe": 8, "netherite_axe": 9, "golden_axe": 12},
    "axe_cap_pct": 80,        # an axe takes at most this % of the time fists would
    # Domino enchantment (items pack): the search for the next tree is unrolled up to this radius
    # (domino_radius picks how much of it is used) and this many blocks up and down
    "domino_reach": 10,
    "domino_rise": 3,
    # vanilla durability of each axe (checked against 26.3); wear_per_log needs it to know when an axe is spent.
    # An axe whose max_damage component was changed (the SVMC axe upgrades) is worn to that instead.
    "axe_durability": {"wooden_axe": 59, "stone_axe": 131, "copper_axe": 190, "iron_axe": 250,
                       "diamond_axe": 1561, "netherite_axe": 2031, "golden_axe": 32},
    # regrowth placement
    "scatter_min": 3,         # new trees appear at least this far from the stump (on one axis)
    "scatter_tries": 40,      # attempts before the tree gives up and grows on its stump
    "scatter_wait": 10,       # ticks between attempts
    "ground_search": 4,       # blocks above and below the stump searched for ground
    "zone_max_radius": 128,
    "plant_scan": (5, -4, 6), # sapling placement guard: horizontal reach, lowest and highest offset
    "knock_tiers": [          # (min logs, sound, volume, pitch) - layers add up with tree size
        (1, "minecraft:block.wood.hit", 0.7, 1.0),
        (9, "minecraft:block.wood.break", 0.5, 0.6),
        (13, "minecraft:block.wood.place", 1.0, 0.5),
        (17, "minecraft:block.creaking_heart.hit", 0.8, 0.6),
    ],
    # tree analysis
    "trunk_max": 14,          # trunk logs scanned above the base
    "branch_reach": 4,        # how far a branch may stick out (vanilla poplars: up to 3 seen)
    "leaf_from": 3,           # natural leaves must touch the trunk at or above this height
    "min_trunk": 4,           # fewer vertical logs than this is not a tree (fallen stumps)
    # timber fall: (start tick, angle in degrees, interpolation ticks)
    "fall_keys": [(2, 25, 10), (12, 55, 6), (18, 90, 4)],
    "fall_impact": 22,
    "fall_end": 31,
    # rotten trees: stillness after the fall, ticks the trunk takes to fold into a heap, ticks
    # without a chop before the eyes close, re-breaks ignored this soon (creative), loop period, spore range
    "rot_silence": 20,
    "rot_fold": 8,
    "rot_eyes_idle": 200,
    "rot_debounce": 10,
    "rot_loop": 40,
    "rot_puff_range": 16,
    # canopy burst: horizontal radius, y slices from the top down
    "crumble_radius": 7,
    "crumble_slices": [(13, 16), (9, 12), (5, 8), (0, 4)],
    "crumble_gap": 2,
    # regrowth
    "loop_ticks": 5,
    "min_stage_ticks": 30,    # a sapling or young tree stays visible at least this long
    "mob_ticks": 10,          # how often monsters and animals are swept
    "stump_delay": 20,        # timber_fall 0 only: ticks before the stump appears
    "unloaded_retry": 100,
    "id_range": 2147483646,
    # clearance volumes per target stage: (ring radius, height). Radius 0 = trunk column only
    "clear": {"sapling": (1, 2), "small": (2, 8), "full": (3, 12)},
    "terrain_height": 4,      # natural terrain is tolerated in the ring up to this height
    # grow animations: kind -> (end tick, interpolation ticks, ticks between layers)
    "grow": {"stump": (12, 8, 0), "sapling": (16, 12, 0), "small": (24, 10, 4), "full": (30, 10, 5)},
}

# Entity types by the game's own mob category. Bosses, traders and allays are left alone.
HOSTILE = """blaze bogged breeze camel_husk cave_spider creaking creeper drowned elder_guardian enderman
endermite evoker ghast giant guardian hoglin husk illusioner magma_cube parched phantom piglin
piglin_brute pillager ravager shulker silverfish skeleton slime spider stray sulfur_cube vex
vindicator warden witch wither_skeleton zoglin zombie zombie_horse zombie_nautilus zombie_villager
zombified_piglin""".split()
PASSIVE = """armadillo axolotl bat bee camel cat chicken cod cow dolphin donkey fox frog glow_squid goat
happy_ghast horse llama mooshroom mule nautilus ocelot panda parrot pig polar_bear pufferfish rabbit
salmon sheep skeleton_horse sniffer squid strider tadpole tropical_fish turtle wolf""".split()

# The only animals that spawn and stay.
FARM = ["sheep", "cow", "chicken"]

# biome_scope 0 / 1. Scope 2 skips the biome test.
SCOPE_MAIN = "minecraft:dappled_forest"
SCOPE_WIDE = ["minecraft:dappled_forest", "minecraft:taiga", "minecraft:snowy_taiga", "minecraft:grove"]

# score fr.sp -> species. `grow` is the vanilla feature used for the final tree.
# weight = chance of being picked when a tree regrows. Spruce is 0: it never grows back, but
# the pack still recognises and fells any spruce that is standing.
SPECIES = {
    1: dict(name="red_poplar", weight=200, family="poplar", leaves="minecraft:red_poplar_leaves",
            grow="minecraft:red_poplar"),
    2: dict(name="orange_poplar", weight=240, family="poplar", leaves="minecraft:orange_poplar_leaves",
            grow="minecraft:orange_poplar"),
    3: dict(name="yellow_poplar", weight=90, family="poplar", leaves="minecraft:yellow_poplar_leaves",
            grow="minecraft:yellow_poplar"),
    4: dict(name="spruce", weight=0, family="spruce", leaves="minecraft:spruce_leaves",
            grow="minecraft:spruce"),
}

FAMILIES = {
    "poplar": dict(log="minecraft:poplar_log", stripped="minecraft:stripped_poplar_log",
                   sapling="minecraft:poplar_sapling", branches=True, default_species=2),
    "spruce": dict(log="minecraft:spruce_log", stripped="minecraft:stripped_spruce_log",
                   sapling="minecraft:spruce_sapling", branches=False, default_species=4),
}

# Blocks a growing tree may occupy (all of them are things the biome grows by itself).
SPACE_FREE = [
    "#minecraft:air", "minecraft:short_grass", "minecraft:fern", "minecraft:tall_grass",
    "minecraft:large_fern", "minecraft:leaf_litter", "minecraft:red_shrub",
    "minecraft:brown_mushroom", "minecraft:red_mushroom", "minecraft:shelf_mushroom",
    "minecraft:bush", "minecraft:short_dry_grass", "minecraft:tall_dry_grass",
]
TERRAIN = [
    "#minecraft:substrate_overworld", "minecraft:stone", "minecraft:andesite",
    "minecraft:diorite", "minecraft:granite", "minecraft:gravel",
]
# Sapling items refused (and returned) inside clearing zones: the vanilla #saplings tag.
SAPLINGS = ["oak_sapling", "spruce_sapling", "birch_sapling", "jungle_sapling", "acacia_sapling",
            "dark_oak_sapling", "cherry_sapling", "pale_oak_sapling", "poplar_sapling",
            "mangrove_propagule", "azalea", "flowering_azalea"]

# Young (stage 3) trees. Several shapes per family, generated from fixed seeds so a tree
# can be removed exactly. Logs are (x, y, z, axis), leaves are (x, y, z).
YOUNG_VARIANTS = {"poplar": 6, "spruce": 4}
SIDES = [(1, 0, "x"), (-1, 0, "x"), (0, 1, "z"), (0, -1, "z")]


def _young_poplar(rng, index):
    height = 4 + index % 3
    logs = [(0, y, 0, "y") for y in range(height)]
    if index % 2:
        dx, dz, axis = rng.choice(SIDES)
        logs.append((dx, 3, dz, axis))
    leaves = set()
    low = 2 if height < 6 else 3
    for y in range(low, height + 1):
        edge = y in (low, height)
        for x in (-1, 0, 1):
            for z in (-1, 0, 1):
                if (x and z) and (edge or rng.random() < 0.35):
                    continue
                leaves.add((x, y, z))
        if not edge:
            for dx, dz, _ in rng.sample(SIDES, rng.randint(0, 3)):
                leaves.add((2 * dx, y, 2 * dz))
    leaves |= {(dx, 3, dz) for dx, dz, _ in SIDES}
    leaves.add((0, height + 1, 0))
    taken = {c[:3] for c in logs}
    return dict(logs=logs, leaves=sorted(leaves - taken))


def _young_spruce(rng, index):
    height = 4 + index % 3
    logs = [(0, y, 0, "y") for y in range(height)]
    leaves = {(0, height, 0), (0, height + 1, 0)}
    wide = True
    for y in range(1 + index % 2, height):
        reach = 2 if wide and y < height - 1 else 1
        for x in range(-reach, reach + 1):
            for z in range(-reach, reach + 1):
                if abs(x) + abs(z) <= reach or (reach == 1 and wide and rng.random() < 0.6):
                    leaves.add((x, y, z))
        wide = not wide
    leaves |= {(dx, 3, dz) for dx, dz, _ in SIDES}
    taken = {c[:3] for c in logs}
    return dict(logs=logs, leaves=sorted(leaves - taken))


def young_trees():
    makers = {"poplar": _young_poplar, "spruce": _young_spruce}
    return {family: [makers[family](random.Random(f"{family}-{i}"), i) for i in range(count)]
            for family, count in YOUNG_VARIANTS.items()}


YOUNG = young_trees()

# Temporary display "ghost" of the full tree, shown while it grows: trunk height and
# leaf radius per height. Only every `thin`-th shell cell is drawn to keep entities low.
GHOSTS = {
    "poplar": dict(trunk=9, radius={3: 2, 4: 3, 5: 4, 6: 3, 7: 3, 8: 2, 9: 2, 10: 1, 11: 0}, thin=4),
    "spruce": dict(trunk=6, radius={2: 2, 3: 1, 4: 2, 5: 1, 6: 1, 7: 0}, thin=3),
}
