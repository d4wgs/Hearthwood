"""Software renderer for the generator's parts: textured boxes, using the textures in the
installed 26.3 jar. It applies the same T * rotation * scale as the game; lighting and
colours are an approximation, so treat the images as shape and readability previews.
Used by glum/generator/preview_custom.py.
"""
import math
import zipfile

import numpy as np

from . import png
from . import quat as Q

FACE_TEX = {  # block -> (side, top/bottom)
    "dark_oak_log": ("dark_oak_log", "dark_oak_log_top"), "dark_oak_wood": ("dark_oak_log",) * 2,
    "stripped_dark_oak_wood": ("stripped_dark_oak_log",) * 2, "ochre_froglight": ("ochre_froglight_side", "ochre_froglight_top"),
    "magma_block": ("magma",) * 2, "grass_block": ("grass_block_side", "moss_block"), "oak_log": ("oak_log", "oak_log_top"),
    "stripped_mangrove_log": ("stripped_mangrove_log", "stripped_mangrove_log_top"),
    "stripped_mangrove_wood": ("stripped_mangrove_log",) * 2, "spruce_wood": ("spruce_log",) * 2,
}


def _fire_planes():
    """(corner points in block units, texture) for the vanilla fire model with no neighbours"""
    out = []
    k = 1 / math.cos(math.radians(22.5))                     # the model's "rescale"
    for axis, offset, angle in (("x", 8.8, -22.5), ("x", 7.2, 22.5), ("z", 8.8, -22.5), ("z", 7.2, 22.5)):
        a = math.radians(angle)
        pts = []
        for u, v in ((0, 22.4), (16, 22.4), (16, 0), (0, 0)):
            p = [u, v, offset] if axis == "x" else [offset, v, u]
            x, y, z = [(c - 8) / 16 for c in p]
            if axis == "x":
                y, z = (y * math.cos(a) - z * math.sin(a)) * k, (y * math.sin(a) + z * math.cos(a)) * k
            else:
                x, y = (x * math.cos(a) - y * math.sin(a)) * k, (x * math.sin(a) + y * math.cos(a)) * k
            pts.append((x + 0.5, y + 0.5, z + 0.5))
        out.append((pts, "fire_0" if offset > 8 else "fire_1"))
    for turn, tex in ((0, "fire_0"), (90, "fire_1"), (180, "fire_0"), (270, "fire_1")):
        pts = []
        for u, v in ((0, 1.4), (1, 1.4), (1, 0), (0, 0)):
            x, y, z = Q.rotate(Q.ry(turn), (u - 0.5, v - 0.5, -0.499))
            pts.append((x + 0.5, y + 0.5, z + 0.5))
        out.append((pts, tex))
    return out

# 3x5 font
_FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -+.:/()", [
    "25755", "65656", "34443", "65556", "74647", "74644", "34553", "55755", "72227", "11152", "55655", "44447", "57755",
    "65555", "25552", "65644", "25573", "65655", "34216", "72222", "55557", "55552", "55775", "55255", "55222", "71247",
    "75557", "26227", "61247", "61216", "55711", "74616", "34757", "71222", "75757", "75716", "00000", "00700", "02720",
    "00002", "02020", "11244", "12221", "42224"]))


class Textures:
    def __init__(self, jar):
        self.zip = zipfile.ZipFile(jar)
        self.cache = {}

    def get(self, name):
        if name not in self.cache:
            data = self.zip.read(f"assets/minecraft/textures/block/{name}.png")
            img = png.read(data)
            self.cache[name] = img[:img.shape[1], :]          # first animation frame
        return self.cache[name]


def corners(centre, size, q, r=Q.IDENTITY):
    """left rotation * scale * right rotation of a unit cube, like a display entity"""
    out = []
    for i in range(8):
        v = Q.rotate(r, [0.5 if (i >> a) & 1 else -0.5 for a in range(3)])
        out.append(Q.add(centre, Q.rotate(q, [v[a] * size[a] for a in range(3)])))
    return out


# corner indices per face: (a, b, c, d) with texture coords (0,0) (1,0) (1,1) (0,1), and the local normal
FACES = [((6, 7, 5, 4), (0, 0, 1)), ((3, 2, 0, 1), (0, 0, -1)), ((7, 3, 1, 5), (1, 0, 0)),
         ((2, 6, 4, 0), (-1, 0, 0)), ((2, 3, 7, 6), (0, 1, 0)), ((4, 5, 1, 0), (0, -1, 0))]


class Camera:
    def __init__(self, target, yaw, pitch, dist, fov, width, height):
        self.w, self.h = width, height
        cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
        back = np.array([sy * cp, sp, cy * cp])               # from target to eye
        self.eye = np.array(target, float) + back * dist
        self.fwd = -back
        self.right = np.array([cy, 0.0, -sy])
        self.up = np.cross(self.right, self.fwd)
        self.focal = (height / 2) / math.tan(math.radians(fov) / 2)

    def project(self, p):
        d = p - self.eye
        z = d @ self.fwd
        return np.stack([self.w / 2 + self.focal * (d @ self.right) / z, self.h / 2 - self.focal * (d @ self.up) / z, z], -1)


