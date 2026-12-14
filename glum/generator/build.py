"""Builds SVMC_Glum1 from source:  python glum/generator/build.py

The generator is the source of truth; never edit files under glum/build/ by hand.
  glumgen/config.py       THE data table: every tunable number
  glumgen/model.py        the four body shapes (proportions, cracks, eyes, mouths)
  glumgen/custom.py       the look: resource-pack models on item displays, every stage
  glumgen/custom_art.py   their textures
  glumgen/expressions.py  what each expression does on its 12 keyframes
  glumgen/anim.py         bakes poses, keyframes and model swaps into functions
  glumgen/core.py         tick, config storage, turning, hunger, light, hooks
  glumgen/play.py         mood, feeding, sequences, stage changes
  glumgen/commands.py     operator commands and item tags
  glumgen/health.py       damage, healing, zero health and the moods from it
  glumgen/hud.py          the display over his head and its resource pack
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
sys.dont_write_bytecode = True

from glumgen import anim, commands, config as C, core, custom, fight, health, hud, play, ui, ui_art  # noqa: E402
from glumgen.pack import Pack  # noqa: E402


def main():
    pack = Pack()
    pack.json("pack.mcmeta", {"pack": {
        "description": C.DESCRIPTION,
        "min_format": [C.PACK_FORMAT, 0],
        "max_format": [C.PACK_FORMAT, 0]}})
    info = anim.generate(pack)
    core.generate(pack, info)
    play.generate(pack)
    commands.generate(pack)
    health.generate(pack)
    hud.generate(pack)
    fight.generate(pack, play.sequence)
    ui.generate(pack)
    folder, zpath = pack.write(ROOT)
    resources = hud.resources()
    resources.update(ui_art.resources())
    resources.update(custom.resources())
    with zipfile.ZipFile(ROOT / f"{C.PACK_NAME}_resources.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(resources):
            info_ = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            info_.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info_, resources[path])
    functions = [t for n, t in pack.files.items() if n.endswith(".mcfunction")]
    lines = sum(1 for t in functions for line in t.splitlines() if line.strip() and not line.startswith("#"))
    print(f"built {zpath.name}: {len(pack.files)} files, {len(functions)} functions, {lines} command lines, "
          f"{zpath.stat().st_size // 1024} KB, model build {info['version']}")
    for stage in C.STAGES:
        print(f"  stage {stage} {C.STAGE_NAMES[stage]}: {info[stage]['parts']} model parts")


if __name__ == "__main__":
    main()
