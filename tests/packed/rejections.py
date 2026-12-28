"""Independent CH01 negative controls. No production serializer or parser."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import zlib

HERE = Path(__file__).parent
FROZEN = HERE / "rejections.txt"


def seal(data):
    data = bytearray(data)
    flags, n, m = unpack_from("<III", data, 8)
    start, = unpack_from("<Q", data, 88)
    bundle = b"CH01DATA" + pack("<IIII", n, m, flags, 0) + data[136:168] + data[start:start+12*m]
    data[104:136] = sha256(bundle).digest()
    pack_into("<I", data, 168, 0)
    pack_into("<I", data, 168, zlib.crc32(data))
    return data


def example(order, edges, represented, shortcut=None):
    n, m = len(order), len(edges)
    records = edges + ([shortcut[:3]] if shortcut else [])
    rank = [order.index(i) for i in range(n)]
    sections = [pack(f"<{n}I", *rank), pack(f"<{n}I", *order)]
    tables = []
    counts = []
    for backward in [False, True]:
        entries = bytearray()
        offsets = [0]
        for u in order:
            for i in represented:
                a, b, w = records[i]
                if backward:
                    a, b = b, a
                if a == u and rank[a] < rank[b]:
                    entries.extend(pack("<IIQ", rank[b], i, w))
            offsets.append(len(entries)//16)
        sections.append(pack(f"<{n+1}I", *offsets))
        counts.append(offsets[-1])
        tables.append(entries)
    sections.extend(tables)
    sections.append(b"".join(pack("<III", *e) for e in edges))
    sections.append(b"" if not shortcut else pack("<Q6I", shortcut[2], *shortcut[:2], *shortcut[3:], 0))
    data = bytearray(192)
    for i, section in enumerate(sections):
        data.extend(bytes(-len(data)%8))
        pack_into("<Q", data, 40+8*i, len(data))
        data.extend(section)
    pack_into("<4sHH6IQ", data, 0, b"CH01", 1, 192, 0, n, m, len(records), *counts, len(data))
    return data


def cases():
    golden = json.loads((HERE/"bytes.json").read_text())
    chain = bytearray.fromhex(golden["chain.ch01"])
    for offset in (424,312):
        pack_into("<Q", chain, offset, 8589934590)
    yield "sum", 33, chain
    replacement = bytearray.fromhex(golden["replacement-bare.ch01"])
    pack_into("<I", replacement, 324, 2)
    yield "replacement", 38, replacement
    yield "zero", 33, example([0,1], [(0,1,0)], [0])
    yield "order", 31, example([0,1,2], [(1,2,1),(0,1,1)], [0,1])
    yield "duplicate", 31, example([0,1], [(0,1,2),(0,1,1)], [1])
    edges = [(0,1,1),(1,2,1)]
    yield "midpoint", 32, example([0,2,1], edges, [2,0,1], (0,2,2,1,0,1))
    yield "absent", 37, example([0,1], [(0,1,7)], [])
    bare = bytearray.fromhex(golden["chain-bare.ch01"])
    bare[136] = 1
    yield "flag", 22, bare
    yield "incomplete", 1, example([1,0,2], edges, [0,1])
    for name, status, pos, value in (
        ("overshoot", 34, 228, 0xffffffff), ("decrease", 34, 232, 0),
        ("rank", 30, 192, 0xffffffff), ("endpoint", 31, 356, 9),
    ):
        data = bytearray.fromhex(golden["chain.ch01"])
        pack_into("<I", data, pos, value)
        yield name, status, data
    for name, pos, edge, cost in (("owner", 308, 6, 3), ("target", 276, 1, 5)):
        data = bytearray.fromhex(golden["nested-bare.ch01"])
        pack_into("<IQ", data, pos, edge, cost)
        yield name, 36, data


def text():
    lines = []
    for name, status, data in cases():
        blob = seal(data)
        lines.append(f"{name} {status} {sha256(blob).hexdigest()} {blob.hex()}\n")
    return "".join(lines)


if __name__ == "__main__":
    if FROZEN.read_text() != text():
        raise SystemExit("negative fixture bytes differ from their frozen definitions")
