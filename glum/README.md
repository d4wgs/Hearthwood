# SVMC_Glum1 — "Glum", the campfire creature (Java 26.3 datapack)

Glum is a reddish charred log with a flame on his head and a permanent little frown. He starts small and sad. Feed him from the poplar trees and he grows into a 4-block guardian. He is still called Glum.

No mods. His resource pack draws his body (custom models), the bars over his head and his chest menu, so it is needed. Tested in the real 26.3 server engine with simulated players. Seen working in the game client: his health display and the chest menu; stages 2 to 4 are not confirmed yet (see `PLAN.md`).

## Install

1. Put `SVMC_Glum1.zip` in `<world>/datapacks/`, and `SVMC_Glum1_resources.zip` in `<world>/resourcepacks/resources.zip` (his models, bars and menu).
2. Run `/reload`, or open the world.
3. Stand where you want him and run `/function glum:place`.

Works alone or next to `SVMC_Forest1`. With both, run `/function forest:zone_add {radius:8}` beside Glum so trees do not regrow into his camp (his light block would also stall a stump within 3 blocks).

## How it plays

- **Feed him:** drop an item onto him with `Q`. Only items thrown by a player count.
- **He eats only what poplar trees drop:** poplar logs (and wood, stripped or not), poplar saplings, sticks and shelf mushrooms. Each fills his hunger, gives experience and heals him at once.
- **Shelf mushrooms** are his favorite and get a bigger cheer.
- **Anything else** (other wood, apples, charcoal, planks) gets sniffed, coughed up and spat back at you. The item is never destroyed.
- **Fuel** (hunger) burns over time. Full flame above 60%, normal between, sad and dim below 20%.
- **Growth** is the experience he has eaten. He grows when he has enough of it and more than 50% fuel.
- **Starving:** 10 minutes at 0 fuel drops him one stage, never below Ember.
- He turns to face you within 8 blocks, gets curious when you arrive or hold food, and sleeps after 30 s with nobody within 16 blocks.

## Health

| Stage | Max health |
|---|---|
| Ember | 60 |
| Hearthling | 100 |
| Bonfire Spirit | 160 |
| Hearth Guardian | 240 |

- Health is separate from fuel. Attacks take health; food heals him at once.
- With fuel above 60% and no hit for 10 s, he heals 1 every 3 s.
- **At zero** he drops a stage, comes back at 50% health, loses his growth and is safe for 10 s.
- **The Ember goes out** instead: dark, ignoring everything except food. Food relights him at 50% health.
- He needs at least 50% health to grow. Growing fills his health.
- Starving still drops a stage, keeping the same share of health.

**Moods:** sleeping, hungry, idle, content, curious, eating, happy, plus **hurt** (below 30% health), **under attack** (5 s after a hit), **gone out** and **fighting**.

**Over his head:** his mood, a health bar (green above 60%, yellow down to 30%, red below) and a growth bar that reads MAX on the Guardian. Hide it for filming with `/function glum:hud {on:0}`.

| Stage | Height | Max fuel | 1 fuel burns in | Full tank lasts | Growth to next |
|---|---|---|---|---|---|
| 1 Ember | 1 | 64 | 20 s | 21 min | 512 (64 logs) |
| 2 Hearthling | 2 | 128 | 15 s | 32 min | 1280 (160 logs) |
| 3 Bonfire Spirit | 3 | 256 | 10 s | 43 min | 2560 (320 logs) |
| 4 Hearth Guardian | 4 | 512 | 6 s | 51 min | — |

| Food, rarest last | Heals | Hunger | Experience | Where it comes from |
|---|---|---|---|---|
| Stick | 1 | 1 | 1 | Leaves, or crafted (8 from a log, so crafting gains nothing in hunger or experience) |
| Poplar log | 8 | 8 | 8 | Trunks |
| Poplar sapling | 14 | 12 | 16 | Leaves, 1 in 20 |
| Shelf mushroom | 40 | 24 | 40 | On trunks (with the forest pack, see its README); also poplar leaves, 1 in 200 |

Leaves give roughly one mushroom for every two or three trees broken. To change that chance, edit `mushroom_drop` in `generator/glumgen/config.py` and rebuild. The pack replaces the three poplar leaf loot tables: the vanilla drops plus the mushroom.

## Commands (`/function glum:...`)

