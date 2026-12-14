"""Builds every pack and publishes SVMC_Hearthwood.zip + SVMC_Hearthwood_resources.zip as a
GitHub Release of the commit you are on (https://github.com/d4wgs/Hearthwood/releases).

    python combined/release.py                     # tag v<today>, e.g. v2026.12.14 (.2, .3 if taken)
    python combined/release.py v0.3 --notes "Rotten trees, dagger tiers"
    python combined/release.py --draft             # upload as a draft, publish it on GitHub later
    python combined/release.py --no-build          # use the zips already in combined/

The zips stay out of git (.gitignore); a release is where a build is kept. Before anything is
uploaded it checks that the working tree has no changes and that this commit is on GitHub, so the
tag always points at the source the zips were built from. Needs the GitHub CLI, signed in once
with `gh auth login`.
"""
import argparse
import datetime
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = "d4wgs/Hearthwood"
BUILDS = ["forest/generator/build.py", "glum/generator/build.py", "rotcap/generator/build.py",
          "items/build.py", "hearth/generator/build.py", "combined/build.py"]
ASSETS = [HERE / "SVMC_Hearthwood.zip", HERE / "SVMC_Hearthwood_resources.zip"]
INSTALL = """\
## Install

1. Copy `SVMC_Hearthwood.zip` into `<world>/datapacks/`. Remove any other `SVMC_` zips there.
2. Copy `SVMC_Hearthwood_resources.zip` to `<world>/resourcepacks/resources.zip`.
3. Open the world. Stand where you want Glum and run `/function glum:place`, then `/function forest:zone_add {radius:8}`.

Java Edition 26.3. More in [combined/README.md](https://github.com/%s/blob/%s/combined/README.md).
"""


def run(*args, check=True):
    return subprocess.run(args, cwd=ROOT, check=check, capture_output=True, text=True).stdout.strip()


def fail(text):
    sys.exit("release: " + text)


def find_gh():
    gh = shutil.which("gh") or next((str(p) for p in [Path(r"C:\Program Files\GitHub CLI\gh.exe")] if p.exists()), None)
    if not gh:
        fail("the GitHub CLI is missing: winget install GitHub.cli, then gh auth login")
    if subprocess.run([gh, "auth", "status"], capture_output=True).returncode:
        fail("the GitHub CLI is not signed in: run gh auth login")
    return gh


def free_tag(wanted):
    tags = set(run("git", "ls-remote", "--tags", "--refs", "origin").split())
    tags = {t.rsplit("/", 1)[-1] for t in tags if t.startswith("refs/tags/")}
    if wanted:
        if wanted in tags:
            fail(f"tag {wanted} already exists on GitHub")
        return wanted
    base = "v" + datetime.date.today().strftime("%Y.%m.%d")
    tag, n = base, 1
    while tag in tags:
        n += 1
        tag = f"{base}.{n}"
    return tag


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tag", nargs="?", help="release tag; default v<today>")
    ap.add_argument("--notes", default="", help="what changed, shown above the install steps")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()

    gh = find_gh()
    if run("git", "status", "--porcelain"):
        fail("commit or stash your changes first, so the release matches a commit")
    run("git", "fetch", "-q", "origin")
    head = run("git", "rev-parse", "HEAD")
    if run("git", "branch", "-r", "--contains", head) == "":
        fail("this commit is not on GitHub yet: git push")
    tag = free_tag(a.tag)

    if not a.no_build:
        for script in BUILDS:
            print("building", script)
            r = subprocess.run([sys.executable, script], cwd=ROOT)
            if r.returncode:
                fail(f"{script} failed")
    for f in ASSETS:
        if not f.exists():
            fail(f"{f.name} is missing: build it first")

    notes = (a.notes.strip() + "\n\n" if a.notes.strip() else "") + INSTALL % (REPO, tag)
    cmd = [gh, "release", "create", tag, *map(str, ASSETS), "--repo", REPO, "--target", head,
           "--title", f"Hearthwood {tag}", "--notes", notes]
    if a.draft:
        cmd.append("--draft")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode:
        fail("gh release create failed")


if __name__ == "__main__":
    main()