class Canvas:
    def __init__(self, width, height, sky=((46, 40, 64), (150, 96, 76))):
        t = np.linspace(0, 1, height)[:, None, None]
        self.rgb = (np.array(sky[0]) * (1 - t) + np.array(sky[1]) * t) * np.ones((height, width, 3))
        self.depth = np.full((height, width), np.inf)

    def tri(self, pts, uv, tex, shade, tint=1.0):
        h, w = self.depth.shape
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        if z.min() <= 0.05:
            return
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 2, w)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 2, h)
        if x0 >= x1 or y0 >= y1:
            return
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-9:
            return
        l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
        l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not inside.any():
            return
        iz = l0 / z[0] + l1 / z[1] + l2 / z[2]
        depth = 1 / iz
        view = self.depth[y0:y1, x0:x1]
        hit = inside & (depth < view)
        if not hit.any():
            return
        u = (l0 * uv[0, 0] / z[0] + l1 * uv[1, 0] / z[1] + l2 * uv[2, 0] / z[2]) * depth
        v = (l0 * uv[0, 1] / z[0] + l1 * uv[1, 1] / z[1] + l2 * uv[2, 1] / z[2]) * depth
        th, tw = tex.shape[:2]
        tx = np.clip((u * tw).astype(int), 0, tw - 1)
        ty = np.clip((v * th).astype(int), 0, th - 1)
        texel = tex[ty, tx]
        hit &= texel[:, :, 3] > 100
        colour = texel[:, :, :3] * shade * tint
        region = self.rgb[y0:y1, x0:x1]
        region[hit] = np.minimum(colour[hit], 255)
        view[hit] = depth[hit]

    def box(self, cam, textures, name, centre, size, q, glow, ambient=0.78, r=Q.IDENTITY):
        if min(size) <= 1e-5:
            return
        pts = np.array(corners(centre, size, q, r))
        side, cap = FACE_TEX.get(name, (name, name))
        for idx, normal in FACES:
            quad = pts[list(idx)]
            n = np.cross(quad[3] - quad[0], quad[1] - quad[0])
            length = np.linalg.norm(n)
            if length < 1e-12:
                continue
            n /= length
            if n @ (cam.eye - quad.mean(0)) <= 0:
                continue
            tex = textures.get(cap if normal[1] else side) if isinstance(name, str) else name
            light = 0.50 + 0.30 * abs(n[2]) + 0.12 * abs(n[0]) + (0.50 * max(0, n[1]))
            light = min(light, 1.0)
            shade = (0.80 + 0.20 * light) if glow else light * ambient
            p = cam.project(quad)
            uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float) * 0.9999
            self.tri(p[[0, 1, 2]], uv[[0, 1, 2]], tex, shade)
            self.tri(p[[0, 2, 3]], uv[[0, 2, 3]], tex, shade)

    def fire(self, cam, textures, centre, size, q):
        for pts, name in _FIRE:
            quad = np.array([Q.add(centre, Q.rotate(q, [(p[a] - 0.5) * size[a] for a in range(3)])) for p in pts])
            tex = textures.get(name)
            p = cam.project(quad)
            uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float) * 0.9999
            self.tri(p[[0, 1, 2]], uv[[0, 1, 2]], tex, 1.0)
            self.tri(p[[0, 2, 3]], uv[[0, 2, 3]], tex, 1.0)

    def text(self, x, y, message, px=3, colour=(255, 240, 220)):
        for ch in message.upper():
            rows = _FONT.get(ch)
            if rows:
                for r, bits in enumerate(rows):
                    for c in range(3):
                        if int(bits) >> (2 - c) & 1:
                            self.rgb[y + r * px:y + (r + 1) * px, x + c * px:x + (c + 1) * px] = colour
            x += 4 * px


_FIRE = _fire_planes()


def render(parts, textures, block_of, glowing, width=320, height=360, yaw=0, pitch=8, dist=8.0, fov=35,
           target=(0, 0.6, 0), label=None, player=None, supersample=2, ground=True, sky=None, blocks=()):
    w, h = width * supersample, height * supersample
    cam = Camera(target, yaw, pitch, dist, fov, w, h)
    can = Canvas(w, h, sky) if sky else Canvas(w, h)
    for name, centre, size, turn in blocks:                     # extra scenery: (block, centre, size, yaw)
        can.box(cam, textures, name, centre, size, Q.ry(turn), False, ambient=0.9)
    for gx in range(-6, 6) if ground else ():
        for gz in range(-6, 6):
            can.box(cam, textures, "moss_block", (gx + 0.5, -0.5, gz + 0.5), (1, 1, 1), Q.IDENTITY, False, ambient=0.55)
    if player is not None:
        for c, s, colour in (((0, 0.375, 0), (0.5, 0.75, 0.25), "blue_concrete"), ((0, 1.125, 0), (1.0, 0.75, 0.25), "cyan_concrete"),
                             ((0, 1.65, 0), (0.5, 0.5, 0.5), "brown_concrete")):
            can.box(cam, textures, colour, (c[0] + player, c[1], c[2]), s, Q.IDENTITY, False)
    for _, _, mat, centre, size, q, r in parts:
        name = block_of(mat).split(":")[1]
        if name != "fire":
            can.box(cam, textures, name, centre, size, q, mat in glowing, r=r, ambient=1.15 if mat.startswith("leaf") else 0.78)
        elif min(size) > 1e-5:
            can.fire(cam, textures, centre, size, q)
    img = can.rgb.reshape(height, supersample, width, supersample, 3).mean((1, 3))
    if label:
        c2 = Canvas(width, height)
        c2.rgb = img
        c2.text(8, 8, label, 3)
        img = c2.rgb
    return img.astype(np.uint8)


def grid(images, columns):
    h, w = images[0].shape[:2]
    rows = (len(images) + columns - 1) // columns
    sheet = np.full((rows * h + (rows - 1) * 4, columns * w + (columns - 1) * 4, 3), 20, np.uint8)
    for i, img in enumerate(images):
        r, c = divmod(i, columns)
        sheet[r * (h + 4):r * (h + 4) + h, c * (w + 4):c * (w + 4) + w] = img
    return sheet
