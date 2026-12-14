"""Time per tick for the pack that is played (SVMC_Hearthwood.zip), with Glum and Rotcaps.

    python combined/build.py
    python combined/perf.py

Milliseconds come from the server's /tick query: average and 95th percentile over the last 100
ticks (headless, this PC; a tick has 50 ms). They wobble by a few tenths between runs, so
compare rows against the "nothing placed" row of the same run. Commands per tick for the
Rotcaps are counted by running rotcap:tick under /debug function, as glum/tests/engine/perf.py
does for Glum. Takes about 5 minutes: run it in the background.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "testlib"))

import mc  # noqa: E402
import world as worlds  # noqa: E402

Y = worlds.Y
COMBINED = ROOT / "combined" / "SVMC_Hearthwood.zip"
X, Z = 40.5, 40.5
MOB = "@e[type=minecraft:husk,tag=rc.mob]"
KINDS = ("sporeling", "capling", "shelfback", "mother_rot")
rows, notes = [], []


def main():
    folder = mc.WORK / "perf_combined_pack"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SVMC_Glum1.zip").write_bytes(COMBINED.read_bytes())   # World loads the zip by this name
    worlds.ROOT = folder
    w = worlds.World("perf_combined")
    s = w.s
    s.cmd("gamerule max_command_sequence_length 1000000")
    for command in ("difficulty normal", "gamerule spawn_mobs false", "gamerule advance_time false", "time set 15000"):
        s.cmd(command)
    tune = lambda key, value: s.cmd(f'function rotcap:tune {{key:"{key}",value:{value}}}')
    tune("night_on", 0)
    w.player("p", X, Z + 30)

    def run(ticks, each=None):
        for i in range(ticks):
            s.tick(1)
            if each and i % 20 == 0:
                each()

    def measure(label, each=None, ticks=200):
        run(ticks, each)
        text = " ".join(s.cmd("tick query")[2])
        avg = float(re.search(r"Average time per tick: ([\d.]+)ms", text).group(1))
        p95 = float(re.search(r"P95: ([\d.]+)ms", text).group(1))
        rows.append((label, avg, p95, w.count("@e")))
        print(f"{label:<60} {avg:5.1f} ms   P95 {p95:5.1f} ms   {w.count('@e'):4d} entities", flush=True)

    def trace_rotcaps(ticks=60, each=None):
        """commands rotcap:tick runs per tick (the night loop once a second is left out)"""
        totals = []
        for i in range(ticks):
            out = " ".join(s.cmd("debug function rotcap:tick")[2])
            name = re.search(r"output file (\S+\.txt)", out)
            trace = next((s.root / "debug").rglob(name.group(1)))
            totals.append(sum(1 for line in trace.read_text(encoding="utf-8", errors="replace").splitlines()
                              if line.lstrip().startswith("[C]")))
            trace.unlink()
            s.cmd("data modify storage rotcap:config installed set value 0b")
            s.tick(1)
            s.cmd("data modify storage rotcap:config installed set value 1b")
            if each and i % 20 == 0:
                each()
        return sum(totals) / len(totals), max(totals)

    measure("nothing placed, 1 player")

    gid = w.spawn(X, Z)
    w.set(gid, hold=0)
    w.as_glum(gid, "function glum:set_stage {stage:4}")
    w.wait_for(lambda: w.get(gid, "seq") == 0 and w.get(gid, "stage") == 4, 300)

    def heal():
        w.as_glum(gid, "function glum:health/full")
        w.set(gid, shield=0, fuel=512)

    heal()
    measure("1 Glum (stage 4), player 30 blocks away")
    w.look_at("p", X, Z, 6)
    measure("1 Glum (stage 4), player 6 blocks away looking at him")

    # the night raid as it is played: it keeps 4 Rotcaps about, and Glum fights them
    tune("night_gap", 1)
    tune("night_on", 1)
    for _ in range(60):
        run(20, heal)
        if w.count(MOB) >= 4:
            break
    notes.append(f"raid: {w.count(MOB)} Rotcaps up after the wait")
    measure("night raid: Glum fighting 4 Rotcaps, player 6 away", heal)
    avg, peak = trace_rotcaps(each=heal)
    notes.append(f"rotcap:tick during the raid: {avg:.0f} commands per tick on average, peak {peak} "
                 f"({w.count(MOB)} Rotcaps)")
    tune("night_on", 0)
    s.cmd("function rotcap:dispel")
    run(60, heal)
    s.cmd("kill @e[type=minecraft:item]")

    # each kind, 4 at once, held at Glum (he does not strike back, so all four stay)
    s.cmd('function glum:tune {key:"attack",value:0}')
    for key in KINDS:
        for i in range(4):
            s.cmd(f"execute positioned {X - 4.5 + 3 * i} {Y} {Z + 8} rotated 180 0 run function rotcap:summon/{key}")
        run(80, heal)
        parts = w.count("@e[type=minecraft:item_display,tag=rc.part]")
        measure(f"4 {key.replace('_', ' ')}s attacking Glum", heal)
        avg, peak = trace_rotcaps(each=heal)
        notes.append(f"4 {key}s: rotcap:tick {avg:.0f} commands per tick (peak {peak}), "
                     f"{parts // 4} model parts each, {w.count(MOB)} still up")
        s.cmd("function rotcap:dispel")
        run(60, heal)
        s.cmd("kill @e[type=minecraft:item]")
    s.cmd('function glum:tune {key:"attack",value:1}')

    w.as_glum(gid, "function glum:rig/remove")
    s.cmd(f"tp p {X} {Y} {Z + 30}")
    measure("everything removed again, 1 player")
    errors = [line[:200] for line in s.log if "/ERROR]" in line or "Failed to execute" in line]
    s.close()

    print()
    for note in notes:
        print(note)
    print(f"server errors: {len(errors)}")
    for e in errors[:5]:
        print("  ", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
