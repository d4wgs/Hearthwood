# SVMC_Hearth1: quests, NPCs and buildings

The frameworks for Hearthwood's quests, NPCs and buildings. Everything a player meets is one
table in [`generator/hwgen/content.py`](generator/hwgen/content.py); the build turns it into
commands. The pack is played inside the combined pack (`combined/SVMC_Hearthwood.zip`),
because feeding, felling and raids come from the Glum, forest and Rotcap packs.

```
python hearth/generator/build.py      # this pack -> hearth/SVMC_Hearth1.zip
python combined/build.py              # the pack that is played
python hearth/tests/load_check.py     # seconds: does it load?
python hearth/tests/test_hearth.py    # a few minutes: the whole story in the real engine
```

Never edit `hearth/build/` by hand; it is generated.

## What is in it now (first examples, change freely)

| Quest | Giver | Steps | Rewards |
|---|---|---|---|
| First Spark | starts by itself | fell a poplar; feed Glum 4 logs | 30 XP, 4 bread |
| The Woodwarden | by itself, after First Spark | talk to Old Birch | 10 XP |
| Shelf Life | Old Birch | feed Glum a shelf mushroom | Woodshed blueprint, 20 XP |
| A Roof for the Logs | Old Birch | build the Woodshed | Mushroom Farm blueprint, Woodshed level 2 blueprint, 40 XP |
| Dawn Patrol | by itself, after First Spark | kill 3 Rotcaps | iron axe |
| Hold the Line | by itself, after Dawn Patrol | be near Glum when the night raid ends (time 22000) | 60 XP |
| Hearthling | by itself, after A Roof for the Logs | Glum reaches stage 2 | 50 XP |
| A Traveller | by itself, after First Spark | talk to Moss | — |
| Timber! | Moss | chop 32 poplar logs | 2 shelf mushrooms, 20 XP |
| Logs for Mushrooms | Moss, repeatable | bring 16 poplar logs (taken) | 1 shelf mushroom |

NPCs: **Old Birch** (Woodwarden) at -698 72 291 and **Moss** (Wandering Trader) at -697 72 300,
placed by `/function hearth:setup` (run near Glum) and kept on those blocks, facing Glum. Buildings: **Woodshed** (2 levels) and **Mushroom Shelf Farm**
(2 levels; fills its barrel with shelf mushrooms every 120 s, then 60 s).

## For players

