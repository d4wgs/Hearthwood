"""Buildings: blueprints, placing and upgrading, and what a building does afterwards.

Rules:
- A blueprint is a paper with custom_data {hearth_bp:{key,level}} and a consumable component
  that never finishes, so holding right-click fires the advancement hearth:build/use (trigger
  using_item) every tick; a 1 s cooldown (hw.cd) makes one try out of it.
- Level 1 is built in front of the player, facing them: the front row 2 blocks ahead, centred.
  The player's facing is snapped to south, west, north or east (rotation 0..3); every layout is
  generated for all four, with "{front}", "{back}", "{left}", "{right}" in block states turned.
- Layer 0 replaces the ground (it must be solid); the layers above must be free (air, grass,
  litter...) wherever the layout puts a block or "_" (air). Not within 4 blocks of Glum or an
  NPC, nor within 10 of another building's origin.
- The cost is paid in survival only (creative builds for free); nothing is taken if it fails.
- Each building leaves a marker at its origin (the player's block when built): tags hw.site,
  hw.b.<key>; scores hw.site = building number, hw.lvl, hw.rot, hw.owner (the builder's hw.pid),
  hw.t (producer timer). A forest clearing circle (zone) keeps trees from regrowing inside it.
- An upgrade blueprint (level 2+) is used within 10 blocks of that building at the level below;
  it rebuilds the layout of the new level over the old one (same footprint).
- Once a second, a building with a player within site_range runs #hearth:building/<key>/tick
  and its level's producer: every N seconds (scaled by produce_pct) the item is put into the
  container block with `loot insert` (lost if the container is full).
- Players may change a building freely afterwards; only the marker matters to the pack.
"""
import json

from .pack import NS, say

FORWARD = {0: (0, 1), 1: (-1, 0), 2: (0, -1), 3: (1, 0)}        # rotation -> the way the player faces (x, z)
CARDINAL = {(0, 1): "south", (0, -1): "north", (1, 0): "east", (-1, 0): "west"}
GAP = 1                                                            # free blocks between the player and the front row
GLUM = "type=minecraft:item_display,tag=gl.root"


def num(v):
    """a coordinate offset as text: whole numbers plainly, halves with .5"""
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


def right_of(f):
    return (-f[1], f[0])


def offset(b, rot, col, row, layer):
    """block offset from the player's block for a layout cell"""
    width, depth, _ = b.size
    f = FORWARD[rot]
    r = right_of(f)
    ahead = GAP + 1 + (depth - 1 - row)
    side = col - (width - 1) // 2
    return (f[0] * ahead + r[0] * side, layer - 1, f[1] * ahead + r[1] * side)


