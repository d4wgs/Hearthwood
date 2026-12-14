"""The display over Glum's head: his name and stage title, mood, a health bar and a growth bar.

It is one text display riding the root, always turned towards the viewer. The bars are
pictures in a bitmap font from the resource pack, one glyph for each fill level; without the
resource pack they show as empty boxes. Nothing is rewritten unless something shown changes.
"""
import json
import struct
import zlib

from . import config as C
from .pack import NS, floats

FONT = "glum:hud"
STEPS = 20                      # fill levels of a bar
MAX = STEPS + 1                 # growth frame for a fully grown Glum
CELL_W, CELL_H = 64, 8
HEALTH_CHAR, GROWTH_CHAR, FUEL_CHAR = 0xE100, 0xE200, 0xE300
SCALE = {1: 0.6, 2: 0.8, 3: 1.0, 4: 1.2}
RESOURCE_FORMAT = [97, 1]       # Java 26.3

# mood score -> (word, colour)
WORDS = {0: ("Sleeping", "#9fb7ff"), 1: ("Hungry", "#ffb347"), 2: ("Idle", "#ffffff"), 3: ("Content", "#c8f56a"),
         4: ("Curious", "#7fe3ff"), 5: ("Eating", "#ffd966"), 6: ("Happy", "#8cff66"), 7: ("Hurt", "#ff8a5c"),
         8: ("Under attack!", "#ff4d4d"), 9: ("Gone out", "#9a9a9a"),
         10: ("Fighting!", "#ff8a2a")}

# stage -> colour of its title
TITLE_COLOURS = {1: "#ff9a3c", 2: "#ffc04d", 3: "#ff7048", 4: "#ffd84a"}
# the empty first entry keeps the name's bold style away from the lines after it
NAME = '"",{text:"Glum",bold:true,color:"#fff1d0"},{text:" \u00b7 ",color:"gray"},{text:"$(title)",color:"$(tcolor)"}'

# ---------------------------------------------------------------- art
OUTLINE = (22, 16, 26, 255)
EMPTY = (62, 50, 66, 255)
GREEN = ((150, 240, 110), (88, 204, 62), (50, 142, 42))
YELLOW = ((255, 232, 130), (242, 192, 48), (176, 122, 20))
RED = ((255, 140, 110), (230, 66, 47), (150, 30, 28))
AMBER = ((255, 214, 120), (255, 162, 44), (200, 98, 24))
GOLD = ((255, 244, 180), (255, 210, 70), (214, 150, 30))
HEART = (".##.##.", "#######", "#######", ".#####.", "..###..", "...#...")
ARROW = ("...#...", "..###..", ".#####.", "#######", "..###..", "..###..")
LETTERS = {"M": ("#...#", "##.##", "#.#.#", "#...#", "#...#"), "A": (".###.", "#...#", "#####", "#...#", "#...#"),
           "X": ("#...#", ".#.#.", "..#..", ".#.#.", "#...#")}
BAR_X1, BAR_X2 = 9, 62          # outline columns of a bar


def blank():
    return [[(0, 0, 0, 0)] * CELL_W for _ in range(CELL_H)]


def icon(cell, shape, colours, top):
    for y, row in enumerate(shape):
        for x, mark in enumerate(row):
            if mark == "#":
                cell[top + y][x] = (colours[0] if y < 2 else colours[1] if y < 4 else colours[2]) + (255,)


def bar(cell, top, bottom, filled, colours):
    """outline from row top to row bottom; `filled` steps of STEPS are coloured"""
    inner = BAR_X2 - BAR_X1 - 1
    width = 0 if filled == 0 else max(1, round(inner * filled / STEPS))
    for y in range(top, bottom + 1):
        for x in range(BAR_X1, BAR_X2 + 1):
            edge_x, edge_y = x in (BAR_X1, BAR_X2), y in (top, bottom)
            if edge_x and edge_y:
                continue
            if edge_x or edge_y:
                cell[y][x] = OUTLINE
            elif x - BAR_X1 - 1 < width:
                shade = 0 if y == top + 1 else 2 if y == bottom - 1 else 1
                cell[y][x] = colours[shade] + (255,)
            else:
                cell[y][x] = EMPTY


