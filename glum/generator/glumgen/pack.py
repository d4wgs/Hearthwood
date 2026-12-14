"""Collects datapack files in memory, then writes the folder and the zip. Plus small helpers."""
import json
import shutil
import textwrap
import zipfile

from . import config as C

NS = C.NAMESPACE
ROOT_SEL = "type=minecraft:item_display,tag=gl.root"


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
        self._put(path, json.dumps(value, indent=1) + "\n")

    def tree(self, name, score, branches, doc):
        """Run the branch whose value equals `score` using as few checks as possible.
        branches: sorted list of (int value, command)."""
        if len(branches) <= 4:
            return [f"execute if score {score} matches {v} run {cmd}" for v, cmd in branches]
        half = len(branches) // 2
        lines = []
        for tag, part in (("a", branches[:half]), ("b", branches[half:])):
            lo, hi = part[0][0], part[-1][0]
            sub = f"{name}_{tag}"
            self.fn(sub, doc, self.tree(sub, score, part, doc))
            lines.append(f"execute if score {score} matches {lo}..{hi} run function {NS}:{sub}")
        return lines

    def write(self, root):
        out = root / "build" / C.PACK_NAME
        if out.exists():
            shutil.rmtree(out)
        for path, text in self.files.items():
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        zpath = root / f"{C.PACK_NAME}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(self.files):
                info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, self.files[path])
        return out, zpath


def num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def floats(values):
    return "[" + ",".join(num(v) + "f" for v in values) + "]"


def text(message, color="white"):
    return json.dumps({"text": message, "color": color})


def score(name, objective="gl.cfg"):
    return '{score:{name:"%s",objective:"%s"}}' % (name, objective)
