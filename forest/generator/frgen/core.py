"""Load, tick, config storage, block tags and the hooks that connect the three systems."""
from . import config as C

OBJECTIVES = {
    "cfg": "mirror of storage forest:config (fake players #key)",
    "tmp": "scratch registers, only meaningful inside one function chain",
    # per player (chopping)
    "tx": "aimed log x", "ty": "aimed log y", "tz": "aimed log z", "dim": "aimed log dimension",
    "mult": "applied break-time multiplier in percent", "age": "ticks since the tree was counted",
    "tool": "vanilla log speed of the held tool the multiplier was worked out for",
    "bonus": "extra % break speed of the held tool (hook chop_bonus) the multiplier was worked out for",
    "pid": "player number, so a Domino chain finds its player (#next = last one given)",
    "left": "Domino chain marker: trees still to topple",
    # per player (tracking)
    "bx": "aimed tree base x", "by": "aimed tree base y", "bz": "aimed tree base z",
    "ok": "1 = aimed tree verified natural", "n": "logs attached to the aimed tree",
    # per tree (marker); fr.sp is also cached per player
    "sp": "species", "stage": "0 felled, 1 stump, 2 sapling, 3 young tree",
    "var": "young-tree shape", "tries": "placement attempts",
    "id": "random id linking a tree to its temporary displays",
    "dur": "regrowth length in ticks", "t2": "game time: sapling", "t3": "game time: small tree",
    "t4": "game time: full tree", "next": "game time of the next attempt",
    "kind": "animation kind", "t": "animation tick", "beat": "game time of the last animation step",
    "bt": "canopy burst tick (timber_fall 0)",
    "h": "highest trunk log that fell", "logs": "logs that fell", "strip": "stripped logs that fell",
    # rotten trees (rot marker)
    "chops": "rotten tree: bottom-log chops taken", "last": "rotten tree: game time of the last chop",
}

# per player: the vanilla "mined" statistic of every slowed log, a fallback for fell detection
MINED = {f"m{i}": block for i, block in enumerate(
    block for family in C.FAMILIES.values() for block in (family["log"], family["stripped"]))}


def generate(p):
    load = [f"# {C.PREFIX}.{k}: {v}\nscoreboard objectives add {C.PREFIX}.{k} dummy" for k, v in OBJECTIVES.items()]
    load += [f"scoreboard objectives add {C.PREFIX}.{k} minecraft.mined:{block.replace(':', '.')}" for k, block in MINED.items()]
    load += [f"scoreboard players set #{n} fr.tmp {n}" for n in (-1, 20, 90, 100, 360, 24000)]
    load += [
        "function forest:config/defaults",
        "function forest:config/sync",
        "function forest:mobs/events",
        "data modify storage forest:config installed set value 1b",
        f"schedule function forest:regrow/loop {C.BUILD['loop_ticks']}t replace",
        "schedule function forest:anim/loop 1t replace",
        "schedule function forest:mobs/loop 1t replace",
        "scoreboard players set #domino fr.tmp 0",
        "schedule function forest:domino/loop 1t replace",
        "function forest:rot/load",
    ]
    p.fn("load", "Runs on /reload and world load. Safe to run repeatedly.", load)
    p.json("data/minecraft/tags/function/load.json", {"values": ["forest:load"]})
    p.json("data/minecraft/tags/function/tick.json", {"values": ["forest:tick"]})
    p.fn("tick", """
        Chopping system entry point. Per player outside the target biome this is 3 commands.
        The guard stops everything after /function forest:uninstall.""", """
        execute unless data storage forest:config {installed:1b} run return 0
        execute as @a[gamemode=!spectator] at @s run function forest:chop/player
        execute if score #no_creepers fr.cfg matches 1 run function forest:mobs/creepers
        """)

    # ---- config
    defaults = []
    for key, (value, lo, hi, doc) in C.RUNTIME.items():
        defaults.append(f"# {key} ({lo}..{hi}): {doc}")
        defaults.append(f"execute unless data storage forest:config {key} run data modify storage forest:config {key} set value {value}")
    for key, value in C.INTERNAL.items():
        defaults.append(f"execute unless data storage forest:config {key} run data modify storage forest:config {key} set value {value}")
    # 2026-12-02: quick regrowth on the same spot, no stump. Worlds made before get it once,
    # over their saved values (later tuning is kept).
    defaults.append("execute unless data storage forest:config {regrow_v:2} run function forest:config/regrow_v2")
    defaults.append("# clearing zones: circles {x, z, r} that stay open")
    defaults.append("execute unless data storage forest:config zones run data modify storage forest:config zones set value []")
    p.fn("config/defaults", """
        THE tunable table as storage (generated from generator/frgen/config.py RUNTIME).
        Only missing keys are written, so tuned values survive /reload.""", defaults)
    p.fn("config/regrow_v2", "Once per world: a sapling right where the tree fell, a full tree within a minute.", [
        *[f"data modify storage forest:config {k} set value {C.RUNTIME[k][0]}" for k in ("regrow_min", "regrow_max", "stump", "scatter")],
        "data modify storage forest:config regrow_v set value 2"])
    p.fn("config/sync", """
        storage forest:config -> scoreboard mirror used for arithmetic. After editing storage
        by hand, run this.""",
         [f"execute store result score #{k} fr.cfg run data get storage forest:config {k}"
          for k in [*C.RUNTIME, *C.INTERNAL]])

    # ---- block tags
    fam = C.FAMILIES
    p.block_tag("poplar_logs", [fam["poplar"]["log"], fam["poplar"]["stripped"]])
    p.block_tag("spruce_logs", [fam["spruce"]["log"], fam["spruce"]["stripped"]])
    p.block_tag("logs", ["#forest:poplar_logs", "#forest:spruce_logs"])
    p.block_tag("poplar_leaves", [s["leaves"] for s in C.SPECIES.values() if s["family"] == "poplar"])
    p.block_tag("spruce_leaves", [s["leaves"] for s in C.SPECIES.values() if s["family"] == "spruce"])
    p.block_tag("natural_leaves", ["#forest:poplar_leaves", "#forest:spruce_leaves"])
    p.block_tag("soil", ["#minecraft:supports_vegetation"])
    p.block_tag("terrain", C.TERRAIN)
    p.block_tag("space_free", C.SPACE_FREE)
    p.block_tag("ray_pass", ["#forest:space_free", "minecraft:water"])
    p.json("data/forest/tags/worldgen/biome/scope_wide.json", {"values": C.SCOPE_WIDE})

    # ---- hooks: the only places where one system calls another
    p.hook("log_broken", ["chop/on_log_broken", "track/on_log_broken"])
    p.hook("log_mined", ["track/check_base"])
    p.hook("tree_felled", ["regrow/on_felled", "anim/on_felled"])
    p.hook("tree_timber", ["anim/on_timber"])
    p.hook("stage_changed", ["anim/on_stage"])
    p.hook("tree_regrown", ["anim/on_regrown"])
    # asked of other packs, as the player: extra break speed % of the held tool, Domino level
    p.hook("chop_bonus", ["chop/bonus_none"])
    p.hook("domino_level", ["domino/level_none"])
    # rotten trees (rot.py): a woken tree for another pack to raise a monster from, any trunk landing
    p.hook("rotten_wake", ["rot/wake_none"])
    p.hook("trunk_impact", ["rot/impact_none"])
