"""Builds the Rotcap datapack and resource pack.  python rotcap/generator/build.py

  rotgen/types.py      what makes one kind differ from another: size, strength, moves
  rotgen/model.py      the four creatures, built from boxes
  rotgen/texture.py    paints one texture sheet per body part
  rotgen/anim.py       skeletons and keyframes
  rotgen/datapack.py   behaviour
  rotgen/resources.py  item models, definitions and textures
The generator is the source of truth.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
sys.dont_write_bytecode = True

from rotgen import datapack, resources  # noqa: E402
from rotgen.pack import Pack  # noqa: E402


def main():
    for module, name in ((datapack, "SVMC_Rotcap1.zip"), (resources, "SVMC_Rotcap1_resources.zip")):
        pack = Pack()
        module.generate(pack)
        path = pack.write(ROOT / name)
        print(f"built {name}: {len(pack.files)} files, {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
