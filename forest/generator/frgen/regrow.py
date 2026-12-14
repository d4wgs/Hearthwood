"""SYSTEM 3a - regrowth: timers, placement, space checks, stages and the scheduler.

Rules
- Each tree stores absolute game-time stamps (t2 sapling, t3 young tree, t4 full). Total
  time and the two stage points are random per tree. Nothing counts down, so an unloaded
  tree jumps straight to the right stage when it loads.
- The loop runs every `loop_ticks`, looks only at loaded trees within near_range of a
  player, and processes at most batch_size of them per pass.
- Stages: 0 felled, 1 stump, 2 sapling, 3 young tree, then the vanilla tree (record
  removed). With `stump` 0 (the default since 2026-12-02) stage 1 shows nothing and the
  sapling comes at once; with the default timers the full tree stands 30-60 s after felling.
- A tree whose full-tree time is further away than regrow_max (an older, slower setting)
  gets new timers the next time a player is near it.
- Before its sapling appears a tree MOVES: a random block up to `scatter` away, on
  natural ground, spaced from other trunks, with room for the full tree and outside every
  clearing zone. One attempt per pass; after `scatter_tries` failures it grows on the
  stump if that spot is allowed. It also picks a new random species (biome weights) and a
  random young-tree shape.
- The sapling is a block display, not a block: it cannot be broken, bone-mealed or grow
  by itself.
- Never destroy player blocks: before each stage the trunk column must hold nothing but
  air, biome plants or natural leaves, and the ring around it additionally allows forest
  logs and low natural terrain. Otherwise the tree waits `retry` seconds.
  Exception by design: with timber_fall = 0, logs of the felled tree that were still
  standing (recorded at felling time) are broken, with drops, when regrowth starts.
- A player standing in the trunk column also delays growth.
- Stumps inside the spawn exclusion circle are forgotten. A tree felled in the buffer around
  a clearing still shows its stump (then regrows elsewhere); only a stump inside a clearing
  circle itself is left out.
- The final tree is the vanilla feature without ground decoration. The shelf mushrooms the
  feature adds to trunks are removed again (mushrooms already there are kept); then the tree
  may sprout its own (mushroom.py).
"""
from . import config as C
from .pack import rel, block_state
from .track import arms, own_branch

B = C.BUILD
FREE = "#forest:space_free"
LEAF = "#forest:natural_leaves[persistent=false]"


def ids(name):
    return "1..3" if name == "poplar" else "4"


def variants():
    """every (species id, species, variant number, young tree shape)"""
    for sid, s in C.SPECIES.items():
        for number, tree in enumerate(C.YOUNG[s["family"]], start=1):
            yield sid, s, number, tree


def generate(p):
    scheduler(p)
    timers(p)
    spaces(p)
    relocation(p)
    stages(p)
    exclusion(p)
    remnants(p)


