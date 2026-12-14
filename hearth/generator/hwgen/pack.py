"""Collects datapack files in memory, then writes the folder and the zip. Plus small helpers."""
import json
import shutil
import textwrap
import zipfile

NS = "hearth"
PACK_NAME = "SVMC_Hearth1"
PACK_FORMAT = 121                 # Java 26.3
DESCRIPTION = "SVMC Hearth 1 - quests, NPCs and buildings for Hearthwood"


class Pack:
    def __init__(self):
        self.files = {}

    def _put(self, path, text):
        if path in self.files:
            raise ValueError("duplicate file " + path)
        self.files[path] = text

    def fn(self, name, doc, body):
        """body: string or list of strings; doc becomes comment lines at the top"""
        if isinstance(body, list):
            body = "\n".join(body)
        body = textwrap.dedent(body).strip("\n")
        head = "".join("# " + line + "\n" for line in textwrap.dedent(doc).strip().splitlines())
        self._put(f"data/{NS}/function/{name}.mcfunction", head + body + "\n")

    def json(self, path, value):
        self._put(path, json.dumps(value, indent=1, ensure_ascii=False) + "\n")

    def tag(self, kind, name, values, ns=NS):
        """a tag; function tags are the open ends other packs add to"""
        self.json(f"data/{ns}/tags/{kind}/{name}.json", {"values": values})

    def tree(self, name, score, branches, doc):
        """Run the branch whose value equals `score` with few checks. branches: sorted (int, command)."""
        if len(branches) <= 4:
            return [f"execute if score {score} matches {v} run return run {cmd}" for v, cmd in branches]
        half = len(branches) // 2
        lines = []
        for tag, part in (("a", branches[:half]), ("b", branches[half:])):
            lo, hi = part[0][0], part[-1][0]
            sub = f"{name}_{tag}"
            self.fn(sub, doc, self.tree(sub, score, part, doc))
            lines.append(f"execute if score {score} matches {lo}..{hi} run return run function {NS}:{sub}")
        return lines

    def write(self, root):
        out = root / "build" / PACK_NAME
        if out.exists():
            shutil.rmtree(out)
        for path, text in self.files.items():
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        zpath = root / f"{PACK_NAME}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(self.files):
                info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, self.files[path])
        return out, zpath


def text(message, color="white", **extra):
    """a text component as JSON (also valid SNBT)"""
    return json.dumps(dict({"text": message, "color": color}, **extra), ensure_ascii=False)


def quoted(s):
    """a double-quoted SNBT string"""
    return json.dumps(s, ensure_ascii=False)


def say(*parts):
    """tellraw @s of (text, colour) pairs; a part may also be a dict component"""
    comps = [p if isinstance(p, dict) else {"text": p[0], "color": p[1]} for p in parts]
    return "tellraw @s " + json.dumps({"text": "", "extra": comps}, ensure_ascii=False)
