"""Tiny PNG reader/writer (zlib + numpy only), enough for vanilla block textures."""
import struct
import zlib

import numpy as np


def read(data):
    """PNG bytes -> RGBA uint8 array (h, w, 4). Non-interlaced images only."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, palette, alpha = 8, b"", None, None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert interlace == 0
        elif kind == b"PLTE":
            palette = np.frombuffer(body, np.uint8).reshape(-1, 3)
        elif kind == b"tRNS":
            alpha = np.frombuffer(body, np.uint8)
        elif kind == b"IDAT":
            idat += body
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    raw = zlib.decompress(idat)
    stride = (w * channels * depth + 7) // 8
    bpp = max(1, channels * depth // 8)
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    arr = np.frombuffer(b"".join(rows), np.uint8).reshape(h, stride)
    if depth < 8:
        bits = np.unpackbits(arr, axis=1)[:, :w * channels * depth].reshape(h, w * channels, depth)
        arr = (bits * (1 << np.arange(depth - 1, -1, -1))).sum(-1).astype(np.uint8)
        if color == 0:
            arr = arr * (255 // ((1 << depth) - 1))
    elif depth == 16:
        arr = arr.reshape(h, w * channels, 2)[:, :, 0]
    arr = arr.reshape(h, w, channels)
    out = np.full((h, w, 4), 255, np.uint8)
    if color == 3:
        idx = arr[:, :, 0]
        out[:, :, :3] = palette[idx]
        if alpha is not None:
            table = np.full(256, 255, np.uint8)
            table[:len(alpha)] = alpha
            out[:, :, 3] = table[idx]
    elif color in (0, 4):
        out[:, :, :3] = arr[:, :, :1]
        if color == 4:
            out[:, :, 3] = arr[:, :, 1]
    else:
        out[:, :, :channels] = arr
    if alpha is not None and color in (0, 2):             # one colour marked as transparent
        key = alpha.reshape(-1, 2)[:, 1]
        out[(arr[:, :, :len(key)] == key).all(-1), 3] = 0
    return out


def write(path, rgb):
    """(h, w, 3) uint8 array -> PNG file"""
    h, w = rgb.shape[:2]
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