def scheduler(p):
    p.fn("regrow/loop", f"Scheduler, every {B['loop_ticks']} ticks.", f"""
        schedule function forest:regrow/loop {B['loop_ticks']}t replace
        execute unless entity @e[type=minecraft:marker,tag=fr.tree,limit=1] run return 0
        execute store result score #now fr.tmp run time query gametime
        function forest:regrow/mark_near with storage forest:config
        # trees still waiting on a slower setting than regrow_max follow the new one
        scoreboard players operation #limit fr.tmp = #regrow_max fr.cfg
        scoreboard players operation #limit fr.tmp *= #20 fr.tmp
        scoreboard players operation #limit fr.tmp += #now fr.tmp
        execute as @e[type=minecraft:marker,tag=fr.near,tag=!fr.anim] if score @s fr.t4 > #limit fr.tmp run function forest:regrow/start_timers
        # restart animations that were interrupted by a chunk unload
        scoreboard players operation #stale fr.tmp = #now fr.tmp
        scoreboard players remove #stale fr.tmp 10
        execute as @e[type=minecraft:marker,tag=fr.near,tag=fr.anim] if score @s fr.beat < #stale fr.tmp run schedule function forest:anim/loop 1t replace
        execute as @e[type=minecraft:marker,tag=fr.near,tag=fr.burst] if score @s fr.beat < #stale fr.tmp run schedule function forest:anim/loop 1t replace
        execute as @e[type=minecraft:marker,tag=fr.near,tag=!fr.anim] if score @s fr.next <= #now fr.tmp run tag @s add fr.due
        function forest:regrow/batch with storage forest:config
        tag @e[type=minecraft:marker,tag=fr.near] remove fr.near
        tag @e[type=minecraft:marker,tag=fr.due] remove fr.due
        """)
    p.fn("regrow/mark_near", "Macro: trees near any player.", """
        $execute at @a run tag @e[type=minecraft:marker,tag=fr.tree,distance=..$(near_range)] add fr.near
        """)
    p.fn("regrow/batch", "Macro: the per-pass cap.", """
        $execute as @e[type=minecraft:marker,tag=fr.due,sort=random,limit=$(batch_size)] at @s run function forest:regrow/process
        """)
    p.fn("regrow/process", "As one due tree (#now is set).", """
        execute if entity @s[tag=fr.burst] run return 0
        execute if function forest:regrow/spawn_excluded_here run return run function forest:regrow/discard
        # a clearing zone added over a tree that already moved there wins
        execute if entity @s[tag=fr.moved] if function forest:regrow/zoned_here run return run function forest:regrow/discard
        execute unless function forest:regrow/loaded run return run function forest:regrow/postpone
        scoreboard players set #target fr.tmp 1
        execute if score #now fr.tmp >= @s fr.t2 run scoreboard players set #target fr.tmp 2
        execute if score #now fr.tmp >= @s fr.t3 run scoreboard players set #target fr.tmp 3
        execute if score #now fr.tmp >= @s fr.t4 run scoreboard players set #target fr.tmp 4
        execute if score #target fr.tmp <= @s fr.stage run return run function forest:regrow/set_next
        execute if score #target fr.tmp matches 2.. if entity @s[tag=fr.remnants] run return run function forest:regrow/wither_pass
        execute if score #target fr.tmp matches 1 run return run function forest:regrow/try/stump
        execute if entity @s[tag=!fr.moved] run return run function forest:regrow/relocate/pass
        execute if score #target fr.tmp matches 2 run return run function forest:regrow/try/sapling
        execute if score #target fr.tmp matches 3 run return run function forest:regrow/try/small
        function forest:regrow/try/full
        """)
    p.fn("regrow/on_felled", """
        Hook listener. With toppling on, timers start when the trunk has landed.""", """
        execute if score #timber_fall fr.cfg matches 1 run return 0
        execute if score @s fr.sp matches 1..3 run function forest:regrow/record/poplar
        execute if score @s fr.sp matches 4 run function forest:regrow/record/spruce
        function forest:regrow/start_timers
        """)
    p.fn("regrow/after_topple", "Timers start and the stump rises.", """
        execute if function forest:regrow/spawn_excluded_here run return run function forest:regrow/discard
        function forest:regrow/start_timers
        function forest:regrow/try/stump
        """)
    p.fn("regrow/postpone", "The surroundings are not loaded yet.", f"""
        scoreboard players operation @s fr.next = #now fr.tmp
        scoreboard players add @s fr.next {B['unloaded_retry']}
        """)
    p.fn("regrow/blocked", "Something is in the way: wait and try again.", """
        tag @s add fr.blocked
        execute store result score #now fr.tmp run time query gametime
        scoreboard players operation #wait fr.tmp = #retry fr.cfg
        execute if score #demo fr.cfg matches 1 run scoreboard players operation #wait fr.tmp = #demo_retry fr.cfg
        scoreboard players operation #wait fr.tmp *= #20 fr.tmp
        scoreboard players operation @s fr.next = #now fr.tmp
        scoreboard players operation @s fr.next += #wait fr.tmp
        """)
    p.fn("regrow/drop_sapling", "Remove this tree's sapling display.", """
        scoreboard players operation #id fr.tmp = @s fr.id
        execute as @e[type=minecraft:block_display,tag=fr.sapling,distance=..2] if score @s fr.id = #id fr.tmp run kill @s
        """)
    p.fn("regrow/discard", "Forget this tree.", """
        function forest:anim/clear
        function forest:regrow/drop_sapling
        kill @s
        """)