| Command | What it does |
|---|---|
| `help` | Lists commands and current settings |
| `place` | A new Ember at your feet, facing back at you |
| `remove` | Removes the nearest Glum (within 64) and his light |
| `stats` | Nearest Glum: stage, mood, fuel, growth |
| `tune {key:"food_log",value:10}` | Changes one number (whole numbers only) |
| `set_stage {stage:3}` | Transforms to that stage, with the animation |
| `set_mood {mood:"happy"}` | Holds `idle`, `content`, `hungry`, `sad`, `curious`, `happy`, `eating` or `sleeping`; `auto` releases |
| `expressions` | Tour on the nearest Glum, 4 s each: idle, hungry, curious, happy, eating, sleeping |
| `freeze_hunger {on:1}` | Stops hunger |
| `fast {on:1}` | Drain ×30, growth ×8, starving after 20 s |
| `set_health {health:20}` | Nearest Glum's health; 0 makes him fall |
| `damage {amount:10}` | Hurts the nearest Glum (respects his protection) |
| `hud {on:0}` | Hides or shows the display over his head |
| `uninstall` | Removes entities, lights, objectives and storage |

Gameplay needs no commands.

## Filming

- Stay within 48 blocks while recording, or he freezes. Replay Mod only records what your client receives.
- Most particles reach 32 blocks. The transformation burst and stage-down smoke are sent further.
- A **spectator** keeps him animating but is ignored: he will not turn, get curious or wake. Use a second player, or record in survival or creative.
- Transformation clip: `/function glum:set_stage {stage:2}`. Setting the stage he already has replays it.
- Spit clip: toss a diamond. About 1 s after catching it he spits it back; it can be picked up 1.25 s after that, so it lands before you grab it.
- Growth clip: `/function glum:fast {on:1}`, then toss a stack of logs.
- `set_mood` holds until `auto`. A real meal or refusal still plays, then the held mood returns.

## Tuning

`/function glum:tune {key:"...",value:N}`. Values live in `storage glum:config` and survive `/reload`. If you edit storage by hand, run `/function glum:config/sync`. Defaults are in `generator/glumgen/config.py`.

| Key | Default | Meaning |
|---|---|---|
| `fuel_max_1`…`4` | 64, 128, 256, 512 | Fuel capacity per stage |
| `drain_1`…`4` | 20, 15, 10, 6 | Seconds to burn 1 fuel |
| `grow_1`…`3` | 512, 1280, 2560 | Growth to leave a stage |
| `grow_min_pct` | 50 | Fuel must be above this to grow |
| `happy_pct` / `hungry_pct` | 60 / 20 | Mood thresholds |
| `start_fuel_pct` | 10 | Fuel of a newly placed Glum |
| `starve_s` | 600 | Seconds at 0 fuel before a stage drop |
| `health_max_1`…`4` | 60, 100, 160, 240 | Health capacity per stage |
| `heal_s` / `heal_pct` | 3 / 60 | Seconds per point healed / fuel percent needed |
| `hurt_delay_s` | 10 | Seconds after a hit before healing resumes |
| `hurt_pct` / `grow_health_pct` | 30 / 50 | Looks hurt below / grows at or above, percent |
| `attacked_t` | 100 | Ticks the under attack mood lasts |
| `shield_s` / `recover_pct` | 10 / 50 | Safety after a fall / health percent he returns with |
| `hud` | 1 | Display over his head |
| `food_stick`, `food_log`, `food_sapling`, `food_mushroom` | 1, 8, 12, 24 | Hunger filled per item |
| `xp_stick`, `xp_log`, `xp_sapling`, `xp_mushroom` | 1, 8, 16, 40 | Experience per item |
| `hp_stick`, `hp_log`, `hp_sapling`, `hp_mushroom` | 1, 8, 14, 40 | Health healed per item |
| `meal_cap` | 16 | Most items eaten from a stack per meal |
| `thrown_only` | 1 | 0 = also react to items nobody threw |
| `reach_1`…`4` | 15, 18, 21, 25 | Feeding radius, tenths of a block |
| `anim_range` | 48 | Animate only with a player this close |
| `curious_range` / `sleep_range` | 8 / 16 | Turn and curiosity / sleep radius |
| `sleep_after_s` | 30 | Seconds alone before sleeping |
| `turn_speed` | 22 | Most degrees turned per 4 ticks |
| `curious_t` / `happy_t` / `joy_t` | 60 / 60 / 80 | Reaction lengths in ticks |
| `light_1`…`4` | 8, 10, 12, 13 | Idle light level |
| `light_fed` / `light_hungry` / `light_sleep` | +2 / −5 / −4 | Light changes by mood |
| `freeze`, `fast`, `fast_drain`, `fast_growth`, `fast_starve_s` | 0, 0, 30, 8, 20 | Filming |

