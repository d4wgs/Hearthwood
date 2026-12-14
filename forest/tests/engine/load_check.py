"""Load the built pack in the real engine and report every load error."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def run():
    mc.compile_harness()
    s = mc.Server(datapack=ROOT / "SVMC_Forest1.zip", name="load")
    errors = []
    for i, line in enumerate(s.log):
        if "/ERROR]" in line or ("/WARN]" in line and "forest" in line) or "Whilst parsing" in line:
            errors.append(line[:600])
    loaded = s.cmd("datapack list enabled")[2]
    s.close()
    print(loaded[0][:200])
    for e in errors:
        print(e)
    print(f"{len(errors)} load error lines")
    return not errors and "SVMC_Forest1" in loaded[0]


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
