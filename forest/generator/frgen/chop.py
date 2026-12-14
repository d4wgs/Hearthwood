"""SYSTEM 1 - chopping: what each player aims at, how slowly it breaks, and break effects.

Rules
- Only players standing in the target biome(s) are raycast, and only logs that are
  themselves inside the target biome(s) are slowed.
- Slowing uses the player attribute block_break_speed, applied only while a forest log is
  targeted. A datapack cannot change block hardness.
- With an axe: chop_mult for any forest log. For the BOTTOM log of a verified natural
  tree (timber_fall = 1): chop_mult x (100 + size_pct x (logs - 1)) %.
- Without an axe: the same formula with hand_mult and hand_size_pct.
- No axe is ever slower than fists: an axe is capped at `axe_cap_pct` of the fist time.
- Another pack may make the held tool faster on forest logs: listeners of the hook
  `#forest:hooks/chop_bonus` (as the player) add a percentage to #bonus fr.tmp, and the
  break speed is multiplied by (100 + bonus) / 100 after the cap (the SVMC axe upgrades).
- A log counts as broken when the aimed position turns to air after the aim moves off it.
  That covers survival and creative without reading item statistics.
- Nothing plays while a player only looks at a tree. Vanilla cannot tell a datapack that
  attack is held, so the crack, chips and hit sounds during mining are the game's own
  (they last as long as the longer break), and the pack adds a burst, scaled by tree
  size, at the moment a log actually breaks.
"""
from . import config as C
from .core import MINED

B = C.BUILD