**Which foods count** is in item tags `data/glum/tags/item/food/*.json` and `favorite.json`. A world from an earlier build takes the new food values once.

**Needs a rebuild:** stage sizes (`SCALE` in `config.py`), body proportions (`model.py`), models and textures (`custom.py`, `custom_art.py`), expressions (`expressions.py`), sequence timing (`play.py`). After `/reload`, existing Glums change into the new model by themselves.

## For other packs

Scores on each Glum's root (`@e[type=minecraft:item_display,tag=gl.root]`):

| Score | Meaning |
|---|---|
| `gl.id` | Stable id |
| `gl.fuel`, `gl.growth`, `gl.stage` | Current values |
| `gl.mood` | 0 sleeping, 1 hungry, 2 idle, 3 content, 4 curious, 5 eating, 6 happy, 7 hurt, 8 under attack, 9 gone out, 10 fighting |
| `gl.health`, `gl.out` | Health; 1 while his flame is out (he also carries the tag `gl.dark`) |

To damage him from another pack, as the Glum and at him:

```
scoreboard players set #damage gl.hook 6
function glum:health/hit
```

Add your function to a tag. It runs **as the Glum, at his position**.

| Tag | When | `storage glum:hook` | Also |
|---|---|---|---|
| `#glum:on_feed` | Food consumed | `feed.{id, item, value, unit, feeder}` | feeder tagged `gl.feeder`, `#value gl.hook` |
| `#glum:on_reject` | Non-food grabbed | `reject.{id, item, thrower}` | thrower tagged `gl.thrower` |
| `#glum:on_stage_change` | Model changed | `stage.{id, old, new}` | `#old` / `#new gl.hook` |

`value` is the hunger for the meal (`xp` and `health` hold the other totals), `unit` the value of one item, `feeder` and `thrower` are player UUIDs. `on_stage_change` also fires for `set_stage`.

## Uninstall

1. `/function glum:uninstall`
2. `/datapack disable "file/SVMC_Glum1.zip"` (do not `/reload` first: that reinstalls it)
3. Delete the zip.

Glums in unloaded chunks stay behind. Before step 1, visit them and run `/function glum:remove`. If you already uninstalled, stand next to one and run `/kill @e[type=!minecraft:player,tag=gl.part,distance=..3]`, then `/kill @e[type=minecraft:item_display,tag=gl.root]`, and break the leftover light block with `/setblock <x> <y> <z> air`.

## His look

