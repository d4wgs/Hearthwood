"""Combines the packs into one datapack, SVMC_Hearthwood.zip, and one resource pack,
SVMC_Hearthwood_resources.zip.

    python combined/build.py

The pack is called Hearthwood (it was SVMC_ForestGlumSnuffer1 until 2026-12-01). The namespaces
(forest, glum, rotcap, svmc) did not change, so worlds keep their data; only the zip names did.

Inputs are the zips of the forest, Glum, the Rotcaps, the custom items and Hearth (quests, NPCs,
buildings) (see SOURCES and
RESOURCES), so rebuild those first if their generators changed. A world can hold only one
resource pack, so those are merged too. Everything is copied unchanged except:
  - pack.mcmeta (new description)
  - the load and tick function tags (every pack's entries: forest, Glum, Rotcaps, Hearth)
  - any other tag file that two packs both have: their values are joined (Hearth listens to
    #glum:on_feed and #forest:hooks/tree_felled this way)
  - the uninstall messages, which name the zip to disable
"""
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAME = "SVMC_Hearthwood"
SOURCES = [ROOT / "forest" / "SVMC_Forest1.zip", ROOT / "glum" / "SVMC_Glum1.zip", ROOT / "rotcap" / "SVMC_Rotcap1.zip",
           ROOT / "items" / "SVMC_Items1.zip", ROOT / "hearth" / "SVMC_Hearth1.zip"]
RESOURCES = [ROOT / "rotcap" / "SVMC_Rotcap1_resources.zip", ROOT / "items" / "SVMC_Items1_resources.zip",
             ROOT / "glum" / "SVMC_Glum1_resources.zip"]
OUT = HERE / f"{NAME}.zip"
RESOURCE_OUT = HERE / f"{NAME}_resources.zip"
DESCRIPTION = "SVMC Hearthwood - regrowing forest, campfire creature, toadstool raiders, quests"
MERGED_TAGS = ["data/minecraft/tags/function/load.json", "data/minecraft/tags/function/tick.json"]

# (file, text that marks the line, replacement line)
def message(text, color="gold"):
    return "tellraw @s " + json.dumps({"text": text, "color": color})


def disable(first):
    return f'{first}/datapack disable "file/{NAME}.zip"'


MESSAGES = [
    ("data/forest/function/uninstall.mcfunction", "SVMC_Forest1.zip", message(
        disable("1) run /function glum:uninstall and rotcap:uninstall too, then ") + "  (do not /reload before this)",
        "white")),
    ("data/glum/function/uninstall.mcfunction", "SVMC_Glum1.zip", message(
        disable("[glum] Removed. For full removal also run forest:uninstall and rotcap:uninstall, then ")
        + " (do not /reload first), then delete the zip.")),
    ("data/rotcap/function/uninstall.mcfunction", "SVMC_Rotcap1.zip", message(
        disable("[rotcap] Removed. For full removal also run forest:uninstall and glum:uninstall, then ")
        + " (do not /reload first), then delete the zip.")),
    ("data/hearth/function/uninstall.mcfunction", "SVMC_Hearth1.zip", message(
        disable("[hearth] Removed (buildings keep their blocks). For full removal also run forest:uninstall, "
                "glum:uninstall and rotcap:uninstall, then ") + " (do not /reload first).")),
]


def read(path):
    with zipfile.ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist() if not name.endswith("/")}


def merge():
    packs = [read(path) for path in SOURCES]
    metas = [json.loads(p["pack.mcmeta"])["pack"] for p in packs]
    formats = {json.dumps([m["min_format"], m["max_format"]]) for m in metas}
    if len(formats) != 1:
        sys.exit(f"the packs target different formats: {formats}")
    files = {}
    for pack in packs:
        for name, data in pack.items():
            if name in MERGED_TAGS or name == "pack.mcmeta":
                continue
            if name in files:
                if "/tags/" in name and name.endswith(".json"):
                    MERGED_TAGS.append(name)
                    continue
                sys.exit(f"both packs contain {name}")
            files[name] = data
    for tag in MERGED_TAGS:
        files.pop(tag, None)
        values = []
        for pack in packs:
            if tag not in pack:
                continue
            content = json.loads(pack[tag])
            if set(content) - {"values"}:
                sys.exit(f"{tag}: unexpected keys {set(content)}")
            values += content["values"]
        files[tag] = (json.dumps({"values": values}, indent=2) + "\n").encode()
    meta = dict(metas[0], description=DESCRIPTION)
    files["pack.mcmeta"] = (json.dumps({"pack": meta}, indent=2) + "\n").encode()
    for name, mark, line in MESSAGES:
        lines = files[name].decode("utf-8").split("\n")
        found = [i for i, text in enumerate(lines) if mark in text]
        if len(found) != 1:
            sys.exit(f"{name}: expected one line naming {mark}, found {len(found)}")
        lines[found[0]] = line
        files[name] = "\n".join(lines).encode("utf-8")
    return files


def merge_resources():
    """the first pack's description and icon are replaced and kept; no other file may clash"""
    packs = [read(path) for path in RESOURCES]
    metas = [json.loads(p["pack.mcmeta"])["pack"] for p in packs]
    if len({json.dumps([m["min_format"], m["max_format"]]) for m in metas}) != 1:
        sys.exit(f"the resource packs target different formats: {metas}")
    files = {}
    for pack in packs:
        for name, data in pack.items():
            if name == "pack.mcmeta":
                continue
            if name in files:
                sys.exit(f"two resource packs contain {name}")
            files[name] = data
    meta = dict(metas[0], description="SVMC - Rotcap models, custom tools and Glum's display")
    files["pack.mcmeta"] = (json.dumps({"pack": meta}, indent=2) + "\n").encode()
    return files


def write(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, files[name])
    print(f"built {path.relative_to(ROOT)}: {len(files)} files, {path.stat().st_size // 1024} KB")


def main():
    write(OUT, merge())
    write(RESOURCE_OUT, merge_resources())


if __name__ == "__main__":
    main()