def timers(p):
    p.fn("util/random", "#r = random number between #lo and #hi (either order, may be equal).", """
        scoreboard players operation #a fr.tmp = #lo fr.tmp
        scoreboard players operation #a fr.tmp < #hi fr.tmp
        scoreboard players operation #b fr.tmp = #lo fr.tmp
        scoreboard players operation #b fr.tmp > #hi fr.tmp
        scoreboard players operation #r fr.tmp = #a fr.tmp
        execute if score #a fr.tmp = #b fr.tmp run return 0
        execute store result storage forest:tmp rand.lo int 1 run scoreboard players get #a fr.tmp
        execute store result storage forest:tmp rand.hi int 1 run scoreboard players get #b fr.tmp
        function forest:util/roll with storage forest:tmp rand
        """)
    p.fn("util/roll", "Macro.", """
        $execute store result score #r fr.tmp run random value $(lo)..$(hi)
        """)
    p.fn("regrow/start_timers", "Stamp three random stage times on this tree.", """
        execute store result score #now fr.tmp run time query gametime
        scoreboard players operation #lo fr.tmp = #regrow_min fr.cfg
        scoreboard players operation #hi fr.tmp = #regrow_max fr.cfg
        execute if score #demo fr.cfg matches 1 run scoreboard players operation #lo fr.tmp = #demo_min fr.cfg
        execute if score #demo fr.cfg matches 1 run scoreboard players operation #hi fr.tmp = #demo_max fr.cfg
        scoreboard players operation #lo fr.tmp *= #20 fr.tmp
        scoreboard players operation #hi fr.tmp *= #20 fr.tmp
        function forest:util/random
        scoreboard players operation @s fr.dur = #r fr.tmp
        # sapling point
        function forest:regrow/jitter
        scoreboard players operation #p1 fr.tmp = #sapling_at fr.cfg
        scoreboard players operation #p1 fr.tmp += #r fr.tmp
        execute if score #p1 fr.tmp matches ..0 run scoreboard players set #p1 fr.tmp 1
        execute if score #p1 fr.tmp matches 91.. run scoreboard players set #p1 fr.tmp 90
        # no stump: the sapling comes at once
        execute if score #stump fr.cfg matches 0 run scoreboard players set #p1 fr.tmp 0
        # young tree point, always after the sapling
        function forest:regrow/jitter
        scoreboard players operation #p2 fr.tmp = #small_at fr.cfg
        scoreboard players operation #p2 fr.tmp += #r fr.tmp
        scoreboard players operation #floor fr.tmp = #p1 fr.tmp
        scoreboard players add #floor fr.tmp 5
        scoreboard players operation #p2 fr.tmp > #floor fr.tmp
        execute if score #p2 fr.tmp matches 100.. run scoreboard players set #p2 fr.tmp 99
        scoreboard players operation @s fr.t2 = @s fr.dur
        scoreboard players operation @s fr.t2 *= #p1 fr.tmp
        scoreboard players operation @s fr.t2 /= #100 fr.tmp
        scoreboard players operation @s fr.t2 += #now fr.tmp
        scoreboard players operation @s fr.t3 = @s fr.dur
        scoreboard players operation @s fr.t3 *= #p2 fr.tmp
        scoreboard players operation @s fr.t3 /= #100 fr.tmp
        scoreboard players operation @s fr.t3 += #now fr.tmp
        scoreboard players operation @s fr.t4 = @s fr.dur
        scoreboard players operation @s fr.t4 += #now fr.tmp
        function forest:regrow/set_next
        """)
    p.fn("regrow/jitter", "#r = random shift of a stage point.", """
        scoreboard players operation #hi fr.tmp = #stage_jitter fr.cfg
        scoreboard players operation #lo fr.tmp = #hi fr.tmp
        scoreboard players operation #lo fr.tmp *= #-1 fr.tmp
        function forest:util/random
        """)
    p.fn("regrow/set_next", "When should this tree be looked at again?", f"""
        execute store result score #now fr.tmp run time query gametime
        execute if score @s fr.stage matches 0 run scoreboard players operation @s fr.next = #now fr.tmp
        execute if score @s fr.stage matches 0 if entity @s[tag=!fr.moved] run scoreboard players add @s fr.next {B['stump_delay']}
        execute if score @s fr.stage matches 1 run scoreboard players operation @s fr.next = @s fr.t2
        execute if score @s fr.stage matches 2 run scoreboard players operation @s fr.next = @s fr.t3
        execute if score @s fr.stage matches 3 run scoreboard players operation @s fr.next = @s fr.t4
        # even with very short timers, every stage stays on screen for a moment
        scoreboard players operation #soonest fr.tmp = #now fr.tmp
        scoreboard players add #soonest fr.tmp {B['min_stage_ticks']}
        execute if score @s fr.stage matches 2.. run scoreboard players operation @s fr.next > #soonest fr.tmp
        """)


