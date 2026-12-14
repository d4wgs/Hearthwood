"""Domino felling: one cut topples a few more trees, one after another.

Rules
- The forest does not know the enchantment. Another pack (items: svmc:domino) tells it how many
  extra trees the held tool topples: listeners of `#forest:hooks/domino_level` (as the player)
  set #domino_lvl fr.tmp. 0 = none.
- Only a tree the player fells by cutting its bottom log (timber_fall 1) starts a chain. A tree
  toppled by the chain never starts another one (#domino = 1 while it falls).
- Every domino_delay ticks the next tree falls: the nearest bottom log within domino_radius
  blocks (and domino_rise up or down) of the tree that fell last. It goes through the same steps
  as a player's cut: in a forest biome, a verified natural tree (player-built logs fail this),
  not already recorded, and not where regrowth is forbidden (clearing zones and their buffer,
  the spawn exclusion circle), so every domino tree comes back, and not rotten (rot.py). Then its bottom log breaks
  (dropped as an item, none in creative) and the log_broken hook runs as for a player's cut:
  chips, the tree record, wear on the axe, the tree_felled hook (topple, regrowth, quests).
- It falls away from the tree before it. The chain stops when the player no longer holds a
  Domino tool (the axe broke or was put away), leaves, or no tree is in range.
- One marker per running chain (tag fr.domino) at the tree that fell last; it is gone when the
  chain ends. The loop is scheduled only while a chain runs.
"""
from . import config as C

B = C.BUILD
# fall direction (as track/init snaps it): +z south 0, -x west 90, -z north 180, +x east -90
YAW = {"s": 0, "w": 90, "n": 180, "e": -90}
SAVED = ("ok", "n", "sp", "bx", "by", "bz", "tx", "ty", "tz")


def direction(dx, dz):
    if abs(dx) >= abs(dz):
        return "e" if dx > 0 else "w"
    return "s" if dz > 0 else "n"


def rings():
    """ring k: every offset with (k-1)^2 < dx^2 + dz^2 <= k^2, nearest first, level ground first"""
    reach, rise = B["domino_reach"], B["domino_rise"]
    out = {k: [] for k in range(1, reach + 1)}
    for dx in range(-reach, reach + 1):
        for dz in range(-reach, reach + 1):
            d2 = dx * dx + dz * dz
            if d2 == 0 or d2 > reach * reach:
                continue
            k = next(k for k in range(1, reach + 1) if d2 <= k * k)
            for dy in range(-rise, rise + 1):
                out[k].append((d2, abs(dy), -dy, dx, dz, dy))
    return {k: [(dx, dy, dz) for *_, dx, dz, dy in sorted(v)] for k, v in out.items()}


