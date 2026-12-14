"""Static checks of the built pack against the data of the installed 26.3 game:
ids (blocks, items, entities, particles, sounds), function references, function tags,
predicates and declared objectives.

    python glum/tests/validate_ids.py

The registry reports are produced by the game jar's own data generator into a temp folder.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "testlib"))
import mc  # noqa: E402

PACK = ROOT / "build" / "SVMC_Glum1"
NS = "glum"
# run by players or server operators, or listed in a vanilla tag
ENTRY = {"load", "tick", "help", "place", "remove", "tune", "stats", "uninstall", "set_stage", "set_mood", "expressions",
         "freeze_hunger", "fast", "halo"}


def reports():
    out = mc.WORK / "reports"
    if not (out / "reports/registries.json").exists():
        mc.WORK.mkdir(parents=True, exist_ok=True)
        argfile = mc.WORK / "datagen.args"
        argfile.write_text('-cp "%s"\n' % mc.classpath().replace("\\", "/"))
        subprocess.run([str(mc.JBIN / "java.exe"), "-Xmx2G", "@" + str(argfile), "net.minecraft.data.Main", "--reports",
                        "--output", str(out)], cwd=mc.WORK, check=True, capture_output=True)
    registries = json.loads((out / "reports/registries.json").read_text())
    blocks = json.loads((out / "reports/blocks.json").read_text())
    return registries, blocks


def main():
    registries, blocks = reports()
    problems, checked = [], {}
    import zipfile
    jar = zipfile.ZipFile(mc.GAME)
    version = json.loads(jar.read("version.json"))
    vanilla_tags = set(jar.namelist())

    def need(kind, value, where):
        value = value if ":" in value else "minecraft:" + value
        checked.setdefault(kind, set()).add(value)
        if value not in registries["minecraft:" + kind]["entries"]:
            problems.append(f"{where}: unknown {kind} {value}")

    meta = json.loads((PACK / "pack.mcmeta").read_text())["pack"]
    if meta["min_format"] != [version["pack_version"]["data_major"], version["pack_version"]["data_minor"]]:
        problems.append(f"pack.mcmeta format {meta['min_format']} does not match {version['pack_version']}")

    base = PACK / "data" / NS
    functions = {p.relative_to(base / "function").as_posix()[:-len(".mcfunction")]: p.read_text(encoding="utf-8")
                 for p in (base / "function").rglob("*.mcfunction")}
    predicates = {p.stem for p in (base / "predicate").glob("*.json")}
    item_tags = {p.relative_to(base / "tags/item").with_suffix("").as_posix(): json.loads(p.read_text())["values"]
                 for p in (base / "tags/item").rglob("*.json")}
    function_tags = {p.stem: json.loads(p.read_text())["values"] for p in (base / "tags/function").glob("*.json")}
    for name, values in item_tags.items():
        for v in values:
            if v.startswith(f"#{NS}:"):
                if v.split(":")[1] not in item_tags:
                    problems.append(f"item tag {name}: missing tag {v}")
            elif v.startswith("#minecraft:"):
                if f"data/minecraft/tags/item/{v.split(':')[1]}.json" not in vanilla_tags:
                    problems.append(f"item tag {name}: unknown vanilla item tag {v}")
            else:
                need("item", v, f"item tag {name}")
    for p in (PACK / "data/minecraft/tags/function").glob("*.json"):
        for v in json.loads(p.read_text())["values"]:
            if v.split(":")[1] not in functions:
                problems.append(f"{p.name}: missing function {v}")

    declared = set(re.findall(r"scoreboard objectives add (gl\.[a-z_]+)", functions["load"]))
    referenced, used = set(), set()
    for name, body in functions.items():
        for number, line in enumerate(body.splitlines(), 1):
            if line.startswith("#") or not line.strip():
                continue
            where = f"{name}:{number}"
            for hashed, ref in re.findall(rf"\bfunction (#?){NS}:([a-z0-9_/]+)", line):
                if hashed:
                    if ref not in function_tags:
                        problems.append(f"{where}: missing function tag {ref}")
                else:
                    referenced.add(ref)
                    if ref not in functions:
                        problems.append(f"{where}: missing function {ref}")
            # entity tags and score selectors use the same prefix: only count real objective slots
            for obj in (re.findall(r"@[a-z](?:\[[^\]]*\])? (gl\.[a-z_]+)", line)
                        + re.findall(r"#[a-z0-9_]+ (gl\.[a-z_]+)", line)
                        + re.findall(r"objective:\"(gl\.[a-z_]+)\"", line)
                        + re.findall(r"scores=\{(gl\.[a-z_]+)", line)):
                used.add(obj)
                if obj not in declared:
                    problems.append(f"{where}: objective {obj} is never declared")
            for s in re.findall(r"playsound (\S+)", line):
                need("sound_event", s, where)
            for s in re.findall(r"\bparticle (minecraft:[a-z_]+)", line):
                need("particle_type", s, where)
            for e in re.findall(r"type=(minecraft:[a-z_]+)", line) + re.findall(r"summon (minecraft:[a-z_]+)", line) \
                    + re.findall(r'\{id:"(minecraft:(?:block_display|interaction|item_display))"', line):
                need("entity_type", e, where)
            for b in re.findall(r'block_state:\{id:"([a-z_:]+)"', line):
                need("block", b, where)
            for b in re.findall(r"(?:if|unless) block \S+ \S+ \S+ (?!#)([a-z_:]+)", line) \
                    + re.findall(r"setblock \S+ \S+ \S+ ([a-z_:]+)", line):
                need("block", b, where)
            for b, level in re.findall(r"(minecraft:light)\[level=(\d+)", line):
                if level not in blocks[b]["properties"]["level"]:
                    problems.append(f"{where}: bad light level {level}")
            for tag in re.findall(r"#minecraft:([a-z_]+)", line):
                if f"data/minecraft/tags/block/{tag}.json" not in vanilla_tags:
                    problems.append(f"{where}: unknown vanilla block tag {tag}")
            for tag in re.findall(rf"contents #{NS}:([a-z_/]+)", line) + re.findall(rf"weapon\.\* #{NS}:([a-z_/]+)", line):
                if tag not in item_tags:
                    problems.append(f"{where}: missing item tag {tag}")
            for i in re.findall(r'id:"(minecraft:[a-z_]+)",count', line) + re.findall(r"contents (minecraft:[a-z_]+)", line):
                need("item", i, where)
            for pr in re.findall(rf"predicate {NS}:([a-z_]+)", line):
                if pr not in predicates:
                    problems.append(f"{where}: missing predicate {pr}")

    hooked = {v.split(":", 1)[1] for values in function_tags.values() for v in values}
    for orphan in sorted(set(functions) - referenced - hooked - ENTRY):
        problems.append(f"function never called: {orphan}")
    unused = declared - used

    # negative control: the id check itself must be able to fail
    before = len(problems)
    need("block", "minecraft:not_a_block", "control")
    assert len(problems) == before + 1
    problems.pop()
    checked["block"].discard("minecraft:not_a_block")

    for p in problems[:60]:
        print(p)
    summary = ", ".join(f"{len(v)} {k}" for k, v in sorted(checked.items()))
    print(f"checked {len(functions)} functions, {len(declared)} objectives (declared but unused: {sorted(unused) or 'none'})")
    print(f"distinct ids verified: {summary}")
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
