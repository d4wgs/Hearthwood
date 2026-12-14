"""Copies the combined datapack and resource pack into a world once the game has closed it.

    python combined/install_when_closed.py "<world folder>" [minutes to wait]

The files being replaced are saved to combined/backup/ first, named after the world
("<world> - <file> replaced <time>.zip"). A file that is already identical to the new one is
not backed up. Move old backups to ../ForestClearing_archive/install_backups/ now and then.

A zip from the pack's earlier name (OLD_NAMES) is saved to combined/backup/ and removed from the
world's datapacks folder: left there it would run beside the new one and everything would happen
twice. The game enables the new zip by itself (checked on a copy of a played world).
"""
import filecmp
import msvcrt
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACK = HERE / "SVMC_Hearthwood.zip"
RESOURCES = HERE / "SVMC_Hearthwood_resources.zip"
OLD_NAMES = ["SVMC_ForestGlumSnuffer1.zip"]


def is_open(world):
    """the game holds a lock on session.lock while a world is loaded"""
    try:
        with open(world / "session.lock", "r+b") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def backup(path, world, stamp):
    (HERE / "backup").mkdir(exist_ok=True)
    shutil.copy2(path, HERE / "backup" / f"{world.name} - {path.stem} replaced {stamp}.zip")


def main():
    if "--custom" in sys.argv:                  # the old prototype flag: there is only one build now
        sys.argv.remove("--custom")
    world = Path(sys.argv[1]).resolve()
    if not (world / "level.dat").exists():
        sys.exit(f"{world} is not a world folder")
    end = time.time() + 60 * (float(sys.argv[2]) if len(sys.argv) > 2 else 0)
    while is_open(world):
        if time.time() >= end:
            sys.exit("the world is still open in the game; nothing was changed")
        time.sleep(2)
    stamp = time.strftime("%Y-%m-%d %H%M%S")
    for source, target in ((PACK, world / "datapacks" / PACK.name), (RESOURCES, world / "resourcepacks" / "resources.zip")):
        if target.exists() and not filecmp.cmp(source, target, shallow=False):
            backup(target, world, stamp)
        target.parent.mkdir(exist_ok=True)
        shutil.copy(source, target)
        if not filecmp.cmp(source, target, shallow=False):
            sys.exit(f"{target} did not copy correctly")
    for name in OLD_NAMES:
        old = world / "datapacks" / name
        if old.exists() and old.name != PACK.name:
            backup(old, world, stamp)
            old.unlink()
            print(f"removed the old {name} (a copy is in combined/backup/)")
    print(f'installed into "{world.name}" at {time.strftime("%H:%M:%S")}; open the world again to use it')


if __name__ == "__main__":
    main()
