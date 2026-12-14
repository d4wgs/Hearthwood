"""Python wrapper around WorldServer.java."""
import os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "testlib"))
import mc  # noqa: E402

OUT = mc.WORK / "worldtools"


def compile_server():
    OUT.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(mc.JBIN / "javac.exe"), "-nowarn", "-d", str(OUT), "-cp", mc.classpath(), str(HERE / "WorldServer.java")],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-5000:])


class World(mc.Server):
    def __init__(self, saves: Path, name: str, seed=None):
        self.root = OUT / "run"
        self.root.mkdir(parents=True, exist_ok=True)
        self.log = []
        cp = os.pathsep.join([str(OUT), mc.classpath()])
        argfile = self.root / "args.txt"
        argfile.write_text('-cp "%s"\n' % cp.replace("\\", "/"))
        mode = ["new", str(seed)] if seed is not None else ["open"]
        self.p = subprocess.Popen(
            [str(mc.JBIN / "java.exe"), "-Xmx4G", "@" + str(argfile), "WorldServer", str(saves), name, *mode],
            cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1)
        self._until(lambda l: l == "@@READY")

    def blocks(self, x1, y1, z1, x2, y2, z2, axes=None):
        lines = self._req(f"V {x1} {y1} {z1} {x2} {y2} {z2}")
        out = {}
        for line in lines:
            if line.startswith("@@V "):
                _, x, y, z, block, axis = line.split()
                at = (int(x), int(y), int(z))
                out[at] = block
                if axes is not None and axis != "-":
                    axes[at] = axis
        self.log.clear()
        return out

    def ground(self, x1, z1, x2, z2, step=1):
        out = {}
        for line in self._req(f"H {x1} {z1} {x2} {z2} {step}"):
            if line.startswith("@@H "):
                _, x, z, y, block, water, biome, trunk = line.split()
                out[(int(x), int(z))] = (int(y), block, water == "1", biome, trunk == "1")
        return out

    def load(self, x1, z1, x2, z2, timeout=600):
        """forceload in pieces of at most 16x16 chunks and wait until all are loaded"""
        for x in range(x1, x2 + 1, 256):
            for z in range(z1, z2 + 1, 256):
                super().load_area(x, z, min(x + 255, x2), min(z + 255, z2), timeout)

    def join(self, name):
        """add a player where a new player would spawn; returns that position"""
        for line in self._req(f"P {name}"):
            if line.startswith("@@MSG spawn "):
                return tuple(float(v) for v in line.split()[2:5])

    def save_and_close(self):
        self.p.stdin.write("W\n")
        self.p.stdin.flush()
        lines = self._until(lambda l: l.startswith("@@OK") or l.startswith("@@ERR"))
        self.p.wait(120)
        return lines[-1]
