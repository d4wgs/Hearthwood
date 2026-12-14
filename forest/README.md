# SVMC_Forest1 — regrowing Dappled Forest (Java 26.3 datapack)

Poplar logs break slowly. Cut the bottom log and the whole tree topples. A sapling appears where it stood and grows into a new tree within a minute. Clearings you define stay open. No mods, no resource pack.

Tested in the real 26.3 server engine with simulated players.

**Mobs:** sheep, cows and chickens only. No monsters day or night, and no other animals.

This pack is played inside the combined pack (`SVMC_Hearthwood`, see [the front page](../README.md)); it also works alone.

## The forest world

The play world "Glum Guardian Prototype" started as a copy of the forest world that `tools/world/make_world.py` builds:

- A 13 × 13 chunk square of thickened Dappled Forest (x −800 to −593, z 192 to 399). **Everything outside it is void.**
- **Only poplars:** red, orange and yellow. No spruce.
- **Bare ground:** no leaf litter, mushrooms (including the ones on trunks), grass, ferns, bushes or fallen logs.
- You spawn at the exact middle, x −696, z 296, inside an irregular clearing that trees cannot take over.
- Survival, normal difficulty, cheats on.

![top-down map](spawn_map.png)

## Install in another world

1. Copy `SVMC_Forest1.zip` into `<world>/datapacks/`.
2. Run `/reload`, or open the world.

## How it plays

- Poplar logs (stripped ones too) break slower in the Dappled Forest. Other blocks are unchanged. Spruce someone plants is handled the same way, but grows back as poplar.
- The **bottom log** takes longer the bigger the tree is. Cutting it topples the tree and drops all its logs. Higher logs and branches do not fell it.
- Nothing plays while you only look at a tree. While you mine, the crack, chips and knocks are the game's own. A burst, bigger for bigger trees, plays when a log breaks.
- A **sapling** appears on the block where the tree stood, right after it falls (since 2026-12-02; before, a stripped-log stump stood there for 30-60 minutes). Within 30 to 60 seconds it grows, through a young tree, into a full tree with a random poplar colour and shape, which leaves nothing on the ground.
- Not inside a clearing or its buffer: a tree felled there does not come back, so the clearing stays open.
- The old behaviour is still there: `stump` 1 brings back the stump, `scatter` 6 the new tree 3-6 blocks away, longer `regrow_min`/`regrow_max` the slow growth.
- The sapling cannot be broken: it is a display, not a block.
- Saplings planted in or near a clearing come straight back to your inventory.
- **Rotten trees** (since 2026-12-14, `rot.py`): about 1 poplar in 20 is dead inside, always the same ones. Aim at one and shelf mushrooms climb one side and it puffs spores. Its bottom log takes three shorter chops: the first creaks, the second opens two glowing eyes, the third fells it toward you (4 damage if you stand under it, no logs). It lies still for a second with a glowing heartknot on it (hit it: the monster starts at half health), folds into a heap and stands up as three Sporelings (up to 11 logs), a Capling (12-18) or a Shelfback (19+), which hunt you first. A ring of mushrooms is left around the stump. Needs the Rotcap pack for the monster.

Break time of the bottom log (calculated; hardness 2):

| Tool | 9-log tree | 14-log tree | 19-log tree | 25-log tree |
|---|---|---|---|---|
| Bare hand | 19.7 s | 24.5 s | 29.3 s | 35.0 s |
| Wooden axe | 15.8 s | 19.6 s | 23.4 s | 28.0 s |
| Stone axe | 13.5 s | 19.1 s | 23.4 s | 28.0 s |
| Iron axe | 9.0 s | 12.8 s | 16.5 s | 21.0 s |
| Netherite axe | 6.0 s | 8.5 s | 11.0 s | 14.0 s |
| Netherite, Efficiency V | 1.6 s | 2.2 s | 2.9 s | 3.6 s |

Upper logs take 6× vanilla with an axe, 4× with fists.

## Tool wear

Toppling a tree from one swing is cheap, so a big tree now costs the axe more. Vanilla still takes 1 durability for the bottom log; the pack adds `wear_per_log` (default 1) for every other log in the tree, counted up to 30 logs. A 14-log tree costs 13 extra.

| Axe (durability) | Cost of a 14-log tree | Trees from a new axe |
|---|---|---|
| Wooden (59) | 14 | about 4 |
| Stone (131) | 14 | about 9 |
| Iron (250) | 14 | about 17 |
| Netherite (2031) | 14 | about 145 |

- An axe that runs out **breaks** with the usual sound and splinters.
- Only axes wear. Fists, other tools and axes with the `unbreakable` component pay nothing.
- Creative mode, demo mode and `timber_fall 0` (logs break one by one, so vanilla wear applies) pay nothing extra.
- The axe in the hand when the tree is detected as felled pays. Switching to another tool in that instant skips the wear.
- Unbreaking is not counted yet. Set `wear_per_log` to 0 to switch the wear off.

## Mobs

