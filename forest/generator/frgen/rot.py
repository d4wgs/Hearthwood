"""The Rotten Tree: some poplars are dead inside. Chop one and it stands up as a Rotcap.

Rules
- Which trees: a verified natural poplar (not a recorded or regrowing tree) whose base x,z hashes
  (rot_hash, mod 100) below rot_pct. Nothing is stored for healthy trees, and the choice is the
  same after every reload. Off with rot_pct 0 or timber_fall 0.
- The first time a player aims at one, one marker (tag fr.rot, never fr.tree: regrowth reads
  those) appears at its base with 3+ shelf mushrooms climbing one side (into low canopy too) of the trunk. While a
  player is within rot_puff_range, the trunk puffs spores every two seconds.
- Three chops on the bottom log, each rot_chop_pct of a normal felling chop. Chops 1 and 2 put
  the same log back at once (its dropped item is removed): 1 creaks, 2 opens two glowing eyes on
  the trunk facing the chopper. The count stays on the marker; the eyes close after
  rot_eyes_idle ticks without a chop. A break within rot_debounce ticks of the last counted chop
  (creative) is put back but not counted.
- Chop 3 fells it toward the chopper. No trunk log drops, its tell mushrooms are removed first
  (they would drop), no Domino chain starts from it, and a Domino chain never fells one. A
  player under the trunk takes rot_squash damage.
- At impact: a modest spore burst, then rot_silence ticks of stillness without sound. A glowing
  heartknot (block display + interaction) sits on the trunk meanwhile; hitting it halves the
  monster's health.
- Then the trunk displays fold into a heap, puff, vanish, and the hook rotten_wake runs at the
  heap (another pack raises the monster there). Never twice for one tree (tag fr.woke).
- Size by all logs (fr.n): under rot_capling = size 1, under rot_shelfback = 2, else 3.
- Afterwards a ring of small mushrooms (on podzol, so light cannot pop them) grows around the
  stump and the tree regrows as usual.
- Any toppling trunk runs the hook trunk_impact at impact (the Rotcap pack crushes Rotcaps).

Hooks for other packs (as the tree marker):
- rotten_wake: at the heap on open ground, facing the fall direction (towards the chopper).
  #rot_size fr.tmp 1..3, #rot_knot fr.tmp 1 if the heartknot was hit, #rot_pid fr.tmp = the
  chopper's fr.pid (0 if unknown), #rot_n fr.tmp = logs.
- trunk_impact: at the stump, facing the fall direction; @s fr.h = trunk height. The trunk lies
  along ^ ^0.5 ^(d+1) for d = 1..fr.h.
"""
import math

from . import config as C
from .pack import rel, block_state, transformation

B = C.BUILD
TRUNK = "#forest:poplar_logs[axis=y]"
LOG = C.FAMILIES["poplar"]["log"]
STRIPPED = C.FAMILIES["poplar"]["stripped"]
ROT = "@e[type=minecraft:marker,tag=fr.rot,distance=..0.6,limit=1]"
# (dx, dz, the way a mushroom on that side faces)
SIDES = ((0, -1, "north"), (0, 1, "south"), (-1, 0, "west"), (1, 0, "east"))
TELL_HEIGHTS = (1, 2, 3, 4, 5)
TELL_INTO = "#forest:tell_room"     # air, or the canopy hanging low over the trunk
# snapped player yaw (as track/init: 0 south, 1 west, 2 north, 3 east) -> the way they look
FORWARD = {0: (0, 1), 1: (-1, 0), 2: (0, -1), 3: (1, 0)}
EYE = "minecraft:ochre_froglight"
KNOT = "minecraft:shroomlight"
GLOW = "brightness:{sky:15,block:15}"
RING = [(dx, dz) for dx in range(-2, 3) for dz in range(-2, 3) if 3 < dx * dx + dz * dz <= 5]
HASH_A = 1103515245
HEAP_Z = 2.5          # the heap and the monster: this far along the fall direction


