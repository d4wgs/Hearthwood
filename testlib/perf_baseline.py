"""Shared by the Forest and Glum perf scripts: save a command-count baseline, or check against it.

    python forest/tests/engine/perf.py --save          write this run into testlib/perf_baseline.json
    python forest/tests/engine/perf.py --check         fail if a scenario's AVERAGE got worse
    python glum/tests/engine/perf.py --save / --check        same for Glum

A scenario regressed when its average is more than TOLERANCE times the baseline plus SLACK
commands (SLACK keeps tiny numbers such as "idle, no players" from tripping on one extra
command). Peaks are printed but never fail the check: they depend on which tick a random
event lands on. Scenarios are matched by label with digits replaced, because a label carries
the size of the random tree it happened to use.

Commands per tick are not milliseconds; see PERFORMANCE.md.
"""
import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parent / "perf_baseline.json"
TOLERANCE = 1.25
SLACK = 3


def key(label):
    return re.sub(r"\d+", "N", label)


def load():
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def finish(pack, rows, argv):
    """rows: (label, average, peak). Returns the process exit code."""
    rows = [(key(l), l, a, p) for l, a, p in rows]
    if "--save" in argv:
        data = load()
        data[pack] = {k: {"label": l, "avg": round(a, 1), "peak": p} for k, l, a, p in rows}
        FILE.write_text(json.dumps(data, indent=1), encoding="utf-8")
        print(f"\nsaved {len(rows)} {pack} scenarios to {FILE}")
        return 0
    if "--check" not in argv:
        return 0
    base = load().get(pack)
    if not base:
        print(f"\nno {pack} baseline in {FILE}: run with --save first")
        return 2
    print(f"\n{pack} against baseline (average may rise {int((TOLERANCE - 1) * 100)}% + {SLACK} commands):")
    bad = 0
    for k, label, avg, peak in rows:
        old = base.get(k)
        if not old:
            print(f"  new      {label}  avg {avg:.1f}")
            continue
        limit = old["avg"] * TOLERANCE + SLACK
        verdict = "ok" if avg <= limit else "WORSE"
        bad += avg > limit
        print(f"  {verdict:<8} {label:<58} {old['avg']:7.1f} -> {avg:7.1f}   (peak {old['peak']} -> {peak})")
    for k, old in base.items():
        if k not in {r[0] for r in rows}:
            print(f"  missing  {old['label']}")
    print(f"{bad} scenario(s) worse than the baseline" if bad else "no regression")
    return 1 if bad else 0