def spaces(p):
    for stage, (radius, height) in B["clear"].items():
        lines = ["execute unless block ~ ~-1 ~ #forest:soil run return fail"]
        for h in range(height + 1):
            lines.append(f"execute unless block {rel(0, h, 0)} {FREE} unless block {rel(0, h, 0)} {LEAF} run return fail")
        for h in range(height + 1):
            for x in range(-radius, radius + 1):
                for z in range(-radius, radius + 1):
                    if (x == 0 and z == 0) or (radius > 1 and abs(x) == radius and abs(z) == radius):
                        continue
                    c = rel(x, h, z)
                    cond = f"unless block {c} {FREE} unless block {c} {LEAF} unless block {c} #forest:logs"
                    if h <= B["terrain_height"]:
                        cond += f" unless block {c} #forest:terrain"
                    lines.append(f"execute {cond} run return fail")
        lines.append("return 1")
        p.fn(f"regrow/space/{stage}", f"Clearance for the {stage} stage: column + ring radius {radius}, height {height}.", lines)
    for reach in (1, 2):
        spaced = [f"execute if block {rel(x, y, z)} #forest:logs run return fail"
                  for x in range(-reach, reach + 1) for z in range(-reach, reach + 1) for y in range(0, 4)]
        p.fn(f"regrow/spaced/{reach}", f"No trunk or stump within {reach} blocks, so trees do not merge.", spaced + ["return 1"])
    p.fn("regrow/loaded", "Are the chunks a tree can touch loaded?", """
        execute unless loaded ~-8 ~ ~-8 run return fail
        execute unless loaded ~8 ~ ~-8 run return fail
        execute unless loaded ~-8 ~ ~8 run return fail
        execute unless loaded ~8 ~ ~8 run return fail
        return 1
        """)
    p.fn("regrow/occupied", "Is a player standing where the trunk goes?", """
        execute positioned ~-0.5 ~ ~-0.5 if entity @a[gamemode=!spectator,dx=0,dy=12,dz=0] run return 1
        return fail
        """)