def _int(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= 1 << 31 else v


def rot_hash(x, z):
    """the same number rot/is_rotten works out in game (Java int arithmetic), 0..99"""
    h = _int(_int(_int(x * HASH_A) + z) * HASH_A + 12345)
    return (h // 65536) % 100


def size_of(n):
    caps = (C.RUNTIME["rot_capling"][0], C.RUNTIME["rot_shelfback"][0])
    return 1 if n < caps[0] else 2 if n < caps[1] else 3


def heap(h):
    """where the trunk log at height h ends up in the heap: (translation, left rotation, scale)"""
    layer, k = divmod(h - 1, 5)
    s = (0.55, 0.48, 0.42)[min(layer, 2)]
    r = (0.38, 0.26, 0.0)[min(layer, 2)]
    a = math.radians(k * 72 + layer * 36)
    cx, cy, cz = r * math.cos(a), layer * 0.38 + s / 2, HEAP_Z + r * math.sin(a)
    t = math.radians(h * 47)
    # rotation about y: x' = x cos + z sin, z' = -x sin + z cos; centre the scaled cube on c
    hx = hz = s / 2
    rx, rz = hx * math.cos(t) + hz * math.sin(t), -hx * math.sin(t) + hz * math.cos(t)
    translation = (cx - rx, cy - s / 2, cz - rz)
    return transformation(translation, (0, math.sin(t / 2), 0, math.cos(t / 2)), (s, s, s))


def generate(p):
    top = B["trunk_max"]
    impact, silence, fold = B["fall_impact"], B["rot_silence"], B["rot_fold"]
    fold_at = impact + silence
    wake_at = fold_at + fold

    p.fn("rot/load", "Constants and the loop (from forest:load).", f"""
        scoreboard players set #rot_a fr.tmp {HASH_A}
        scoreboard players set #65536 fr.tmp 65536
        schedule function forest:rot/loop {B['rot_loop']}t replace
        """)

    # ---- which trees
    p.fn("rot/is_rotten", """
        As a player whose fr.bx/fr.bz/fr.sp describe a verified tree. Succeeds if it is rotten.
        Mirrored by rot_hash() in generator/frgen/rot.py.""", f"""
        execute unless score #timber_fall fr.cfg matches 1 run return fail
        execute if score #rot_pct fr.cfg matches ..0 run return fail
        execute unless score @s fr.sp matches 1..3 run return fail
        scoreboard players operation #rh fr.tmp = @s fr.bx
        scoreboard players operation #rh fr.tmp *= #rot_a fr.tmp
        scoreboard players operation #rh fr.tmp += @s fr.bz
        scoreboard players operation #rh fr.tmp *= #rot_a fr.tmp
        scoreboard players add #rh fr.tmp 12345
        scoreboard players operation #rh fr.tmp /= #65536 fr.tmp
        scoreboard players operation #rh fr.tmp %= #100 fr.tmp
        execute if score #rh fr.tmp matches ..-1 run scoreboard players add #rh fr.tmp 100
        execute if score #rh fr.tmp < #rot_pct fr.cfg run return 1
        return fail
        """)
    p.fn("rot/check", """
        As the player, at the base of the tree just analysed (end of track/at_base). fr.rotaim
        tells chop/apply to use rot_chop_pct.""", f"""
        tag @s remove fr.rotaim
        execute unless score @s fr.ok matches 1 run return 0
        execute if entity @e[type=minecraft:marker,tag=fr.tree,distance=..0.6,limit=1] run return 0
        execute unless function forest:rot/is_rotten run return 0
        tag @s add fr.rotaim
        execute unless entity {ROT} run function forest:rot/create
        execute as {ROT} run function forest:rot/look
        """)
    p.fn("rot/look", "As the rot marker: remember whether the bottom log is stripped.", f"""
        tag @s remove fr.rstrip
        execute if block ~ ~ ~ {STRIPPED} run tag @s add fr.rstrip
        """)
    p.fn("rot/create", "As the player, at the base: the tree shows what it is.", """
        summon minecraft:marker ~ ~ ~ {Tags:["fr.rot","fr.rnew"]}
        execute as @e[type=minecraft:marker,tag=fr.rnew,distance=..0.6,limit=1] run function forest:rot/init
        """)
    p.fn("rot/init", "As the new rot marker.", f"""
        tag @s remove fr.rnew
        scoreboard players set @s fr.chops 0
        scoreboard players set @s fr.last -100000
        execute store result score @s fr.id run random value 1..{B['id_range']}
        function forest:rot/tells
        function forest:rot/puff
        """)

    # ---- tells: mushrooms climbing one side
    tells = ["execute store result score #r fr.tmp run random value 0..3"]
    for r in range(4):
        for k in range(4):
            i = (r + k) % 4
            tells.append(f"execute if score #r fr.tmp matches {r} if function forest:rot/tells/fits{i} run return run function forest:rot/tells/put{i}")
    tells.append("# no side has room for three: as many as fit on one")
    tells += [f"execute if score #r fr.tmp matches {r} run return run function forest:rot/tells/put{r}" for r in range(4)]
    p.fn("rot/tells", "At the base: 3+ shelf mushrooms climbing one side (the first side with room).", tells)
    for i, (dx, dz, facing) in enumerate(SIDES):
        free = [f"execute if block {rel(0, h, 0)} {TRUNK} if block {rel(dx, h, dz)} {TELL_INTO} run scoreboard players add #free fr.tmp 1"
                for h in TELL_HEIGHTS]
        p.fn(f"rot/tells/fits{i}", f"Room for three on the {facing} side?",
             ["scoreboard players set #free fr.tmp 0", *free, "execute if score #free fr.tmp matches 3.. run return 1", "return fail"])
        put = []
        for h in TELL_HEIGHTS:
            put.append(f"execute if block {rel(0, h, 0)} {TRUNK} if block {rel(dx, h, dz)} {TELL_INTO} run "
                       f"setblock {rel(dx, h, dz)} minecraft:shelf_mushroom[facing={facing},age={h % 2}]")
        put.append("return 1")
        p.fn(f"rot/tells/put{i}", f"Mushrooms up the {facing} side.", put)
    p.block_tag("tell_room", ["#minecraft:air", "#forest:natural_leaves"])
    untell = []
    for dx, dz, facing in SIDES:
        for h in range(1, top + 1):
            untell.append(f"execute if block {rel(dx, h, dz)} minecraft:shelf_mushroom[facing={facing}] run setblock {rel(dx, h, dz)} minecraft:air")
    p.fn("rot/untell", "At the base: remove the trunk's shelf mushrooms before it falls (they would drop).", untell)

    # ---- loop: spores, eyes closing, trees that went another way
    p.fn("rot/loop", f"Every {B['rot_loop']} ticks.", f"""
        schedule function forest:rot/loop {B['rot_loop']}t replace
        execute unless entity @e[type=minecraft:marker,tag=fr.rot,limit=1] run return 0
        execute store result score #now fr.tmp run time query gametime
        execute as @e[type=minecraft:marker,tag=fr.rot] at @s run function forest:rot/tend
        """)
    p.fn("rot/tend", "As a rot marker.", f"""
        execute unless score #timber_fall fr.cfg matches 1 run return run function forest:rot/forget
        execute unless block ~ ~ ~ {TRUNK} run return run function forest:rot/forget
        execute if entity @a[gamemode=!spectator,distance=..{B['rot_puff_range']},limit=1] run function forest:rot/puff
        scoreboard players operation #idle fr.tmp = #now fr.tmp
        scoreboard players operation #idle fr.tmp -= @s fr.last
        execute if score #idle fr.tmp matches {B['rot_eyes_idle']}.. run function forest:rot/eyes/shut
        """)
    p.fn("rot/puff", "Spores from the trunk.", """
        particle minecraft:spore_blossom_air ~ ~1.6 ~ 0.4 0.9 0.4 0 8
        particle minecraft:mycelium ~ ~1.2 ~ 0.45 0.7 0.45 0 6
        """)
    p.fn("rot/forget", "As a rot marker whose tree is gone (or that fell): eyes and marker go.", """
        function forest:rot/eyes/shut
        kill @s
        """)

    # ---- the three chops (as the player, at the base, the bottom log just became air)
    p.fn("rot/chop", """
        From track/fell. Succeeds if the chop was taken here (the log is back); fails for the
        felling chop, with #rot = 1.""", f"""
        execute store result score #now fr.tmp run time query gametime
        scoreboard players set #since fr.tmp 100000
        execute as {ROT} run function forest:rot/since
        execute if score #since fr.tmp matches ..{B['rot_debounce'] - 1} run return run function forest:rot/rebreak
        execute if entity @e[type=minecraft:marker,tag=fr.rot,distance=..0.6,scores={{fr.chops=2..}},limit=1] run return run function forest:rot/felling
        function forest:rot/restore
        scoreboard players set #chop fr.tmp 0
        execute as {ROT} run function forest:rot/count
        execute if score #chop fr.tmp matches 1 run function forest:rot/creak
        execute if score #chop fr.tmp matches 2.. run function forest:rot/eyes/open
        return 1
        """)
    p.fn("rot/since", "As the rot marker: #since = ticks since the last counted chop.", """
        scoreboard players operation #since fr.tmp = #now fr.tmp
        scoreboard players operation #since fr.tmp -= @s fr.last
        """)
    p.fn("rot/count", "As the rot marker.", """
        scoreboard players add @s fr.chops 1
        scoreboard players operation @s fr.last = #now fr.tmp
        scoreboard players operation #chop fr.tmp = @s fr.chops
        """)
    p.fn("rot/rebreak", "Too soon after the last chop (creative): the log is put back, nothing counts.", """
        function forest:rot/restore
        return 1
        """)
    p.fn("rot/felling", "The third chop.", """
        scoreboard players set #rot fr.tmp 1
        return fail
        """)
    p.fn("rot/restore", """
        The same log again, upright; its dropped item is removed at once (no free logs, nothing
        for auto-pickup).""", f"""
        scoreboard players set #rs fr.tmp 0
        execute if entity @e[type=minecraft:marker,tag=fr.rot,tag=fr.rstrip,distance=..0.6,limit=1] run scoreboard players set #rs fr.tmp 1
        execute as @e[type=minecraft:item,distance=..1.6] if items entity @s contents {LOG} run scoreboard players set #rs fr.tmp 0
        execute as @e[type=minecraft:item,distance=..1.6] if items entity @s contents {STRIPPED} run scoreboard players set #rs fr.tmp 1
        execute as @e[type=minecraft:item,distance=..1.6] if items entity @s contents {LOG} run kill @s
        execute as @e[type=minecraft:item,distance=..1.6] if items entity @s contents {STRIPPED} run kill @s
        execute if score #rs fr.tmp matches 0 run setblock ~ ~ ~ {LOG}[axis=y]
        execute if score #rs fr.tmp matches 1 run setblock ~ ~ ~ {STRIPPED}[axis=y]
        """)
    p.fn("rot/creak", "Chop 1.", """
        playsound minecraft:entity.creaking.ambient block @a ~ ~1 ~ 1.2 0.6
        playsound minecraft:block.wood.hit block @a ~ ~ ~ 1 0.5
        particle minecraft:spore_blossom_air ~ ~1 ~ 0.3 0.5 0.3 0 6
        """)

    # ---- eyes
    eyes = [f"execute as {ROT} run function forest:rot/eyes/shut",
            "execute store result score #yaw fr.tmp run data get entity @s Rotation[0]",
            "scoreboard players add #yaw fr.tmp 405",
            "scoreboard players operation #yaw fr.tmp %= #360 fr.tmp",
            "scoreboard players operation #yaw fr.tmp /= #90 fr.tmp",
            f"scoreboard players operation #id fr.tmp = {ROT} fr.id"]
    eyes += [f"execute if score #yaw fr.tmp matches {d} run function forest:rot/eyes/face{d}" for d in FORWARD]
    eyes += ["playsound minecraft:entity.creaking.activate block @a ~ ~1 ~ 1.2 0.6",
             "playsound minecraft:block.wood.hit block @a ~ ~ ~ 1 0.4"]
    p.fn("rot/eyes/open", "Chop 2, as the player at the base: two glowing eyes on the trunk, facing them.", eyes)
    for d, (fx, fz) in FORWARD.items():
        nx, nz = -fx, -fz                 # the trunk face looking back at the player
        px, pz = nz, nx                   # along that face
        body = []
        for side in (-1, 1):
            cx, cz = nx * 0.53 + px * 0.17 * side, nz * 0.53 + pz * 0.17 * side
            nbt = ('{Tags:["fr.reye","fr.enew"],%s,block_state:%s,transformation:%s}'
                   % (GLOW, block_state(EYE), transformation((-0.06, -0.05, -0.06), scale=(0.12, 0.1, 0.12))))
            body.append(f"summon minecraft:block_display {rel(round(cx, 3), 1.42, round(cz, 3))} {nbt}")
        body.append("execute as @e[type=minecraft:block_display,tag=fr.enew,distance=..2] run function forest:rot/eyes/assign")
        p.fn(f"rot/eyes/face{d}", "Eyes on the trunk face towards the player.", body)
    p.fn("rot/eyes/assign", "As a new eye.", """
        scoreboard players operation @s fr.id = #id fr.tmp
        tag @s remove fr.enew
        """)
    p.fn("rot/eyes/shut", "As the rot marker (at it): its eyes close.", """
        scoreboard players operation #id fr.tmp = @s fr.id
        execute as @e[type=minecraft:block_display,tag=fr.reye,distance=..3] if score @s fr.id = #id fr.tmp run kill @s
        """)

    # ---- felling (as the player, at the base, from track/fell)
    p.fn("rot/fell", "The third chop: what the tree record needs, then the rot marker and the tells go.", """
        scoreboard players operation #rn fr.tmp = @s fr.n
        execute unless score @s fr.pid matches 1.. run function forest:domino/number
        scoreboard players operation #rpid fr.tmp = @s fr.pid
        execute as @e[type=minecraft:marker,tag=fr.rot,distance=..0.6] run function forest:rot/forget
        function forest:rot/untell
        tag @s remove fr.rotaim
        """)
    p.fn("rot/mark", "As the new tree marker (track/init).", """
        tag @s add fr.rotten
        tag @s add fr.nodrop
        scoreboard players operation @s fr.n = #rn fr.tmp
        scoreboard players operation @s fr.pid = #rpid fr.tmp
        """)

    # ---- impact, silence, heartknot (as the tree marker, at it, facing the fall)
    impact_fx = []
    for d in range(1, top + 1):
        impact_fx.append(f"execute if score @s fr.h matches {d}.. run particle minecraft:spore_blossom_air ^ ^0.9 ^{d + 1} 0.4 0.3 0.4 0 3")
    for d in range(1, top + 1, 2):
        impact_fx.append(f"execute if score @s fr.h matches {d}.. run particle minecraft:mycelium ^ ^1 ^{d + 1} 0.5 0.3 0.5 0 4")
    squash = [f"execute if score @s fr.h matches {d}.. positioned ^ ^ ^{d + 1} as @a[gamemode=!creative,gamemode=!spectator,distance=..1.1,tag=!fr.squashed] run function forest:rot/squash"
              for d in range(1, top + 1)]
    knot = [f"execute if score @s fr.h matches {h} positioned ^ ^ ^{(h + 1) // 2 + 1} run function forest:rot/knot/put" for h in range(1, top + 1)]
    p.fn("rot/impact", "The rotten trunk lands: it stays lying (no anim/clear), spores, squash, heartknot.",
         impact_fx
         + ["execute store result storage forest:tmp rot.dmg int 1 run scoreboard players get #rot_squash fr.cfg"]
         + squash
         + ["tag @a remove fr.squashed"]
         + knot)
    p.fn("rot/squash", "As a player under the trunk.", """
        tag @s add fr.squashed
        execute if score #rot_squash fr.cfg matches 1.. run function forest:rot/hurt with storage forest:tmp rot
        """)
    p.fn("rot/hurt", "Macro.", "$damage @s $(dmg) minecraft:falling_block")
    p.fn("rot/knot/put", "On top of the lying trunk, half way along.", f"""
        scoreboard players operation #id fr.tmp = @s fr.id
        summon minecraft:block_display ~ ~1 ~ {{Tags:["fr.knot","fr.knew"],{GLOW},block_state:{block_state(KNOT)},transformation:{transformation((-0.22, -0.18, -0.22), scale=(0.44, 0.36, 0.44))}}}
        summon minecraft:interaction ~ ~0.55 ~ {{Tags:["fr.knot","fr.knew"],width:0.9f,height:0.9f,response:1b}}
        execute as @e[tag=fr.knew,distance=..2] run function forest:rot/knot/assign
        """)
    p.fn("rot/knot/assign", "", """
        scoreboard players operation @s fr.id = #id fr.tmp
        tag @s remove fr.knew
        """)
    p.fn("rot/knot/check", "Each tick of the silence: was the heartknot hit?", """
        scoreboard players set #khit fr.tmp 0
        execute as @e[type=minecraft:interaction,tag=fr.knot,distance=..16] if score @s fr.id = #id fr.tmp if data entity @s attack run scoreboard players set #khit fr.tmp 1
        execute if score #khit fr.tmp matches 1 run function forest:rot/knot/hit
        """)
    p.fn("rot/knot/hit", "As the marker: the heart is cut out; the monster wakes weak.", """
        tag @s add fr.knotted
        execute as @e[type=minecraft:interaction,tag=fr.knot,distance=..16] if score @s fr.id = #id fr.tmp at @s run particle minecraft:block{block_state:"minecraft:shroomlight"} ~ ~0.5 ~ 0.25 0.25 0.25 1 30
        execute as @e[type=minecraft:interaction,tag=fr.knot,distance=..16] if score @s fr.id = #id fr.tmp at @s run playsound minecraft:block.shroomlight.break block @a ~ ~ ~ 1 0.6
        function forest:rot/knot/clear
        """)
    p.fn("rot/knot/clear", "As the marker: its heartknot goes.", """
        scoreboard players operation #id fr.tmp = @s fr.id
        execute as @e[type=minecraft:interaction,tag=fr.knot,distance=..16] if score @s fr.id = #id fr.tmp run kill @s
        execute as @e[type=minecraft:block_display,tag=fr.knot,distance=..16] if score @s fr.id = #id fr.tmp run kill @s
        """)

    # ---- the rotten timeline after the fall (anim/topple/step)
    p.fn("rot/step", f"""
        Rotten trees: impact at {impact}, silence to {fold_at}, the trunk folds into a heap until
        {wake_at}, then the monster rises.""", f"""
        execute if score @s fr.t matches {impact + 1}..{wake_at - 1} unless entity @s[tag=fr.knotted] run function forest:rot/knot/check
        execute if score @s fr.t matches {fold_at} run function forest:rot/fold
        execute if score @s fr.t matches {wake_at}.. run function forest:rot/wake
        """)
    fold_lines = ["execute as %s run data merge entity @s {start_interpolation:0,interpolation_duration:%d,transformation:%s}"
                  % ("@e[type=minecraft:block_display,tag=fr.h%d,distance=..0.6] if score @s fr.id = #id fr.tmp" % h, fold, heap(h))
                  for h in range(1, top + 1)]
    fold_lines += ["playsound minecraft:block.wood.break block @a ~ ~ ~ 1 0.5",
                   "playsound minecraft:block.fungus.break block @a ~ ~ ~ 1 0.6",
                   f"particle minecraft:block{{block_state:\"{LOG}\"}} ^ ^0.6 ^{HEAP_Z} 0.8 0.3 0.8 1 20"]
    p.fn("rot/fold", "The trunk pulls itself together into a heap.", fold_lines)
    p.fn("rot/wake", "As the marker: the heap stands up, then regrowth and the ring.", """
        execute if entity @s[tag=!fr.woke] run function forest:rot/rise
        function forest:anim/topple/end
        function forest:rot/ring
        """)
    p.fn("rot/rise", "Once per tree.", f"""
        tag @s add fr.woke
        function forest:rot/knot/clear
        particle minecraft:poof ^ ^0.7 ^{HEAP_Z} 0.5 0.4 0.5 0.04 24
        particle minecraft:spore_blossom_air ^ ^1 ^{HEAP_Z} 0.8 0.6 0.8 0 30
        scoreboard players set #rot_size fr.tmp 1
        execute if score @s fr.n >= #rot_capling fr.cfg run scoreboard players set #rot_size fr.tmp 2
        execute if score @s fr.n >= #rot_shelfback fr.cfg run scoreboard players set #rot_size fr.tmp 3
        scoreboard players set #rot_knot fr.tmp 0
        execute if entity @s[tag=fr.knotted] run scoreboard players set #rot_knot fr.tmp 1
        scoreboard players set #rot_pid fr.tmp 0
        execute if score @s fr.pid matches 1.. run scoreboard players operation #rot_pid fr.tmp = @s fr.pid
        scoreboard players operation #rot_n fr.tmp = @s fr.n
        execute positioned ^ ^ ^{HEAP_Z} run function forest:rot/ground
        """)
    ground = []
    for dy in (0, 1, -1, 2, -2):
        ground.append(f"execute positioned {rel(0, dy, 0)} if block ~ ~ ~ #forest:space_free if block ~ ~1 ~ #forest:space_free "
                      f"unless block ~ ~-1 ~ #forest:space_free run return run function forest:rot/wake_here")
    ground.append("# no ground near the heap: at the stump")
    ground.append(f"execute positioned ^ ^ ^-{HEAP_Z} run function forest:rot/wake_here")
    p.fn("rot/ground", "Open ground at the heap, at most two blocks up or down.", ground)
    p.fn("rot/wake_here", "Other packs raise the monster here.", """
        function #forest:hooks/rotten_wake
        return 1
        """)

    ring = []
    for i, (dx, dz) in enumerate(RING):
        kind = "brown_mushroom" if i % 2 else "red_mushroom"
        ring.append(f"execute positioned {rel(dx, 0, dz)} run function forest:rot/ring/{kind}")
    ring.append("particle minecraft:spore_blossom_air ~ ~0.4 ~ 1.6 0.2 1.6 0 16")
    p.fn("rot/ring", "A ring of small mushrooms around the stump.", ring)
    for kind in ("brown_mushroom", "red_mushroom"):
        p.fn(f"rot/ring/{kind}", "Only where the ground is grass (made podzol, so light cannot pop it) or podzol.", f"""
            execute if block ~ ~ ~ #forest:ring_clear run setblock ~ ~ ~ minecraft:air
            execute unless block ~ ~ ~ minecraft:air run return 0
            execute if block ~ ~-1 ~ minecraft:grass_block run setblock ~ ~-1 ~ minecraft:podzol
            execute if block ~ ~-1 ~ minecraft:podzol run setblock ~ ~ ~ minecraft:{kind}
            """)
    p.block_tag("ring_clear", ["minecraft:short_grass", "minecraft:fern", "minecraft:leaf_litter",
                               "minecraft:short_dry_grass"])

    # ---- the hooks need one listener each, so the tags are never empty
    p.fn("rot/wake_none", "Hook listener: the forest itself raises nothing (keeps the tag non-empty).",
         "scoreboard players add #rot_size fr.tmp 0")
    p.fn("rot/impact_none", "Hook listener: keeps the tag non-empty.", "scoreboard players add #rot_size fr.tmp 0")
