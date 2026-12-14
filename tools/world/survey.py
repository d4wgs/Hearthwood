import shutil, sys
from pathlib import Path
import server

seed, cx, cz = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
server.compile_server()
saves = server.OUT / "survey"
if saves.exists():
    shutil.rmtree(saves)
(saves / "s" / "datapacks").mkdir(parents=True)
shutil.copy(Path(__file__).resolve().parents[2] / "forest" / "SVMC_Forest1.zip", saves / "s" / "datapacks")
w = server.World(saves, "s", seed)
R = 160
w.load(cx - R, cz - R, cx + R - 1, cz + R - 1)
g = w.ground(cx - R, cz - R, cx + R - 1, cz + R - 1, 4)
dappled = sum(v[3] == "dappled_forest" for v in g.values()) / len(g)
water = sum(v[2] for v in g.values()) / len(g)
print(f"area {2*R}x{2*R}: dappled {dappled:.1%}, water {water:.1%}, heights {min(v[0] for v in g.values())}..{max(v[0] for v in g.values())}")
best = []
for ox in range(cx - 112, cx + 113, 8):
    for oz in range(cz - 112, cz + 113, 8):
        disc = [g[(x, z)] for x in range(ox - 28, ox + 29, 4) for z in range(oz - 28, oz + 29, 4)
                if (x, z) in g and (x - ox) ** 2 + (z - oz) ** 2 <= 28 ** 2]
        ys = [v[0] for v in disc]
        if any(v[2] for v in disc) or any(v[3] != "dappled_forest" for v in disc):
            continue
        around = [g[(x, z)] for x in range(ox - 48, ox + 49, 8) for z in range(oz - 48, oz + 49, 8) if (x, z) in g]
        score = (max(ys) - min(ys)) + 20 * sum(v[2] for v in around) / len(around)
        best.append((score, ox, oz, min(ys), max(ys)))
for b in sorted(best)[:5]:
    print("spot score %.1f centre %d %d ground %d..%d" % b)
w.close()
