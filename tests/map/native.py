"""Produce native ABI bytes. Never call Node or the Wasm module here."""
import ctypes as c
import json
from pathlib import Path
import struct
import sys


lib = c.CDLL("build/ch_kernel.so")
u32 = c.c_uint32
pair = [c.c_void_p, c.c_size_t]
lib.ch_validate_packed.argtypes = pair * 3 + [u32, u32]
lib.ch_route_packed.argtypes = pair + [u32] * 3 + pair * 11


def call(fn, *args):
    status = fn(*args)
    if not status or lib.blood_last_trap_code():
        raise RuntimeError("native trap in " + fn.__name__)
    return status


if sys.byteorder != "little" or call(lib.ch_layout_ok) != 1:
    raise RuntimeError("unsupported native layout")

region = sys.argv[1]
if region == "chain":
    fixtures = json.loads(Path("tests/packed/bytes.json").read_text())
    data = bytes.fromhex(fixtures["chain.ch01"])
    points = bytes.fromhex(fixtures["chain.co01"])
    queries = [(0, 3), (3, 0), (1, 1), (4, 1), (1, 4), (4, 4), (0, 3)]
else:
    root = Path("build/regions") / region
    data = (root / "roads.ch01").read_bytes()
    points = (root / "roads.co01").read_bytes()
    with (root / "final.bin").open("rb") as f:
        queries = list(struct.iter_unpack("<II", f.read(128 * 8)))
    assert len(queries) == 128
    if len(sys.argv) > 2:
        source,target = map(int,sys.argv[2:])
        queries = [(source,target),(target,source)]

n, m, a = struct.unpack_from("<III", data, 12)
assert call(lib.ch_validate_packed, data, len(data), points, len(points), data, 0, len(data), 4*a) == 1
# Mirror the typed slices in ch_route_packed. Retain ownership across calls.
sizes = [(n, 24)] * 2 + [(n, 4)] * 5 + [(1, 4), (n, 4), (n, 4), (4, 8)]
buffers = [c.create_string_buffer(count * stride) for count, stride in sizes]
scratch = [v for buf, (count, _) in zip(buffers, sizes, strict=True) for v in (buf, count)]
nodes, edges, header = buffers[-3:]
out = sys.stdout.buffer
for src, dst in queries:
    for flags in range(4):
        status = call(lib.ch_route_packed, data, len(data), src, dst, flags, *scratch)
        distance, meeting, nc, ec = struct.unpack("<QQQQ", header)
        assert nc <= n and ec <= n
        out.write(struct.pack("<I", status) + header.raw + nodes[:4*nc] + edges[:4*ec])