- Only **sheep, cows and chickens** spawn naturally. The pack replaces the Dappled Forest's spawn list (read when a world is opened, not on `/reload`). The game spawns animals slowly, so give them time to appear.
- No monsters, day or night: the game rule `spawn_monsters` is off, as are phantoms, patrols and wardens, and any monster that appears is removed.
- Other animals, bats and fish are removed within half a second of appearing. Wandering traders are off.
- **Creepers** are removed the moment they appear, spawn eggs included.
- Kept: named, tamed and leashed mobs, bosses, villagers, golems, and anything with the tag `fr.keep` (Rotcaps have it).
- **For a custom mascot or mob:** give it a name or `/tag <selector> add fr.keep`.
- To allow things again: `tune {key:"night_mobs_off",value:0}`, `tune {key:"day_mobs_off",value:0}`, `tune {key:"passive_off",value:0}` and `tune {key:"no_creepers",value:0}`. `passive_off 0` stops the removal, but the replaced spawn list still only offers the three farm animals.

## Filming

```
/function forest:demo {on:1}
/give @s minecraft:netherite_axe[minecraft:enchantments={"minecraft:efficiency":5}]
```

- Demo mode: a whole regrowth takes a random 8 to 16 seconds.
- Aim at the bottom log before you hold attack.
- The new tree grows on the same block (`scatter` 0). With `scatter` 6 it appears up to 6 blocks away, so frame wide.
- Stay within 96 blocks, or the tree waits.

## Commands (`/function forest:...`)

| Command | What it does |
|---|---|
| `help` | Lists commands and current settings |
| `tune {key:"chop_mult",value:3}` | Changes one number (whole numbers only) |
| `demo {on:1}` / `{on:0}` | Filming mode |
| `regrow_here` | Regrows the nearest tree within 64 blocks, instantly |
| `stats` | Tracked and blocked trees in loaded chunks, next full regrowth |
| `zone_add {radius:8}` | Adds a clearing circle where you stand; overlap circles for any shape |
| `zone_remove` | Removes the circles you are standing in |
| `zone_show` | Draws the circles with particles |
| `zone_clear` | Removes all circles |
| `set_spawn` | Centers the optional spawn exclusion circle on you |
| `reset` | Default settings; forgets loaded trees (blocks and zones stay) |
| `uninstall` | Removes everything the pack stored; prints manual steps |

Gameplay needs no commands.

## Tuning

| Key | Default | Range | Meaning |
|---|---|---|---|
| `chop_mult` | 6 | 1–20 | Axes: break-time multiplier for forest logs |
| `size_pct` | 25 | 0–100 | Axes, bottom log: extra % per additional log |
| `hand_mult` | 4 | 1–20 | Fists and other tools: multiplier |
| `hand_size_pct` | 8 | 0–100 | Fists, bottom log: extra % per additional log |
| `regrow_min` / `regrow_max` | 30 / 60 | 1–86400 | Total regrowth in seconds, random per tree. A tree already waiting longer than `regrow_max` is shortened to it |
| `stump` | 0 | 0–1 | 1 = a stripped-log stump stands until the sapling appears; 0 = the sapling appears at once |
| `sapling_at` / `small_at` | 30 / 65 | 1–98 / 2–99 | When the sapling (only with a stump) and young tree appear, % of the total |
| `stage_jitter` | 15 | 0–40 | Random shift of those two points |
| `scatter` | 0 | 0–16 | How far the new tree may appear (0 = same block) |
| `clearing_buffer` | 5 | 0–32 | No new trunks or saplings this close to a clearing circle |
| `retry` | 60 | 1–3600 | Seconds to wait after a blocked attempt |
| `spawn_exclusion` | 0 | 0–30000 | No regrowth within this radius of `spawn_x`/`spawn_z` (0 = off) |
| `batch_size` | 2 | 1–50 | Most trees processed per pass (every 5 ticks) |
| `near_range` | 96 | 16–256 | Trees grow only with a player this close |
| `biome_scope` | 0 | 0–2 | 0 Dappled Forest; 1 also taiga, snowy taiga, grove; 2 every biome |
| `timber_fall` | 1 | 0–1 | 0 = no toppling |
| `rot_pct` / `rot_chop_pct` / `rot_capling` / `rot_shelfback` / `rot_squash` | 5 / 34 / 12 / 19 / 4 | 0–100 / 1–100 / 1–200 / 1–200 / 0–20 | Rotten trees: % of poplars (0 = none), % of a felling chop each of the three chops takes, logs for a Capling and a Shelfback, damage under the falling trunk |
| `wear_per_log` | 1 | 0–10 | Axes: extra durability lost per additional log of a toppled tree (0 = off) |
| `demo_min` / `demo_max` | 8 / 16 | 1–600 | Demo mode regrowth in seconds |
| `demo_retry` | 1 | 1–60 | Demo mode retry in seconds |
| `trunk_spacing` | 1 | 1–2 | Free blocks between a new trunk and its neighbors |
| `day_mobs_off` | 1 | 0–1 | No monsters in the daytime |
| `night_mobs_off` | 1 | 0–1 | No monsters at night |
| `passive_off` | 1 | 0–1 | No animals except sheep, cows and chickens |
| `no_creepers` | 1 | 0–1 | No creepers at any time |
| `night_start` / `day_start` | 12500 / 23500 | 0–23999 | When night begins and ends for the mob rules |

