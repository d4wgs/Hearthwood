"""What a quest, an NPC and a building are made of. content.py fills these in.

Rules:
- Keys are lower case letters, digits and _ (they become objective, function and advancement names).
- A quest is a list of steps done in order. Each step is one Goal. When the last step is done
  the quest is handed in: at once if it has no giver, or by talking to the giver.
- A quest with a giver is offered in that NPC's dialog once its `requires` are done. A quest
  without one starts by itself as soon as its `requires` are done.
- A repeatable quest goes back to "not started" when handed in, so it can be taken again.
  Other quests may not require a repeatable one.
- Building levels share one footprint; level 2+ is an upgrade placed over the level before.
"""
import re
from dataclasses import dataclass

KEY = re.compile(r"^[a-z][a-z0-9_]{0,15}$")

# step kinds -----------------------------------------------------------------------------
#   feed   items fed to Glum (what: item id or list of ids; None = any food)     event
#   fell   poplar trees felled (forest pack)                                     event
#   kill   Rotcaps killed by the player (the husk-kill statistic)                once a second
#   stat   any statistic criterion, e.g. "minecraft.mined:minecraft.poplar_log"  once a second
#   stage  the nearest Glum is at least this stage (what: 1..4)                  once a second
#   talk   talk to an NPC (what: NPC key)                                        event
#   build  build or upgrade a building to `level` (what: building key)          event
#   have   carry items (what: item id); take=True removes them when done       once a second
#   event  a named event another pack fires (what: name)                        event
#          /function hearth:event {name:"<what>",amount:1}  as the player
KINDS = {"feed", "fell", "kill", "stat", "stage", "talk", "build", "have", "event"}
POLLED = {"kill", "stat", "stage", "have"}
KILL_STAT = "minecraft.killed:minecraft.husk"       # Rotcaps are husks underneath; the forest removes other husks


@dataclass
class Goal:
    kind: str
    count: int = 1
    what: object = None
    text: str = ""
    take: bool = False
    level: int = 1

    @property
    def stat(self):
        if self.kind == "kill":
            return KILL_STAT
        return self.what if self.kind == "stat" else None


@dataclass
class Reward:
    kind: str            # item | xp | blueprint | run
    what: str = ""       # item: id (components allowed); blueprint: building key; run: function id
    count: int = 1       # item: count; xp: points; blueprint: level

    def describe(self, buildings):
        if self.kind == "item":
            name = self.what.split("[")[0].split(":")[-1].replace("_", " ")
            return f"{self.count} {name}"
        if self.kind == "xp":
            return f"{self.count} experience"
        if self.kind == "blueprint":
            b = buildings[self.what]
            return f"Blueprint: {b.name}" + (f" (level {self.count})" if self.count > 1 else "")
        return ""


@dataclass
class Quest:
    key: str
    title: str
    summary: str
    steps: list
    requires: tuple = ()
    giver: str = None
    rewards: tuple = ()
    icon: str = "minecraft:paper"
    repeatable: bool = False
    frame: str = "task"          # task | goal | challenge: the advancement's frame
    number: int = 0              # filled in by validate()


@dataclass
class Npc:
    key: str
    name: str
    role: str
    skin: str                    # a player skin texture, e.g. "entity/player/wide/noor" (vanilla) or one from a resource pack
    color: str
    greetings: tuple
    idle: str
    offset: tuple = (5, 3)       # where `setup` puts them, blocks from Glum (x, z), when `at` is not set
    at: tuple = None             # a fixed block (x, y, z) in the world: they are kept standing there, facing Glum
    number: int = 0


@dataclass
class Producer:
    """a container in the building that slowly fills with an item"""
    at: tuple                    # (column, row, layer) of the container block, as in the layers
    item: str
    count: int = 1
    every: int = 120             # seconds (scaled by the runtime key produce_pct)


@dataclass
class Level:
    layers: list                 # bottom first; layer 0 replaces the ground, layer 1 stands on it
    cost: tuple = ()             # (item id, count) pairs, paid in survival
    produce: Producer = None


@dataclass
class Building:
    key: str
    name: str
    summary: str
    legend: dict                 # char -> block state; "{front}" etc. turn with the building. " " = leave as is
    levels: list
    zone: int = 0                # forest clearing radius around it (no trees regrow there); 0 = none
    icon: str = "minecraft:paper"
    number: int = 0

    @property
    def size(self):
        layers = self.levels[0].layers
        return len(layers[0][0]), len(layers[0]), len(layers)        # width, depth, height