def health_cell(step):
    percent = step * 100 // STEPS
    colours = GREEN if percent > 60 else YELLOW if percent >= 30 else RED
    cell = blank()
    icon(cell, HEART, RED, 1)
    bar(cell, 0, 7, step, colours)
    return cell


def growth_cell(step):
    cell = blank()
    icon(cell, ARROW, AMBER, 1)
    if step < MAX:
        bar(cell, 1, 6, step, AMBER)
        return cell
    bar(cell, 0, 7, STEPS, GOLD)
    x = (BAR_X1 + BAR_X2) // 2 - 8
    for letter in "MAX":
        for dy, row in enumerate(LETTERS[letter]):
            for dx, mark in enumerate(row):
                if mark == "#":
                    cell[1 + dy][x + dx] = OUTLINE
        x += 6
    return cell


FLAME_ICON = ("...#...", "..##...", "..###..", ".#####.", ".#####.", "..###..")


def fuel_cell(step):
    """hunger, for the status screen"""
    cell = blank()
    icon(cell, FLAME_ICON, AMBER, 1)
    bar(cell, 0, 7, step, RED if step * 100 // STEPS < 20 else AMBER)
    return cell


def glyphs():
    """[(character code, cell)] in sheet order"""
    return ([(HEALTH_CHAR + i, health_cell(i)) for i in range(STEPS + 1)]
            + [(GROWTH_CHAR + i, growth_cell(i)) for i in range(MAX + 1)]
            + [(FUEL_CHAR + i, fuel_cell(i)) for i in range(STEPS + 1)])


def png(rows):
    height, width = len(rows), len(rows[0])
    raw = b"".join(b"\0" + bytes(c for pixel in row for c in pixel) for row in rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def resources():
    """files of Glum's resource pack"""
    sheet = [row for _, cell in glyphs() for row in cell]
    font = {"providers": [{"type": "bitmap", "file": f"{NS}:font/hud.png", "height": CELL_H, "ascent": CELL_H - 1,
                           "chars": [chr(code) for code, _ in glyphs()]}]}
    meta = {"pack": {"description": "SVMC Glum 1 - overhead display", "min_format": RESOURCE_FORMAT,
                     "max_format": RESOURCE_FORMAT}}
    return {"pack.mcmeta": (json.dumps(meta, indent=1) + "\n").encode(),
            f"assets/{NS}/font/hud.json": (json.dumps(font, indent=1) + "\n").encode(),
            f"assets/{NS}/textures/font/hud.png": png(sheet)}


# ---------------------------------------------------------------- functions
def height(stage):
    """blocks above his feet: clear of the tallest flame of any expression"""
    from . import custom
    return custom.height(stage)


def generate(p):
    p.fn("hud/refresh", "As a Glum: draw the display if anything on it changed.", f"""
        scoreboard players set #has gl.tmp 0
        execute on passengers if entity @s[tag=gl.hud] run scoreboard players set #has gl.tmp 1
        execute if score #has gl.tmp matches 0 run function {NS}:hud/attach
        # health step, rounded up so that any health at all shows
        function {NS}:health/max
        scoreboard players operation #hf gl.tmp = @s gl.health
        scoreboard players operation #hf gl.tmp *= #{STEPS} gl.tmp
        scoreboard players operation #hf gl.tmp += #hmax gl.tmp
        scoreboard players remove #hf gl.tmp 1
        scoreboard players operation #hf gl.tmp /= #hmax gl.tmp
        scoreboard players set #gf gl.tmp {MAX}
        execute unless score @s gl.stage matches 4 run function {NS}:hud/growth
        # one number for everything shown
        scoreboard players operation #code gl.tmp = @s gl.stage
        scoreboard players operation #code gl.tmp *= #100 gl.tmp
        scoreboard players operation #code gl.tmp += @s gl.mood
        scoreboard players operation #code gl.tmp *= #100 gl.tmp
        scoreboard players operation #code gl.tmp += #hf gl.tmp
        scoreboard players operation #code gl.tmp *= #100 gl.tmp
        scoreboard players operation #code gl.tmp += #gf gl.tmp
        scoreboard players operation #code gl.tmp *= #20 gl.tmp
        scoreboard players operation #code gl.tmp += #hud gl.cfg
        execute if score #code gl.tmp = @s gl.hud run return 0
        scoreboard players operation @s gl.hud = #code gl.tmp
        function {NS}:hud/compose
        # his name and title always show; the rest only while the hud setting is on
        execute if score #hud gl.cfg matches 1 on passengers if entity @s[tag=gl.hud] run function {NS}:hud/write with storage glum:tmp hud
        execute if score #hud gl.cfg matches 0 on passengers if entity @s[tag=gl.hud] run function {NS}:hud/name with storage glum:tmp hud
        """)
    p.fn("hud/growth", "#gf = growth step towards the next stage", f"""
        function {NS}:grow/need
        scoreboard players operation #gf gl.tmp = @s gl.growth
        execute if score #gf gl.tmp > #need gl.tmp run scoreboard players operation #gf gl.tmp = #need gl.tmp
        scoreboard players operation #gf gl.tmp *= #{STEPS} gl.tmp
        scoreboard players operation #gf gl.tmp /= #need gl.tmp
        """)
    compose = [f'execute if score @s gl.mood matches {m} run data modify storage glum:tmp hud merge value {{word:"{w}",color:"{c}"}}'
               for m, (w, c) in WORDS.items()]
    compose += [f'execute if score #hf gl.tmp matches {i} run data modify storage glum:tmp hud.h set value "{chr(HEALTH_CHAR + i)}"'
                for i in range(STEPS + 1)]
    compose += [f'execute if score #gf gl.tmp matches {i} run data modify storage glum:tmp hud.g set value "{chr(GROWTH_CHAR + i)}"'
                for i in range(MAX + 1)]
    compose += [f'execute if score @s gl.stage matches {s} run data modify storage glum:tmp hud merge value {{title:"{C.STAGE_NAMES[s]}",tcolor:"{TITLE_COLOURS[s]}"}}'
                for s in C.STAGES]
    p.fn("hud/compose", "storage glum:tmp hud = the title, words and bar glyphs to show", compose)
    p.fn("hud/name", "Macro, as the text display: name and title only.", "$data merge entity @s {text:[" + NAME + "]}")
    p.fn("hud/write", "Macro, as the text display.",
         "$data merge entity @s {text:[" + NAME + ',"\\n",{text:"$(word)",color:"$(color)"},"\\n",'
         f'{{text:"$(h)",font:"{FONT}",color:"white"}},"\\n",{{text:"$(g)",font:"{FONT}",color:"white"}}]}}')
    p.fn("hud/attach", "give him a display, at the height for his stage", [
        "tag @s add gl.host",
        *[f"execute if score @s gl.stage matches {s} summon minecraft:text_display run function {NS}:hud/mount/{s}"
          for s in C.STAGES],
        "tag @s remove gl.host",
        "scoreboard players set @s gl.hud -1"])
    for s in C.STAGES:
        k = SCALE[s]
        p.fn(f"hud/mount/{s}", f"As the new text display of a {C.STAGE_NAMES[s]}.", f"""
            data merge entity @s {{Tags:["gl.part","gl.hud"],billboard:"vertical",background:0,shadow:1b,line_width:200,brightness:{{sky:15,block:15}},transformation:{{translation:{floats((0, height(s), 0))},left_rotation:[0f,0f,0f,1f],scale:{floats((k, k, k))},right_rotation:[0f,0f,0f,1f]}}}}
            ride @s mount @e[type=minecraft:item_display,tag=gl.host,distance=..1,limit=1]
            """)
