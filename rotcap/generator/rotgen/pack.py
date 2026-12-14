"""Collects a pack's files in memory, then writes the zip."""
import json
import textwrap
import zipfile


class Pack:
    def __init__(self):
        self.files = {}

    def file(self, path, data):
        if path in self.files:
            raise ValueError("duplicate file " + path)
        self.files[path] = data.encode("utf-8") if isinstance(data, str) else data

    def json(self, path, value):
        self.file(path, json.dumps(value, indent=1) + "\n")

    def fn(self, name, doc, body):
        """body: string or list of strings; doc becomes comment lines at the top"""
        if isinstance(body, list):
            body = "\n".join(body)
        body = textwrap.dedent(body).strip("\n")
        head = "".join("# " + line + "\n" for line in textwrap.dedent(doc).strip().splitlines())
        self.file(f"data/rotcap/function/{name}.mcfunction", head + body + "\n")

    def write(self, path):
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name in sorted(self.files):
                info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, self.files[name])
        return path