def generate(p):
    p.fn("chop/player", """
        Runs as/at every non-spectator player each tick.""", """
        execute if score #biome_scope fr.cfg matches 0 if biome ~ ~ ~ %s run return run function forest:chop/look
        execute unless score #biome_scope fr.cfg matches 0 if function forest:chop/in_scope run return run function forest:chop/look
        execute if entity @s[tag=fr.aim] run function forest:chop/stop
        """ % C.SCOPE_MAIN)
    p.fn("chop/in_scope", "Succeeds if the current position is in a target biome.", f"""
        execute if score #biome_scope fr.cfg matches 0 if biome ~ ~ ~ {C.SCOPE_MAIN} run return 1
        execute if score #biome_scope fr.cfg matches 1 if biome ~ ~ ~ #forest:scope_wide run return 1
        execute if score #biome_scope fr.cfg matches 2 run return 1
        return fail
        """)

    p.fn("chop/mined", """
        Fallback: if the player mined a forest log while a tree is cached, check that tree's
        base even if the raycast missed the block (aim on the very edge of a log).""",
         [f"execute if score @s fr.{k} matches 1.. run function forest:chop/mined_any" for k in MINED])
    p.fn("chop/mined_any", "Reset the counters, then tell tracking.",
         [f"scoreboard players set @s fr.{k} 0" for k in MINED] + ["function #forest:hooks/log_mined"])

    p.fn("chop/look", "Raycast from the eyes to the first block that is not plant litter.", """
        scoreboard players set #hit fr.tmp 0
        execute anchored eyes positioned ^ ^ ^ run function forest:chop/ray/0
        execute if score #hit fr.tmp matches 0 if entity @s[tag=fr.aim] run function forest:chop/stop
        # last, so a normally detected break keeps its chip burst
        execute if score @s fr.ok matches 1 run function forest:chop/mined
        """)
    steps = B["ray_steps"]
    for i in range(steps):
        body = []
        if i < steps - 1:
            body.append(f"execute if block ~ ~ ~ #forest:ray_pass positioned ^ ^ ^{B['ray_step']} run return run function forest:chop/ray/{i + 1}")
        body.append("execute if block ~ ~ ~ #forest:logs run function forest:chop/hit")
        p.fn(f"chop/ray/{i}", f"Ray step {i} (unrolled: one command per step through air, no counter).", body)

    p.fn("chop/hit", """
        As the player, at the ray sample inside a forest log.
        The probe marker exists only between these two commands; it is the cheapest way to read
        a block position.""", """
        execute unless function forest:chop/in_scope run return 0
        scoreboard players set #hit fr.tmp 1
        execute align xyz summon minecraft:marker run function forest:chop/probe
        execute store result score #d fr.tmp run function forest:chop/dimension
        scoreboard players set #same fr.tmp 0
        execute if entity @s[tag=fr.aim] if score @s fr.tx = #x fr.tmp if score @s fr.ty = #y fr.tmp if score @s fr.tz = #z fr.tmp if score @s fr.dim = #d fr.tmp run scoreboard players set #same fr.tmp 1
        execute if score #same fr.tmp matches 0 run return run function forest:chop/retarget
        function forest:chop/hold
        """)
    p.fn("chop/probe", "Reads the integer position of the aimed block, then removes itself.", """
        execute store result score #x fr.tmp run data get entity @s Pos[0]
        execute store result score #y fr.tmp run data get entity @s Pos[1]
        execute store result score #z fr.tmp run data get entity @s Pos[2]
        kill @s
        """)
    p.fn("chop/dimension", "Returns a number for the current dimension (custom dimensions share 0).", """
        execute if dimension minecraft:overworld run return 1
        execute if dimension minecraft:the_nether run return 2
        execute if dimension minecraft:the_end run return 3
        return 0
        """)

    p.fn("chop/retarget", """
        The aim moved to a different log. First settle the old one (was it broken?), then
        remember the new one. #x/#y/#z are copied first because the hooks reuse scratch.""", """
        scoreboard players operation #nx fr.tmp = #x fr.tmp
        scoreboard players operation #ny fr.tmp = #y fr.tmp
        scoreboard players operation #nz fr.tmp = #z fr.tmp
        execute if entity @s[tag=fr.aim] run function forest:chop/check_old
        scoreboard players operation @s fr.tx = #nx fr.tmp
        scoreboard players operation @s fr.ty = #ny fr.tmp
        scoreboard players operation @s fr.tz = #nz fr.tmp
        execute store result score @s fr.dim run function forest:chop/dimension
        tag @s add fr.aim
        function forest:track/identify
        scoreboard players set @s fr.age 0
        function forest:chop/apply
        """)
    p.fn("chop/hold", "Same log as last tick: react to a tool switch, recount the tree now and then.", f"""
        scoreboard players add @s fr.age 1
        execute store result score #tool fr.tmp run function forest:chop/tool
        execute store result score #bonus fr.tmp run function forest:chop/bonus
        execute unless score @s fr.tool = #tool fr.tmp run return run function forest:chop/apply
        execute unless score @s fr.bonus = #bonus fr.tmp run return run function forest:chop/apply
        execute if score @s fr.age matches {B['refresh_ticks']}.. run function forest:chop/refresh
        """)
    p.fn("chop/refresh", "Other players may be cutting the same tree.", """
        scoreboard players set @s fr.age 0
        function forest:track/identify
        function forest:chop/apply
        """)

    p.fn("chop/check_old", """
        Did the previously aimed log disappear? Only meaningful in the same dimension.""", """
        execute store result score #d fr.tmp run function forest:chop/dimension
        execute unless score #d fr.tmp = @s fr.dim run return 0
        execute store result storage forest:tmp old.x int 1 run scoreboard players get @s fr.tx
        execute store result storage forest:tmp old.y int 1 run scoreboard players get @s fr.ty
        execute store result storage forest:tmp old.z int 1 run scoreboard players get @s fr.tz
        function forest:chop/check_old_at with storage forest:tmp old
        """)
    p.fn("chop/check_old_at", """
        Macro. Air only: a log that was merely stripped has not been broken.""", """
        $execute positioned $(x) $(y) $(z) if loaded ~ ~ ~ if block ~ ~ ~ #minecraft:air run function #forest:hooks/log_broken
        """)
    p.fn("chop/stop", "The player no longer aims at a forest log.", """
        function forest:chop/check_old
        function forest:chop/clear
        """)
    p.fn("chop/clear", "Remove the slowdown. The tree cache (fr.bx.., fr.ok) is kept on purpose.", """
        attribute @s minecraft:block_break_speed modifier remove forest:slow_chop
        tag @s remove fr.slow
        tag @s remove fr.aim
        """)

    # ---- break speed
    p.fn("chop/is_base", "Succeeds if the aimed log is the bottom log of a tree that can topple.", """
        execute unless score @s fr.ok matches 1 run return fail
        execute unless score #timber_fall fr.cfg matches 1 run return fail
        execute unless score @s fr.tx = @s fr.bx run return fail
        execute unless score @s fr.ty = @s fr.by run return fail
        execute unless score @s fr.tz = @s fr.bz run return fail
        return 1
        """)
    p.fn("chop/tool", "Returns the axe's vanilla speed on logs, or 1 for fists and everything else.",
         [f"execute if items entity @s weapon.mainhand minecraft:{axe} run return {speed}" for axe, speed in B["axes"].items()]
         + ["return 1"])
    p.fn("chop/bonus", """
        Returns the held tool's extra break speed on forest logs in percent (0 for most tools),
        as the listeners of #forest:hooks/chop_bonus add it up.""", """
        scoreboard players set #bonus fr.tmp 0
        function #forest:hooks/chop_bonus
        return run scoreboard players get #bonus fr.tmp
        """)
    p.fn("chop/bonus_none", "Hook listener: the forest itself gives no tool a bonus (keeps the tag non-empty).", """
        scoreboard players add #bonus fr.tmp 0
        """)
    p.fn("chop/apply", """
        Work out the multiplier in percent and update the attribute if it changed.
        #h is what fists would get on this log; an axe is never allowed to be slower.
        A tool bonus (chop/bonus) then divides the time by (100 + bonus) %.""", """
        execute store result score @s fr.tool run function forest:chop/tool
        execute store result score @s fr.bonus run function forest:chop/bonus
        scoreboard players operation #m fr.tmp = #hand_mult fr.cfg
        scoreboard players operation #m fr.tmp *= #100 fr.tmp
        scoreboard players operation #pct fr.tmp = #hand_size_pct fr.cfg
        execute if function forest:chop/is_base run function forest:chop/size_scale
        scoreboard players operation #h fr.tmp = #m fr.tmp
        execute if score @s fr.tool matches 2.. run function forest:chop/axe
        execute if score @s fr.bonus matches 1.. run function forest:chop/faster
        execute if score @s fr.mult = #m fr.tmp if entity @s[tag=fr.slow] run return 0
        scoreboard players operation @s fr.mult = #m fr.tmp
        # modifier amount in millionths: speed x (100 / m), as add_multiplied_total
        scoreboard players set #a fr.tmp 100000000
        scoreboard players operation #a fr.tmp /= #m fr.tmp
        scoreboard players remove #a fr.tmp 1000000
        execute store result storage forest:tmp mod.amount double 0.000001 run scoreboard players get #a fr.tmp
        function forest:chop/modifier with storage forest:tmp mod
        """)
    p.fn("chop/axe", f"""
        Axe multiplier, capped so that (vanilla axe time x m) <= {B['axe_cap_pct']}% of the fist time.""", f"""
        scoreboard players operation #m fr.tmp = #chop_mult fr.cfg
        scoreboard players operation #m fr.tmp *= #100 fr.tmp
        scoreboard players operation #pct fr.tmp = #size_pct fr.cfg
        execute if function forest:chop/is_base run function forest:chop/size_scale
        scoreboard players operation #h fr.tmp *= @s fr.tool
        scoreboard players set #k fr.tmp {B['axe_cap_pct']}
        scoreboard players operation #h fr.tmp *= #k fr.tmp
        scoreboard players operation #h fr.tmp /= #100 fr.tmp
        scoreboard players operation #m fr.tmp < #h fr.tmp
        """)
    p.fn("chop/faster", "m = m x 100 / (100 + bonus): the tool breaks forest logs that much faster.", """
        scoreboard players operation #m fr.tmp *= #100 fr.tmp
        scoreboard players operation #e fr.tmp = @s fr.bonus
        scoreboard players operation #e fr.tmp += #100 fr.tmp
        scoreboard players operation #m fr.tmp /= #e fr.tmp
        execute if score #m fr.tmp matches ..0 run scoreboard players set #m fr.tmp 1
        """)
    p.fn("chop/size_scale", f"m = m x (100 + pct x (logs - 1)) / 100, logs capped at {B['log_cap']}.", f"""
        scoreboard players operation #e fr.tmp = @s fr.n
        scoreboard players remove #e fr.tmp 1
        execute if score #e fr.tmp matches ..-1 run scoreboard players set #e fr.tmp 0
        execute if score #e fr.tmp matches {B['log_cap']}.. run scoreboard players set #e fr.tmp {B['log_cap'] - 1}
        scoreboard players operation #e fr.tmp *= #pct fr.tmp
        scoreboard players operation #e fr.tmp += #100 fr.tmp
        scoreboard players operation #m fr.tmp *= #e fr.tmp
        scoreboard players operation #m fr.tmp /= #100 fr.tmp
        execute if entity @s[tag=fr.rotaim] run function forest:chop/rot_scale
        """)
    p.fn("chop/rot_scale", "A rotten tree needs three bottom-log chops: each takes rot_chop_pct of one.", """
        scoreboard players operation #m fr.tmp *= #rot_chop_pct fr.cfg
        scoreboard players operation #m fr.tmp /= #100 fr.tmp
        execute if score #m fr.tmp matches ..0 run scoreboard players set #m fr.tmp 1
        """)
    p.fn("chop/modifier", "Macro: replace the slowdown modifier.", """
        attribute @s minecraft:block_break_speed modifier remove forest:slow_chop
        $attribute @s minecraft:block_break_speed modifier add forest:slow_chop $(amount) add_multiplied_total
        tag @s add fr.slow
        """)

    # ---- tool wear: a toppled tree costs the axe more than the one log vanilla counts
    durability = B["axe_durability"]
    p.fn("chop/wear", f"""
        As the player who felled a whole tree (called from track/fell). Vanilla already took 1
        durability for the bottom log; this adds wear_per_log for every other log, capped at
        {B['log_cap']} logs like the break time. A tree toppled by the Domino enchantment
        (#domino = 1) was not cut by the game, so it pays that 1 here as well. Only the axes in the
        table wear, each to its vanilla durability, or to its own max_damage if that was changed
        (the SVMC axe upgrades). An axe that runs out of durability breaks: the game does not
        break an item that command-set damage pushes past its maximum, so it is removed here
        with the usual sound.""", [
        "scoreboard players operation #w fr.tmp = @s fr.n",
        f"execute if score #w fr.tmp matches {B['log_cap']}.. run scoreboard players set #w fr.tmp {B['log_cap']}",
        "scoreboard players remove #w fr.tmp 1",
        "execute if score #w fr.tmp matches ..-1 run scoreboard players set #w fr.tmp 0",
        "scoreboard players operation #w fr.tmp *= #wear_per_log fr.cfg",
        "execute if score #domino fr.tmp matches 1 run scoreboard players add #w fr.tmp 1",
        "execute if score #w fr.tmp matches ..0 run return 0",
        "scoreboard players set #max fr.tmp 0",
        *[f"execute if items entity @s weapon.mainhand minecraft:{axe} run scoreboard players set #max fr.tmp {n}"
          for axe, n in durability.items()],
        "execute if score #max fr.tmp matches 0 run return 0",
        # one copy of the held axe: every read of the player's own data saves the whole player
        "data modify storage forest:tmp held set from entity @s SelectedItem",
        'execute if data storage forest:tmp held.components."minecraft:max_damage" store result score #max fr.tmp '
        'run data get storage forest:tmp held.components."minecraft:max_damage"',
        "execute if items entity @s weapon.mainhand *[minecraft:unbreakable] run return 0",
        "scoreboard players set #dmg fr.tmp 0",
        'execute store result score #dmg fr.tmp run data get storage forest:tmp held.components."minecraft:damage"',
        "scoreboard players operation #dmg fr.tmp += #w fr.tmp",
        "execute if score #dmg fr.tmp >= #max fr.tmp run return run function forest:chop/wear_break",
        "execute store result storage forest:tmp wear.d int 1 run scoreboard players get #dmg fr.tmp",
        "function forest:chop/wear_set with storage forest:tmp wear",
    ])
    p.fn("chop/wear_set", "Macro: store the new damage on the held axe.", """
        $item modify entity @s weapon.mainhand {type:"minecraft:set_components",components:{"minecraft:damage":$(d)}}
        """)
    p.fn("chop/wear_break", "The axe is spent: splinters, the break sound, and it is gone.", [
        *[f'execute if items entity @s weapon.mainhand minecraft:{axe} at @s run particle minecraft:item{{item:{{id:"minecraft:{axe}"}}}} ~ ~1.3 ~ 0.25 0.25 0.25 0.08 14'
          for axe in durability],
        "execute at @s run playsound minecraft:entity.item.break player @a ~ ~ ~ 0.8 0.9",
        "item replace entity @s weapon.mainhand with minecraft:air",
    ])

    # ---- hook: a log broke (as the player, at the broken block)
    p.fn("chop/on_log_broken", """
        Hook listener: chip burst and crack for every broken forest log. #w = logs coming down.""", [
        "# the displays of a toppling tree make other players' aimed logs vanish: no burst for those",
        "execute positioned ~-2.5 ~-15 ~-2.5 if entity @e[type=minecraft:marker,tag=fr.toppling,dx=4,dy=15,dz=4] run return 0",
        "scoreboard players set #w fr.tmp 1",
        "execute if function forest:chop/is_base run scoreboard players operation #w fr.tmp = @s fr.n",
        "# a rotten tree's first two chops put the log back: a small burst",
        "execute if score #w fr.tmp matches 2.. if entity @e[type=minecraft:marker,tag=fr.rot,distance=..0.6,scores={fr.chops=..1},limit=1] run scoreboard players set #w fr.tmp 1",
        f"scoreboard players set #c fr.tmp {B['chips_per_log']}",
        "scoreboard players operation #c fr.tmp *= #w fr.tmp",
        f"scoreboard players add #c fr.tmp {B['chips_base']}",
        "execute store result storage forest:tmp burst.count int 1 run scoreboard players get #c fr.tmp",
        "function forest:chop/burst with storage forest:tmp burst",
        "playsound minecraft:block.wood.break block @a ~ ~ ~ 1 0.8",
        "playsound minecraft:item.axe.strip block @a ~ ~ ~ 0.8 0.7",
        *[f"execute if score #w fr.tmp matches {need}.. run playsound {sound} block @a ~ ~ ~ {vol} {pitch}"
          for need, sound, vol, pitch in B["knock_tiers"]],
        "execute if score #w fr.tmp matches 2.. run function forest:chop/canopy",
    ])
    burst = []
    for name, fam in C.FAMILIES.items():
        match = "1..3" if name == "poplar" else str(fam["default_species"])
        burst.append(f'$execute if score @s fr.sp matches {match} run particle minecraft:block{{block_state:"{fam["log"]}"}} ~ ~0.5 ~ 0.3 0.3 0.3 1 $(count)')
    p.fn("chop/burst", "Macro: bark chips where the log was.", burst)
    canopy = [
        "execute if score @s fr.sp matches %d positioned ~ ~7 ~ run particle %s ~ ~ ~ 2 1.5 2 0 40" % (
            sid, f"minecraft:{s['name']}_leaves" if s["family"] == "poplar"
            else 'minecraft:block{block_state:"%s"}' % s["leaves"])
        for sid, s in C.SPECIES.items()]
    p.fn("chop/canopy", "Leaves shaken loose when a whole tree is cut loose.", canopy)