def centre(b, rot):
    width, depth, _ = b.size
    x, _, z = offset(b, rot, (width - 1) // 2, (depth - 1) // 2, 1)
    return x, z


def turn(state, rot):
    f = FORWARD[rot]
    r = right_of(f)
    names = {"front": CARDINAL[(-f[0], -f[1])], "back": CARDINAL[f], "right": CARDINAL[r], "left": CARDINAL[(-r[0], -r[1])],
             "axis_w": "x" if r[0] else "z", "axis_d": "x" if f[0] else "z"}
    for k, v in names.items():
        state = state.replace("{" + k + "}", v)
    return state


def cells(b, level):
    """(col, row, layer, char) for every cell the layout sets"""
    for y, layer in enumerate(level.layers):
        for row, line in enumerate(layer):
            for col, ch in enumerate(line):
                if ch != " ":
                    yield col, row, y, ch


def blueprint_item(b, level):
    lv = b.levels[level - 1]
    name = b.name if level == 1 else f"{b.name}, level {level}"
    cost = ", ".join(f"{n} {item.split(':')[1].replace('_', ' ')}" for item, n in lv.cost) or "nothing"
    how = "Hold right-click where you want it." if level == 1 else f"Hold right-click next to your {b.name}."
    lore = [{"text": b.summary, "color": "gray", "italic": False}, {"text": "Costs: " + cost, "color": "yellow", "italic": False},
            {"text": how, "color": "dark_gray", "italic": False}]
    components = (
        f'minecraft:custom_data={{hearth_bp:{{key:"{b.key}",level:{level}}}}},'
        f'minecraft:item_name={json.dumps({"text": "Blueprint: " + name, "color": "gold"}, ensure_ascii=False)},'
        f'minecraft:lore={json.dumps(lore, ensure_ascii=False)},'
        'minecraft:max_stack_size=1,minecraft:enchantment_glint_override=true,'
        'minecraft:consumable={consume_seconds:1000000,animation:"none",has_consume_particles:false,'
        'sound:"minecraft:intentionally_empty"}')
    return f"minecraft:paper[{components}]"


def generate(p, buildings):
    p.tag("block", "free", ["#minecraft:air", "minecraft:short_grass", "minecraft:tall_grass", "minecraft:fern",
                            "minecraft:large_fern", "minecraft:dead_bush", "minecraft:bush", "minecraft:short_dry_grass",
                            "minecraft:tall_dry_grass", "minecraft:leaf_litter", "minecraft:snow"])
    p.tag("block", "no_ground", ["#hearth:free", "minecraft:water", "minecraft:lava"])
    p.json(f"data/{NS}/advancement/build/use.json", {
        "criteria": {"use": {"trigger": "minecraft:using_item", "conditions": {
            "item": {"predicates": {"minecraft:custom_data": "{hearth_bp:{}}"}}}}},
        "requirements": [["use"]], "rewards": {"function": f"{NS}:build/use"}})
    p.fn("build/use", "As a player holding right-click with a blueprint (every tick while held).", [
        f"advancement revoke @s only {NS}:build/use",
        "execute store result score #now hw.tmp run time query gametime",
        "execute if score @s hw.cd > #now hw.tmp run return 0",
        "scoreboard players operation @s hw.cd = #now hw.tmp",
        "scoreboard players add @s hw.cd 20",
        "function hearth:build/facing"]
        + [f'execute if items entity @s weapon.mainhand *[minecraft:custom_data~{{hearth_bp:{{key:"{k}",level:{lv}}}}}] '
           f"run return run function {NS}:build/{k}/use{lv}" for k, b in buildings.items() for lv in range(1, len(b.levels) + 1)])
    p.fn("build/facing", "As the player: #rot = 0 south, 1 west, 2 north, 3 east.", """
        execute store result score #rot hw.tmp run data get entity @s Rotation[0]
        scoreboard players add #rot hw.tmp 405
        scoreboard players operation #rot hw.tmp %= #360 hw.tmp
        scoreboard players operation #rot hw.tmp /= #90 hw.tmp
        """)
    p.fn("build/preview", "Every 5 ticks, as a player holding a level-1 blueprint: show where it would go.", [
        "function hearth:build/facing"]
        + [f'execute if items entity @s weapon.mainhand *[minecraft:custom_data~{{hearth_bp:{{key:"{k}",level:1}}}}] '
           f"align xyz run return run function {NS}:build/{k}/outline" for k in buildings])
    p.fn("build/zone", "Macro, at the centre: a forest clearing circle (no trees regrow inside).", """
        summon minecraft:marker ~ ~ ~ {Tags:["hw.ztmp"]}
        $execute as @e[type=minecraft:marker,tag=hw.ztmp,limit=1] run function forest:zone_add {radius:$(radius)}
        kill @e[type=minecraft:marker,tag=hw.ztmp]
        """)
    p.fn("build/sites", "Macro, once a second: buildings with a player near do their work.", """
        $execute as @e[type=minecraft:marker,tag=hw.site] at @s if entity @a[distance=..$(site_range)] run function hearth:build/site
        """)
    p.fn("build/site", "As a building's marker.",
         p.tree("build/site", "@s hw.site", [(b.number, f"function {NS}:build/{k}/tick") for k, b in buildings.items()],
                "Pick the building."))
    for k, b in buildings.items():
        one_building(p, b)
    p.fn("blueprint", 'Macro, operator: /function hearth:blueprint {key:"woodshed",level:1} gives you that blueprint.',
         f"$function {NS}:build/$(key)/give$(level)")
    p.fn("remove_building", "Operator: forget the building whose origin is nearest (within 8). Its blocks and clearing stay.", f"""
        execute as @e[type=minecraft:marker,tag=hw.site,distance=..8,sort=nearest,limit=1] run kill @s
        {say(("[hearth] Building record removed. Its blocks stay; /function forest:zone_remove there brings trees back.", "gold"))}
        """)


def one_building(p, b):
    k, here = b.key, f"{NS}:build/{b.key}"
    width, depth, height = b.size
    for lv in range(1, len(b.levels) + 1):
        p.fn(f"build/{k}/give{lv}", "As a player.", f"give @s {blueprint_item(b, lv)} 1")
        level = b.levels[lv - 1]
        for rot in range(4):
            lines = []
            # bottom up, so things that hang (lanterns) are placed after... they are fine either way:
            # the block above updates them when it arrives
            for col, row, y, ch in cells(b, level):
                dx, dy, dz = offset(b, rot, col, row, y)
                lines.append(f"setblock ~{dx} ~{dy} ~{dz} {turn(b.legend[ch], rot)}")
            p.fn(f"build/{k}/l{lv}/place{rot}", f"At the origin block: {b.name} level {lv}, rotation {rot}.", lines)

    # can it go here? 1 = something in the way, 2 = no ground, 3 = Glum or an NPC, 4 = another building
    for rot in range(4):
        cx, cz = centre(b, rot)
        at = f"positioned ~{num(cx + 0.5)} ~ ~{num(cz + 0.5)}"
        lines = [f"execute {at} if entity @e[{GLUM},distance=..4] run return 3",
                 f"execute {at} if entity @e[type=minecraft:mannequin,tag=hw.npc,distance=..4] run return 3",
                 f"execute {at} if entity @e[type=minecraft:marker,tag=hw.site,distance=..10] run return 4"]
        ground = set()
        for col, row, y, ch in cells(b, b.levels[0]):
            dx, dy, dz = offset(b, rot, col, row, y)
            if y == 0:
                ground.add((dx, dy, dz))
            else:
                lines.append(f"execute unless block ~{dx} ~{dy} ~{dz} #{NS}:free run return 1")
        lines += [f"execute if block ~{dx} ~{dy} ~{dz} #{NS}:no_ground run return 2" for dx, dy, dz in sorted(ground)]
        lines.append("return 0")
        p.fn(f"build/{k}/blocked{rot}", "At the origin block: 0 if the building fits.", lines)
        # outline for the preview: the footprint's edge cells, at foot level
        edge = sorted({offset(b, rot, c, r, 1) for c in range(width) for r in range(depth)
                       if c in (0, width - 1) or r in (0, depth - 1)})
        p.fn(f"build/{k}/outline{rot}", "At the origin block.",
             [f"particle minecraft:happy_villager ~{num(dx + 0.5)} ~0.2 ~{num(dz + 0.5)} 0 0 0 0 1 normal @s" for dx, _, dz in edge])
    p.fn(f"build/{k}/outline", "As the player, at their block.",
         [f"execute if score #rot hw.tmp matches {r} run function {here}/outline{r}" for r in range(4)])

    # ---- level 1: a new building
    lv1 = b.levels[0]
    pay = [f"clear @s {item} {n}" for item, n in lv1.cost]
    afford = [f"execute store result score #have hw.tmp run clear @s {item} 0\n"
              f"execute if score #have hw.tmp matches ..{n - 1} run return fail" for item, n in lv1.cost] + ["return 1"]
    p.fn(f"build/{k}/afford1", "As the player: carrying the level 1 cost?", afford)
    cost_text = ", ".join(f"{n} {item.split(':')[1].replace('_', ' ')}" for item, n in lv1.cost)
    reasons = {1: "Something is in the way. Find a clear, flat spot.", 2: "It needs solid, flat ground.",
               3: "Too close to Glum or someone standing there.", 4: "Too close to another building."}
    p.fn(f"build/{k}/use1", f"As the player: build a {b.name} in front of them.", [
        f"execute if score #rot hw.tmp matches 0 align xyz store result score #why hw.tmp run function {here}/blocked0",
        f"execute if score #rot hw.tmp matches 1 align xyz store result score #why hw.tmp run function {here}/blocked1",
        f"execute if score #rot hw.tmp matches 2 align xyz store result score #why hw.tmp run function {here}/blocked2",
        f"execute if score #rot hw.tmp matches 3 align xyz store result score #why hw.tmp run function {here}/blocked3"]
        + [f"execute if score #why hw.tmp matches {n} run return run " + say(("[hearth] ", "gold"), (text, "red"))
           for n, text in reasons.items()]
        + [f"execute unless entity @s[gamemode=creative] unless function {here}/afford1 run return run "
           + say(("[hearth] ", "gold"), (f"A {b.name} costs {cost_text}.", "red")),
           "execute unless entity @s[gamemode=creative] run function " + f"{here}/pay1",
           "item replace entity @s weapon.mainhand with minecraft:air",
           f"execute align xyz run function {here}/raise"])
    p.fn(f"build/{k}/pay1", "", pay or ["return 0"])
    raise_ = ["scoreboard players operation #owner hw.tmp = @s hw.pid"]
    raise_ += [f"execute if score #rot hw.tmp matches {r} run function {here}/l1/place{r}" for r in range(4)]
    raise_ += [
        f'summon minecraft:marker ~0.5 ~ ~0.5 {{Tags:["hw.site","hw.b.{k}","hw.new"]}}',
        f"execute as @e[type=minecraft:marker,tag=hw.new,distance=..1] run function {here}/init",
    ]
    if b.zone:
        raise_ += [f"execute if score #rot hw.tmp matches {r} positioned ~{num(centre(b, r)[0] + 0.5)} ~ ~{num(centre(b, r)[1] + 0.5)} "
                   f"run function {NS}:build/zone {{radius:{b.zone}}}" for r in range(4)]
    raise_ += [
        "playsound minecraft:block.wood.place master @a[distance=..16] ~ ~ ~ 1 0.8",
        "particle minecraft:poof ~0.5 ~1 ~0.5 2 1 2 0.02 40",
        say(("[hearth] ", "gold"), (f"{b.name} built.", "green")),
        f"scoreboard players set #bk hw.tmp {b.number}",
        "scoreboard players set #lv hw.tmp 1",
        "scoreboard players set #ev hw.tmp 1",
        f"function {NS}:event/build",
        f'data modify storage {NS}:hook building set value {{key:"{k}",level:1}}',
        f"function #{NS}:building/on_built"]
    p.fn(f"build/{k}/raise", "As the player, at their block: it fits and is paid for.", raise_)
    p.fn(f"build/{k}/init", "As the new marker.", f"""
        tag @s remove hw.new
        scoreboard players set @s hw.site {b.number}
        scoreboard players set @s hw.lvl 1
        scoreboard players operation @s hw.rot = #rot hw.tmp
        scoreboard players set @s hw.t 0
        """ + "\n".join(f"execute if score #rot hw.tmp matches {r} run data modify entity @s Rotation set value [{[0, 90, 180, -90][r]}.0f,0.0f]"
                        for r in range(4)) + """
        scoreboard players operation @s hw.owner = #owner hw.tmp
        """)

    # ---- upgrades
    for lv in range(2, len(b.levels) + 1):
        level = b.levels[lv - 1]
        cost_text = ", ".join(f"{n} {item.split(':')[1].replace('_', ' ')}" for item, n in level.cost) or "nothing"
        p.fn(f"build/{k}/afford{lv}", "", [f"execute store result score #have hw.tmp run clear @s {item} 0\n"
                                         f"execute if score #have hw.tmp matches ..{n - 1} run return fail"
                                         for item, n in level.cost] + ["return 1"])
        p.fn(f"build/{k}/pay{lv}", "", [f"clear @s {item} {n}" for item, n in level.cost] or ["return 0"])
        site = f"type=minecraft:marker,tag=hw.b.{k},distance=..10"
        p.fn(f"build/{k}/use{lv}", f"As the player: upgrade the {b.name} nearby to level {lv}.", [
            f"execute unless entity @e[{site}] run return run " + say(("[hearth] ", "gold"), (f"Stand next to your {b.name}.", "red")),
            f"execute unless entity @e[{site},scores={{hw.lvl={lv - 1}}}] run return run "
            + say(("[hearth] ", "gold"), (f"This upgrade is for a level {lv - 1} {b.name}.", "red")),
            f"execute unless entity @s[gamemode=creative] unless function {here}/afford{lv} run return run "
            + say(("[hearth] ", "gold"), (f"The upgrade costs {cost_text}.", "red")),
            f"execute unless entity @s[gamemode=creative] run function {here}/pay{lv}",
            "item replace entity @s weapon.mainhand with minecraft:air",
            f"execute as @e[{site},scores={{hw.lvl={lv - 1}}},sort=nearest,limit=1] at @s run function {here}/upgrade{lv}",
            "playsound minecraft:block.wood.place master @a[distance=..16] ~ ~ ~ 1 1",
            say(("[hearth] ", "gold"), (f"{b.name} upgraded to level {lv}.", "green")),
            f"scoreboard players set #bk hw.tmp {b.number}",
            f"scoreboard players set #lv hw.tmp {lv}",
            "scoreboard players set #ev hw.tmp 1",
            f"function {NS}:event/build",
            f'data modify storage {NS}:hook building set value {{key:"{k}",level:{lv}}}',
            f"function #{NS}:building/on_upgrade"])
        p.fn(f"build/{k}/upgrade{lv}", "As the marker, at the origin.",
             [f"execute if score @s hw.rot matches {r} align xyz run function {here}/l{lv}/place{r}" for r in range(4)]
             + [f"scoreboard players set @s hw.lvl {lv}", "scoreboard players set @s hw.t 0",
                "particle minecraft:poof ~ ~1 ~ 2 1 2 0.02 40"])

    # ---- once a second, with a player near
    tick = [f"function #{NS}:building/{k}/tick"]
    for lv, level in enumerate(b.levels, 1):
        if level.produce:
            tick.append(f"execute if score @s hw.lvl matches {lv} run function {here}/produce{lv}")
            pr = level.produce
            p.json(f"data/{NS}/loot_table/produce/{k}_{lv}.json", {"pools": [{"rolls": 1, "entries": [
                {"type": "minecraft:item", "name": pr.item, "modifier": [{"type": "minecraft:set_count", "count": pr.count}]}]}]})
            put = []
            for r in range(4):
                dx, dy, dz = offset(b, r, *pr.at)
                put.append(f"execute if score @s hw.rot matches {r} align xyz positioned ~{dx} ~{dy} ~{dz} "
                           f"run loot insert ~ ~ ~ loot {NS}:produce/{k}_{lv}")
            p.fn(f"build/{k}/produce{lv}", f"As the marker: every {pr.every} s (x produce_pct %) one more {pr.item}.", [
                "scoreboard players add @s hw.t 1",
                f"scoreboard players set #every hw.tmp {pr.every}",
                "scoreboard players operation #every hw.tmp *= #produce_pct hw.cfg",
                "scoreboard players operation #every hw.tmp /= #100 hw.tmp",
                "execute if score #every hw.tmp matches ..0 run scoreboard players set #every hw.tmp 1",
                "execute if score @s hw.t < #every hw.tmp run return 0",
                "scoreboard players set @s hw.t 0"] + put)
    p.tag("function", f"building/{k}/tick", [])
    p.fn(f"build/{k}/tick", f"As a {b.name}'s marker, once a second with a player near.", tick)