def relocation(p):
    low = B["scatter_min"] - 1
    depth = 2 * B["ground_search"]
    p.fn("regrow/relocate/pass", "As the tree, at the stump: one attempt to find its new home.", f"""
        scoreboard players set #moved fr.tmp 0
        execute if score #scatter fr.cfg matches 0 run return run function forest:regrow/relocate/in_place
        function forest:regrow/relocate/attempt with storage forest:config
        execute if score #moved fr.tmp matches 1 run return run function forest:regrow/relocate/done
        scoreboard players add @s fr.tries 1
        execute if score @s fr.tries matches {B['scatter_tries']}.. unless function forest:regrow/zoned_here run return run function forest:regrow/relocate/in_place
        execute if score @s fr.tries matches {B['scatter_tries']}.. run return run function forest:regrow/blocked
        execute store result score @s fr.next run time query gametime
        scoreboard players add @s fr.next {B['scatter_wait']}
        """)
    p.fn("regrow/relocate/attempt", "Macro: pick a random column around the stump.", f"""
        $execute store result score #ox fr.tmp run random value -$(scatter)..$(scatter)
        $execute store result score #oz fr.tmp run random value -$(scatter)..$(scatter)
        execute if score #ox fr.tmp matches -{low}..{low} if score #oz fr.tmp matches -{low}..{low} run return 0
        execute store result storage forest:tmp offset.x int 1 run scoreboard players get #ox fr.tmp
        execute store result storage forest:tmp offset.z int 1 run scoreboard players get #oz fr.tmp
        function forest:regrow/relocate/at with storage forest:tmp offset
        """)
    p.fn("regrow/relocate/at", "Macro: search that column from above.", f"""
        scoreboard players set #depth fr.tmp 0
        $execute positioned ~$(x) ~{B['ground_search']} ~$(z) run function forest:regrow/relocate/scan
        """)
    p.fn("regrow/relocate/scan", "Walk down to the first free block standing on soil.", f"""
        execute if block ~ ~-1 ~ #forest:soil if block ~ ~ ~ {FREE} run return run function forest:regrow/relocate/candidate
        scoreboard players add #depth fr.tmp 1
        execute if score #depth fr.tmp matches ..{depth} positioned ~ ~-1 ~ run function forest:regrow/relocate/scan
        """)
    p.fn("regrow/relocate/candidate", "As the tree, at a candidate block: accept it only if everything fits.", """
        function forest:regrow/here
        scoreboard players operation #qx fr.tmp += #ox fr.tmp
        scoreboard players operation #qz fr.tmp += #oz fr.tmp
        execute if function forest:regrow/spawn_excluded run return 0
        execute if function forest:regrow/zoned run return 0
        execute unless function forest:regrow/loaded run return 0
        execute if function forest:regrow/occupied run return 0
        execute if score #trunk_spacing fr.cfg matches 1 unless function forest:regrow/spaced/1 run return 0
        execute if score #trunk_spacing fr.cfg matches 2 unless function forest:regrow/spaced/2 run return 0
        tag @s add fr.self
        scoreboard players set #near fr.tmp 0
        execute if score #trunk_spacing fr.cfg matches 1 if entity @e[type=minecraft:marker,tag=fr.tree,tag=!fr.self,distance=..1.9] run scoreboard players set #near fr.tmp 1
        execute if score #trunk_spacing fr.cfg matches 2 if entity @e[type=minecraft:marker,tag=fr.tree,tag=!fr.self,distance=..2.9] run scoreboard players set #near fr.tmp 1
        tag @s remove fr.self
        execute if score #near fr.tmp matches 1 run return 0
        execute unless function forest:regrow/space/full run return 0
        execute at @s run function forest:regrow/relocate/leave
        tp @s ~ ~ ~
        scoreboard players set #moved fr.tmp 1
        """)
    p.fn("regrow/relocate/leave", "At the old stump: take it away.", """
        function forest:regrow/clear_stage
        tag @s remove fr.cleared
        scoreboard players set @s fr.stage 0
        """)
    p.fn("regrow/relocate/in_place", "Grow on the stump block after all (never inside a clearing).", """
        # growing on the same block only (scatter 0) and that block is in a clearing or its buffer: never
        execute if score #scatter fr.cfg matches 0 if function forest:regrow/zoned_here run return run function forest:regrow/discard
        execute if function forest:regrow/zoned_here run return run function forest:regrow/blocked
        function forest:regrow/relocate/leave
        scoreboard players set #moved fr.tmp 1
        function forest:regrow/relocate/done
        """)
    total = sum(s["weight"] for s in C.SPECIES.values())
    pick = [f"execute store result score #r fr.tmp run random value 1..{total}"]
    start = 1
    for sid, s in C.SPECIES.items():
        if not s["weight"]:
            continue
        pick.append(f"execute if score #r fr.tmp matches {start}..{start + s['weight'] - 1} run scoreboard players set @s fr.sp {sid}")
        start += s["weight"]
    for name, count in C.YOUNG_VARIANTS.items():
        pick.append(f"execute if score @s fr.sp matches {ids(name)} store result score @s fr.var run random value 1..{count}")
    p.fn("regrow/relocate/pick", "A new random species (biome weights) and young-tree shape.", pick)
    p.fn("regrow/relocate/done", "The tree has its new home; growth continues on the next pass.", """
        tag @s add fr.moved
        tag @s remove fr.blocked
        scoreboard players set @s fr.tries 0
        function forest:regrow/relocate/pick
        # ferns and grass on the new block would hide the sapling
        execute at @s run fill ~ ~ ~ ~ ~1 ~ minecraft:air replace #forest:space_free
        execute store result score @s fr.next run time query gametime
        """)