def validate(quests, npcs, buildings):
    """numbers everything, and stops the build on anything that would break in game"""
    problems = []

    def need(ok, message):
        if not ok:
            problems.append(message)

    for table, kind in ((quests, "quest"), (npcs, "NPC"), (buildings, "building")):
        for i, (key, item) in enumerate(table.items(), 1):
            need(KEY.match(key) and key == item.key, f"{kind} key {key!r}: 1-16 of a-z 0-9 _, starting with a letter")
            item.number = i
    for key, n in npcs.items():
        need(n.at is None or (len(n.at) == 3 and all(isinstance(v, int) for v in n.at)),
             f"NPC {key}: at must be three whole numbers (x, y, z)")
    for key, q in quests.items():
        need(q.steps, f"quest {key}: no steps")
        need(q.frame in ("task", "goal", "challenge"), f"quest {key}: frame {q.frame}")
        need(q.giver is None or q.giver in npcs, f"quest {key}: unknown giver {q.giver}")
        for r in q.requires:
            need(r in quests and r != key, f"quest {key}: requires unknown quest {r}")
            need(r not in quests or not quests[r].repeatable, f"quest {key}: requires repeatable quest {r}")
        for n, g in enumerate(q.steps, 1):
            need(g.kind in KINDS, f"quest {key} step {n}: unknown kind {g.kind}")
            need(g.count >= 1, f"quest {key} step {n}: count must be 1 or more")
            need(g.text, f"quest {key} step {n}: no text")
            need("$(" not in g.text, f"quest {key} step {n}: text may not contain $(")
            if g.kind == "talk":
                need(g.what in npcs, f"quest {key} step {n}: unknown NPC {g.what}")
            if g.kind == "build":
                need(g.what in buildings and 1 <= g.level <= len(buildings[g.what].levels),
                     f"quest {key} step {n}: unknown building or level {g.what} {g.level}")
            if g.kind == "stage":
                need(g.what in (1, 2, 3, 4) and g.count == 1, f"quest {key} step {n}: stage what 1..4, count 1")
            if g.kind in ("have", "stat", "event"):
                need(isinstance(g.what, str) and g.what, f"quest {key} step {n}: needs what")
            if g.kind == "event":
                need(KEY.match(g.what or ""), f"quest {key} step {n}: event name {g.what!r}")
            if g.take:
                need(g.kind == "have" and n == len(q.steps) and q.giver,
                     f"quest {key} step {n}: take=True only on a last 'have' step of a quest with a giver")
        for r in q.rewards:
            need(r.kind in ("item", "xp", "blueprint", "run"), f"quest {key}: reward kind {r.kind}")
            if r.kind == "blueprint":
                need(r.what in buildings and 1 <= r.count <= len(buildings[r.what].levels), f"quest {key}: blueprint {r.what}")
    # no cycles in requires
    seen, done = set(), set()

    def walk(k):
        if k in done:
            return
        need(k not in seen, f"quest {k}: requires itself through others")
        if k in seen:
            return
        seen.add(k)
        for r in quests[k].requires:
            if r in quests:
                walk(r)
        done.add(k)
    for k in quests:
        walk(k)
    for key, b in buildings.items():
        size = None
        for n, lv in enumerate(b.levels, 1):
            rows = {len(layer) for layer in lv.layers}
            cols = {len(row) for layer in lv.layers for row in layer}
            need(len(rows) == 1 and len(cols) == 1, f"building {key} level {n}: layers are not all one rectangle")
            this = (cols.pop() if cols else 0, rows.pop() if rows else 0, len(lv.layers))
            need(size is None or this == size, f"building {key} level {n}: footprint differs from level 1")
            size = size or this
            used = {c for layer in lv.layers for row in layer for c in row}
            need(used <= set(b.legend) | {" "}, f"building {key} level {n}: chars without legend {used - set(b.legend) - {' '}}")
            if lv.produce:
                c, r, y = lv.produce.at
                need(0 <= y < len(lv.layers) and 0 <= r < len(lv.layers[0]) and 0 <= c < len(lv.layers[0][0]),
                     f"building {key} level {n}: producer outside the footprint")
    if problems:
        raise SystemExit("content problems:\n  " + "\n  ".join(problems))
