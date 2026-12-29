"""Make cacheable, independently bounded gzip parts for plain static hosting."""

from hashlib import sha256
import gzip
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile

from toronto import CITIES, directory
from web_vendor import vendor

BUILD = Path("build")
OUT = BUILD / "web-demo"
LIMIT = 24_000_000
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
        if len(packed) >= LIMIT or gzip.decompress(packed) != block:
            raise ValueError("invalid compressed part")
        (out / path).write_bytes(packed)
        files.append(dict(url=path, size=len(packed), length=len(block), hash=fingerprint))
    return files


def assets(out, region, expected):
    root = BUILD / "regions" / region
    data = (root / "roads.ch01").read_bytes()
    points = (root / "roads.co01").read_bytes()
    if (
        digest(data) != expected["index"]
        or digest(points) != expected["coordinates"]
        or struct.unpack_from("<I", data, 172)[0] != 1
    ):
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
    size = sum(part["size"] for items in files.values() for part in items)
    print(region, n, "nodes,", m, "arcs,", size, "compressed bytes", flush=True)
    inputs = directory(region)[0]
    meta = json.loads((inputs / "source.json").read_text())
    archive = inputs.name + "-data.zip"
    with zipfile.ZipFile(out / archive, "w", compression=zipfile.ZIP_STORED) as z:
        for name in (
            "graph.bin.gz",
            "coords.bin.gz",
            "osm-ids.bin.gz",
            "classes.bin.gz",
            "source.json",
            "NOTICE.txt",
            "README.md",
        ):
            z.write(inputs / name, name)
    return dict(
        files=files,
        size=size,
        id=data[104:136].hex(),
        archive=archive,
        anchor=meta["example"]["nodes"][0],
        bounds=[v / 1e6 for v in meta["bounds"]],
    )


def main():
    # Never publish a partial bundle or include another project's files.
    pins = {
        city: json.loads((directory(city)[0] / "verification.json").read_text()) for city in CITIES
    }
    with tempfile.TemporaryDirectory(dir=BUILD) as stage:
        root = Path(stage)
        out = root / "site"
        out.mkdir()
        module = (BUILD / "ch_kernel.wasm").read_bytes()
        (out / f"ch_kernel-{digest(module)[:16]}.wasm").write_bytes(module)
        config = {key: assets(out, key, pin) for key, pin in pins.items()}
        (root / "catalog.json").write_text(json.dumps(config, separators=(",", ":")))
        vendor(out)
        (out / "_headers").write_bytes(Path("demo/_headers").read_bytes())
        (out / "NOTICE.txt").write_text(
            "\n".join((directory(city)[0] / "NOTICE.txt").read_text() for city in CITIES)
        )
        subprocess.run(["node", "demo/build.mjs", "--web", root], check=True)
        for file in out.iterdir():
            if not file.is_file() or not 0 < file.stat().st_size < LIMIT:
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
