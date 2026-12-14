# Hearthwood (SVMC datapacks for Minecraft Java 26.3)

A cozy-but-dangerous survival experience made only with datapacks and a resource pack: no mods,
no plugins. Chop a regrowing autumn forest, feed Glum the campfire creature until he grows into a
4-block guardian, and defend him from the Rotcaps that rise at night.

## What is played

One datapack and one resource pack, built from all the packs below:

- `combined/SVMC_Hearthwood.zip` goes in `<world>/datapacks/`
- `combined/SVMC_Hearthwood_resources.zip` goes in `<world>/resourcepacks/resources.zip`

The play world is **"Glum Guardian Prototype"**. Install with the game closed:

```powershell
python combined/install_when_closed.py "<world folder>" 10
```

Install, uninstall and the commands of the whole pack: [combined/README.md](combined/README.md).

## The packs

| Folder | Pack | What it is | README |
|---|---|---|---|
| `forest/` | SVMC_Forest1 | Slow chopping, toppling trees, quick regrowth, clearings, Domino chains, rotten trees, farm-animals-only mobs | [forest/README.md](forest/README.md) |
| `glum/` | SVMC_Glum1 | Glum: feeding, growth through four stages, health, moods, chest menu, fighting back | [glum/README.md](glum/README.md) |
| `rotcap/` | SVMC_Rotcap1 | Four toadstool raiders and the night raids | [rotcap/README.md](rotcap/README.md) |
| `hearth/` | SVMC_Hearth1 | Quests, NPCs, blueprint buildings, auto-pickup near Glum | [hearth/README.md](hearth/README.md) |
| `items/` | SVMC_Items1 | Custom wooden axe, axe upgrades, Domino enchantment, Poison Ball and Poison Dagger | [combined/README.md](combined/README.md) |
| `combined/` | SVMC_Hearthwood | The played pack, plus the install and upgrade scripts | [combined/README.md](combined/README.md) |
| `film/` | hw_film | Removable filming helpers, for a copy of the world | [film/FILMING.md](film/FILMING.md) |

Other folders: `testlib/` (the shared test harness), `tools/` (test world builder, resource pack
checker), `docs/` (social media brief, template for new work).

## Build

The Python generators are the source of truth; the `.mcfunction` files and `build/` folders are
generated. Rebuild the pack you changed, then the combined pack:

```powershell
python forest/generator/build.py
python glum/generator/build.py
python rotcap/generator/build.py
python hearth/generator/build.py
python items/build.py
python combined/build.py
```

## For whoever changes it

- [ARCHITECTURE.md](ARCHITECTURE.md): where everything lives, how to test, 26.3 gotchas.
- `PLAN.md` (kept locally, not in the repo): open work, decisions, and what has been confirmed in the game client.
- [PERFORMANCE.md](PERFORMANCE.md): measured cost per tick.
- [docs/TEMPLATE_new_work.md](docs/TEMPLATE_new_work.md): the short brief for a new feature.

Old versions, install backups and retired looks are in `C:\mc-datapacks\ForestClearing_archive\`,
outside the project.
