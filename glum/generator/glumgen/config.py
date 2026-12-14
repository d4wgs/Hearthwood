"""THE data table. Every tunable number lives here.

RUNTIME -> storage glum:config (changed in game with /function glum:tune, a future plugin config).
BUILD   -> baked into functions; change here and rebuild.
"""

PACK_NAME = "SVMC_Glum1"
NAMESPACE = "glum"
PREFIX = "gl"
PACK_FORMAT = 121          # Java 26.3 data pack format, read from the game's version.json
DESCRIPTION = "SVMC Glum 1 - a campfire creature that feeds on poplar trees and grows"

STAGES = (1, 2, 3, 4)
STAGE_NAMES = {1: "Ember", 2: "Hearthling", 3: "Bonfire Spirit", 4: "Hearth Guardian"}

# ONE scale variable per stage: idle height in blocks, flame included. Change and rebuild to resize.
SCALE = {1: 1.0, 2: 2.0, 3: 3.0, 4: 4.0}

# key: (default, min, max, doc)
RUNTIME = {}


def _add(key, value, lo, hi, doc):
    RUNTIME[key] = (value, lo, hi, doc)


for _s, _v in zip(STAGES, (64, 128, 256, 512)):
    _add(f"fuel_max_{_s}", _v, 1, 100000, f"max fuel, {STAGE_NAMES[_s]}")
for _s, _v in zip(STAGES, (20, 15, 10, 6)):
    _add(f"drain_{_s}", _v, 1, 3600, f"seconds to burn 1 fuel, {STAGE_NAMES[_s]}")
for _s, _v in zip(STAGES[:3], (512, 1280, 2560)):
    _add(f"grow_{_s}", _v, 1, 1000000, f"growth points to leave {STAGE_NAMES[_s]}")
_add("grow_min_pct", 50, 0, 99, "fuel must be above this percent to grow")
_add("happy_pct", 60, 1, 100, "fuel percent above which idle looks content")
_add("hungry_pct", 20, 0, 99, "fuel percent below which Glum looks hungry")
_add("start_fuel_pct", 10, 0, 100, "fuel a newly placed Glum starts with, percent")
_add("starve_s", 600, 1, 86400, "seconds at 0 fuel before dropping a stage")

# He eats only what poplar trees drop. The rarer the thing, the more one of it gives.
FOODS = {  # key: (items, (food, XP, health) per item)
    "stick": (["minecraft:stick"], (1, 1, 1)),             # common, and 8 can be crafted from a log
    "log": (["#minecraft:poplar_logs"], (8, 8, 8)),        # logs and wood, stripped or not
    "sapling": (["minecraft:poplar_sapling"], (12, 16, 14)),  # leaves, 1 in 20
    "mushroom": (["minecraft:shelf_mushroom"], (24, 40, 40)),  # leaves, 1 in 200
}
FAVORITES = ["minecraft:shelf_mushroom"]    # a bigger Happy
VALUES = (("food", "hunger filled"), ("xp", "experience"), ("hp", "health healed"))
for _n, (_prefix, _doc) in enumerate(VALUES):
    for _k, (_, _values) in FOODS.items():
        _add(f"{_prefix}_{_k}", _values[_n], 0, 10000, f"{_doc} per {_k}")

# bump when the food defaults change: worlds that already stored the old ones take the new
FOOD_REVISION = 2
FOOD_KEYS = [k for k in RUNTIME if k.split("_")[0] in ("food", "xp", "hp")]
OLD_FOOD_KEYS = ["food_stripped_log", "food_planks", "food_apple", "food_charcoal"]

_add("meal_cap", 16, 1, 99, "most items eaten from one stack per meal")
_add("thrown_only", 1, 0, 1, "1 = only items thrown by a player are noticed")
for _s, _v in zip(STAGES, (15, 18, 21, 25)):
    _add(f"reach_{_s}", _v, 5, 80, f"feeding radius in tenths of a block, {STAGE_NAMES[_s]}")

_add("anim_range", 48, 8, 128, "animate only with a player this close")
_add("curious_range", 8, 1, 64, "curious and turning radius")
_add("sleep_range", 16, 1, 64, "no player this close means he may sleep")
_add("sleep_after_s", 30, 1, 3600, "seconds alone before sleeping")
_add("turn_speed", 22, 1, 90, "most degrees turned per update (every 4 ticks)")
_add("curious_t", 60, 5, 1200, "ticks of curiosity when someone arrives")
_add("happy_t", 60, 5, 1200, "ticks of happy after food")
_add("joy_t", 80, 5, 1200, "ticks of big happy after a favorite")

for _s, _v in zip(STAGES, (8, 10, 12, 13)):
    _add(f"light_{_s}", _v, 0, 15, f"idle light level, {STAGE_NAMES[_s]}")
_add("light_fed", 2, 0, 15, "extra light when content or happy")
_add("light_hungry", 5, 0, 15, "light lost when hungry")
_add("light_sleep", 4, 0, 15, "light lost when asleep")

for _s, _v in zip(STAGES, (60, 100, 160, 240)):
    _add(f"health_max_{_s}", _v, 1, 100000, f"max health, {STAGE_NAMES[_s]}")
