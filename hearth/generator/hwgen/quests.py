"""Quests: per-player progress, events from the other packs, rewards, the quest log, advancements.

Rules:
- Each quest has three objectives: hwq.<key> its state, hwp.<key> progress on the current step,
  hwb.<key> a statistic's value when the step began (only quests with stat/kill steps).
  State: 0 or unset = not started, 1..N = on step N, 50 = done, waiting to be handed in,
  100 = finished. A repeatable quest goes back to 0 (hwc.<key> counts how often it was done).
- Event steps (feed, fell, talk, build, event) add to the progress when the event happens.
  Polled steps (kill, stat, stage, have) are read once a second, as the player.
- A step is done when its progress reaches its count; the next one starts at once. After the
  last step a quest with a giver waits (50) until handed in through the giver's dialog; one
  without a giver is handed in by itself.
- A `have` step with take=True is the last step of a quest with a giver: it is never done by
  itself; handing it in takes the items (so nothing vanishes from a pocket unasked).
- Quests without a giver start by themselves once a second when their requires are finished.
- Handing in grants the quest's advancement (the quest tree in the advancements screen), gives the
  rewards and calls #hearth:quest/on_complete. #ev hw.tmp is the amount of an event; nothing else
  writes it while an event is being handed out.
"""
import json

from .pack import NS, say
from .schema import POLLED

READY, DONE = 50, 100
GLUM = "type=minecraft:item_display,tag=gl.root"
CODE_ACCEPT, CODE_HANDIN = 1, 2


def code(q, action):
    """the number a dialog button sets the trigger hw.pick to"""
    return 1000 + q.number * 10 + action


def stats(quests):
    """{criterion: objective} for every statistic a quest reads"""
    out = {}
    for q in quests.values():
        for g in q.steps:
            if g.stat and g.stat not in out:
                out[g.stat] = f"hws.{len(out) + 1}"
    return out


def objectives(quests):
    out = []
    for key, q in quests.items():
        out += [f"hwq.{key}", f"hwp.{key}"]
        if any(g.stat for g in q.steps):
            out.append(f"hwb.{key}")
        if q.repeatable:
            out.append(f"hwc.{key}")
    return out


def take_last(q):
    g = q.steps[-1]
    return g.kind == "have" and g.take


def generate(p, quests, npcs, buildings):
    stat_obj = stats(quests)
    for key, q in quests.items():
        one_quest(p, q, quests, npcs, buildings, stat_obj)
    events(p, quests, npcs, buildings)
    offer(p, quests)
    log(p, quests)
    advancements(p, quests)
    commands(p, quests)


