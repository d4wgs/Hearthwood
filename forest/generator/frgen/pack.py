"""Tiny writer: collects datapack files in memory, then writes the folder and the zip."""
import json
import shutil
import textwrap
import zipfile
from pathlib import Path

from . import config as C

NS = C.NAMESPACE


class Pack:
    def __init__(self):
        self.files = {}
        self.objectives = []

    def _put(self, path, text):
        if path in self.files:
            raise ValueError("duplicate file " + path)
        self.files[path] = text

    def fn(self, name, doc, body):
        """body: string or list of strings; doc becomes comment lines at the top."""
        if isinstance(body, list):
            body = "\n".join(body)
        body = textwrap.dedent(body).strip("\n")
        head = "\n".join("# " + line for line in textwrap.dedent(doc).strip().splitlines())
        self._put(f"data/{NS}/function/{name}.mcfunction", head + "\n" + body + "\n")

    def json(self, path, value):
        self._put(path, json.dumps(value, indent=2) + "\n")

    def block_tag(self, name, values):
        self.json(f"data/{NS}/tags/block/{name}.json", {"values": values})

    def hook(self, name, listeners):
        self.json(f"data/{NS}/tags/function/hooks/{name}.json", {"values": [f"{NS}:{x}" for x in listeners]})

    def write(self, root: Path):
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


def rel(x=0, y=0, z=0):
    """relative coordinates, ~ instead of ~0"""
    return " ".join("~" if v == 0 else f"~{v:g}" for v in (x, y, z))


def floats(values):
    return "[" + ",".join(f"{v:.4f}f" for v in values) + "]"


def transformation(translation=(0, 0, 0), left=(0, 0, 0, 1), scale=(1, 1, 1)):
    return ("{translation:%s,left_rotation:%s,scale:%s,right_rotation:[0f,0f,0f,1f]}"
            % (floats(translation), floats(left), floats(scale)))


def block_state(block, **props):
    """26.3 block state NBT uses id/properties (not Name/Properties)."""
    if not props:
        return '{id:"%s"}' % block
    inner = ",".join('%s:"%s"' % kv for kv in props.items())
    return '{id:"%s",properties:{%s}}' % (block, inner)


def text(message, color="white"):
    return json.dumps({"text": message, "color": color})
