"""Parse every function of the built packs with mecha using its 26.3 command tree.

    pip install mecha        (tested with 0.107.0)
    python testlib/lint_mecha.py                         every built pack (<pack>/build/SVMC_*)
    python testlib/lint_mecha.py forest/build/SVMC_Forest1   only these folders

Build the packs first: the build/ folders are generated and not kept.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from beet import Function, run_beet
from mecha import Mecha

ROOT = Path(__file__).resolve().parents[1]
PACKS = [Path(a).resolve() for a in sys.argv[1:]] or sorted(ROOT.glob("*/build/SVMC_*"))


def main():
    errors = []
    count = 0
    with run_beet({"minecraft": "26.3"}) as ctx:
        mc = ctx.inject(Mecha)
        # negative control: the linter must reject a broken command, or a clean run means nothing
        try:
            mc.parse(Function("execute if block ~ ~ run say broken\n"))
            sys.exit("mecha accepted a broken command; lint result would be meaningless")
        except SystemExit:
            raise
        except Exception:
            pass
        if not PACKS:
            sys.exit("no built pack found: run the pack's generator first")
        for pack in PACKS:
            for path in sorted(pack.glob("data/*/function/**/*.mcfunction")):
                count += 1
                try:
                    mc.parse(Function(path.read_text(encoding="utf-8")))
                except Exception as exc:  # mecha raises its own diagnostic types
                    errors.append(f"{path.relative_to(ROOT)}: {exc}")
    for e in errors[:40]:
        print(e)
    print(f"mecha: {count} functions in {len(PACKS)} packs parsed, {len(errors)} with errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
