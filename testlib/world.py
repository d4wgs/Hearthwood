"""A flat test world with Glum's pack loaded, shared by the Glum, Hearth, Rotcap and film tests.
Other tests point ROOT at a staging folder that holds the zip they want under the name
SVMC_Glum1.zip."""
import math
import re
import time
from pathlib import Path

import mc

ROOT = Path(__file__).resolve().parents[1] / "glum"
Y = 4                       # first air block above the test floor
ROOT_SEL = "type=minecraft:item_display,tag=gl.root"


class World:
    def __init__(self, name="logic"):
        mc.compile_harness()
        self.s = mc.Server(datapack=ROOT / "SVMC_Glum1.zip", name=name)
        s = self.s
        s.cmd("difficulty peaceful")
        self.floor(0, 0, 160, 96)
        s.tick(5)
        self.slot = 0

    def floor(self, x1, z1, x2, z2):
        s = self.s
        s.load_area(x1 - 16, z1 - 16, x2 + 15, z2 + 15)
        for x in range(x1 - 16, x2 + 16, 16):
            for z in range(z1 - 16, z2 + 16, 16):
                s.cmd(f"fill {x} {Y} {z} {x+15} {Y+12} {z+15} minecraft:air")
                s.cmd(f"fill {x} {Y-1} {z} {x+15} {Y-1} {z+15} minecraft:grass_block")

    # ---------- players
    def player(self, name, x=0.5, z=0.5, yaw=0.0, mode="survival"):
        self.s.player(name)
        self.s.cmd(f"gamemode {mode} {name}")
        self.s.cmd(f"attribute {name} minecraft:gravity base set 0")
        self.tp(name, x, z, yaw)

    def tp(self, name, x, z, yaw=0.0, pitch=0.0):
        self.s.cmd(f"tp {name} {x} {Y} {z} {yaw:.2f} {pitch:.2f}")

    def look_at(self, name, x, z, distance, from_deg=0, pitch=0.0):
        """stand `distance` away from (x, z), looking at it"""
        a = math.radians(from_deg)
        px, pz = x - math.sin(a) * distance, z + math.cos(a) * distance
        yaw = math.degrees(math.atan2(-(x - px), z - pz))
        self.tp(name, round(px, 3), round(pz, 3), yaw, pitch)

    def hold(self, name, item, count=1):
        if item is None:
            self.s.cmd(f"item replace entity {name} weapon.mainhand with minecraft:air")
        else:
            self.s.cmd(f"item replace entity {name} weapon.mainhand with {item} {count}")

    def uuid(self, name):
        return re.findall(r"\[I; ?([-\d, ]+)\]", self.s.cmd(f"data get entity {name} UUID")[2][0])[0].replace(" ", "")

    def throw(self, name, x, z, item, count=1, y=Y + 0.1):
        """put a freshly player-thrown item at a spot (same data a Q-toss leaves)"""
        ok = self.s.cmd(f'summon minecraft:item {x} {y} {z} {{Item:{{id:"{item}",count:{count}}},PickupDelay:40,'
                        f'Thrower:[I;{self.uuid(name)}],Tags:["t.item"],Motion:[0d,0d,0d]}}')
        assert ok[0], ok

    # ---------- glums
    def spawn(self, x, z, yaw=0.0):
        """what /function glum:place does for a player standing here looking `yaw`"""
        self.s.cmd(f"execute positioned {x} {Y} {z} rotated {yaw} 0 run function glum:rig/spawn")
        self.s.tick(2)
        return self.score(f"@e[{ROOT_SEL},limit=1,sort=nearest,x={x},y={Y},z={z}]", "gl.id")

    def g(self, gid):
        return f"@e[{ROOT_SEL},scores={{gl.id={gid}}},limit=1]"

    def get(self, gid, objective):
        return self.score(self.g(gid), f"gl.{objective}")

    def set(self, gid, **values):
        for k, v in values.items():
            r = self.s.cmd(f"scoreboard players set {self.g(gid)} gl.{k} {v}")
            assert r[0], (k, r)

    def as_glum(self, gid, command):
        return self.s.cmd(f"execute as {self.g(gid)} at @s run {command}")

    def score(self, who, objective):
        ok, v, _ = self.s.cmd(f"scoreboard players get {who} {objective}")
        return v if ok else None

    def count(self, selector):
        ok, n, _ = self.s.cmd(f"execute if entity {selector}")
        return n if ok else 0

    def passengers(self, gid):
        self.s.cmd("tag @e remove t.p")
        self.as_glum(gid, "execute on passengers run tag @s add t.p")
        return (self.count("@e[tag=t.p,tag=gl.part,type=minecraft:item_display]"), self.count("@e[tag=t.p,type=minecraft:interaction]"))

    def data(self, selector, path):
        ok, _, msgs = self.s.cmd(f"data get entity {selector} {path}")
        return msgs[0].split("data: ", 1)[1] if ok else None

    def tune(self, **values):
        for k, v in values.items():
            self.s.cmd(f'function glum:tune {{key:"{k}",value:{v}}}')

    def wait_for(self, condition, limit=400, step=1):
        """tick until condition() is true; returns ticks waited or None"""
        for t in range(0, limit, step):
            if condition():
                return t
            self.s.tick(step)
        return None

    def now(self):
        return self.s.cmd("time query gametime")[1]

    def unload(self, x, z, radius=32):
        self.s.cmd(f"forceload remove {x-radius} {z-radius} {x+radius} {z+radius}")
        for _ in range(60):
            self.s.tick(20)
            if not self.s.test(f"if loaded {x} {Y} {z}"):
                return True
            time.sleep(0.05)
        return False

    def clean(self):
        self.s.cmd("execute as @e[type=minecraft:item_display,tag=gl.root] at @s run function glum:rig/remove")
        self.s.cmd("kill @e[type=minecraft:item]")
        self.s.cmd("kill @e[tag=gl.prop]")
