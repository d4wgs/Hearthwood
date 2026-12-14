"""Compile and run a Java tool in this folder against the installed 26.3 game jar.

    python tools/world/run_java.py FindSeed 1 5000 200
"""
import os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "testlib"))
import mc  # noqa: E402

out = mc.WORK / "worldtools"
out.mkdir(parents=True, exist_ok=True)
name = sys.argv[1]
r = subprocess.run([str(mc.JBIN / "javac.exe"), "-nowarn", "-d", str(out), "-cp", mc.classpath(), str(HERE / f"{name}.java")],
                   capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stderr[-4000:])
cp = os.pathsep.join([str(out), mc.classpath()])
argfile = out / f"{name}.args"
argfile.write_text('-cp "%s"\n' % cp.replace("\\", "/"))
run = out / "cwd"
run.mkdir(exist_ok=True)
sys.exit(subprocess.run([str(mc.JBIN / "java.exe"), "-Xmx3G", "@" + str(argfile), name, *sys.argv[2:]], cwd=run).returncode)
