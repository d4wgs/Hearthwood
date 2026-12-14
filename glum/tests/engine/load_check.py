"""Load the built pack in the real 26.3 engine and report every load error.

    python glum/tests/engine/load_check.py [extra pack zip ...]
"""
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "testlib"))   # the shared harness
import mc  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def run(extra=()):
    mc.compile_harness()
    s = mc.Server(datapack=ROOT / "SVMC_Glum1.zip", name="load")
    if extra:
        for pack in extra:
            shutil.copy(pack, s.root / "universe/w/datapacks" / Path(pack).name)
        s.cmd("reload")
        s.tick(20)
        for pack in extra:
            s.cmd(f'datapack enable "file/{Path(pack).name}"')
        s.tick(60)
    errors = [line[:900] for line in s.log
              if "/ERROR]" in line or ("/WARN]" in line and ("glum" in line or "forest" in line)) or "Whilst parsing" in line
              or "Failed to load function" in line]
    loaded = s.cmd("datapack list enabled")[2]
    ran = s.cmd("scoreboard players get #ver gl.cfg")[0]
    s.close()
    print(loaded[0][:200])
    for e in errors[:30]:
        print(e)
    print(f"{len(errors)} load error lines, load function ran: {ran}")
    return not errors and ran and "SVMC_Glum1" in loaded[0] and all(Path(p).name[:-4] in loaded[0] for p in extra)


if __name__ == "__main__":
    sys.exit(0 if run(sys.argv[1:]) else 1)