Keep `scatter` at 0 or at least 3. The values live in `storage forest:config` and survive `/reload`.

**Updating an older world:** replace the zip and `/reload`. Stored settings keep their old values, so run `/function forest:reset` to get the new defaults. The one exception: the quick regrowth of 2026-12-02 (`regrow_min` 30, `regrow_max` 60, `stump` 0, `scatter` 0) is applied once to every world, over its saved values. Spruce and ground plants already in that world stay.

**Other new worlds:** apart from the spawn list, the pack does not change world generation, so the game still generates spruce and ground plants there. `tools/world/make_world.py` is what removes them.

## Uninstall

1. `/function forest:uninstall`
2. `/datapack disable "file/SVMC_Forest1.zip"` (do not `/reload` first)
3. Delete the zip.
4. Trees in unloaded chunks keep one invisible marker each: visit them and run `/kill @e[type=minecraft:marker,tag=fr.tree]`.
5. For a player who was offline while aiming at a log:
   `/attribute <name> minecraft:block_break_speed modifier remove forest:slow_chop`

## Shelf mushrooms

- A poplar that finishes regrowing has a 15% chance to sprout shelf mushrooms on its trunk, 1 to 3 blocks up. Change it with `/function forest:tune {key:"mushroom_pct",value:30}` (0 = never).
- Trees already standing: stand in the forest and run `/function forest:mushrooms {radius:96}` once. It gives each poplar around you the same chance. Radius 8 to 128, loaded chunks only; trunks that already carry a mushroom are skipped, but bare ones get a new chance every time you run it.
- Felling a tree drops its mushrooms.

## Still to check in a real client

1. World opens without a warning and you spawn in the clearing.
2. Frame rate and tick time.
3. Whether the thinner view at ground level still looks thick enough (median eye-level sight is 6.2 blocks).
4. Animals, monsters or creepers flickering into view.
5. Break-time feel with fists and each axe; switching tools mid-aim.
6. Sapling display: lighting and look from a Replay camera.
7. Relocation (`scatter` above 0): whether new trees land where you like them.
8. Planting a sapling inside and just outside the clearing.
9. Canopy burst and growth animations.
10. Regrowth after leaving and rejoining.
11. Island edge: how the cut-off terrain and falling off look.

## Known limits

- The daytime mob switch is a game rule, so it probably also stops new Nether monsters during Overworld daytime (not tested).
- Spawn eggs and commands do not get around the mob rules: animals and creepers are always removed, other monsters too, unless named or tagged `fr.keep`.
- Items dropped on the ground (saplings and sticks from decaying leaves) still appear and despawn as usual.
- Extra effects cannot follow "while mining", only the break moment. A datapack cannot see that attack is held.
- The very edge of a log can be missed by the aim check (survival has a fallback; creative does not).
- Clearing zones are 2D circles. Leaves from trees outside can overhang them. Saplings placed by commands are not removed.
- In a crowded spot a tree can fail 40 placement tries and then grow on its stump block. This is more likely in the dense forest.
- A tree wandering over many cycles can drift from where the original stood.
- In the void world, trees near the edge can only regrow on the island; a falling trunk can hang over the void.
- Player-placed poplar and spruce logs in the biome are slowed too. Logs stacked on a trunk count as part of that tree.
- The space check covers radius 3, height 12, and allows logs in the ring.
- A broken stump gives one extra stripped log.
- The sapling stage can be blocked by placing a block there; the tree waits.
- With `timber_fall 0`, leftover logs of a felled tree are broken (with drops) when regrowth starts.
- `stats`, `reset` and `uninstall` reach loaded chunks only.

Not built: claim integration, per-player opt-outs, economy balance, non-circular zone shapes, hubs, plugin code.

## Build and test

The generator is the source of truth. Do not edit `forest/build/` by hand. Run from the project folder:

```powershell
python forest/generator/build.py
```

| Script | Needs | Does |
|---|---|---|
| `forest/tests/engine/load_check.py` | Installed 26.3 | Pack loads with no errors |
| `forest/tests/engine/test_logic.py [scenario...]` | Installed 26.3 | Gameplay with simulated players |
| `forest/tests/engine/perf.py [--save\|--check]` | Installed 26.3 | Commands per tick; `--check` compares with `testlib/perf_baseline.json` (numbers in [PERFORMANCE.md](../PERFORMANCE.md)) |
| `forest/tests/engine/spawn_check.py <copy of a forest world> <pack zip>` | Installed 26.3 | Lets the game spawn mobs naturally and reports what appears |
| `testlib/lint_mecha.py` | `pip install mecha` | Parses every function of every built pack |
| `forest/tests/validate_ids.py <mcmeta 26.3-summary folder>` | misode/mcmeta data | IDs, references, objectives |
| `tools/world/make_world.py <empty folder>` | Installed 26.3 | Builds and checks the forest world (the base of the play world) |

The engine scripts use the game jar and Java runtime your launcher installed.
