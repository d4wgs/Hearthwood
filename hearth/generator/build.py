"""Builds SVMC_Hearth1 (quests, NPCs, buildings) from source:  python hearth/generator/build.py

The generator is the source of truth; never edit files under hearth/build/ by hand.
  hwgen/content.py    THE tables: every quest, NPC and building
  hwgen/schema.py     what those are made of, and the checks run on them
  hwgen/quests.py     progress, events from the other packs, rewards, quest log, advancements
  hwgen/npcs.py       mannequins, clicking, dialogs
  hwgen/buildings.py  blueprints, placing, upgrades, producers
  hwgen/core.py       load, tick, settings, triggers, help, uninstall

It is played inside the combined pack (combined/build.py), which needs the forest, Glum and
Rotcap packs alongside: feeding, felling and raids come from them.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
sys.dont_write_bytecode = True

from hwgen import buildings, content, core, npcs, quests, schema  # noqa: E402
from hwgen.pack import Pack  # noqa: E402


def main():
    schema.validate(content.QUESTS, content.NPCS, content.BUILDINGS)
    pack = Pack()
    core.generate(pack, content.QUESTS, content.NPCS, content.BUILDINGS)
    quests.generate(pack, content.QUESTS, content.NPCS, content.BUILDINGS)
    npcs.generate(pack, content.QUESTS, content.NPCS)
    buildings.generate(pack, content.BUILDINGS)
    folder, zpath = pack.write(ROOT)
    functions = [t for n, t in pack.files.items() if n.endswith(".mcfunction")]
    lines = sum(1 for t in functions for line in t.splitlines() if line.strip() and not line.startswith("#"))
    print(f"built {zpath.relative_to(ROOT.parent)}: {len(pack.files)} files, {len(functions)} functions, {lines} command lines, "
          f"{len(content.QUESTS)} quests, {len(content.NPCS)} NPCs, {len(content.BUILDINGS)} buildings")


if __name__ == "__main__":
    main()
