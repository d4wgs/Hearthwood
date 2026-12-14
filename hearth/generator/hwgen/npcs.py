"""NPCs: a mannequin (a player-shaped entity with a skin) and an interaction box to click.

Rules:
- Each NPC is two entities on the same spot, both tagged hw.npc_part, hw.n.<key> and fr.keep
  (the forest's mob rules spare them) and scored hw.npc = the NPC's number: a mannequin
  (tag hw.npc; skin, name over the head, role under it) and an interaction box (tag hw.click).
- A right-click on the box fires the advancement hearth:npc/click, whose reward runs as the
  player. The box remembers who clicked it last (`execute on target`), which tells the NPC.
- Talking first counts for talk steps, then calls #hearth:npc/on_talk, then opens the dialog.
- The dialog is built in storage hearth:ui d and shown with /dialog: the NPC's role and a
  greeting, a line per quest of theirs in progress, and buttons: new quests, quests to hand in.
  Buttons run /trigger hw.pick set <code>, which any player may run; every action checks again
  that it is allowed and that the giver is within 8 blocks.
- A dialog with no buttons is a notice (a multi_action dialog must have at least one).
- An NPC with a fixed block (`at` in content.py) is put there by `setup` and kept there: once a
  second, while that block is loaded, an NPC that is not on it is moved back, facing the nearest
  Glum. One without stands at its offset from Glum, placed by `setup` (skipped if already within
  96 blocks). NPCs turn their heads to a player within 6 blocks.
"""
import json

from .pack import NS, quoted, say
from . import quests as Q

MANNEQUIN = "type=minecraft:mannequin,tag=hw.npc"
GLUM = Q.GLUM


def generate(p, quests, npcs):
    p.json(f"data/{NS}/advancement/npc/click.json", {
        "criteria": {"click": {"trigger": "minecraft:player_interacted_with_entity", "conditions": {"entity": {
            "type": "minecraft:entity_properties", "entity": "this",
            "predicate": {"minecraft:entity_type": "minecraft:interaction", "minecraft:nbt": '{Tags:["hw.click"]}'}}}}},
        "requirements": [["click"]], "rewards": {"function": f"{NS}:npc/clicked"}})
    p.fn("npc/clicked", "As a player who right-clicked an NPC.", f"""
        advancement revoke @s only {NS}:npc/click
        tag @s add hw.me
        scoreboard players set #npc hw.tmp 0
        execute as @e[type=minecraft:interaction,tag=hw.click,distance=..8] if data entity @s interaction run function {NS}:npc/whose
        tag @s remove hw.me
        execute if score #npc hw.tmp matches 1.. run function {NS}:npc/talk
        """)
    p.fn("npc/whose", "As a click box that was clicked: by this player?", f"""
        scoreboard players set #me hw.tmp 0
        execute on target if entity @s[tag=hw.me] run scoreboard players set #me hw.tmp 1
        execute if score #me hw.tmp matches 0 run return 0
        scoreboard players operation #npc hw.tmp = @s hw.npc
        data remove entity @s interaction
        """)
    p.fn("npc/talk", "As the player; #npc hw.tmp = which NPC.",
         p.tree("npc/talk", "#npc hw.tmp", [(n.number, f"function {NS}:npc/{k}/talk") for k, n in npcs.items()],
                "Pick the NPC."))
    p.fn("ui/show", "Macro: show the dialog built in storage hearth:ui d.", "$return run dialog show @s $(d)")
    p.fn("npc/look", "Every 4 ticks: NPCs turn their heads to a player close by.", f"""
        execute as @e[{MANNEQUIN}] at @s if entity @a[gamemode=!spectator,distance=..6] run rotate @s facing entity @p[gamemode=!spectator,distance=..6] eyes
        """)
    for k, n in npcs.items():
        one_npc(p, n, [q for q in quests.values() if q.giver == k])
    commands(p, npcs)