# ================================================================ one quest
def one_quest(p, q, quests, npcs, buildings, stat_obj):
    k, here = q.key, f"{NS}:quest/{q.key}"
    state, prog, base = f"hwq.{k}", f"hwp.{k}", f"hwb.{k}"
    n = len(q.steps)
    giver = npcs[q.giver] if q.giver else None

    # ---- entering a step
    for i, g in enumerate(q.steps, 1):
        lines = [f"scoreboard players set @s {state} {i}", f"scoreboard players set @s {prog} 0"]
        if g.stat:
            lines += [f"scoreboard players add @s {stat_obj[g.stat]} 0",
                      f"scoreboard players operation @s {base} = @s {stat_obj[g.stat]}"]
        if i > 1:
            lines.append(say(("  Next: ", "gray"), (g.text, "white"), (f" (0/{g.count})", "yellow")))
        p.fn(f"quest/{k}/step{i}", f"As the player: step {i} of {q.title} begins.", lines)

    p.fn(f"quest/{k}/start", "As the player.", [
        say(("✦ New quest: ", "gold"), (q.title, "yellow"), (f"  {q.summary}", "gray")),
        say(("  ", "white"), (q.steps[0].text, "white"), (f" (0/{q.steps[0].count})", "yellow")),
        "execute if score #quest_sounds hw.cfg matches 1 run playsound minecraft:ui.toast.in master @s ~ ~ ~ 0.8 1.2",
        f"function {here}/step1",
        f'data modify storage {NS}:hook quest set value {{key:"{k}",step:1}}',
        f"function #{NS}:quest/on_start",
        # a step that is already met (Glum already grown, items already carried) is seen at once
        f"function {here}/poll",
    ])

    # ---- progress and steps done
    bar = []
    for i, g in enumerate(q.steps, 1):
        comps = [{"text": q.title + ": ", "color": "gold"}, {"text": g.text + " ", "color": "white"},
                 {"score": {"name": "@s", "objective": prog}, "color": "yellow"}, {"text": f"/{g.count}", "color": "yellow"}]
        bar.append(f"execute if score @s {state} matches {i} run title @s actionbar "
                   + json.dumps({"text": "", "extra": comps}, ensure_ascii=False))
    p.fn(f"quest/{k}/bar", "As the player: the current step's progress above the hotbar.", bar)
    p.fn(f"quest/{k}/gain", "As the player: an event added #ev hw.tmp to the current step.", f"""
        scoreboard players operation @s {prog} += #ev hw.tmp
        function {here}/bar
        function {here}/check
        """)
    check = []
    for i, g in enumerate(q.steps, 1):
        if g.kind == "have" and g.take:
            continue            # handed in through the giver
        check.append(f"execute if score @s {state} matches {i} if score @s {prog} matches {g.count}.. "
                     f"run return run function {here}/done{i}")
    p.fn(f"quest/{k}/check", "As the player: is the current step done?", check or ["return 0"])
    for i, g in enumerate(q.steps, 1):
        lines = [say(("  ✔ ", "green"), (g.text, "gray")),
                 "execute if score #quest_sounds hw.cfg matches 1 run playsound minecraft:entity.experience_orb.pickup master @s ~ ~ ~ 0.6 1.4",
                 f'data modify storage {NS}:hook quest set value {{key:"{k}",step:{i}}}',
                 f"function #{NS}:quest/on_step"]
        if i < n:
            lines += [f"function {here}/step{i + 1}", f"function {here}/poll"]
        elif giver:
            lines.append(f"function {here}/ready")
        else:
            lines.append(f"function {here}/claim")
        p.fn(f"quest/{k}/done{i}", f"As the player: step {i} of {q.title} is done.", lines)
    if giver:
        p.fn(f"quest/{k}/ready", "As the player: everything done, waiting to be handed in.", [
            f"scoreboard players set @s {state} {READY}",
            say(("✦ ", "gold"), (q.title, "yellow"), (": return to ", "white"), (giver.name, giver.color),
                (" to hand it in.", "white")),
        ])

    # ---- once a second
    poll = []
    for i, g in enumerate(q.steps, 1):
        if g.kind not in POLLED:
            continue
        poll.append(f"execute if score @s {state} matches {i} run return run function {here}/poll{i}")
        if g.stat:
            body = ["scoreboard players operation #old hw.tmp = @s " + prog,
                    f"scoreboard players add @s {stat_obj[g.stat]} 0",
                    f"scoreboard players operation @s {prog} = @s {stat_obj[g.stat]}",
                    f"scoreboard players operation @s {prog} -= @s {base}",
                    f"execute unless score @s {prog} = #old hw.tmp run function {here}/bar",
                    f"function {here}/check"]
        elif g.kind == "stage":
            body = [f"scoreboard players set @s {prog} 0",
                    f"execute if score #gstage hw.tmp matches {g.what}.. run scoreboard players set @s {prog} 1",
                    f"function {here}/check"]
        else:       # have
            body = ["scoreboard players operation #old hw.tmp = @s " + prog,
                    f"execute store result score @s {prog} run clear @s {g.what} 0",
                    f"execute unless score @s {prog} = #old hw.tmp run function {here}/bar",
                    f"function {here}/check"]
        p.fn(f"quest/{k}/poll{i}", f"As the player, once a second: {g.text}", body)
    p.fn(f"quest/{k}/poll", "As the player: read the current step if it is read rather than told.", poll or ["return 0"])

    # ---- available, accept, hand in, claim
    avail = [f"execute if score @s {state} matches 1..{READY} run return fail"]
    if not q.repeatable:
        avail.append(f"execute if score @s {state} matches {DONE} run return fail")
    avail += [f"execute unless score @s hwq.{r} matches {DONE} run return fail" for r in q.requires]
    avail.append("return 1")
    p.fn(f"quest/{k}/available", "As the player: may this quest start now?", avail)

    if giver:
        near = f"type=minecraft:mannequin,tag=hw.n.{giver.key},distance=..8"
        away = say(("Talk to ", "gray"), (giver.name, giver.color), (" for that.", "gray"))
        p.fn(f"quest/{k}/accept", "As the player, from the giver's dialog.", [
            f"execute unless entity @e[{near}] run return run {away}",
            f"execute unless function {here}/available run return fail",
            f"function {here}/start",
            f"function {NS}:npc/{giver.key}/dialog"])
        hand = [f"execute unless entity @e[{near}] run return run {away}",
                f"execute if score @s {state} matches {READY} run return run function {here}/handin_ok"]
        if take_last(q):
            g = q.steps[-1]
            hand.append(f"execute if score @s {state} matches {n} run return run function {here}/handin_take")
            p.fn(f"quest/{k}/handin_take", "As the player: hand over the items, if they are all there.", [
                f"execute store result score #have hw.tmp run clear @s {g.what} 0",
                f"execute if score #have hw.tmp matches ..{g.count - 1} run return run "
                + say((f"You need {g.count}. ", "red"), (g.text, "gray")),
                f"clear @s {g.what} {g.count}",
                say(("  ✔ ", "green"), (g.text, "gray")),
                f"function {here}/claim",
                f"function {NS}:npc/{giver.key}/dialog"])
        p.fn(f"quest/{k}/handin", "As the player, from the giver's dialog.", hand + ["return fail"])
        p.fn(f"quest/{k}/handin_ok", "", [f"function {here}/claim", f"function {NS}:npc/{giver.key}/dialog"])

    rewards = []
    for r in q.rewards:
        if r.kind == "item":
            rewards.append(f"give @s {r.what} {r.count}")
        elif r.kind == "xp":
            rewards.append(f"xp add @s {r.count} points")
        elif r.kind == "blueprint":
            rewards.append(f"function {NS}:build/{r.what}/give{r.count}")
        else:
            rewards.append(f"function {r.what}")
    got = ", ".join(x for x in (r.describe(buildings) for r in q.rewards) if x)
    claim = [f"scoreboard players set @s {state} {0 if q.repeatable else DONE}"]
    if q.repeatable:
        claim.append(f"scoreboard players add @s hwc.{k} 1")
    else:
        claim.append("scoreboard players add @s hw.done 1")
    claim += rewards + [
        f"advancement grant @s only {NS}:quests/{k}",
        say(("★ Quest complete: ", "gold"), (q.title, "yellow")) if not got else
        say(("★ Quest complete: ", "gold"), (q.title, "yellow"), ("  " + got, "aqua")),
        "execute if score #quest_sounds hw.cfg matches 1 run playsound minecraft:entity.player.levelup master @s ~ ~ ~ 0.6 1.1",
        f'data modify storage {NS}:hook quest set value {{key:"{k}",step:{n}}}',
        f"function #{NS}:quest/on_complete",
        f"function {NS}:quest/offer"]
    p.fn(f"quest/{k}/claim", "As the player: hand in, rewards, what comes next.", claim)

    # ---- one line in the quest log, and in the giver's dialog
    lines = []
    for i, g in enumerate(q.steps, 1):
        comps = [{"text": "• ", "color": "gold"}, {"text": q.title, "color": "yellow"}, {"text": "  " + g.text + " ", "color": "white"},
                 {"score": {"name": "@s", "objective": prog}, "color": "yellow"}, {"text": f"/{g.count}", "color": "yellow"}]
        lines.append(f"execute if score @s {state} matches {i} run tellraw @s " + json.dumps({"text": "", "extra": comps}, ensure_ascii=False))
    if giver:
        lines.append(f"execute if score @s {state} matches {READY} run " + say(
            ("• ", "gold"), (q.title, "yellow"), ("  done: return to ", "green"), (giver.name, giver.color)))
    p.fn(f"quest/{k}/log", "As the player: this quest's line in /trigger quests.", lines)
    if giver:
        talk = [f"execute store result storage {NS}:ui a.p int 1 run scoreboard players get @s {prog}"]
        for i, g in enumerate(q.steps, 1):
            talk.append(f"execute if score @s {state} matches {i} run return run function {here}/talk{i} with storage {NS}:ui a")
            line = {"type": "minecraft:plain_message", "width": 250, "contents": {"text": "", "extra": [
                {"text": q.title + ": ", "color": "gold"}, {"text": g.text + " ", "color": "white"},
                {"text": "$(p)" + f"/{g.count}", "color": "yellow"}]}}
            p.fn(f"quest/{k}/talk{i}", "Macro: the line in the giver's dialog.",
                 "$data modify storage hearth:ui d.body append value " + json.dumps(line, ensure_ascii=False))
        p.fn(f"quest/{k}/talk", "As the player: the progress line in the giver's dialog.", talk)


