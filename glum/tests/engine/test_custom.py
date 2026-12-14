"""Quick checks of Glum's look (custom models), all four stages, in the 26.3 server engine.

    python glum/generator/build.py
    python glum/tests/engine/test_custom.py
"""
import re
import shutil
import sys
from pathlib import Path
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402
import world as worlds  # noqa: E402

ROOT = worlds.ROOT
PIECES = {1: 10, 2: 10, 3: 11, 4: 13}
TITLES = {1: "Ember", 2: "Hearthling", 3: "Bonfire Spirit", 4: "Hearth Guardian"}
checks = {}


SHOW_ALL = "--all" in sys.argv     # also print the checks that pass


def check(text, passed, detail=""):
    checks[text] = bool(passed)
    if SHOW_ALL or not passed:
        print(("  ok    " if passed else "  FAIL  ") + text + (f"   [{detail}]" if detail != "" else ""), flush=True)


def main():
    pack = ROOT / "SVMC_Glum1.zip"
    with zipfile.ZipFile(pack) as data, zipfile.ZipFile(ROOT / "SVMC_Glum1_resources.zip") as res:
        used = set()
        for name in data.namelist():
            if name.endswith(".mcfunction"):
                used |= set(re.findall(r'"minecraft:item_model":"glum:([\w/]+)"', data.read(name).decode()))
        have = set(res.namelist())
        missing = [m for m in used if f"assets/glum/items/{m}.json" not in have
                   or f"assets/glum/textures/item/{m}.png" not in have]
        check(f"every model the datapack asks for is in the resource pack ({len(used)} used)", used and not missing,
              missing[:4])
    stage_dir = mc.WORK / "custom_stage"
    stage_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(pack, stage_dir / "SVMC_Glum1.zip")
    worlds.ROOT = stage_dir
    w = worlds.World("custom")
    s = w.s
    x, z = 8.5, 8.5
    gid = w.spawn(x, z)
    w.player("vi")
    w.look_at("vi", x, z, 7)
    near = f"x={x},y={worlds.Y},z={z},distance=..3"

    def count(kind, extra=""):
        return w.count(f"@e[type=minecraft:{kind},{near}{extra}]")

    def look(part):
        got = w.data(f"@e[tag=gl.g_{part},{near},limit=1]", 'item.components."minecraft:item_model"')
        return (got or "").strip('"').split("/")[-1]

    def settle():
        w.wait_for(lambda: w.get(gid, "seq") == 0, 200)
        s.tick(10)

    def shape():
        return (count("item_display", ",tag=gl.part"), count("block_display"), count("text_display"), count("interaction"))

    def hud_text():
        return w.data(f"@e[type=minecraft:text_display,{near},limit=1]", "text") or ""

    settle()
    check("a new Glum is born in the new look", shape() == (PIECES[1], 0, 1, 1), shape())
    for stage in (1, 2, 3, 4):
        if stage > 1:
            w.as_glum(gid, f"function glum:set_stage {{stage:{stage}}}")
            settle()
        check(f"stage {stage}: {PIECES[stage]} model pieces, no block displays", shape() == (PIECES[stage], 0, 1, 1), shape())
        s.tick(25)
        shown = hud_text()
        check(f"stage {stage}: name tag reads Glum, {TITLES[stage]}", "Glum" in shown and TITLES[stage] in shown,
              ascii(shown)[:200])
        wrong = []
        for mood, palette in (("happy", "happy"), ("hungry", "low"), ("sleeping", "embers"), ("idle", "hot")):
            w.as_glum(gid, f'function glum:set_mood {{mood:"{mood}"}}')
            s.tick(50)
            got = (look("face"), look("flame"), look("cracks"), look("torso"))
            if not (got[0].startswith(f"{palette}_") and got[1] == f"flame_{palette}" and got[2] == f"cracks_{palette}"
                    and got[3] == "torso"):
                wrong.append((mood, got))
        check(f"stage {stage}: face, flame and veins follow his mood", not wrong, wrong[:2])
        w.as_glum(gid, 'function glum:set_mood {mood:"auto"}')
        s.tick(10)
    s.cmd("function glum:hud {on:0}")
    s.tick(30)
    shown = hud_text()
    check("bars hidden: the name tag stays", shape()[2] == 1 and "Glum" in shown and "glum:hud" not in shown,
          ascii(shown)[:160])
    s.cmd("function glum:hud {on:1}")
    s.tick(30)
    check("bars back", "glum:hud" in hud_text() and "Glum" in hud_text(), ascii(hud_text())[:200])
    w.as_glum(gid, 'function glum:set_mood {mood:"eating"}')
    mouths = set()
    for _ in range(60):
        s.tick(2)
        mouths.add(re.sub(r".*_(open|flat|frown|pout|smile)\d.*", r"\1", look("face")))
    check("eating: the mouth opens and shuts", {"open", "flat"} <= mouths, mouths)
    w.as_glum(gid, 'function glum:set_mood {mood:"idle"}')
    s.tick(20)

    def read(part, path):
        return w.data(f"@e[tag=gl.g_{part},{near},limit=1]", path)

    flames, spins = set(), set()
    for _ in range(10):
        s.tick(7)
        flames.add(read("flame", "transformation.left_rotation"))
        spins.add(read("runes", "Rotation[0]"))
    check(f"the flame sways ({len(flames)} poses) and the runes circle ({len(spins)} angles)",
          len(flames) >= 5 and len(spins) >= 5)
    blinks = set()
    for _ in range(200):
        s.tick(3)
        blinks.add("blink" in look("face"))
    check("he blinks", blinks == {True, False}, blinks)
    w.as_glum(gid, 'function glum:set_mood {mood:"auto"}')
    s.tick(20)
    w.set(gid, hit=-100000, shield=0, hold=0)
    s.cmd("scoreboard players set #damage gl.hook 5")
    w.as_glum(gid, "function glum:health/hit")
    s.tick(10)
    check("health still works: hit, under attack, worried face", (w.get(gid, "health"), w.get(gid, "mood")) == (235, 8)
          and look("face").startswith("low_"), (w.get(gid, "health"), w.get(gid, "mood"), look("face")))
    w.set(gid, hit=-100000, shield=0, hold=0)
    s.cmd("scoreboard players set #damage gl.hook 999")
    w.as_glum(gid, "function glum:health/hit")
    settle()
    check("beaten down: the new Bonfire Spirit", w.get(gid, "stage") == 3 and shape() == (PIECES[3], 0, 1, 1), shape())
    w.set(gid, growth=2560, fuel=250, health=160, hold=0)
    w.wait_for(lambda: w.get(gid, "stage") == 4, 200)
    settle()
    check("grows back into the Guardian", w.get(gid, "stage") == 4 and shape() == (PIECES[4], 0, 1, 1), shape())
    hud = read("halo", "view_range")
    s.cmd("function glum:halo {on:0}")
    off = read("halo", "view_range")
    s.cmd("function glum:halo {on:1}")
    check("halo switch", (off, read("halo", "view_range")) == ("0.0f", "1.0f"), (hud, off))

    def tick_time():
        s.tick(220)
        return " ".join(s.cmd("tick query")[2]).split("Average time per tick: ")[-1].split(" (")[0]

    w.as_glum(gid, 'function glum:set_mood {mood:"idle"}')
    print(f"    server time per tick, Guardian: {tick_time()}")
    w.as_glum(gid, "function glum:rig/remove")
    check("remove leaves nothing", count("item_display") + count("text_display") + count("interaction") == 0)
    errors = [line[:250] for line in s.log if "/ERROR]" in line or "Failed to execute" in line or "Failed to load" in line]
    check("no server errors", not errors, errors[:3])
    s.close()
    print(f"{sum(checks.values())} of {len(checks)} passed")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