def stages(p):
    clear = []
    restore = []
    for name, fam in C.FAMILIES.items():
        sp = f"execute if score @s fr.sp matches {ids(name)}"
        clear.append(f"{sp} if score @s fr.stage matches 1 if block ~ ~ ~ {fam['stripped']} run function forest:regrow/take/{name}_stump")
        restore.append(f"{sp} if score @s fr.stage matches 1 if block ~ ~ ~ {FREE} run setblock ~ ~ ~ {fam['stripped']}[axis=y]")
        restore.append(f"{sp} if score @s fr.stage matches 2 run function forest:regrow/sapling/{name}")
        p.fn(f"regrow/take/{name}_stump", "Remove our own stump and remember that we did.", """
            setblock ~ ~ ~ minecraft:air
            tag @s add fr.cleared
            """)
        nbt = '{Tags:["fr.sapling","fr.new"],block_state:%s}' % block_state(fam["sapling"])
        p.fn(f"regrow/sapling/{name}", "The sapling: a display, so nobody can break it.", f"""
            summon minecraft:block_display ~-0.5 ~ ~-0.5 {nbt}
            scoreboard players operation #id fr.tmp = @s fr.id
            execute as @e[type=minecraft:block_display,tag=fr.new,distance=..1.5] run function forest:anim/grow/assign
            """)
    clear.append("execute if score @s fr.stage matches 2 run function forest:regrow/take/sapling")
    p.fn("regrow/take/sapling", "Remove the sapling display.", """
        function forest:regrow/drop_sapling
        tag @s add fr.cleared
        """)
    for sid, s, number, tree in variants():
        fam = C.FAMILIES[s["family"]]
        when = f"execute if score @s fr.sp matches {sid} if score @s fr.var matches {number}"
        clear.append(f"{when} if score @s fr.stage matches 3 if block ~ ~ ~ {fam['log']} run function forest:regrow/small/remove/{sid}_{number}")
        restore.append(f"{when} if score @s fr.stage matches 3 run function forest:regrow/small/place/{sid}_{number}")
        place = []
        for x, y, z, axis in tree["logs"]:
            for cond in (FREE, LEAF):
                place.append(f"execute if block {rel(x, y, z)} {cond} run setblock {rel(x, y, z)} {fam['log']}[axis={axis}]")
        for cell in tree["leaves"]:
            distance = min(7, min(sum(abs(a - b) for a, b in zip(cell, log[:3])) for log in tree["logs"]))
            place.append(f"execute if block {rel(*cell)} {FREE} run setblock {rel(*cell)} {s['leaves']}[persistent=false,distance={distance}]")
        p.fn(f"regrow/small/place/{sid}_{number}", f"Young {s['name']}, shape {number}.", place)
        remove = [f"execute if block {rel(*c)} {s['leaves']}[persistent=false] run setblock {rel(*c)} minecraft:air" for c in tree["leaves"]]
        remove += [f"execute if block {rel(x, y, z)} {fam['log']}[axis={axis}] run setblock {rel(x, y, z)} minecraft:air" for x, y, z, axis in tree["logs"]]
        remove.append("tag @s add fr.cleared")
        p.fn(f"regrow/small/remove/{sid}_{number}", "Take exactly this young tree away again.", remove)
    p.fn("regrow/clear_stage", "Remove the current stage so the next one can grow.", clear)
    p.fn("regrow/restore", "Put the current stage back, only if we were the ones who removed it.",
         ["execute unless entity @s[tag=fr.cleared] run return 0", "tag @s remove fr.cleared"] + restore)
    p.fn("regrow/restore_blocked", "Growth refused.", """
        function forest:regrow/restore
        function forest:regrow/blocked
        """)

    p.fn("regrow/try/stump", "The stump is optional: none if switched off, the spot is taken or inside a clearing circle.", f"""
        execute if score #stump fr.cfg matches 1 unless function forest:regrow/in_clearing_here if block ~ ~ ~ {FREE} run return run function forest:anim/grow/start/stump
        scoreboard players set @s fr.stage 1
        function forest:regrow/set_next
        """)
    for stage in ("sapling", "small", "full"):
        p.fn(f"regrow/try/{stage}", f"Check space, then animate into the {stage} stage.", f"""
            execute if function forest:regrow/occupied run return run function forest:regrow/blocked
            function forest:regrow/clear_stage
            execute unless function forest:regrow/space/{stage} run return run function forest:regrow/restore_blocked
            tag @s remove fr.blocked
            function forest:anim/grow/start/{stage}
            """)
    p.fn("regrow/finish/stump", "Animation done.", [
        *[f"execute if score @s fr.sp matches {ids(n)} if block ~ ~ ~ {FREE} run setblock ~ ~ ~ {f['stripped']}[axis=y]" for n, f in C.FAMILIES.items()],
        "scoreboard players set @s fr.stage 1",
        "function #forest:hooks/stage_changed",
        "function forest:regrow/set_next",
    ])
    for stage, number in (("sapling", 2), ("small", 3)):
        if stage == "sapling":
            place = [f"execute if score @s fr.sp matches {ids(n)} run function forest:regrow/sapling/{n}" for n in C.FAMILIES]
        else:
            place = [f"execute if score @s fr.sp matches {sid} if score @s fr.var matches {v} run function forest:regrow/small/place/{sid}_{v}"
                     for sid, _, v, _ in variants()]
        p.fn(f"regrow/finish/{stage}", "Animation done. Check again: something may have moved in.", [
            "execute if function forest:regrow/occupied run return run function forest:regrow/restore_blocked",
            f"execute unless function forest:regrow/space/{stage} run return run function forest:regrow/restore_blocked",
            *place,
            "tag @s remove fr.cleared",
            f"scoreboard players set @s fr.stage {number}",
            "function #forest:hooks/stage_changed",
            "function forest:regrow/set_next",
        ])
    p.fn("regrow/finish/full", "Animation done: grow the real tree.", """
        execute if function forest:regrow/occupied run return run function forest:regrow/restore_blocked
        execute unless function forest:regrow/space/full run return run function forest:regrow/restore_blocked
        function forest:regrow/place_full
        execute if score #placed fr.tmp matches 0 run return run function forest:regrow/restore_blocked
        function #forest:hooks/tree_regrown
        kill @s
        """)
    box = f"{rel(-5, 0, -5)} {rel(5, B['trunk_max'] + 2, 5)}"
    full = ["scoreboard players set #placed fr.tmp 0",
            "# were there shelf mushrooms here before? cloning them onto themselves counts them",
            f"execute store success score #shroom fr.tmp run clone {box} {rel(-5, 0, -5)} filtered minecraft:shelf_mushroom force"]
    for sid, s in C.SPECIES.items():
        full.append(f"execute if score @s fr.sp matches {sid} store success score #placed fr.tmp run place feature {s['grow']} ~ ~ ~")
    full.append(f"execute if score #shroom fr.tmp matches 0 run fill {box} minecraft:air replace minecraft:shelf_mushroom")
    full.append("execute if score #placed fr.tmp matches 1 run function forest:mushroom/roll")
    p.fn("regrow/place_full", "Sets #placed to 1 if the vanilla feature generated.", full)

    # ---- regrow_here
    p.fn("regrow/force", "regrow_here: as the chosen tree.", """
        execute if function forest:regrow/spawn_excluded_here run return run tellraw @a[tag=fr.caller] {text:"[forest] That tree is inside the spawn exclusion circle.",color:"red"}
        function forest:anim/clear
        tag @s remove fr.anim
        execute unless score @s fr.t2 = @s fr.t2 run function forest:regrow/start_timers
        execute if entity @s[tag=fr.remnants] run function forest:regrow/wither
        scoreboard players set @s fr.tries 0
        execute if entity @s[tag=!fr.moved] at @s run function forest:regrow/force_move
        execute if entity @s[tag=!fr.moved] run return run function forest:regrow/force_failed
        execute at @s run function forest:regrow/force_grow
        """)
    p.fn("regrow/force_move", "All the placement attempts at once.", f"""
        scoreboard players set #moved fr.tmp 0
        execute if score #scatter fr.cfg matches 1.. run function forest:regrow/relocate/attempt with storage forest:config
        execute if score #moved fr.tmp matches 1 run return run function forest:regrow/relocate/done
        scoreboard players add @s fr.tries 1
        execute if score #scatter fr.cfg matches 1.. if score @s fr.tries matches ..{B['scatter_tries']} at @s run return run function forest:regrow/force_move
        execute at @s run function forest:regrow/relocate/in_place
        """)
    p.fn("regrow/force_grow", "At the tree's new home.", """
        function forest:regrow/clear_stage
        execute if function forest:regrow/occupied run return run function forest:regrow/force_failed
        execute unless function forest:regrow/space/full run return run function forest:regrow/force_failed
        function forest:regrow/place_full
        execute if score #placed fr.tmp matches 0 run return run function forest:regrow/force_failed
        function #forest:hooks/tree_regrown
        tellraw @a[tag=fr.caller] {text:"[forest] Tree regrown.",color:"green"}
        kill @s
        """)
    p.fn("regrow/force_failed", "regrow_here could not grow.", """
        execute if score @s fr.stage matches 0 run scoreboard players set @s fr.stage 1
        function forest:regrow/restore_blocked
        tellraw @a[tag=fr.caller] {text:"[forest] Blocked: no free spot to grow in right now.",color:"red"}
        """)