def one_npc(p, n, given):
    k, here = n.key, f"{NS}:npc/{n.key}"
    p.fn(f"npc/{k}/spawn", f"Here, facing the way the context faces: {n.name}.", f"""
        summon minecraft:mannequin ~ ~ ~ {{Tags:["hw.npc","hw.npc_part","hw.n.{k}","fr.keep","hw.new"],profile:{{texture:{quoted(n.skin)}}},immovable:1b,Invulnerable:1b,Silent:1b,CustomName:{{text:{quoted(n.name)},color:{quoted(n.color)}}},CustomNameVisible:1b,description:{{text:{quoted(n.role)},color:"gray"}}}}
        summon minecraft:interaction ~ ~ ~ {{Tags:["hw.click","hw.npc_part","hw.n.{k}","fr.keep","hw.new"],width:0.9f,height:2.0f,response:1b}}
        scoreboard players set @e[tag=hw.new,distance=..1] hw.npc {n.number}
        execute as @e[tag=hw.new,distance=..1] run tp @s ~ ~ ~ ~ ~
        tag @e[tag=hw.new,distance=..1] remove hw.new
        """)
    p.fn(f"npc/{k}/talk", f"As the player: talking to {n.name}.", f"""
        scoreboard players set #ev hw.tmp 1
        function {NS}:event/talk
        data modify storage {NS}:hook npc set value {{key:"{k}"}}
        function #{NS}:npc/on_talk
        function {here}/dialog
        """)
    title = {"text": n.name, "color": n.color}
    start = {"type": "minecraft:multi_action", "title": title, "external_title": title, "columns": 1, "pause": False,
             "after_action": "close", "can_close_with_escape": True,
             "body": [{"type": "minecraft:plain_message", "contents": {"text": n.role, "color": "gray", "italic": True}}],
             "actions": [], "exit_action": {"label": {"text": "Goodbye"}}}
    lines = [f"data modify storage {NS}:ui d set value " + json.dumps(start, ensure_ascii=False),
             "scoreboard players set #any hw.tmp 0",
             f"execute store result score #r hw.tmp run random value 0..{len(n.greetings) - 1}"]
    for i, g in enumerate(n.greetings):
        line = {"type": "minecraft:plain_message", "width": 250, "contents": {"text": f"“{g}”"}}
        lines.append(f"execute if score #r hw.tmp matches {i} run data modify storage {NS}:ui d.body append value "
                     + json.dumps(line, ensure_ascii=False))
    for q in given:
        s, last = f"hwq.{q.key}", len(q.steps)
        new = {"label": {"text": "✦ " + q.title, "color": "gold"}, "tooltip": {"text": q.summary},
               "action": {"type": "minecraft:run_command", "command": f"trigger hw.pick set {Q.code(q, Q.CODE_ACCEPT)}"}}
        done = {"label": {"text": "✔ Hand in: " + q.title, "color": "green"}, "tooltip": {"text": q.summary},
                "action": {"type": "minecraft:run_command", "command": f"trigger hw.pick set {Q.code(q, Q.CODE_HANDIN)}"}}
        append = f"data modify storage {NS}:ui d.actions append value "
        lines.append(f"execute if function {NS}:quest/{q.key}/available run {append}{json.dumps(new, ensure_ascii=False)}")
        lines.append(f"execute if score @s {s} matches {Q.READY} run {append}{json.dumps(done, ensure_ascii=False)}")
        if Q.take_last(q):
            g = q.steps[-1]
            lines.append(f"execute if score @s {s} matches {last} if score @s hwp.{q.key} matches {g.count}.. "
                         f"run {append}{json.dumps(done, ensure_ascii=False)}")
        lines.append(f"execute if score @s {s} matches 1..{last} run function {NS}:quest/{q.key}/talk")
        lines.append(f"execute if score @s {s} matches 1..{last} run scoreboard players set #any hw.tmp 1")
    idle = {"type": "minecraft:plain_message", "width": 250, "contents": {"text": n.idle, "color": "gray"}}
    lines += [
        f"execute unless data storage {NS}:ui d.actions[0] if score #any hw.tmp matches 0 run data modify storage {NS}:ui d.body append value "
        + json.dumps(idle, ensure_ascii=False),
        # with no buttons it must be a notice
        f"execute unless data storage {NS}:ui d.actions[0] run function {NS}:ui/notice",
        f"return run function {NS}:ui/show with storage {NS}:ui"]
    p.fn(f"npc/{k}/dialog", f"As the player: {n.name}'s dialog, built from what the player can do now.", lines)


