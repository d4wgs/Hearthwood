"""Builds SVMC_Forest1 from source:  python forest/generator/build.py

The generator is the source of truth; never edit files under build/ by hand.
  frgen/config.py    every tunable number
  frgen/core.py      load, tick, config storage, tags, hooks between systems
  frgen/chop.py      system 1: aiming, break speed, chop effects
  frgen/track.py     system 2: recognising and recording felled trees
  frgen/regrow.py    system 3a: timers, space checks, stages
  frgen/zones.py     clearing zones and the sapling placement guard
  frgen/mobs.py      no daytime monsters, no passive animals
  frgen/anim.py      system 3b: timber fall, canopy burst, growth animation
  frgen/commands.py  operator commands
  frgen/mushroom.py  shelf mushrooms on trunks
  frgen/domino.py    Domino felling: a cut topples more trees (level from another pack)
  frgen/rot.py       rotten trees: tells, three chops, a fall toward you, a Rotcap (via a hook)

Entity budget: one marker per felled tree (removed when it is full grown), one block
display while that tree is a sapling, more block displays only while it animates, one marker
per running Domino chain, and a
probe marker that is created and removed within a single function chain to read a block
position.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))

from frgen import config as C, core, chop, track, regrow, zones, mobs, anim, commands, mushroom, domino, rot  # noqa: E402
from frgen.pack import Pack  # noqa: E402


def main():
    pack = Pack()
    pack.json("pack.mcmeta", {"pack": {
        "description": C.DESCRIPTION,
        "min_format": [C.PACK_FORMAT, 0],
        "max_format": [C.PACK_FORMAT, 0]}})
    for module in (core, chop, track, regrow, zones, mobs, anim, commands, mushroom, domino, rot):
        module.generate(pack)
    folder, zpath = pack.write(ROOT)
    functions = [t for n, t in pack.files.items() if n.endswith(".mcfunction")]
    lines = sum(1 for t in functions for line in t.splitlines() if line.strip() and not line.startswith("#"))
    print(f"built {zpath.name}: {len(pack.files)} files, {len(functions)} functions, {lines} command lines")


if __name__ == "__main__":
    main()