_add("heal_s", 3, 1, 3600, "seconds for each point of health healed")
_add("heal_pct", 60, 0, 99, "fuel must be above this percent to heal")
_add("hurt_delay_s", 10, 0, 600, "seconds after a hit before healing resumes")
_add("hurt_pct", 30, 0, 99, "health percent below which he looks hurt")
_add("attacked_t", 100, 5, 1200, "ticks the under attack mood lasts after a hit")
_add("shield_s", 10, 0, 600, "seconds of safety after losing a stage or relighting")
_add("recover_pct", 50, 1, 100, "health percent after losing a stage or relighting")
_add("grow_health_pct", 50, 0, 100, "health percent needed to grow")
_add("hud", 1, 0, 1, "1 = show mood, health and growth under his name")

_add("attack", 1, 0, 1, "1 = he strikes Rotcaps that come close")
for _key, _values, _lo, _hi, _doc in (
        ("atk_damage", (2, 4, 6, 9), 0, 1000, "damage per blow, half hearts"),
        ("atk_burn", (2, 3, 4, 5), 0, 60, "seconds a struck mob burns"),
        ("atk_knock", (30, 33, 36, 40), 0, 80, "knockback, tenths of a block"),
        ("atk_reach", (23, 28, 33, 38), 10, 80, "reach, tenths of a block"),
        ("atk_wait", (120, 100, 85, 70), 24, 1200, "ticks from one blow to the next")):
    for _s, _v in zip(STAGES, _values):
        _add(f"{_key}_{_s}", _v, _lo, _hi, f"{_doc}, {STAGE_NAMES[_s]}")
_add("knock_scale", 242, 1, 1000, "tuning of the knockback push; the distance is atk_knock")

_add("freeze", 0, 0, 1, "filming: hunger stops")
_add("fast", 0, 0, 1, "filming: fast drain and growth")
_add("fast_drain", 30, 1, 1000, "fast mode: drain multiplier")
_add("fast_growth", 8, 1, 1000, "fast mode: growth multiplier")
_add("fast_starve_s", 20, 1, 3600, "fast mode: seconds at 0 fuel before a stage drop")

# mood score (gl.mood), readable by other packs
MOODS = {0: "sleeping", 1: "hungry", 2: "idle", 3: "content", 4: "curious", 5: "eating", 6: "happy",
         7: "hurt", 8: "under attack", 9: "gone out", 10: "fighting"}

# bump when the attack defaults change: worlds that already stored the old ones take the new
ATTACK_REVISION = 2
ATTACK_KEYS = [k for k in RUNTIME if k.startswith("atk_")] + ["knock_scale"]

BUILD = {
    # chance for one broken or decayed poplar leaf to drop a shelf mushroom, by Fortune level
    "mushroom_drop": (0.005, 0.0056, 0.0063, 0.0083),
    "frames": 12,             # keyframes per expression loop
    "slow_ticks": 20,         # hunger, mood, light, growth check
    "culling": 10.0,          # display culling box, blocks
    "item_scale": {1: 0.35, 2: 0.55, 3: 0.75, 4: 0.95},
}

OBJECTIVES = {
    "cfg": "mirror of storage glum:config (fake players #key)",
    "tmp": "scratch registers, only meaningful inside one function chain",
    "hook": "values handed to #glum:on_* listeners",
    "id": "per Glum: stable id",
    "stage": "per Glum (readable): 1 Ember .. 4 Hearth Guardian",
    "fuel": "per Glum (readable): fuel",
    "growth": "per Glum (readable): growth points toward the next stage",
    "mood": "per Glum (readable): 0 sleeping 1 hungry 2 idle 3 content 4 curious 5 eating 6 happy 7 hurt 8 under attack 9 out",
    "health": "per Glum (readable): health", "out": "per Glum (readable): 1 = his flame is out",
    "hit": "per Glum: game time of the last damage", "shield": "per Glum: game time his protection ends",
    "heal": "per Glum: ticks toward the next health point", "hud": "per Glum: what the overhead display shows, -1 none",
    "swing": "per Glum: ticks until he may strike again", "hits": "per Glum: blows landed",
    "meals": "per Glum: meals eaten", "born": "per Glum: game time he was first seen",
    "stagger": "per struck mob: ticks until it may walk", "pid": "per player and menu: whose menu it is",
    "live": "per menu: the tick it was last looked past", "cstage": "per menu: the stage it was painted for",
    "t": "per Glum: tick slot 1..20", "lag": "per Glum: 0..4 ticks of offset between neighbours", "anim": "per Glum: 1 = a player is close enough to animate",
    "expr": "per Glum: expression being played", "f": "per Glum: keyframe", "w": "per Glum: ticks to next keyframe",
    "blink": "per Glum: eyes shut", "seq": "per Glum: running sequence", "st": "per Glum: sequence tick",
    "hold": "per Glum: ticks left of a reaction", "hexpr": "per Glum: reaction expression",
    "force": "per Glum: forced expression for filming, -1 none", "demo": "per Glum: expression tour ticks left",
    "near": "per Glum: someone was close last time", "seen": "per Glum: game time a player was last in sleep range",
    "yaw": "per Glum: facing, tenths of a degree", "last": "per Glum: game time of last hunger update",
    "acc": "per Glum: ticks toward the next fuel point", "zero": "per Glum: game time fuel ran out, -1 not starving",
    "ly": "per Glum: height of his light block", "lvl": "per Glum: light level placed, -1 none",
    "ver": "per Glum: model build he is wearing", "to": "per Glum: stage being changed to",
    "fav": "per Glum: meal in progress is a favorite",
}
