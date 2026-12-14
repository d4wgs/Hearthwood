"""Static checks against real 26.3 data (misode/mcmeta): ids, references, objectives.

    python forest/tests/validate_ids.py <folder with 26.3 summary data>
    (or set MCMETA to that folder; get it from the `26.3-summary` tag of misode/mcmeta)
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "build" / "SVMC_Forest1"


def main():
    meta = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MCMETA", ""))
    registries = json.loads((meta / "registries/data.json").read_text())
    blocks = json.loads((meta / "blocks/data.json").read_text())
    version = json.loads((meta / "version.json").read_text())
    problems, checked = [], {}

    def need(kind, value, where):
        value = value.split(":", 1)[1] if value.startswith("minecraft:") else value
        checked.setdefault(kind, set()).add(value)
        if value not in registries[kind]:
            problems.append(f"{where}: unknown {kind} minecraft:{value}")

    def block_state(spec, where):
        m = re.fullmatch(r"(?:minecraft:)?([a-z0-9_]+)(?:\[(.*)\])?", spec)
        name, props = m.group(1), m.group(2)
        need("block", name, where)
        if props and name in blocks:
            for pair in props.split(","):
                k, v = pair.split("=")
                if v not in blocks[name][0].get(k, []):
                    problems.append(f"{where}: {name} has no state {k}={v}")

    mcmeta_pack = json.loads((PACK / "pack.mcmeta").read_text())["pack"]
    if mcmeta_pack["min_format"][0] != version["data_pack_version"]:
        problems.append("pack.mcmeta format does not match 26.3")

    functions = {p.relative_to(PACK / "data/forest/function").as_posix()[:-len(".mcfunction")]: p.read_text(encoding="utf-8")
                 for p in PACK.glob("data/forest/function/**/*.mcfunction")}
    tags = {}
    for p in PACK.glob("data/*/tags/**/*.json"):
        ns = p.relative_to(PACK / "data").parts[0]
        parts = p.relative_to(PACK / "data" / ns / "tags").with_suffix("").parts
        depth = 2 if parts[0] == "worldgen" else 1
        tags[("/".join(parts[:depth]), f"{ns}:{'/'.join(parts[depth:])}")] = json.loads(p.read_text())["values"]

    def vanilla_tag(kind, name, where):
        key = {"block": "tag/block", "item": "tag/item"}[kind]
        if name not in registries[key]:
            problems.append(f"{where}: unknown vanilla {kind} tag {name}")

    for (kind, name), values in tags.items():
        for v in values:
            where = f"tag {name}"
            if kind == "function":
                if v.split(":", 1)[1] not in functions:
                    problems.append(f"{where}: missing function {v}")
            elif v.startswith("#minecraft:"):
                vanilla_tag("block", v[len("#minecraft:"):], where)
            elif v.startswith("#"):
                if (kind, v[1:]) not in tags:
                    problems.append(f"{where}: missing tag {v}")
            elif kind == "block":
                block_state(v, where)
            elif kind == "worldgen/biome":
                need("worldgen/biome", v, where)

    objectives = set(re.findall(r"scoreboard objectives add (\S+)", "\n".join(functions.values())))
    referenced = set()
    for name, body in functions.items():
        for number, line in enumerate(body.splitlines(), 1):
            if line.startswith("#") or not line.strip():
                continue
            where = f"{name}:{number}"
            for ref in re.findall(r"function (#?)forest:([a-z0-9_/]+)", line):
                if ref[0]:
                    if ("function", f"forest:{ref[1]}") not in tags:
                        problems.append(f"{where}: missing function tag {ref[1]}")
                else:
                    referenced.add(ref[1])
                    if ref[1] not in functions:
                        problems.append(f"{where}: missing function {ref[1]}")
            for obj in re.findall(r"\bfr\.[a-z0-9_]+(?=\b)", re.sub(r"tag[=!]*fr\.[a-z0-9_]+|Tags:\[[^\]]*\]|tag @\S+ (?:add|remove) fr\.\S+", "", line)):
                if obj not in objectives:
                    problems.append(f"{where}: objective {obj} is never declared")
            for s in re.findall(r"playsound (\S+)", line):
                need("sound_event", s, where)
            m = re.search(r"\bparticle (minecraft:[a-z_]+)", line)
            if m:
                need("particle_type", m.group(1), where)
            for spec in re.findall(r"block_state:\\?\"(minecraft:[a-z_]+)", line):
                need("block", spec, where)
            for spec in re.findall(r"(?:if|unless) block \S+ \S+ \S+ (?!#)(\S+)", line):
                block_state(spec, where)
            for spec in re.findall(r"setblock \S+ \S+ \S+ (\S+)", line):
                block_state(spec, where)
            for tag in re.findall(r"(?:if|unless) block \S+ \S+ \S+ #([a-z_]+:[a-z_]+)", line) + re.findall(r"replace #([a-z_]+:[a-z_]+)", line):
                if tag.startswith("minecraft:"):
                    vanilla_tag("block", tag.split(":")[1], where)
                elif ("block", tag) not in tags:
                    problems.append(f"{where}: missing block tag {tag}")
            for tag in re.findall(r"items entity \S+ \S+ #minecraft:([a-z_]+)", line):
                vanilla_tag("item", tag, where)
            for ids in re.findall(r"id:\"(minecraft:[a-z_]+)\",(?:count)", line):
                need("item", ids, where)
            for e in re.findall(r"type=(minecraft:[a-z_]+)", line) + re.findall(r"summon (minecraft:[a-z_]+)", line):
                need("entity_type", e, where)
            for a in re.findall(r"attribute @s (minecraft:[a-z_]+)", line):
                need("attribute", a, where)
            for f in re.findall(r"place feature (\S+)", line):
                need("worldgen/feature", f, where)
            for b in re.findall(r"if biome \S+ \S+ \S+ (?!#)(\S+)", line):
                need("worldgen/biome", b, where)

    entry = {"load", "tick", "help", "tune", "demo", "regrow_here", "stats", "reset", "uninstall", "set_spawn",
             "zone_add", "zone_remove", "zone_clear", "zone_show"}
    for p in PACK.glob("data/forest/advancement/*.json"):
        referenced.add(json.loads(p.read_text())["rewards"]["function"].split(":")[1])
    hooked = {v.split(":", 1)[1] for (kind, _), vals in tags.items() if kind == "function" for v in vals}
    for orphan in sorted(set(functions) - referenced - hooked - entry):
        problems.append(f"function never called: {orphan}")

    for p in problems[:60]:
        print(p)
    summary = ", ".join(f"{len(v)} {k}" for k, v in sorted(checked.items()))
    print(f"checked {len(functions)} functions, {len(objectives)} objectives; distinct ids: {summary}")
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