# ================================================================ events from the other packs
def events(p, quests, npcs, buildings):
    def listeners(kind):
        return [(q, i, g) for q in quests.values() for i, g in enumerate(q.steps, 1) if g.kind == kind]

    # feeding Glum (#glum:on_feed, as Glum; the feeder carries the tag gl.feeder)
    p.tag("function", "on_feed", [f"{NS}:listen/feed"], ns="glum")
    p.fn("listen/feed", "#glum:on_feed, as Glum: credit whoever threw the food.", f"""
        execute store result score #ev hw.tmp run data get storage glum:hook feed.item.count
        execute as @a[tag=gl.feeder] run function {NS}:event/feed
        """)
    feed = []
    for q, i, g in listeners("feed"):
        test = ""
        if g.what:
            items = [g.what] if isinstance(g.what, str) else g.what
            p.fn(f"quest/{q.key}/match{i}", "Was the food one of these?",
                 [f'execute if data storage glum:hook feed.item{{id:"{item}"}} run return 1' for item in items] + ["return fail"])
            test = f"if function {NS}:quest/{q.key}/match{i} "
        feed.append(f"execute if score @s hwq.{q.key} matches {i} {test}run function {NS}:quest/{q.key}/gain")
    p.fn("event/feed", "As the player who fed Glum; #ev = how many items.", feed or ["return 0"])

    # felling a tree (forest hook tree_felled, as the new tree record at the stump)
    p.tag("function", "hooks/tree_felled", [f"{NS}:listen/fell"], ns="forest")
    p.fn("listen/fell", "forest hook tree_felled, at the stump: credit the nearest player.", f"""
        scoreboard players set #ev hw.tmp 1
        execute as @p[gamemode=!spectator,distance=..16] run function {NS}:event/fell
        """)
    p.fn("event/fell", "As the player who felled a tree.",
         [f"execute if score @s hwq.{q.key} matches {i} run function {NS}:quest/{q.key}/gain" for q, i, g in listeners("fell")]
         or ["return 0"])

    p.fn("event/talk", "As the player; #npc hw.tmp = the NPC's number. #ev must be 1.",
         [f"execute if score #npc hw.tmp matches {npcs[g.what].number} if score @s hwq.{q.key} matches {i} "
          f"run function {NS}:quest/{q.key}/gain" for q, i, g in listeners("talk")] or ["return 0"])
    p.fn("event/build", "As the player; #bk hw.tmp = building number, #lv hw.tmp = its new level. #ev must be 1.",
         [f"execute if score #bk hw.tmp matches {buildings[g.what].number} if score #lv hw.tmp matches {g.level}.. "
          f"if score @s hwq.{q.key} matches {i} run function {NS}:quest/{q.key}/gain" for q, i, g in listeners("build")]
         or ["return 0"])

    # named events: /function hearth:event {name:"...",amount:1}, as the player
    names = sorted({g.what for _, _, g in listeners("event")} | {"raid_over"})
    p.fn("event", 'Macro, as the player. Usage: /function hearth:event {name:"raid_over",amount:1}', f"""
        $scoreboard players set #ev hw.tmp $(amount)
        $return run function {NS}:event/custom/$(name)
        """)
    for name in names:
        p.fn(f"event/custom/{name}", f'As the player: the event "{name}"; #ev = amount.',
             [f"execute if score @s hwq.{q.key} matches {i} run function {NS}:quest/{q.key}/gain"
              for q, i, g in listeners("event") if g.what == name] + ["return 1"])

    # raid_over: fired here when the Rotcap night raid ends (#phase rc.night turns from 0 to 1 at night_end)
    p.fn("event/raid_watch", "Once a second: did a night raid just end? (reads the Rotcap pack's rc.night)", f"""
        execute unless score #phase rc.night matches 0.. run return 0
        execute if score #phase rc.night matches 1 if score #raid hw.tmp matches 0 if score #session rc.night matches 0.. run function {NS}:event/raid_over
        scoreboard players operation #raid hw.tmp = #phase rc.night
        """)
    p.fn("event/raid_over", "A raid ended: everyone near a lit Glum was there for it.", f"""
        scoreboard players set #ev hw.tmp 1
        execute as @e[{GLUM},tag=!gl.dark] at @s as @a[gamemode=!spectator,distance=..60] run function {NS}:event/custom/raid_over
        """)


