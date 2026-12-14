# SVMC_Hearthwood — the forest, Glum, the Rotcaps and custom tools (Java 26.3)

`SVMC_Forest1`, `SVMC_Glum1`, `SVMC_Rotcap1`, `SVMC_Items1` and `SVMC_Hearth1` (quests, NPCs, buildings) in one datapack, plus one resource pack (`SVMC_Hearthwood_resources.zip`). Every function is the same as in the separate packs (apart from the uninstall messages), so their READMEs describe how things play and which commands exist:
[forest](../forest/README.md) (`/function forest:...`), [Glum](../glum/README.md) (`/function glum:...`), [Rotcap](../rotcap/README.md) (`/function rotcap:...`) and [Hearth](../hearth/README.md) (`/function hearth:...`; run `/function hearth:setup` near Glum once to place the NPCs). Tag files that two packs share (Hearth listening to feeding and felling) are joined. The Rotcaps replaced the Snuffer. The pack was called `SVMC_ForestGlumSnuffer1` until 2026-12-01; only the zip names changed, not the namespaces, so a world keeps its data.

## Play world

"Glum Guardian Prototype" runs this pack. Install a new build with the game closed (see "Install in another world" for what goes where):

```powershell
python combined/install_when_closed.py "<world folder>" 10
```

A quick raid to try it:

```
/time set night
/function rotcap:ambush
```

## Glum's health

Rotcap hits take Glum's health. His mood, health and growth show over his head; see the [Glum README](../glum/README.md).

```
/function glum:damage {amount:10}
/function glum:set_health {health:5}
/function glum:hud {on:0}
```

Right-click Glum for his chest menu. The menu's resource pack makes every minecart in the world invisible (on purpose: Hearthwood has no minecarts).

Glum eats only poplar tree drops (see the Glum README). In builds with this food system, shelf mushrooms grow on some regrown trunks, `/function forest:mushrooms {radius:96}` sprouts them on standing trees, and poplar leaves drop the odd one.

## Poison Ball and Poison Dagger

Killed Rotcaps drop Poison Balls: Sporeling 15% for 1, Capling 20% for 2, Shelfback 30% for 3, Mother Rot 50% for 4. A kill by Glum counts; a Rotcap that withers at dawn drops nothing. Nothing else gives the ball.

Dagger recipe: a wooden sword in the middle, a ball above, below, left and right. 100 durability, 5 attack damage, 1.6 attack speed. A hit gives 5 s of Slowness I and Poison I. Rotcaps and other undead are immune to the game's poison, so for them the pack takes the same health itself.

For recording, `/function svmc:film/sporeling` raises a Sporeling at the edge of the nearest Glum's clearing (Glum within 64 blocks) that always drops 1 ball.

The numbers are at the top of `../items/build.py`; change them, then build `items/build.py` and `combined/build.py`. Recipes and the venom enchantment need the world to be **reopened**. Underneath, the ball is a command block minecart (hence "can be placed on rails").

## Custom wooden axe

Crafting a wooden axe (any wooden planks) gives the axe with the custom picture. It is still a vanilla wooden axe, so the forest's chopping speed applies. To change the picture, replace `../items/textures/wooden_axe.png`, then build `items/build.py` and `combined/build.py`.

```
/give @s minecraft:wooden_axe[minecraft:item_model="svmc:wooden_axe"]
```

Axes you already had keep the vanilla look, as do axes found in loot and the result of combining two axes in a crafting grid.

## Sneak-click crafting (axe upgrades, wooden axe, dagger)

Sneak and right-click a crafting table with the item in your main hand; the materials come from your inventory. A plain right-click still opens the table. Each upgrade is made from the one below it.

| Hold | Needs in the inventory | Makes |
|---|---|---|
| SVMC wooden axe | 64 of any log (`#minecraft:logs`, mixed is fine) | Splitwood Axe (Upgrade 1): forest logs 10% faster, 65 durability, Domino I |
| Upgrade 1 | 128 logs | Heartwood Axe (Upgrade 2): 20% faster, 71 durability, Domino II |
| Upgrade 2 | 256 logs | Elderwood Axe (Upgrade 3): 30% faster, 77 durability, Domino III |
| a stick | 3 planks and 2 sticks (the held one counts) | SVMC wooden axe |
| a plain wooden sword | 4 Poison Balls | Poison Dagger |

