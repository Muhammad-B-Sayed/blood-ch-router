"""Make cacheable, independently bounded gzip parts for plain static hosting."""

from hashlib import sha256
import gzip
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zipfile

BUILD = Path("build")
OUT = BUILD / "web-demo"
LIMIT = 24 * 1024 * 1024
PART = 8 * 1024 * 1024


def digest(data):
    return sha256(data).hexdigest()


def pieces(out, name, raw):
    files = []
    for i in range(0, len(raw), PART):
        block = raw[i : i + PART]
        packed = gzip.compress(block, compresslevel=7, mtime=0)
        # .bin keeps the host from treating the gzip stream as HTTP encoding.
        fingerprint = digest(packed)
        path = f"{name}-{i // PART}-{fingerprint[:16]}.bin"
        if len(packed) > LIMIT or gzip.decompress(packed) != block:
            raise ValueError("invalid compressed part")
        (out / path).write_bytes(packed)
        files.append(dict(url=path, size=len(packed), length=len(block), hash=fingerprint))
    return files


def assets(out, region, expected):
    root = BUILD / "regions" / region
    data = (root / "roads.ch01").read_bytes()
    points = (root / "roads.co01").read_bytes()
    if digest(data) != expected:
        raise ValueError(f"wrong index for {region}")
    n, m = struct.unpack_from("<II", data, 12)
    if (
        len(points) != 48 + 8 * n
        or points[:4] != b"CO01"
        or points[16:48] != data[104:136]
        or sha256(points[48:]).digest() != data[136:168]
    ):
        raise ValueError(f"wrong coordinates for {region}")
    files = {
        "index": pieces(out, region + "-roads", data),
        "coords": pieces(out, region + "-points", points),
    }
    if region == "TO":
        classes = (root / "classes.bin").read_bytes()
        source = json.loads(Path("data/toronto/source.json").read_text())
        if len(classes) != m or digest(classes) != source["files"]["classes.bin"]["sha256"]:
            raise ValueError("wrong road styles")
        files["classes"] = pieces(out, "TO-classes", classes)
    size = sum(part["size"] for items in files.values() for part in items)
    print(region, n, "nodes,", m, "arcs,", size, "compressed bytes", flush=True)
    return dict(files=files, size=size, id=data[104:136].hex())


def main():
    # Never publish a partial bundle or include another project's files.
    checks = json.loads(Path("data/toronto/verification.json").read_text())
    dimacs = json.loads(Path("bench/results/final.json").read_text())["regions"]
    pins = {"TO": checks["index"], **{k: dimacs[k]["files"]["roads.ch01"] for k in ("NY", "BAY")}}
    with tempfile.TemporaryDirectory(dir=BUILD) as stage:
        root = Path(stage)
        out = root / "site"
        out.mkdir()
        module = (BUILD / "ch_kernel.wasm").read_bytes()
        (out / f"ch_kernel-{digest(module)[:16]}.wasm").write_bytes(module)
        config = {key: assets(out, key, pin) for key, pin in pins.items()}
        (root / "catalog.json").write_text(json.dumps(config, separators=(",", ":")))
        shutil.copyfile("data/toronto/NOTICE.txt", out / "NOTICE.txt")
        with zipfile.ZipFile(out / "toronto-data.zip", "w", compression=zipfile.ZIP_STORED) as z:
            for name in (
                "graph.bin.gz",
                "coords.bin.gz",
                "osm-ids.bin.gz",
                "classes.bin.gz",
                "source.json",
                "NOTICE.txt",
                "README.md",
            ):
                z.write(Path("data/toronto") / name, name)
        subprocess.run(["node", "demo/build.mjs", "--web", root], check=True)
        for file in out.iterdir():
            if not file.is_file() or not 0 < file.stat().st_size <= LIMIT:
                raise ValueError(f"invalid asset {file.name}")
        if OUT.is_symlink():
            raise ValueError("refusing to replace a symlink")
        if OUT.exists():
            if (
                not (OUT / "index.html").exists()
                or 'name="route-atlas-build"' not in (OUT / "index.html").read_text()
            ):
                raise ValueError("unexpected output directory")
            OUT.rename(root / "old")
        try:
            out.rename(OUT)
        except OSError:
            if (root / "old").exists():
                (root / "old").rename(OUT)
            raise
    print(OUT, "largest asset", max(f.stat().st_size for f in OUT.iterdir()), "bytes")


if __name__ == "__main__":
    main()
