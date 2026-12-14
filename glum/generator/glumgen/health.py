"""Health: damage, healing, what happens at zero, and the moods that come from it.

Rules
- Health is separate from fuel. Attacks take health; fuel is food.
- Well fed (fuel above heal_pct) and left alone for hurt_delay_s, he heals 1 per heal_s.
- At zero he drops a stage, comes back with recover_pct health and is safe for shield_s.
  The Ember has no stage to lose: it goes out, dark, until somebody feeds it.
- Growing a stage fills his health. A starvation drop keeps the same share of it.

All functions run as one Glum, at him. Other packs damage him with:
    scoreboard players set #damage gl.hook <amount>
    function glum:health/hit
"""
from . import anim
from . import config as C
from .pack import NS

HURT, ATTACKED, OUT, FIGHTING = 7, 8, 9, 10


def sound(name, volume=1.0, pitch=1.0):
    return f"playsound minecraft:{name} ambient @a ~ ~ ~ {volume} {pitch}"


def generate(p):
    p.fn("health/max", "#hmax = this Glum's health capacity", [
        f"execute if score @s gl.stage matches {s} run scoreboard players operation #hmax gl.tmp = #health_max_{s} gl.cfg"
        for s in C.STAGES])
    p.fn("health/percent", "#hpct = health as a percentage of capacity", f"""
        function {NS}:health/max
        scoreboard players operation #hpct gl.tmp = @s gl.health
        scoreboard players operation #hpct gl.tmp *= #100 gl.tmp
        scoreboard players operation #hpct gl.tmp /= #hmax gl.tmp
        """)
    p.fn("health/init", "A Glum that has no health yet (new, or from before health existed) starts full.", f"""
        function {NS}:health/full
        scoreboard players set @s gl.hit -100000
        scoreboard players set @s gl.shield 0
        scoreboard players set @s gl.heal 0
        scoreboard players set @s gl.hud -1
        """)
    p.fn("health/ensure", "", f"""
        execute unless score @s gl.health matches 0.. run function {NS}:health/init
        # his record starts the first time he is seen with it
        execute unless score @s gl.born matches -2147483648.. run function {NS}:health/record
        """)
    p.fn("health/record", "", """
        execute store result score @s gl.born run time query gametime
        scoreboard players set @s gl.hits 0
        scoreboard players set @s gl.meals 0
        scoreboard players set @s gl.swing 0
        """)
    p.fn("health/full", "full health, and alight", f"""
        function {NS}:health/max
        scoreboard players operation @s gl.health = #hmax gl.tmp
        function {NS}:health/kindle
        """)
    p.fn("health/kindle", "no longer out", """
        scoreboard players set @s gl.out 0
        tag @s remove gl.dark
        """)

    # ------------------------------------------------------------ taking damage
    p.fn("health/hit", """
        Take #damage gl.hook damage. Fails (does nothing) while he is out, changing stage or
        protected after a fall.""", f"""
        function {NS}:health/ensure
        execute if score @s gl.out matches 1 run return fail
        execute if score @s gl.seq matches 3..4 run return fail
        execute store result score #now gl.tmp run time query gametime
        execute if score @s gl.shield > #now gl.tmp run return fail
        execute unless score #damage gl.hook matches 1.. run return fail
        scoreboard players operation @s gl.health -= #damage gl.hook
        scoreboard players operation @s gl.hit = #now gl.tmp
        # a blow wakes him
        scoreboard players operation @s gl.seen = #now gl.tmp
        scoreboard players set @s gl.heal 0
        execute if score @s gl.health matches ..0 run return run function {NS}:health/zero
        execute if score @s gl.seq matches 0 if score @s gl.force matches -1 run function {NS}:health/flinch
        function {NS}:health/mood
        return 1
        """)
    p.fn("health/flinch", "look worried for two seconds", f"""
        scoreboard players set @s gl.hold 40
        scoreboard players set @s gl.hexpr 2
        execute if score @s gl.anim matches 1 run function {NS}:anim/play/hungry
        {sound("entity.allay.hurt", 0.8, 0.7)}
        """)
    p.fn("health/zero", "out of health", f"""
        scoreboard players set @s gl.health 0
        scoreboard players set @s gl.demo 0
        scoreboard players set @s gl.force -1
        function {NS}:rig/cleanup
        execute if score @s gl.stage matches 2.. run return run function {NS}:health/drop
        function {NS}:health/go_out
        return 1
        """)
    p.fn("health/drop", "lose a stage (stage/apply gives back some health)", f"""
        scoreboard players operation @s gl.to = @s gl.stage
        scoreboard players remove @s gl.to 1
        scoreboard players set @s gl.fav 1
        function {NS}:stage/fall
        function {NS}:health/mood
        return 1
        """)
    p.fn("health/go_out", "the Ember's flame dies; he waits to be fed", f"""
        scoreboard players set @s gl.out 1
        # a tag too, so other packs can leave a dark Glum alone
        tag @s add gl.dark
        scoreboard players set @s gl.hold 0
        execute if score @s gl.anim matches 1 run function {NS}:anim/play/gutter
        particle minecraft:large_smoke ~ ~0.7 ~ 0.25 0.25 0.25 0.02 30 force
        {sound("block.fire.extinguish", 1.2, 0.6)}
        {sound("block.beacon.deactivate", 0.8, 0.6)}
        function {NS}:light/update
        function {NS}:health/mood
        """)
    p.fn("health/relight", "fed while out", f"""
        function {NS}:health/kindle
        function {NS}:health/recover
        function {NS}:health/shield
        particle minecraft:flame ~ ~0.7 ~ 0.25 0.25 0.25 0.05 30 force
        {sound("item.flintandsteel.use", 1.0, 0.8)}
        {sound("item.firecharge.use", 0.8, 1.0)}
        function {NS}:light/update
        """)
    p.fn("health/eat", "food heals at once: #heal points, up to capacity", f"""
        function {NS}:health/ensure
        execute if score #heal gl.tmp matches ..0 run return 0
        function {NS}:health/max
        execute if score @s gl.health >= #hmax gl.tmp run return 0
        scoreboard players operation @s gl.health += #heal gl.tmp
        execute if score @s gl.health > #hmax gl.tmp run scoreboard players operation @s gl.health = #hmax gl.tmp
        particle minecraft:heart ~ ~1.2 ~ 0.5 0.4 0.5 0 6
        function {NS}:health/mood
        function {NS}:hud/refresh
        """)
    p.fn("health/recover", "come back with recover_pct of capacity", f"""
        function {NS}:health/max
        scoreboard players operation @s gl.health = #hmax gl.tmp
        scoreboard players operation @s gl.health *= #recover_pct gl.cfg
        scoreboard players operation @s gl.health /= #100 gl.tmp
        execute if score @s gl.health matches ..0 run scoreboard players set @s gl.health 1
        """)
    p.fn("health/shield", "safe from damage for shield_s", """
        execute store result score @s gl.shield run time query gametime
        scoreboard players operation #wait gl.tmp = #shield_s gl.cfg
        scoreboard players operation #wait gl.tmp *= #20 gl.tmp
        scoreboard players operation @s gl.shield += #wait gl.tmp
        """)

    # ------------------------------------------------------------ stage changes
    p.fn("health/after_stage", """
        Part of stage/apply: #old/#new gl.hook are the stages, #oldhmax the old capacity,
        gl.fav 1 = earned in play, 0 = set_stage for filming.""", f"""
        scoreboard players set @s gl.hud -1
        execute if score @s gl.fav matches 0 run return run function {NS}:health/full
        execute if score #new gl.hook > #old gl.hook run return run function {NS}:health/full
        execute if score #new gl.hook = #old gl.hook run return 0
        # starved down: the same share of the smaller capacity
        execute if score @s gl.health matches 1.. run return run function {NS}:health/rescale
        # beaten down
        function {NS}:health/recover
        function {NS}:health/shield
        """)
    p.fn("health/rescale", "", f"""
        function {NS}:health/max
        scoreboard players operation @s gl.health *= #hmax gl.tmp
        scoreboard players operation @s gl.health /= #oldhmax gl.tmp
        execute if score @s gl.health matches ..0 run scoreboard players set @s gl.health 1
        execute if score @s gl.health > #hmax gl.tmp run scoreboard players operation @s gl.health = #hmax gl.tmp
        """)

    # ------------------------------------------------------------ once a second
    p.fn("health/slow", "healing, mood and the display", f"""
        function {NS}:health/ensure
        function {NS}:health/heal
        function {NS}:health/mood
        """)
    p.fn("health/heal", "well fed and left alone, he mends", f"""
        execute if score @s gl.out matches 1 run return 0
        function {NS}:health/max
        execute if score @s gl.health >= #hmax gl.tmp run return run scoreboard players set @s gl.heal 0
        execute store result score #since gl.tmp run time query gametime
        scoreboard players operation #since gl.tmp -= @s gl.hit
        scoreboard players operation #wait gl.tmp = #hurt_delay_s gl.cfg
        scoreboard players operation #wait gl.tmp *= #20 gl.tmp
        execute if score #since gl.tmp < #wait gl.tmp run return 0
        function {NS}:hunger/percent
        execute if score #pct gl.tmp <= #heal_pct gl.cfg run return 0
        scoreboard players add @s gl.heal 20
        scoreboard players operation #wait gl.tmp = #heal_s gl.cfg
        scoreboard players operation #wait gl.tmp *= #20 gl.tmp
        execute if score @s gl.heal < #wait gl.tmp run return 0
        scoreboard players operation @s gl.heal -= #wait gl.tmp
        scoreboard players add @s gl.health 1
        """)

    # ------------------------------------------------------------ mood
    p.fn("health/mood", "Out, under attack and hurt come before whatever expression shows. Then redraw.", f"""
        function {NS}:health/ensure
        execute if score @s gl.mood matches {HURT}..{FIGHTING} run function {NS}:health/base_mood
        function {NS}:health/condition
        function {NS}:hud/refresh
        """)
    p.fn("health/base_mood", "the mood that goes with the expression showing", ["scoreboard players set @s gl.mood 2"] + [
        f"execute if score @s gl.expr matches {e} run scoreboard players set @s gl.mood {m}" for e, m in anim.MOOD_OF.items()])
    p.fn("health/condition", "", f"""
        execute if score @s gl.out matches 1 run return run scoreboard players set @s gl.mood {OUT}
        execute if score @s gl.seq matches 6 run return run scoreboard players set @s gl.mood {FIGHTING}
        execute store result score #since gl.tmp run time query gametime
        scoreboard players operation #since gl.tmp -= @s gl.hit
        execute if score #since gl.tmp < #attacked_t gl.cfg run return run scoreboard players set @s gl.mood {ATTACKED}
        function {NS}:health/percent
        execute if score #hpct gl.tmp < #hurt_pct gl.cfg run scoreboard players set @s gl.mood {HURT}
        """)

    # ------------------------------------------------------------ operator
    p.fn("health/set", "as the Glum: set health to #v (filming and testing)", f"""
        function {NS}:health/ensure
        execute if score @s gl.seq matches 3..4 run return 0
        function {NS}:health/max
        execute if score #v gl.tmp > #hmax gl.tmp run scoreboard players operation #v gl.tmp = #hmax gl.tmp
        execute if score #v gl.tmp matches 0 run return run function {NS}:health/zero
        scoreboard players operation @s gl.health = #v gl.tmp
        function {NS}:health/kindle
        function {NS}:light/update
        function {NS}:health/mood
        """)