def commands(p, npcs):
    p.fn("ui/notice", "The dialog in storage has no buttons: make it a notice.", f"""
        data modify storage {NS}:ui d.type set value "minecraft:notice"
        data remove storage {NS}:ui d.actions
        data remove storage {NS}:ui d.columns
        data remove storage {NS}:ui d.exit_action
        data modify storage {NS}:ui d.action set value {{label:{{text:"Goodbye"}}}}
        """)
    p.fn("place_npc", 'Macro, operator: /function hearth:place_npc {key:"birch"} puts that NPC where you stand, facing you.',
         f"$execute at @s align xz positioned ~0.5 ~ ~0.5 rotated ~180 0 run function {NS}:npc/$(key)/spawn")
    p.fn("remove_npc", "Operator: removes the NPC nearest to you (within 5 blocks).", f"""
        execute as @e[{MANNEQUIN},distance=..5,sort=nearest,limit=1] at @s run function {NS}:npc/remove_here
        """)
    p.fn("npc/remove_here", "As an NPC's mannequin.", """
        scoreboard players operation #npc hw.tmp = @s hw.npc
        execute as @e[tag=hw.npc_part,distance=..1] if score @s hw.npc = #npc hw.tmp run kill @s
        """)
    p.fn("setup", "Operator, near Glum: put every NPC around him (any already within 96 blocks is left alone).", f"""
        execute unless entity @e[{GLUM},distance=..64] run return run {say(("[hearth] Stand within 64 blocks of Glum.", "red"))}
        execute as @e[{GLUM},sort=nearest,limit=1,distance=..64] at @s run function {NS}:npc/setup_here
        {say(("[hearth] NPCs are in place.", "gold"))}
        """)
    setup = []
    for k, n in npcs.items():
        if n.at:
            x, y, z = n.at
            setup.append(f"execute unless entity @e[type=minecraft:mannequin,tag=hw.n.{k}] positioned {x + 0.5} {y} {z + 0.5} "
                         f"facing entity @s feet rotated ~ 0 run function {NS}:npc/{k}/spawn")
        else:
            setup.append(f"execute unless entity @e[type=minecraft:mannequin,tag=hw.n.{k},distance=..96] positioned ~{n.offset[0]} ~ ~{n.offset[1]} "
                         f"align xz positioned ~0.5 ~ ~0.5 facing entity @s feet rotated ~ 0 run function {NS}:npc/{k}/spawn")
    p.fn("npc/setup_here", "At Glum.", setup + [f"function {NS}:npc/keep"])
    keep = []
    for k, n in npcs.items():
        if not n.at:
            continue
        x, y, z = n.at
        keep.append(f"execute if loaded {x} {y} {z} positioned {x + 0.5} {y} {z + 0.5} as @e[tag=hw.npc_part,tag=hw.n.{k}] "
                    f"unless entity @s[distance=..0.3] run function {NS}:npc/{k}/home")
        p.fn(f"npc/{k}/home", f"As a part of {n.name} that is not on its block: back there, facing the nearest Glum.", f"""
            execute positioned {x + 0.5} {y} {z + 0.5} if entity @e[{GLUM},distance=..128] facing entity @e[{GLUM},sort=nearest,limit=1] feet rotated ~ 0 run return run tp @s ~ ~ ~ ~ ~
            tp @s {x + 0.5} {y} {z + 0.5}
            """)
    p.fn("npc/keep", "Once a second: NPCs with a fixed block stand on it.", keep or ["return 0"])