# ================================================================ starting, the log
def offer(p, quests):
    auto = [q for q in quests.values() if q.giver is None]
    p.fn("quest/offer", "As the player: start every quest without a giver that may start now.",
         [f"execute unless score @s hwq.{q.key} matches 1.. if function {NS}:quest/{q.key}/available "
          f"run function {NS}:quest/{q.key}/start" for q in auto] or ["return 0"])
    polled = [q for q in quests.values() if any(g.kind in POLLED for g in q.steps)]
    p.fn("quest/second", "As each player, once a second.", [
        "scoreboard players set #gstage hw.tmp 0",
        f"execute as @e[{GLUM},sort=nearest,limit=1,distance=..128] run scoreboard players operation #gstage hw.tmp = @s gl.stage"]
        + [f"execute if score @s hwq.{q.key} matches 1..{len(q.steps)} run function {NS}:quest/{q.key}/poll" for q in polled]
        + [f"function {NS}:quest/offer"])


def log(p, quests):
    p.fn("quest/log", "As a player who ran /trigger quests.", [
        "scoreboard players set @s quests 0",
        "scoreboard players enable @s quests",
        say(("— Quests —", "gold")),
        "scoreboard players set #shown hw.tmp 0"]
        + [f"execute if score @s hwq.{k} matches 1..{READY} run function {NS}:quest/{k}/log" for k in quests]
        + [f"execute if score @s hwq.{k} matches 1..{READY} run scoreboard players set #shown hw.tmp 1" for k in quests]
        + ["execute if score #shown hw.tmp matches 0 run " + say(("No quest in progress. Talk to the folk around Glum.", "gray")),
           "tellraw @s " + json.dumps({"text": "", "extra": [{"text": "Finished: ", "color": "gray"},
                                                            {"score": {"name": "@s", "objective": "hw.done"}, "color": "white"},
                                                            {"text": f" of {sum(1 for q in quests.values() if not q.repeatable)}", "color": "gray"},
                                                            {"text": "   (L: the quest tree)", "color": "dark_gray"}]})])


