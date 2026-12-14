"""Bakes every pose and keyframe into functions. No maths happens in game: each keyframe is a
list of `data merge` commands and the client interpolates between them. The models and poses
themselves are in custom.py (resource-pack models on item displays); this file holds what every
stage shares: the dispatch functions, moods and particles.

anim/s<stage>/e<expr>/enter   full pose 0, a cross-fade from whatever was showing
anim/s<stage>/e<expr>/f<n>    keyframe n: flame parts that changed, plus body parts on body keys
anim/s<stage>/collapse        everything folds into the heart (transformations)
rig/swap/<stage>              replace the passengers with another stage's model, collapsed
rig/spawn                     a new Glum
"""
import zlib

from . import config as C
from . import custom
from . import model
from . import quat as Q
from .expressions import LIST, N
from .pack import NS, num

ORBIT_STEP = 18       # degrees per keyframe for the Bonfire Spirit's ember ring
STAGGERED = ("idle", "content", "hungry", "curious", "sleeping")
# expression id -> gl.mood (yuck, cough and stretch keep the mood they interrupt)
MOOD_OF = {0: 2, 1: 3, 2: 1, 3: 4, 4: 6, 5: 5, 6: 0, 10: 6, 11: 1}


def transformation(part):
    """display transformation: translation + left_rotation * scale * right_rotation * unit cube"""
    _, _, _, c, s, q, r = part
    half = Q.rotate(r, (0.5, 0.5, 0.5))
    offset = Q.rotate(q, (s[0] * half[0], s[1] * half[1], s[2] * half[2]))
    return Q.sub(c, offset), q, s, r


def merge(index, body):
    return f"execute on passengers if entity @s[tag=gl.p{index}] run data merge entity @s {{{body}}}"


def particles(stage, expr, f):
    a = model.anatomy(stage)
    k = C.SCALE[stage]
    top = a["body_top"] + (k - a["body_top"]) * 0.7
    spread = a["half"] * 0.5
    at = f"^ ^{num(top)} ^"

    def p(kind, dx, dy, speed, count, height=at):
        return f"particle {kind} {height} {num(dx)} {num(dy)} {num(dx)} {num(speed)} {count}"

    def sound(name, volume, pitch, chance=None):
        line = f"playsound {name} ambient @a ~ ~ ~ {volume} {pitch}"
        return f"execute if predicate {NS}:{chance} run {line}" if chance else line

    out = []
    n = expr.name
    if n in ("idle", "content", "curious") and f == 3:
        out.append(p("minecraft:small_flame", spread * 0.5, 0.06 * k, 0.004, 1))
    if n in ("idle", "content", "eating", "curious") and f % 4 == 2 and stage <= 2:
        out.append(f"particle minecraft:smoke ^ ^{num(k * 1.02)} ^ 0.04 0.05 0.04 0.008 {stage}")
    if n in ("idle", "content") and f == 0:
        out.append(sound("minecraft:block.campfire.crackle", 0.5, 1.0, "sometimes"))
    if n == "hungry" and f % 3 == 0:
        out.append(p("minecraft:smoke", spread * 0.7, 0.05 * k, 0.012, 1 + stage))
        if f == 0:
            out.append(p("minecraft:large_smoke", spread * 0.3, 0.05, 0.01, 1))
            out.append(sound("minecraft:entity.fox.sniff", 0.5, 0.7, "sometimes"))
    if n == "happy" and f % 2 == 0:
        out.append(p("minecraft:lava", spread, 0.05, 0, 1))
        out.append(p("minecraft:flame", spread, 0.12 * k, 0.025, 2))
    if n == "joy":
        out.append(p("minecraft:lava", spread, 0.05, 0, 2))
        if f % 2 == 0:
            out.append(p("minecraft:flame", spread, 0.18 * k, 0.05, 4 + 2 * stage))
            out.append(p("minecraft:wax_on", spread * 2.2, 0.3 * k, 1.0, 4 + stage))
    if n == "eating" and f % 4 == 1:
        out.append(p("minecraft:flame", spread, 0.12 * k, 0.05, 5 + 3 * stage))
        out.append(p("minecraft:lava", spread, 0.05, 0, 2))
    if n == "sleeping" and f == 0:
        out.append(sound("minecraft:entity.fox.sleep", 0.6, 0.65))
    return out


def generate(p):
    """returns facts the logic needs; writes every animation function"""
    info = {}
    seen_hash = 0
    for stage in C.STAGES:
        seen_hash = zlib.crc32(custom.generate(p, stage, info).encode(), seen_hash)

    p.fn("rig/adopt", "move a part from the carrier onto the root", """
        ride @s dismount
        ride @s mount @e[type=minecraft:item_display,tag=gl.cur,limit=1]
        """)

    custom.extras(p)

    p.fn("anim/step", "Next keyframe of whatever expression is showing.", [
        "scoreboard players add @s gl.f 1",
        f"execute if score @s gl.f matches {N}.. run scoreboard players set @s gl.f 0"]
        + [f"execute if score @s gl.stage matches {s} run function {NS}:anim/s{s}/step" for s in C.STAGES])
    for expr in LIST:
        lines = [f"execute if score @s gl.stage matches {s} run function {NS}:anim/s{s}/e{expr.id}/enter" for s in C.STAGES]
        if expr.name in STAGGERED:
            lines += ["# Glums side by side take their big keyframes on different ticks",
                      "scoreboard players operation @s gl.w += @s gl.lag"]
        lines.append(f"function {NS}:health/mood")
        p.fn(f"anim/play/{expr.name}", f"Show '{expr.name}' on this Glum, whatever his stage.", lines)
    for kind in ("collapse", "grow", "settle"):
        p.fn(f"anim/{kind}", f"{kind}, whatever his stage",
             [f"execute if score @s gl.stage matches {s} run function {NS}:anim/s{s}/{kind}" for s in C.STAGES])
    p.json(f"data/{NS}/predicate/blink.json", {"type": "minecraft:random_chance", "chance": 0.22})
    p.json(f"data/{NS}/predicate/sometimes.json", {"type": "minecraft:random_chance", "chance": 0.35})
    info["version"] = seen_hash & 0x7FFFFFFF
    return info
