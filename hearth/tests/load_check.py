"""Load the combined pack (with Hearth) in the real engine and report every load error.

    python combined/build.py
    python hearth/tests/load_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "testlib"))
import mc  # noqa: E402


def run(pack=ROOT / "combined" / "SVMC_Hearthwood.zip"):
    mc.compile_harness()
    s = mc.Server(datapack=pack, name="hearth_load")
    errors = [line[:800] for line in s.log
              if "/ERROR]" in line or "Whilst parsing" in line or ("/WARN]" in line and "hearth" in line)]
    loaded = s.cmd("datapack list enabled")[2]
    probe = s.cmd("function hearth:help")
    s.close()
    print(loaded[0][:200])
    for e in errors:
        print(e)
    print(f"{len(errors)} load error lines; hearth:help -> {probe[0]}")
    return not errors and pack.stem in loaded[0]


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
