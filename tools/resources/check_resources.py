"""Parses the resource pack with the 26.3 client's own model code, and checks that every
texture and model it names exists.   python tools/resources/check_resources.py [resource pack zip]
"""
import json, os, struct, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "testlib"))
import mc  # noqa: E402

PACK = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "rotcap" / "SVMC_Rotcap1_resources.zip"
out = mc.WORK / "resource_check"
out.mkdir(parents=True, exist_ok=True)
r = subprocess.run([str(mc.JBIN / "javac.exe"), "-nowarn", "-d", str(out), "-cp", mc.classpath(),
                    str(Path(__file__).with_name("CheckResources.java"))], capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stderr[-4000:])
(out / "args.txt").write_text('-cp "%s"\n' % os.pathsep.join([str(out), mc.classpath()]).replace("\\", "/"))
parsed = subprocess.run([str(mc.JBIN / "java.exe"), "@" + str(out / "args.txt"), "CheckResources", str(PACK)],
                        cwd=out, capture_output=True, text=True)
print("\n".join(l for l in parsed.stdout.splitlines() if "BAD " in l or "parsed " in l))
if parsed.returncode:
    print((parsed.stdout + parsed.stderr)[-3000:])
problems = []


def model_refs(node):
    """every model an item definition can show, also inside conditions"""
    if node["type"] == "minecraft:model":
        return [node["model"]]
    return [r for v in node.values() if isinstance(v, dict) for r in model_refs(v)]


with zipfile.ZipFile(PACK) as z:
    names = set(z.namelist())
    version = json.loads(zipfile.ZipFile(mc.GAME).read("version.json"))["pack_version"]
    meta = json.loads(z.read("pack.mcmeta"))["pack"]
    if meta["min_format"] > [version["resource_major"], version["resource_minor"]] or meta["max_format"][0] != version["resource_major"]:
        problems.append(f"pack format {meta} does not cover the game's {version}")
    for n in sorted(names):
        if "/items/" in n and n.endswith(".json"):
            for ref in model_refs(json.loads(z.read(n))["model"]):
                ref = ref.split(":")
                if f"assets/{ref[0]}/models/{ref[1]}.json" not in names:
                    problems.append(f"{n}: missing model {ref}")
        if "/font/" in n and n.endswith(".json"):
            for provider in json.loads(z.read(n))["providers"]:
                if "file" not in provider:                 # spacing has no picture
                    continue
                ns, path = provider["file"].split(":")
                png = f"assets/{ns}/textures/{path}"
                if png not in names:
                    problems.append(f"{n}: missing picture {png}")
                    continue
                w, h = struct.unpack(">II", z.read(png)[16:24])
                if h != provider["height"] * len(provider["chars"]):
                    problems.append(f"{png}: {h} pixels tall for {len(provider['chars'])} rows of {provider['height']}")
        if "/models/" in n:
            model = json.loads(z.read(n))
            for ref in model["textures"].values():
                ref = ref["sprite"] if isinstance(ref, dict) else ref
                ns, path = ref.split(":")
                png = f"assets/{ns}/textures/{path}.png"
                if png not in names:
                    problems.append(f"{n}: missing texture {ref}")
                else:
                    w, h = struct.unpack(">II", z.read(png)[16:24])
                    animated = png + ".mcmeta" in names        # frames stacked downwards
                    sheet = not animated and w == 2 * h and not h & (h - 1)
                    if ((h % w if animated else h != w) and not sheet) or w & (w - 1):
                        problems.append(f"{png}: size {w}x{h}")
for p in problems:
    print("BAD", p)
print(f"{len(problems)} reference problems")
sys.exit(1 if parsed.returncode or problems else 0)
