"""Count the commands the pack really executes per tick, using the engine's /debug function.

    python forest/tests/engine/perf.py [--save | --check]
Scheduled loops are cleared and invoked by hand so their commands are traced too.
--save writes the averages to testlib/perf_baseline.json, --check fails when one got worse
(see testlib/perf_baseline.py and PERFORMANCE.md).
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402
import perf_baseline  # noqa: E402
import test_logic as t  # noqa: E402

ROWS = []


class Tracer:
    def __init__(self, w):
        self.w = w
        self.errors = set()

    def run(self, function):
        """run one function under the tracer; counts every [C] line, nested functions included"""
        messages = " ".join(self.w.s.cmd(f"debug function {function}")[2])
        name = re.search(r"output file (\S+\.txt)", messages)
        assert name, messages
        trace = next((self.w.s.root / "debug").rglob(name.group(1)))
        self.last = trace.read_text(encoding="utf-8", errors="replace")
        trace.unlink()
        self.errors.update(line.strip()[:200] for line in self.last.splitlines() if line.lstrip().startswith("[E]"))
        return sum(1 for line in self.last.splitlines() if line.lstrip().startswith("[C]"))

    def tick_cost(self, ticks=40):
        """per game tick: tick function + the two loops at their real cadence"""
        w = self.w
        totals = []
        for i in range(ticks):
            n = self.run("forest:tick")
            if w.entities("@e[type=minecraft:marker,tag=fr.anim]"):
                n += self.run("forest:anim/loop")
            if i % 5 == 0:
                n += self.run("forest:regrow/loop")
            w.s.cmd("schedule clear forest:regrow/loop")
            w.s.cmd("schedule clear forest:anim/loop")
            w.s.cmd("data modify storage forest:config installed set value 0b")
            w.s.tick(1)
            w.s.cmd("data modify storage forest:config installed set value 1b")
            totals.append(n)
        return totals


def report(label, totals):
    ROWS.append((label, sum(totals) / len(totals), max(totals)))
    print(f"{label:<62} avg {sum(totals)/len(totals):8.1f}   peak {max(totals):6d}")


def main():
    mc.compile_harness()
    w = t.World("perf")
    tr = Tracer(w)
    s = w.s
    s.cmd("schedule clear forest:regrow/loop")
    s.cmd("schedule clear forest:anim/loop")
    report("idle, no players", tr.tick_cost(20))
    w.player("p")
    x, z = w.tree("minecraft:orange_poplar")
    s.cmd(f"fillbiome {x-16} {t.Y-8} {z-16} {x+16} {t.Y+12} {z+16} minecraft:plains")
    s.cmd(f"tp p {x+3.5} {t.Y} {z+0.5} 0 0")
    report("idle, 1 player outside the biome", tr.tick_cost(20))
    s.cmd(f"fillbiome {x-16} {t.Y-8} {z-16} {x+16} {t.Y+12} {z+16} minecraft:dappled_forest")
    s.cmd(f"tp p {x+8.5} {t.Y+30} {z+0.5} 0 -90")
    report("1 player in the biome, looking at open sky (longest ray)", tr.tick_cost(20))
    assert w.aim_any("p", x, z)
    logs = w.score("p", "fr.n")
    report(f"1 player aiming at the base of a {logs}-log poplar", tr.tick_cost(40))
    w.s.brk("p", x, t.Y, z)
    s.tick(2)
    w.park("p")
    report("1 tree toppling", tr.tick_cost(40))
    w.clean()

    if True:
        w.player("q")
        spots = []
        for _ in range(10):
            a, b = w.tree()
            assert w.aim_any("q", a, b)
            w.fell("q", a, b)
            w.park("q")
            spots.append((a, b))
        s.tick(5)
        for _ in range(60):
            if w.entities("@e[type=minecraft:marker,tag=fr.anim]") == 0:
                break
            s.cmd("function forest:anim/loop")
            s.tick(1)
        cx = sum(a for a, _ in spots) // 10
        cz = sum(b for _, b in spots) // 10
        s.cmd(f"tp q {cx} {t.Y+40} {cz} 0 -90")
        s.cmd("kick p")
        w.tune(near_range=256)
        s.cmd("schedule clear forest:regrow/loop")
        report("10 stumps waiting (nothing due)", tr.tick_cost(40))
        w.tune(scatter=6)
        w.demo(1)
        s.cmd("schedule clear forest:regrow/loop")
        s.cmd("schedule clear forest:anim/loop")
        totals = tr.tick_cost(240)
        left = w.entities("@e[type=minecraft:marker,tag=fr.tree]")
        report(f"10 trees regrowing at once (demo), 240 ticks, {left} left", totals)
        print("  ten most expensive ticks:", sorted(totals)[-10:])

    print(f"distinct command errors seen in traces: {len(tr.errors)}")
    for line in sorted(tr.errors)[:20]:
        print("  ", line)
    s.close()
    return perf_baseline.finish("forest", ROWS, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
