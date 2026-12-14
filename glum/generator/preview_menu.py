"""Mock-up of the chest menu and its hover text from the generator's own data: glum/previews/menu/.

    python glum/generator/preview_menu.py

The window below the painted part is the game's own chest picture; letters are the game's own font.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT.parent / "testlib"))
sys.dont_write_bytecode = True

import mc  # noqa: E402
from glumgen import config as C, hud, ui, ui_art as U  # noqa: E402

jar = zipfile.ZipFile(mc.GAME)


def game_picture(path):
    return Image.open(io.BytesIO(jar.read(f"assets/minecraft/textures/{path}"))).convert("RGBA")


icons = U.icons()
chest = game_picture("gui/container/generic_54.png")
ascii_sheet = game_picture("font/ascii.png")
bars = {chr(code): Image.fromarray(np.array(cell, np.uint8), "RGBA") for code, cell in hud.glyphs()}
pictures = {U.PICTURE_CHAR[n]: Image.fromarray(U.picture(n), "RGBA") for n in U.PICTURES}
pads = {chr(U.PAD_BASE + n): size for n, size in enumerate(U.PAD_SIZES)}


def letter(c):
    """(picture, advance) of one character of the default font"""
    if c == " ":
        return None, 4
    if c == "→":
        im = Image.new("RGBA", (7, 8))
        d = ImageDraw.Draw(im)
        d.line([(0, 3), (6, 3)], fill="white")
        d.line([(4, 1), (6, 3), (4, 5)], fill="white")
        return im, 8
    n = ord(c)
    cell = ascii_sheet.crop(((n % 16) * 8, (n // 16) * 8, (n % 16) * 8 + 8, (n // 16) * 8 + 8))
    box = cell.getbbox()
    return cell, (box[2] + 1 if box else 4)


# the spacing the generator assumes must be the game's
for ch in "".join(chr(n) for n in range(33, 127)):
    assert letter(ch)[1] == U.width(ch), (ch, letter(ch)[1], U.width(ch))


def tinted(im, colour):
    a = np.array(im).astype(float)
    a[..., :3] *= np.array(colour) / 255
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def draw_line(target, pieces, x, y, bold=False):
    """pieces: (text, colour[, font]); returns the width used"""
    start = x
    for piece in pieces:
        words, colour = piece[0], rgb(piece[1])
        for c in words:
            if c in pads:
                x += pads[c]
                continue
            if c in pictures or c in bars:
                im = pictures.get(c) or bars[c]
                if target is not None:
                    target.alpha_composite(im, (x, y - 1 if c in pictures else y + 1))
                x += im.width + 1
                continue
            im, advance = letter(c)
            if im is not None and target is not None:
                for dx in ((0, 1) if bold else (0,)):
                    target.alpha_composite(tinted(im, tuple(v // 4 for v in colour)), (x + 1 + dx, y + 1))
                    target.alpha_composite(tinted(im, colour), (x + dx, y))
            x += advance + (1 if bold else 0)
    return x - start


def nine_slice(im, w, h, border=14):
    out = Image.new("RGBA", (w, h))
    sw, sh = im.size
    xs = [(0, border, 0, border), (border, sw - border, border, w - border), (sw - border, sw, w - border, w)]
    ys = [(0, border, 0, border), (border, sh - border, border, h - border), (sh - border, sh, h - border, h)]
    for sx0, sx1, dx0, dx1 in xs:
        for sy0, sy1, dy0, dy1 in ys:
            if dx1 > dx0 and dy1 > dy0:
                out.alpha_composite(im.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.NEAREST), (dx0, dy0))
    return out


def values(stage, health, hunger, growth, mood):
    """what storage glum:ui would hold for a Glum in this state"""
    def hearts(s):
        d = C.RUNTIME[f"atk_damage_{s}"][0]
        return str(d // 2), ".5" if d % 2 else ""

    def tenths(v):
        return str(v // 10), str(v % 10)

    hmax, fmax = C.RUNTIME[f"health_max_{stage}"][0], C.RUNTIME[f"fuel_max_{stage}"][0]
    need = C.RUNTIME[f"grow_{min(stage, 3)}"][0]
    v = dict(stage=stage, title=C.STAGE_NAMES[stage], tcolor=hud.TITLE_COLOURS[stage], stars=ui.stars(stage),
             hl=health, hbar=chr(hud.HEALTH_CHAR + health * 2), health=hmax * health // 10, hmax=hmax,
             heal="Full" if health == 10 else "Too hungry to heal", healc=ui.GOOD if health == 10 else "#ffb347",
             fl=hunger, fbar=chr(hud.FUEL_CHAR + hunger * 2), fuel=fmax * hunger // 10, fmax=fmax, fleft=14,
             xl=growth, gbar=chr(hud.GROWTH_CHAR + growth * 2), growth=need * growth // 10, need=need,
             gnum=(need - need * growth // 10 + 7) // 8, gtext=" logs to go", gcolor="#ffc04d",
             moodn=mood, mood=hud.WORDS[mood][0], mcolor=hud.WORDS[mood][1], tip="He could use a snack.",
             burn=C.RUNTIME[f"atk_burn_{stage}"][0], hits=18, meals=2, age=45)
    v["damage"], v["damageh"] = hearts(stage)
    v["knock"], v["knockd"] = tenths(C.RUNTIME[f"atk_knock_{stage}"][0])
    v["every"], v["everyd"] = tenths(C.RUNTIME[f"atk_wait_{stage}"][0] // 2)
    if stage < 4:
        n = stage + 1
        v.update(next=C.STAGE_NAMES[n], nstage=n, nhealth=C.RUNTIME[f"health_max_{n}"][0], nfuel=C.RUNTIME[f"fuel_max_{n}"][0])
        v["ndamage"], v["ndamageh"] = hearts(n)
        v["nevery"], v["neveryd"] = tenths(C.RUNTIME[f"atk_wait_{n}"][0] // 2)
    for key, _, _ in ui.FOODS:
        for kind in ("hp", "food", "xp"):
            number = C.RUNTIME[f"{kind}_{key}"][0]
            v[f"{kind}_{key}"] = number
            v[f"p{kind}_{key}"] = U.pad(max(2, ui.NUM_COL - 6 * len(str(number))))
    return v


def fill(text, v):
    return re.sub(r"\$\((\w+)\)", lambda m: str(v[m.group(1)]), text)


def tooltip(name, v):
    _, title, colour, lines = ui.tooltips(v["stage"] == 4)[name]
    rows = [[(fill(title, v), fill(colour, v))]] + [[(fill(p[0], v), fill(p[1], v), *p[2:]) for p in line] for line in lines]
    w = max(draw_line(None, r, 0, 0, bold=i == 0) for i, r in enumerate(rows))
    h = 8 if len(rows) == 1 else 10 * len(rows)
    back, frame = U.tooltip()
    im = Image.new("RGBA", (w + 24, h + 24))
    for layer in (back, frame):
        im.alpha_composite(nine_slice(Image.fromarray(layer, "RGBA"), w + 24, h + 24))
    for i, r in enumerate(rows):
        draw_line(im, r, 12, 12 + i * 10 + (2 if i else 0), bold=i == 0)
    return im


def window(stage, tick, health, hunger, growth, mood, scale=4):
    W, H = U.WIDTH, 168 + U.LIFT
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.paste(chest.crop((0, 0, 176, 71)), (0, U.LIFT))
    base.paste(chest.crop((0, 126, 176, 222)), (0, U.LIFT + 71))
    base.alpha_composite(Image.fromarray(U.panel(stage), "RGBA"), (0, 0))
    draw_line(base, [("Inventory", "#404040")], 8, U.LIFT + 73)
    base = base.resize((W * scale, H * scale), Image.NEAREST)
    chosen = {"portrait": f"portrait_{stage}", "health": f"health_{health}", "hunger": f"hunger_{hunger}",
              "growth": f"growth_{growth}" if stage < 4 else "growth_max", "mood": f"mood_{mood}",
              "strike": f"strike_{stage}", "food": "food", "next": f"next_{stage + 1}" if stage < 4 else "next_max",
              "record": "record"}
    for name, slot in U.SLOTS.items():
        frames = icons[chosen[name]]
        icon = Image.fromarray(frames[(tick // 3) % len(frames)], "RGBA").resize((16 * scale, 16 * scale), Image.NEAREST)
        x, y = 8 + (slot % 9) * 18, 18 + (slot // 9) * 18 + U.LIFT
        base.alpha_composite(icon, (x * scale, y * scale))
    back = Image.new("RGBA", base.size, (40, 28, 24, 255))
    back.alpha_composite(base)
    return back.convert("RGB")


def board(names, v, columns, scale=3):
    """tooltips side by side on a dim ground"""
    images = [tooltip(n, v) for n in names]
    cells = [images[i:i + columns] for i in range(0, len(images), columns)]
    widths = [max(row[c].width for row in cells if c < len(row)) for c in range(columns)]
    heights = [max(im.height for im in row) for row in cells]
    sheet = Image.new("RGBA", (sum(widths) + 4 * columns, sum(heights) + 4 * len(cells)), (58, 50, 52, 255))
    y = 2
    for row, h in zip(cells, heights):
        x = 2
        for im, w in zip(row, widths):
            sheet.alpha_composite(im, (x, y))
            x += w + 4
        y += h + 4
    return sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST).convert("RGB")


def main():
    out = ROOT / "previews" / "menu"
    out.mkdir(parents=True, exist_ok=True)
    cases = [(1, 0, 7, 9, 1, 3), (2, 0, 10, 6, 4, 6), (3, 0, 4, 3, 7, 7), (4, 0, 9, 10, 10, 10)]
    images = [window(*c, scale=3) for c in cases]
    w, h = images[0].size
    sheet = Image.new("RGB", (w * 2 + 6, h * 2 + 6))
    for i, im in enumerate(images):
        sheet.paste(im, ((i % 2) * (w + 6), (i // 2) * (h + 6)))
    sheet.save(out / "stages.png")
    window(4, 0, 9, 10, 10, 2).crop((0, 0, 704, 360)).save(out / "closeup.png")
    frames = [window(2, t, 8, 6, 4, 6).crop((0, 0, 704, 360)) for t in range(0, 24, 3)]
    frames[0].save(out / "menu.gif", save_all=True, append_images=frames[1:], duration=150, loop=0)
    v = values(1, 10, 5, 1, 1)
    board(["portrait", "health", "hunger", "growth", "mood", "strike", "food", "next", "record"], v, 3).save(out / "hover_text.png")
    row = Image.new("RGBA", (36 * 12, 36 * 4), (30, 20, 22, 255))
    names = [f"mood_{m}" for m in U.MOODS] + ["growth_max"] + [f"health_{n}" for n in (0, 3, 6, 10)] + [
        f"hunger_{n}" for n in (0, 3, 6, 10)] + [f"growth_{n}" for n in (0, 3, 6, 10)] + [f"portrait_{n}" for n in (1, 2, 3, 4)] + [
        f"strike_{n}" for n in (1, 4)] + ["next_2", "next_4", "next_max", "food", "record"]
    for i, name in enumerate(names):
        row.alpha_composite(Image.fromarray(icons[name][0], "RGBA"), (2 + (i % 12) * 36, 2 + (i // 12) * 36))
    row.resize((row.width * 3, row.height * 3), Image.NEAREST).save(out / "icons.png")
    print("wrote", out)


if __name__ == "__main__":
    main()
