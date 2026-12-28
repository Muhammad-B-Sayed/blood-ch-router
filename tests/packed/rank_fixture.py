"""Materialize the first 256 sets of Dijkstra ranks. Run after tools/regions.py."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
from pairs import uniform, take_pairs

BASE = Path(__file__).parent
REGIONS = Path("build/regions")
RANKS = (64, 4096, 65536)
EXPECTED = {
    "NY": "d5791ef3188284ca48dfe7df6d7082d1693e0f7474a24299f43a59898a728330",
    "BAY": "3de17b7b4da287bf2e0a751f32a073f300ae8d98c87fe66b6edfc919849d8f54",
}


def packed(row):
    return struct.pack("<II", *row[:2])


def write_group(directory, kind, rows, expected):
    data = b"".join(map(packed, rows))
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"wrong {directory.name} {kind} inputs")
    (directory / (kind + ".bin")).write_bytes(data)


def prepare(label):
    region = "NY" if label == "directed" else label
    n = {"NY": 264346, "BAY": 321270}[region]
    directory = REGIONS / label
    digests = {}
    for line in Path("docs/PACKED_VERIFICATION.md").read_text().splitlines():
        fields = [v.strip() for v in line.split("|")]
        if len(fields) == 7 and fields[1] == region and fields[2] in ("warm", "tune", "final"):
            digests[fields[2]] = fields[5]
    used = set()
    for name, count in (("warm", 1024), ("tune", 2048), ("final", 10000)):
        rows = take_pairs(n, region, name, count, used)
        write_group(directory, name, rows, digests[name])
    if label == "directed":
        return
    rows = [tuple(map(int, line.split())) for line in (BASE / f"{region}.ranks").read_text().splitlines()]
    sources = {}
    for u in uniform(n, f"router-v1/{region}/rank"):
        sources[u] = None
        if len(sources) == 256:
            break
    if len(rows) != 768 or len({(u,v) for u,v,_ in rows}) != 768:
        raise ValueError("rank count or duplicate")
    for i, u in enumerate(sources):
        for j, rank in enumerate(RANKS):
            source, v, k = rows[3*i+j]
            if source != u or k != rank or not 0 <= v < n or u == v or (u,v) in used:
                raise ValueError("invalid rank fixture")
    rows.sort(key=lambda row: (sha256(packed(row)).digest(), packed(row)))
    write_group(directory, "rank", rows, EXPECTED[region])
    (directory / "rank-groups.bin").write_bytes(b"".join(struct.pack("<I", r) for _,_,r in rows))


if __name__ == "__main__":
    for name in sys.argv[1:] or ("NY", "BAY", "directed"):
        prepare(name)