- **Auto-pickup:** anything that drops within 33 blocks of Glum (broken blocks, a toppled
  tree's logs, mob drops, farm drops) goes straight into the nearest player's inventory. What
  you throw yourself (food for Glum) stays where it lands. With a full inventory the item
  waits at your feet. `pickup_range` changes the distance, 0 turns it off.

- `/trigger quests` lists your quests and their progress. The current step's progress also shows
  above the hotbar when it changes, and each finished quest is an advancement (its own tab).
- Right-click an NPC to talk. Their window has a button per quest they can give you now and per
  quest you can hand in.
- A blueprint is a paper: hold it to see an outline of where the building goes (in front of
  you, facing you), then hold right-click to build. It costs the items on its tooltip (free in
  creative). An upgrade blueprint is used next to the building.

## Adding things

**A quest:** add a `Quest(...)` to `QUESTS`. Steps are done in order; each is a `Goal`:

| kind | counts | `what` |
|---|---|---|
| `feed` | items fed to Glum | item id or list, or None for any |
| `fell` | poplars felled | — |
| `kill` | Rotcaps killed | — |
| `stat` | any statistic, from when the step began | criterion, e.g. `minecraft.mined:minecraft.poplar_log` |
| `stage` | Glum at least this stage | 1..4 |
| `talk` | talking to an NPC | NPC key |
| `build` | building (or upgrading to `level`) | building key |
| `have` | carrying items; `take=True` takes them at hand-in (last step, giver quests) | item id |
| `event` | a named event fired by another pack or a command | event name |

`giver="birch"` makes the quest offered (and handed in) by that NPC; without a giver it starts
by itself once `requires` are done and finishes on the spot. `repeatable=True` lets it be taken
again. Rewards: `Reward("item", id, n)`, `Reward("xp", count=n)`, `Reward("blueprint", key, level)`,
`Reward("run", "<command>")` (run as the player).

**An NPC:** add an `Npc(key, name, role, skin, color, greetings=..., idle=..., at=(x, y, z))`.
`at` is the block they stand on (kept there, facing Glum); without it, `offset=(x, z)` from Glum.
Skins are texture ids such as `entity/player/wide/noor` (vanilla: alex, ari, efe, kai, makena,
noor, steve, sunny, zuri).

**A building:** add a `Building` with a block palette and `Level`s. Each level is a list of
layers from the bottom: layer 0 replaces the ground, the rest go above it. Rows run from the
back to the front (the player stands in front); `_` is air, a space leaves the block alone.
`{front}` / `{back}` / `{left}` / `{right}` in block states turn with the building. Levels share
one footprint. `produce=Producer(at=(column, row, layer), item, every)` makes a container fill up.

The build checks the tables (unknown keys, cycles in `requires`, layouts that are not rectangles,
`take` in the wrong place...) and stops with a list of problems.

**Events from elsewhere:** `/function hearth:event {name:"<name>",amount:1}` as a player. The
pack fires `raid_over` itself when the Rotcap night raid ends (time 22000), for everyone within
60 blocks of a lit Glum.

**Hooks** (function tags other packs can add to): `#hearth:quest/on_start`, `on_step`,
`on_complete` (storage `hearth:hook quest {key, step}`), `#hearth:npc/on_talk` (`hook npc {key}`),
`#hearth:building/on_built`, `on_upgrade` (`hook building {key, level}`), and
`#hearth:building/<key>/tick` (as that building's marker, once a second, with a player near).

## Operator commands

`/function hearth:help` lists them: `setup`, `place_npc {key:"birch"}`, `remove_npc`,
`blueprint {key:"woodshed",level:1}`, `remove_building`, `start_quest {key:...}`,
`finish_quest {key:...}`, `reset_quests`, `tune {key:...,value:N}`, `uninstall`.

| Setting | Default | Range | Meaning |
|---|---|---|---|
| `npc_look` | 1 | 0–1 | NPCs turn their heads to a player within 6 blocks |
| `preview` | 1 | 0–1 | holding a blueprint shows the outline |
| `produce_pct` | 100 | 1–1000 | time buildings take to produce, percent |
| `site_range` | 48 | 8–256 | buildings work only with a player this close |
| `quest_sounds` | 1 | 0–1 | sounds for quest start, step, finish |
| `pickup_range` | 33 | 0–128 | drops this close to Glum go to the nearest player (0 = off) |

## How it works (for whoever changes the generator)

- Per quest, per player: `hwq.<key>` (0 not started, 1..N on that step, 50 ready to hand in,
  100 done), `hwp.<key>` (progress in the step), `hwb.<key>` (statistic baseline),
  `hwc.<key>` (times a repeatable one was handed in).
- Dialog buttons run `/trigger hw.pick set <code>` (code = 1000 + 10 x quest number + 1 accept /
  2 hand in). Every action checks again that it is allowed and that the giver is within 8 blocks.
- NPCs are a mannequin plus an interaction box; a right-click fires the advancement
  `hearth:npc/click`. The dialog is built in storage and shown with `/dialog`.
- Blueprints are papers with a consumable component that never finishes; holding right-click
  fires the `using_item` advancement `hearth:build/use`. Buildings leave a marker (`hw.site`)
  and a forest clearing zone so trees do not regrow inside.
- Listens to `#glum:on_feed` and `#forest:hooks/tree_felled` (the combined build joins those tag
  files) and reads the Rotcap pack's `rc.night` scores for raids.

## Uninstall

`/function hearth:uninstall` removes NPCs, building records (the blocks stay), objectives,
storage and advancements, then tells you the `/datapack disable` command.

## Not yet checked in the game client

How the dialogs look, NPC heads turning, the blueprint outline particles, and how holding
right-click with a blueprint feels. The engine test covers the logic.