def advancements(p, quests):
    p.json(f"data/{NS}/advancement/quests/root.json", {
        "display": {"icon": {"id": "minecraft:campfire"}, "title": {"text": "Hearthwood"},
                    "description": {"text": "Keep Glum's flame alive"},
                    "background": "minecraft:block/poplar_planks", "show_toast": False, "announce_to_chat": False},
        "criteria": {"joined": {"trigger": "minecraft:tick"}}, "requirements": [["joined"]]})
    for k, q in quests.items():
        parent = f"{NS}:quests/{q.requires[0]}" if q.requires else f"{NS}:quests/root"
        p.json(f"data/{NS}/advancement/quests/{k}.json", {
            "parent": parent,
            "display": {"icon": {"id": q.icon}, "title": {"text": q.title}, "description": {"text": q.summary},
                        "frame": q.frame, "show_toast": True, "announce_to_chat": False, "hidden": False},
            "criteria": {"done": {"trigger": "minecraft:impossible"}}, "requirements": [["done"]]})


def commands(p, quests):
    p.fn("start_quest", 'Macro, operator, as a player: /function hearth:start_quest {key:"first_spark"}',
         f"$function {NS}:quest/$(key)/start")
    p.fn("finish_quest", 'Macro, operator, as a player: hand in a quest now, rewards included.',
         f"$function {NS}:quest/$(key)/claim")
    p.fn("reset_quests", "Operator, as a player: forget all of your quests (rewards stay).",
         [f"scoreboard players reset @s hwq.{k}" for k in quests]
         + [f"scoreboard players reset @s hwp.{k}" for k in quests]
         + ["scoreboard players reset @s hw.done", f"advancement revoke @s from {NS}:quests/root",
            say(("[hearth] Your quests were reset.", "gold"))])