Every stage is built from resource-pack models: painted bark and veins, painted eyes, cartoon pixel flames and folded pixel leaves, in 10 to 13 item displays. The Bonfire Spirit keeps its orbiting embers; the Guardian has flame fists and a ring of signs. This has been the only look since 2026-12-14; the earlier block-display look (40 to 101 block displays) is in `..\ForestClearing_archive\glum_archive\`.

His **name tag** (Glum and the stage title) always floats above him; `hud {on:0}` hides only the mood and bars. `/function glum:halo {on:0}` hides the soft glow.

Source: `generator/glumgen/custom.py` (models and poses) and `custom_art.py` (textures); `model.py` holds the body proportions they are built on. Compare changes with the concept sheet in `previews/concept_compare.png`: the concept sheet outranks the written spec.

## Design notes (where he differs from the written spec)

- Stage 1 is "Ember", not "Spark", and holds a fed log in small arms. The saplings have 2 leaves on stages 1-3 and 4 on the Guardian. Sleeping eyes are flat glowing dashes. The frown stays even when happy.
- His light is a `light` block inside him (datapacks have no moving entity light). It can stall forest regrowth within 3 blocks, so give his camp a clearing (`forest:zone_add`).
- Only player-thrown items count (`thrown_only 1`), so block drops near camp are not eaten or spat out. Non-burning wood (crimson, warped) is rejected.
- Feeding reach grows by stage (1.5, 1.8, 2.1, 2.5 blocks).

## Build and test

The generator is the source of truth. Do not edit `glum/build/` by hand. Run from the project folder.

```powershell
python glum/generator/build.py
```

| Script | Needs | Checks |
|---|---|---|
| `glum/generator/preview_custom.py` | numpy, Pillow, installed 26.3 | Renders `previews/custom/` (every stage, expressions, angles) |
| `glum/generator/preview_menu.py` | numpy, Pillow, installed 26.3 | Renders the chest menu and its hover text into `previews/menu/` |
| `glum/tests/engine/load_check.py [other.zip]` | Installed 26.3 | Pack loads with no errors |
| `glum/tests/engine/test_custom.py` | Installed 26.3 | His look on all four stages (a few minutes) |
| `glum/tests/engine/test_glum.py [scenario...]` | Installed 26.3 | Gameplay with simulated players (about 15 min for all) |
| `glum/tests/engine/test_combat.py` | Installed 26.3, the combined zip | The strike, ledges and the chest menu |
| `glum/tests/engine/perf.py` | Installed 26.3 | Commands per tick, entity counts |
| `glum/tests/validate_ids.py` | Installed 26.3 | Ids, references, objectives |
| `testlib/lint_mecha.py` | `pip install mecha` | Parses every function |

The engine tools use the game jar and Java runtime your launcher installed. They only read from `.minecraft`; test worlds go in your temp folder.

## Fighting back

Glum strikes anything tagged `gl.foe` (Rotcaps carry it) that comes into reach: one slow sweep that hits everything in reach, sets it burning and throws it back. He does not attack while his flame is out, while eating or changing stage, or with nobody within 48 blocks. Players and animals are never targets.

| Stage | Damage | Burns | Knockback | Reach | Between blows |
|---|---|---|---|---|---|
| Ember | 2 | 2 s | 3.0 blocks | 2.3 | 6.0 s |
| Hearthling | 4 | 3 s | 3.35 blocks | 2.8 | 5.0 s |
| Bonfire Spirit | 6 | 4 s | 3.65 blocks | 3.3 | 4.25 s |
| Hearth Guardian | 9 | 5 s | 4.0 blocks | 3.8 | 3.5 s |

Damage is in half hearts. It goes through armour and is not reduced by a burn tick just before; burning adds its own. Tune with `atk_damage_1`…`4`, `atk_burn_*`, `atk_knock_*` (tenths of a block), `atk_reach_*` (tenths), `atk_wait_*` (ticks), `knock_scale` and `attack` (0 = off). Knockback was measured on flat ground. A world from an earlier build takes these new attack values once, replacing any attack values tuned there.

## His menu

**Look at Glum from within about 4.8 blocks and right-click.** Nothing shows until you click. A chest opens with a painted window for his stage and nine animated icons. Hover an icon for a short table.

| Icon | Shows |
|---|---|
| Portrait (top) | Stage title and stage stars |
| Heart | Health bar and why he is or is not healing |
| Flame | Hunger bar and minutes left |
| Sprout | Experience bar, logs to go, or what is stopping him growing |
| Face | Mood and one line of advice |
| Fist | Damage in hearts, burn, knockback, time between blows |
| Food | Heal, hunger and experience for each of the four foods |
| Crown / arrow | What changes at the next stage |
| Book | Blows landed, meals, time with you |

- The values update every second while it is open.
- The icons cannot be taken. Anything you put in comes back to you.
- It is not offered while you look steeply down, to a spectator, when a Rotcap is in the way of your click, or through a wall (grass, flowers and saplings do not block it; since 2026-12-14).
- How it works: while you look at him, an invisible, unnamed chest minecart is held a block in front of your eyes (it shows a structure void instead of its chest: "air" is never sent to the game client, which would then draw the chest). The painted window is an oversized item in the first slot. **The resource pack therefore makes every minecart invisible in that world** (on purpose: Hearthwood has no minecarts; a bamboo chest raft was tried on 2026-12-02 and dropped, because boats are solid and force the player to lie down). You may see the cart's faint shadow on the ground while you look at him.
- It needs the resource pack. Source: `generator/glumgen/ui.py` and `ui_art.py`; previews: `generator/preview_menu.py`.