def exclusion(p):
    p.fn("regrow/here", "#qx/#qz = this tree's block column.", """
        execute store result score #qx fr.tmp run data get entity @s Pos[0]
        execute store result score #qz fr.tmp run data get entity @s Pos[2]
        """)
    p.fn("regrow/spawn_excluded_here", "Is this tree inside the spawn exclusion circle?", """
        function forest:regrow/here
        return run function forest:regrow/spawn_excluded
        """)
    p.fn("regrow/zoned_here", "Is this tree inside (or too close to) a clearing zone?", """
        function forest:regrow/here
        return run function forest:regrow/zoned
        """)
    p.fn("regrow/in_clearing_here", "Is this tree inside a clearing circle itself (buffer not counted)?", """
        function forest:regrow/here
        scoreboard players set #pad fr.tmp 0
        return run function forest:zone/any
        """)
    p.fn("regrow/spawn_excluded", "Is column #qx/#qz inside the spawn exclusion circle?", """
        execute if score #spawn_exclusion fr.cfg matches ..0 run return fail
        scoreboard players operation #zx fr.tmp = #spawn_x fr.cfg
        scoreboard players operation #zz fr.tmp = #spawn_z fr.cfg
        scoreboard players operation #zr fr.tmp = #spawn_exclusion fr.cfg
        return run function forest:zone/inside
        """)
    p.fn("regrow/zoned", "Is column #qx/#qz within clearing_buffer of a clearing zone?", """
        scoreboard players operation #pad fr.tmp = #clearing_buffer fr.cfg
        return run function forest:zone/any
        """)


