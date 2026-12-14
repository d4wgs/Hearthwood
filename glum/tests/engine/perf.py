"""Count the commands the pack really executes per game tick, with the engine's /debug function.

    python glum/tests/engine/perf.py [--save | --check]
glum:tick is run once per tick by the tracer; its normal tick-tag call is switched off for
that tick so nothing runs twice. Also prints the entity count of every stage.
--save / --check write or compare testlib/perf_baseline.json (see testlib/perf_baseline.py). Note: the "idle" rows include the right-click menu's raycast, which
runs whenever a player is within 8 blocks of a Glum, and the test player is 6 away.
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
from world import World, Y  # noqa: E402
import perf_baseline  # noqa: E402


class Tracer:
    def __init__(self, w):
        self.w = w
        self.errors = set()

    def tick(self):
        s = self.w.s
        messages = " ".join(s.cmd("debug function glum:tick")[2])
        name = re.search(r"output file (\S+\.txt)", messages)
        assert name, messages
        trace = next((s.root / "debug").rglob(name.group(1)))
        text = trace.read_text(encoding="utf-8", errors="replace")
        trace.unlink()
        self.errors.update(line.strip()[:200] for line in text.splitlines() if line.lstrip().startswith("[E]"))
        s.cmd("data modify storage glum:config installed set value 0b")
        s.tick(1)
        s.cmd("data modify storage glum:config installed set value 1b")
        return sum(1 for line in text.splitlines() if line.lstrip().startswith("[C]"))

    def window(self, ticks):
        return [self.tick() for _ in range(ticks)]

    def until_idle(self, ids, seq, limit=200):
        """trace from now until every listed Glum has finished sequence `seq`"""
        out, started = [], False
        for _ in range(limit):
            out.append(self.tick())
            running = any(self.w.get(g, "seq") == seq for g in ids)
            started |= running
            if started and not running:
                return out
        raise RuntimeError("sequence never finished")


rows = []


def report(label, totals):
    rows.append((label, sum(totals) / len(totals), max(totals), len(totals)))
    print(f"{label:<58} avg {sum(totals)/len(totals):7.1f}   peak {max(totals):5d}   ({len(totals)} ticks)", flush=True)


def main():
    w = World("perf")
    s = w.s
    tr = Tracer(w)
    s.cmd("gamerule max_command_sequence_length 1000000")
    report("no Glums", tr.window(40))
    x, z = 40.5, 40.5
    gid = w.spawn(x, z)
    w.player("p", 150.5, 8.5)
    s.tick(40)
    report("1 Glum, nobody within 48 (frozen)", tr.window(100))
    w.look_at("p", x, z, 6)
    s.tick(120)
    w.tune(drain_1=3600, drain_2=3600, drain_3=3600, drain_4=3600)

    def settle(g, mood=0):
        w.as_glum(g, "function glum:rig/cleanup")
        w.set(g, force=mood, expr=-1)
        s.tick(30)

    def go_to(g, stage):
        w.set(g, force=-1)
        s.cmd(f"execute positioned {x} {Y} {z} run function glum:set_stage {{stage:{stage}}}")
        w.wait_for(lambda: w.get(g, "seq") == 0, 100)

    entity_rows = []
    for stage in (1, 2, 3, 4):
        if stage > 1:
            go_to(gid, stage)
        settle(gid)
        counts = tuple(w.count(f"@e[type=minecraft:{t}]") for t in ("block_display", "interaction", "item_display"))
        entity_rows.append((stage, *counts, int(bool(w.get(gid, "lvl") >= 0))))
        report(f"idle, stage {stage}", tr.window(240))
    for mood, name in ((4, "happy"), (2, "hungry"), (6, "sleeping")):
        settle(gid, mood)
        report(f"{name} loop, stage 4", tr.window(144))
    settle(gid)
    # a player circling him: turning
    totals = []
    for i in range(120):
        if i % 4 == 0:
            w.look_at("p", x, z, 6, from_deg=i * 3)
        totals.append(tr.tick())
    report("idle while a player circles him (turning), stage 4", totals)
    w.look_at("p", x, z, 6)
    w.set(gid, force=-1, hold=0, growth=0, demo=0, fuel=100)
    s.tick(100)
    for stage, label in ((4, "stage 4"), (1, "stage 1")):
        if w.get(gid, "stage") != stage:
            go_to(gid, stage)
            s.tick(90)
        w.set(gid, hold=0, growth=0, fuel=40)
        w.throw("p", x, z, "minecraft:poplar_log", 1)
        report(f"eating (one meal, throw to swallow), {label}", tr.until_idle([gid], 1))
        s.tick(90)
        w.throw("p", x, z, "minecraft:dirt", 1)
        report(f"rejecting an item, {label}", tr.until_idle([gid], 2))
        s.cmd("kill @e[type=minecraft:item]")
        s.tick(60)
    for old in (1, 3):
        go_to(gid, old)
        s.tick(90)
        w.set(gid, hold=0, growth=100000, fuel=100000)
        report(f"stage-up {old} -> {old+1}", tr.until_idle([gid], 3))
        w.set(gid, growth=0)
        s.tick(80)
    w.tune(starve_s=1)
    w.set(gid, hold=0, fuel=0, zero=-1)
    report("stage-down 4 -> 3", tr.until_idle([gid], 4))
    w.tune(starve_s=600)
    w.as_glum(gid, "function glum:rig/remove")
    s.tick(5)

    ids = [w.spawn(28.5 + 6 * i, 52.5) for i in range(5)]
    w.look_at("p", 40.5, 52.5, 12)
    s.tick(60)
    for stage in (1, 4):
        for i, g in enumerate(ids):
            if stage != 1:
                s.cmd(f"execute positioned {28.5 + 6 * i} {Y} 52.5 run function glum:set_stage {{stage:{stage}}}")
        s.tick(100)
        for g in ids:
            settle(g)
        report(f"5 Glums animating at once, idle, stage {stage}", tr.window(240))
        for g in ids:
            w.set(g, force=4, expr=-1)
        s.tick(30)
        report(f"5 Glums animating at once, happy, stage {stage}", tr.window(144))
    for g in ids:
        w.set(g, force=-1, hold=0, fuel=100, growth=0)
    s.tick(60)
    for i in range(5):
        w.throw("p", 28.5 + 6 * i, 52.5, "minecraft:poplar_log", 1)
    report("5 Glums eating at once, stage 4", tr.until_idle(ids, 1))
    s.tick(90)
    for i in range(5):
        s.cmd(f"execute positioned {28.5 + 6 * i} {Y} 52.5 run function glum:set_stage {{stage:4}}")
    report("5 stage-ups at once (worst case), stage 4", tr.until_idle(ids, 3))

    print("\nEntities per Glum, measured")
    print(f"{'stage':<8}{'block_display':>14}{'interaction':>13}{'item_display':>14}{'light block':>13}")
    for stage, blocks, hit, items, light in entity_rows:
        print(f"{stage:<8}{blocks:>14}{hit:>13}{items:>14}{light:>13}")
    print("temporary: 1 item_display during a meal, 4 block_displays during a stage-up")

    # wall-clock indication from the server's own tick timer (headless, this machine)
    for g in ids:
        w.set(g, force=0, expr=-1)
    s.tick(200)
    print("tick query, 5 stage-4 Glums idle:", " | ".join(s.cmd("tick query")[2]))
    s.cmd("execute as @e[type=minecraft:item_display,tag=gl.root] at @s run function glum:rig/remove")
    s.tick(200)
    print("tick query, no Glums:           ", " | ".join(s.cmd("tick query")[2]))
    print(f"\ntracer error lines: {len(tr.errors)}")
    for e in sorted(tr.errors)[:15]:
        print("  ", e)
    s.close()
    return perf_baseline.finish("glum", [(label, avg, peak) for label, avg, peak, _ in rows], sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