def generate(p):
    p.fn("domino/level_none", "Hook listener: the forest's own tools topple nothing extra (keeps the tag non-empty).", """
        scoreboard players add #domino_lvl fr.tmp 0
        """)
    p.fn("domino/start", """
        As the player who just felled a tree by hand, at its base (end of track/fell).""", """
        execute unless score #timber_fall fr.cfg matches 1 run return 0
        scoreboard players set #domino_lvl fr.tmp 0
        function #forest:hooks/domino_level
        execute if score #domino_lvl fr.tmp matches ..0 run return 0
        execute unless score @s fr.pid matches 1.. run function forest:domino/number
        scoreboard players operation #dpid fr.tmp = @s fr.pid
        summon minecraft:marker ~ ~ ~ {Tags:["fr.domino","fr.dnew"]}
        execute as @e[type=minecraft:marker,tag=fr.dnew,distance=..0.1,limit=1] run function forest:domino/init
        schedule function forest:domino/loop 1t replace
        """)
    p.fn("domino/number", "Give the player a number, so a chain can find them again.", """
        scoreboard players add #next fr.pid 1
        scoreboard players operation @s fr.pid = #next fr.pid
        """)
    p.fn("domino/init", "As the new chain marker.", """
        tag @s remove fr.dnew
        scoreboard players operation @s fr.pid = #dpid fr.tmp
        scoreboard players operation @s fr.left = #domino_lvl fr.tmp
        scoreboard players operation @s fr.t = #domino_delay fr.cfg
        """)
    p.fn("domino/loop", "Runs every tick while a chain is running.", """
        execute as @e[type=minecraft:marker,tag=fr.domino] at @s run function forest:domino/wait
        execute if entity @e[type=minecraft:marker,tag=fr.domino,limit=1] run schedule function forest:domino/loop 1t replace
        """)
    p.fn("domino/wait", "As a chain marker: count down, then topple the next tree or end the chain.", """
        scoreboard players remove @s fr.t 1
        execute if score @s fr.t matches 1.. run return 0
        scoreboard players operation #dpid fr.tmp = @s fr.pid
        scoreboard players set #went fr.tmp 0
        tag @s add fr.dhere
        execute as @a[gamemode=!spectator] if score @s fr.pid = #dpid fr.tmp run function forest:domino/step
        tag @s remove fr.dhere
        execute if score #went fr.tmp matches 0 run return run kill @s
        scoreboard players remove @s fr.left 1
        execute if score @s fr.left matches ..0 run return run kill @s
        scoreboard players operation @s fr.t = #domino_delay fr.cfg
        """)
    p.fn("domino/step", """
        As the chain's player, at the tree that fell last. The player's own aim cache is kept
        aside, because felling runs through it.""", [
        "scoreboard players set #domino_lvl fr.tmp 0",
        "function #forest:hooks/domino_level",
        "execute if score #domino_lvl fr.tmp matches ..0 run return fail",
        *[f"scoreboard players operation #d_{k} fr.tmp = @s fr.{k}" for k in SAVED],
        "scoreboard players set #domino fr.tmp 1",
        "function forest:domino/scan",
        "scoreboard players set #domino fr.tmp 0",
        *[f"scoreboard players operation @s fr.{k} = #d_{k} fr.tmp" for k in SAVED],
    ])

    found = rings()
    p.fn("domino/scan", "Nearest ring first, out to domino_radius. Succeeds once a tree fell.",
         [f"execute if score #domino_radius fr.cfg matches {k}.. if function forest:domino/ring/{k} run return 1"
          for k in sorted(found)] + ["return fail"])
    for k, offsets in found.items():
        p.fn(f"domino/ring/{k}", f"Bottom logs {k - 1} to {k} blocks out (on soil), nearest first.", [
            f"execute positioned ~{dx} ~{dy} ~{dz} if block ~ ~ ~ #forest:logs[axis=y] if block ~ ~-1 ~ #forest:soil "
            f"if function forest:domino/try/{direction(dx, dz)} run return 1"
            for dx, dy, dz in offsets])
    for name, yaw in YAW.items():
        p.fn(f"domino/try/{name}", "Falls away from the last tree.", f"""
            scoreboard players set #dyaw fr.tmp {yaw}
            return run function forest:domino/try
            """)
    p.fn("domino/try", """
        As the player, at a bottom log candidate (block centre). The same checks as a cut, then
        the bottom log breaks and the log_broken hook fells the tree.""", """
        execute unless function forest:chop/in_scope run return fail
        execute align xyz summon minecraft:marker run function forest:chop/probe
        scoreboard players operation #qx fr.tmp = #x fr.tmp
        scoreboard players operation #qz fr.tmp = #z fr.tmp
        execute if function forest:regrow/zoned run return fail
        execute if function forest:regrow/spawn_excluded run return fail
        execute if entity @e[type=minecraft:marker,tag=fr.tree,tag=fr.anim,distance=..0.6] run return fail
        scoreboard players set @s fr.ok 0
        function forest:track/identify
        execute unless score @s fr.ok matches 1 run return fail
        execute if function forest:rot/is_rotten run return fail
        scoreboard players operation @s fr.tx = @s fr.bx
        scoreboard players operation @s fr.ty = @s fr.by
        scoreboard players operation @s fr.tz = @s fr.bz
        execute if entity @s[gamemode=creative] run setblock ~ ~ ~ minecraft:air
        execute unless entity @s[gamemode=creative] run setblock ~ ~ ~ minecraft:air destroy
        function #forest:hooks/log_broken
        execute unless entity @e[type=minecraft:marker,tag=fr.tree,tag=fr.toppling,distance=..0.6] run return fail
        scoreboard players set #went fr.tmp 1
        tp @e[type=minecraft:marker,tag=fr.dhere,limit=1] ~ ~ ~
        return 1
        """)
