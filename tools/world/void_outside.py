"""Turns a saved world into a small island of chunks with void all around.

Two edits to a closed save:
  1. drop every overworld chunk outside the kept square from the region files
  2. switch the overworld generator to an empty flat world, so nothing new generates
"""
import gzip
import struct
from pathlib import Path

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTES, STRING, LIST, COMPOUND, INTS, LONGS = range(13)
FIXED = {BYTE: ">b", SHORT: ">h", INT: ">i", LONG: ">q", FLOAT: ">f", DOUBLE: ">d"}


def _read(data, at, kind):
    if kind in FIXED:
        size = struct.calcsize(FIXED[kind])
        return struct.unpack_from(FIXED[kind], data, at)[0], at + size
    if kind == STRING:
        n = struct.unpack_from(">H", data, at)[0]
        return data[at + 2:at + 2 + n].decode("utf-8"), at + 2 + n
    if kind in (BYTES, INTS, LONGS):
        n = struct.unpack_from(">i", data, at)[0]
        width = {BYTES: 1, INTS: 4, LONGS: 8}[kind]
        return data[at + 4:at + 4 + n * width], at + 4 + n * width
    if kind == LIST:
        of = data[at]
        n = struct.unpack_from(">i", data, at + 1)[0]
        at += 5
        items = []
        for _ in range(n):
            value, at = _read(data, at, of)
            items.append(value)
        return (of, items), at
    compound = {}
    while True:
        child = data[at]
        at += 1
        if child == END:
            return compound, at
        name, at = _read(data, at, STRING)
        value, at = _read(data, at, child)
        compound[name] = (child, value)


def _write(kind, value):
    if kind in FIXED:
        return struct.pack(FIXED[kind], value)
    if kind == STRING:
        raw = value.encode("utf-8")
        return struct.pack(">H", len(raw)) + raw
    if kind in (BYTES, INTS, LONGS):
        width = {BYTES: 1, INTS: 4, LONGS: 8}[kind]
        return struct.pack(">i", len(value) // width) + value
    if kind == LIST:
        of, items = value
        return bytes([of]) + struct.pack(">i", len(items)) + b"".join(_write(of, i) for i in items)
    out = b"".join(bytes([k]) + _write(STRING, name) + _write(k, v) for name, (k, v) in value.items())
    return out + bytes([END])


def read_nbt(path: Path):
    """the root compound of a gzipped NBT file as {name: (type, value)}"""
    data = gzip.decompress(path.read_bytes())
    _, at = _read(data, 1, STRING)
    return _read(data, at, data[0])[0]


def empty_overworld_generator(world: Path):
    path = world / "data" / "minecraft" / "world_gen_settings.dat"
    data = gzip.decompress(path.read_bytes())
    kind = data[0]
    name, at = _read(data, 1, STRING)
    root, _ = _read(data, at, kind)
    overworld = root["data"][1]["dimensions"][1]["minecraft:overworld"][1]
    overworld["generator"] = (COMPOUND, {
        "type": (STRING, "minecraft:flat"),
        "settings": (COMPOUND, {
            "biome": (STRING, "minecraft:dappled_forest"),
            "features": (BYTE, 0),
            "lakes": (BYTE, 0),
            "layers": (LIST, (COMPOUND, [{"block": (STRING, "minecraft:air"), "height": (INT, 1)}])),
            "structure_overrides": (LIST, (END, [])),
        }),
    })
    path.write_bytes(gzip.compress(bytes([kind]) + _write(STRING, name) + _write(kind, root)))


def keep_only(world: Path, min_cx, min_cz, size):
    """returns (chunks kept in region/, chunks removed from region/)"""
    kept = removed = 0
    overworld = world / "dimensions" / "minecraft" / "overworld"
    for folder in ("region", "entities", "poi"):
        for path in sorted((overworld / folder).glob("r.*.mca")) if (overworld / folder).exists() else []:
            _, rx, rz, _ = path.name.split(".")
            data = bytearray(path.read_bytes())
            if len(data) < 8192:
                path.unlink()
                continue
            left = 0
            for index in range(1024):
                if data[index * 4:index * 4 + 4] == b"\0\0\0\0":
                    continue
                cx = int(rx) * 32 + index % 32
                cz = int(rz) * 32 + index // 32
                if min_cx <= cx < min_cx + size and min_cz <= cz < min_cz + size:
                    left += 1
                    kept += folder == "region"
                else:
                    data[index * 4:index * 4 + 4] = b"\0\0\0\0"
                    data[4096 + index * 4:4096 + index * 4 + 4] = b"\0\0\0\0"
                    removed += folder == "region"
            if left:
                path.write_bytes(bytes(data))
            else:
                path.unlink()
    for stray in overworld.rglob("*.mcc"):
        stray.unlink()
    return kept, removed