A vanilla wooden axe, too few materials or a fully upgraded axe gets a message over the hotbar and nothing is taken. Upgrades keep the axe's wear, enchantments and custom name, and stay wooden axes underneath. The speed boost is on forest logs only (the bottom log of a tree too; other blocks break as with a wooden axe), and the forest's tree wear breaks each tier at its own durability. Each tier has `custom_data {svmc_axe:1..3}`; `#svmc:upgrade_axes` is the item tag for enchantments. Numbers (`AXE_TIERS`: `chop_pct`, `durability`), names, the textures (`../items/textures/axe_upgrade_1..3.png`) and the default-enchantment table `TIER_ENCHANTS` (with a how-to) are at the top of `../items/build.py`. While you sneak with a wooden axe, sword or stick and look at a table, an invisible click box covers it, so a table cannot be broken that way while sneaking. The crafting-grid recipes for the axe and dagger still work.

**Domino** (`svmc:domino`, I-III): cut the bottom log of a forest tree and, as it topples, 1 / 2 / 3 more trees nearby fall after it, one after another, each the nearest tree to the one that just fell and falling away from it. Every extra tree is felled as if you had cut it: only natural trees (never player-built logs), never trees in or near a clearing zone or in the spawn exclusion circle, full drops, a sapling and regrowth, the `tree_felled` hook and quests, and the same axe wear (if the axe breaks, the chain stops). A toppled tree never starts a chain of its own, and the chain also stops if you put the axe away. Upgrades 1-3 come with Domino I-III; anvils, books and `/enchant` put it on any `#svmc:upgrade_axes`, and the enchanting table never offers it. Tune with `/function forest:tune {key:"domino_radius",value:6}` (how far the next tree may stand, 1-10) and `{key:"domino_delay",value:12}` (ticks between trees).

## Install in another world

1. Copy `SVMC_Hearthwood.zip` into `<world>/datapacks/`. Remove any other `SVMC_` zips there: do not run them together with this pack.
2. Copy `SVMC_Hearthwood_resources.zip` to `<world>/resourcepacks/resources.zip`.
3. Open the world. Stand where you want Glum and run `/function glum:place`, then `/function forest:zone_add {radius:8}`.

## Releases

Builds are kept as GitHub Releases, not in git: https://github.com/d4wgs/Hearthwood/releases. To publish one, commit and push, then:

```powershell
python combined/release.py --notes "what changed"
```

It rebuilds every pack, checks the commit is pushed, and uploads both zips under a tag `v<date>` (or one you give). `--draft` keeps it unpublished; `--no-build` uses the zips already here. Needs the GitHub CLI (`gh auth login` once).

## Uninstall

1. `/function forest:uninstall`
2. `/function glum:uninstall`
3. `/function rotcap:uninstall`
4. `/function hearth:uninstall` (buildings keep their blocks)
5. `/function svmc:uninstall` (the items pack: axes, dagger and Poison Balls stay in inventories)
6. `/datapack disable "file/SVMC_Hearthwood.zip"` (do not `/reload` first)
7. Delete the zip. The READMEs list what is left behind in unloaded chunks.

## Build

Each pack's generator stays the source of truth. Run from the project folder, then rebuild this pack:

```powershell
python forest/generator/build.py
python glum/generator/build.py
python rotcap/generator/build.py
python hearth/generator/build.py
python items/build.py
python combined/build.py
```

Then install the new zips (below) and open the world again; for a `/reload` only, resource pack changes need F3+T.

| Script | Does |
|---|---|
| `combined/check_upgrade.py <copy of a world>` | Checks that a played world keeps its Glum with the new pack |
| `combined/install_when_closed.py <world> [minutes]` | Backs up and replaces both packs once the game has closed the world |
| `combined/perf.py` | Milliseconds per tick for the whole pack: Glum, the night raid, 4 of each Rotcap (about 5 minutes; results in `../PERFORMANCE.md`) |

Install backups go to `combined/backup/` (named after the world; a file identical to the new build is not backed up). Older ones, and the old migration scripts for "Forest Regrowth (4)", are in `..\ForestClearing_archive\`.