def remnants(p):
    """timber_fall 0: what was still standing when the bottom log went."""
    top = B["trunk_max"]
    for name, fam in C.FAMILIES.items():
        record = []
        wither = []
        for h in range(1, top + 1):
            record.append(f"execute if block {rel(0, h, 0)} #forest:{name}_logs[axis=y] run tag @s add fr.r{h}")
            wither.append(f"execute if entity @s[tag=fr.r{h}] if block {rel(0, h, 0)} #forest:{name}_logs[axis=y] run setblock {rel(0, h, 0)} minecraft:air destroy")
        if fam["branches"]:
            for side, h, cells, axis in arms():
                for d in range(B["branch_reach"], 0, -1):
                    tag = f"fr.{side}{h}_{d}"
                    record.append(f"execute {own_branch(name, cells, axis, d)} run tag @s add {tag}")
                    wither.append(f"execute if entity @s[tag={tag}] if block {rel(*cells[d - 1])} #forest:{name}_logs[axis={axis}] run setblock {rel(*cells[d - 1])} minecraft:air destroy")
        record.append("tag @s add fr.remnants")
        p.fn(f"regrow/record/{name}", "Remember exactly which logs of this tree are standing.", record)
        p.fn(f"regrow/wither/{name}", "Break the recorded logs (with drops).", wither)
    p.fn("regrow/wither", "Break this tree's remnants.", """
        execute if score @s fr.sp matches 1..3 run function forest:regrow/wither/poplar
        execute if score @s fr.sp matches 4 run function forest:regrow/wither/spruce
        tag @s remove fr.remnants
        """)
    p.fn("regrow/wither_pass", "Remnants go first; growth continues on a later pass.", """
        function forest:regrow/wither
        scoreboard players operation @s fr.next = #now fr.tmp
        scoreboard players add @s fr.next 40
        execute if entity @s[tag=!fr.timbered] run function forest:track/timber
        """)
