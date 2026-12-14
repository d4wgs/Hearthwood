"""Python wrapper around Harness.java: boots the real Java 26.3 server engine headlessly.
Shared by every pack's tests (testlib/ is the only copy).

Uses the game jar and Java runtime that the Minecraft launcher already installed. Nothing
from the game is copied into this project and nothing in .minecraft is modified.
Overrides: MC_DIR, MC_JAR, JAVA_BIN (folder with java and javac, Java 25+).
"""
import json, os, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("MC_TEST_DIR", Path(tempfile.gettempdir()) / "svmc_engine"))
APPDATA = Path(os.environ.get("MC_DIR", Path(os.environ["APPDATA"]) / ".minecraft"))


def find_jar():
    if os.environ.get("MC_JAR"):
        return Path(os.environ["MC_JAR"])
    for jar in sorted((APPDATA / "versions").glob("*26.3*/*.jar")):
        try:
            with zipfile.ZipFile(jar) as z:
                if json.loads(z.read("version.json"))["id"] == "26.3":
                    return jar
        except (KeyError, zipfile.BadZipFile):
            pass
    sys.exit("No 26.3 game jar found. Launch 26.3 once, or set MC_JAR.")


def find_java():
    if os.environ.get("JAVA_BIN"):
        return Path(os.environ["JAVA_BIN"])
    roots = [Path(os.environ.get("LOCALAPPDATA", "")) / "Packages/Microsoft.4297127D64EC6_8wekyb3d8bbwe/LocalCache/Local/runtime",
             APPDATA / "runtime"]
    for root in roots:
        for javac in root.glob("java-runtime-epsilon/*/java-runtime-epsilon/bin/javac.exe"):
            return javac.parent
    sys.exit("Java 25 runtime not found. Set JAVA_BIN.")


GAME = find_jar()
JBIN = find_java()


def classpath():
    meta = json.loads((APPDATA / "versions/26.3/26.3.json").read_text())
    libs = []
    for lib in meta["libraries"]:
        art = lib.get("downloads", {}).get("artifact")
        if not art or "natives-" in art["path"]:
            continue
        p = APPDATA / "libraries" / art["path"]
        if p.exists():
            libs.append(str(p))
    return os.pathsep.join([str(GAME), *libs])


def compile_harness():
    out = WORK / "classes"
    out.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(JBIN / "javac.exe"), "-nowarn", "-d", str(out), "-cp", classpath(), str(HERE / "Harness.java")], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-4000:])


class Server:
    def __init__(self, datapack=None, name="run"):
        self.root = WORK / name
        if self.root.exists():
            shutil.rmtree(self.root)
        packs = self.root / "universe/w/datapacks"
        packs.mkdir(parents=True)
        if datapack:
            shutil.copy(datapack, packs / Path(datapack).name)
        self.log = []
        cp = os.pathsep.join([str(WORK / "classes"), classpath()])
        argfile = self.root / "args.txt"
        argfile.write_text('-cp "%s"\n' % cp.replace("\\", "/"))
        self.p = subprocess.Popen(
            [str(JBIN / "java.exe"), "-Xmx2G", "@" + str(argfile), "Harness", str(self.root / "universe")],
            cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1)
        self._until(lambda l: l == "@@READY")

    def _until(self, done):
        collected = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("server died:\n" + "\n".join(self.log[-60:]))
            line = line.rstrip("\n")
            if " [main/INFO]: " in line and ("[+]" in line or "====" in line or "required tests" in line):
                continue
            self.log.append(line)
            collected.append(line)
            if done(line):
                return collected

    def _req(self, text):
        self.p.stdin.write(text + "\n")
        self.p.stdin.flush()
        lines = self._until(lambda l: l.startswith("@@OK") or l.startswith("@@ERR"))
        if lines[-1].startswith("@@ERR"):
            raise RuntimeError("\n".join(lines[-30:]))
        return lines

    def cmd(self, command):
        """returns (success, result, messages)"""
        lines = self._req("C " + command)
        msgs = [l[6:] for l in lines if l.startswith("@@MSG ")]
        parts = lines[-1].split()
        if len(parts) < 3:
            return (False, 0, msgs)
        return (parts[1] == "1", int(parts[2]), msgs)

    def ok(self, command):
        r = self.cmd(command)
        if not r[0]:
            raise RuntimeError(f"command failed: {command} -> {r[2]}")
        return r[1]

    def test(self, condition):
        """True if `execute <condition>` passes"""
        return self.cmd("execute " + condition)[0]

    def tick(self, n=1):
        self._req(f"T {n}")

    def player(self, name):
        self._req("P " + name)

    def brk(self, name, x, y, z):
        return self._req(f"B {name} {x} {y} {z}")[-1].endswith("true")

    def progress(self, name, x, y, z):
        """fraction of the block the player mines per tick (the engine's own calculation)"""
        return float(self._req(f"S {name} {x} {y} {z}")[-1].split()[1])

    def sneak(self, name, on):
        self._req(f"K {name} {int(on)}")

    def use(self, name, x, y, z):
        """right-click the top face of a block with the held item"""
        return self._req(f"U {name} {x} {y} {z}")[-1].endswith("true")

    def attack(self, name, tag):
        """the player swings at the nearest entity with that tag (real ServerPlayer.attack)"""
        return self._req(f"A {name} {tag}")[-1].endswith("true")

    def interact(self, name, tag):
        """right-click the nearest entity with this tag, as a client would; returns (consumed, open menu)"""
        parts = self._req(f"I {name} {tag}")[-1].split()
        return parts[1] == "true", parts[2]

    def use_air(self, name):
        """right-click the air with the held item; returns (consumed, still using it)"""
        parts = self._req(f"R {name}")[-1].split()
        return parts[1] == "true", parts[2] == "true"

    def menu(self, name):
        """the menu the player has open: 'inventory' when none"""
        return self._req(f"M {name}")[-1].split()[1]

    def close_menu(self, name):
        self._req(f"X {name}")

    def toss(self, name, whole_stack=True):
        """the player drops the held item with Q"""
        self._req(f"D {name} {int(whole_stack)}")

    def light(self, x, y, z):
        a = self._req(f"L {x} {y} {z}")[-1].split()
        return int(a[1]), int(a[2])

    def load_area(self, x1, z1, x2, z2, timeout=120):
        """forceload an area and wait until every chunk in it ticks entities"""
        self.cmd(f"forceload add {x1} {z1} {x2} {z2}")
        pts = [(x, z) for x in list(range(x1, x2, 16)) + [x2] for z in list(range(z1, z2, 16)) + [z2]]
        end = time.time() + timeout
        while time.time() < end:
            self.tick(1)
            if all(self.test(f"if loaded {x} 0 {z}") for x, z in pts):
                self.tick(5)
                return
            time.sleep(0.05)
        raise RuntimeError("area never loaded")

    def close(self):
        try:
            self.p.stdin.write("Q\n")
            self.p.stdin.flush()
            self.p.wait(30)
        except Exception:
            self.p.kill()
