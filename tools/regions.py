"""Prepare checked DIMACS inputs for the native builder. Run in a Blood slot."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import urllib.request

MIRROR = "https://raw.githubusercontent.com/lbwang95/RSP/759fe271012e2407220da9c8811e1e141ca278ff/data"
RAW = {
    "USA-road-t.NY.gr": "948377c7f0a974bdb0a9be76fd5b7ceff95bb78c2a011fa6661bde2f2f06f732",
    "USA-road-d.NY.co": "c39ec9b87c66d6e254f80cd3cfe20c7eb3c5ce4aca4063dc2efc228ab12fa95f",
    "USA-road-t.BAY.gr": "272f13715fa70a0d029193fa8cac70f4510fa4cadfd8d96b14198f19df20ac75",
    "USA-road-d.BAY.co": "5446a3b07e99a6fbf2aa091bd7095b55e4ba77bb94ac9865133b6b9af98af153",
}
SIZES = {"NY": (264346, 733846, 730100), "BAY": (321270, 800172, 794830)}
DIGESTS = {
    "NY": "427c551ab05d5616f629df231cba873e1935856b95b4f6b8da81256bc6df0591",
    "BAY": "501c3b1482e105387798a0fdde34f5ef9ca8b7a4af1929ac52417c2f8e2a4e40",
    "directed": "5f4c698a0e8c80699e980bdcee20c3c65f17c16ea99b214a0458e69bd1e955cc",
}
COORDS = {
    "NY": "664b8d3ef94919216e514eaf6409b7fbfe5ace89911c2e60daf7ed6a2be6a8c0",
    "BAY": "8332b8c55fcc9fa51fd92fead71f50e578025adfbf58d6cbfe0b7ee2a8df4903",
}
ROOT = Path("build/regions")


def require(ok, text):
    if not ok:
        raise ValueError(text)


def checked_input(region, name):
    path = ROOT / name
    if not path.exists():
        temp = path.with_suffix(".part")
        try:
            with urllib.request.urlopen(f"{MIRROR}/{region}/{name}", timeout=60) as src, temp.open("wb") as dst:
                while block := src.read(65536):
                    require(dst.tell() + len(block) < 20_000_000, "unexpected input length")
                    dst.write(block)
            require(file_hash(temp) == RAW[name], "unexpected mirror bytes")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    require(file_hash(path) == RAW[name], f"wrong input bytes for {name}")
    return path


def file_hash(path):
    h = sha256()
    with path.open("rb") as fd:
        while block := fd.read(65536):
            h.update(block)
    return h.hexdigest()


def records(path, header, tag):
    seen = False
    with path.open() as f:
        for line in f:
            fields = line.split()
            if not fields or fields[0] == "c":
                continue
            if not seen:
                require(fields == header.split(), "bad header")
                seen = True
                continue
            require(len(fields) == 4 and fields[0] == tag, "bad row")
            yield tuple(map(int, fields[1:]))
    require(seen, "missing header")


def prepare(label):
    region = "NY" if label == "directed" else label
    n, count, unique = SIZES[region]
    co = checked_input(region, f"USA-road-d.{region}.co")
    gr = checked_input(region, f"USA-road-t.{region}.gr")
    seen = bytearray(n)
    coords = bytearray(n*8)
    for i, x, y in records(co, f"p aux sp co {n}", "v"):
        require(1 <= i <= n and not seen[i-1], "invalid coordinate ID")
        require(abs(x) <= 180000000 and abs(y) <= 90000000, "invalid coordinate")
        seen[i-1] = 1
        struct.pack_into("<ii", coords, 8*(i-1), x, y)
    require(all(seen) and sha256(coords).hexdigest() == COORDS[region], "wrong coordinate mapping")
    roads = {}
    total = 0
    for i, j, w in records(gr, f"p sp {n} {count}", "a"):
        require(1 <= i <= n and 1 <= j <= n and i != j and 0 < w < 2**32, "bad road")
        total += 1
        key = (i-1)*n+j-1
        roads[key] = min(w, roads.get(key, w))
    require(total == count and len(roads) == unique, "wrong raw or canonical count")
    require(all(roads.get(k%n*n+k//n) == w for k, w in roads.items()), "unexpected asymmetric input")
    if label == "directed":
        roads = {k:w+(7*(k//n)+3*(k%n))%13 for k,w in roads.items() if (31*(k//n)+17*(k%n))%11}
        missing = sum(k%n*n+k//n not in roads for k in roads)
        unequal = sum(roads.get(k%n*n+k//n,w) != w for k,w in roads.items())
        require((len(roads),missing,unequal) == (663437,64197,581694), "directed counts")
    out = ROOT / label
    out.mkdir(exist_ok=True)
    temp = out / "graph.tmp"
    digest = sha256()
    with temp.open("wb") as f:
        f.write(struct.pack("<II",n,len(roads)))
        for k in sorted(roads):
            record = struct.pack("<III", k//n, k%n, roads[k])
            digest.update(record)
            f.write(record)
    require(digest.hexdigest() == DIGESTS[label], "unexpected sorted edges")
    temp.replace(out / "graph.bin")
    (out / "coords.bin").write_bytes(coords)
    print(label,n,len(roads),digest.hexdigest(),flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True,exist_ok=True)
    for label in sys.argv[1:] or ("NY","BAY","directed"):
        prepare(label)
