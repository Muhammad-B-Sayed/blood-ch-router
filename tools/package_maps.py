"""Create two portable archives, one for file:// and one for a static host."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile

BUILD = Path("build")
SITE = BUILD / "web-demo"


def digest(path):
    with path.open("rb") as f:
        return sha256_file(f)


def sha256_file(f):
    h = sha256()
    while chunk := f.read(1024 * 1024):
        h.update(chunk)
    return h.hexdigest()


def archive(name, files, readme=None):
    # Compare each archived file with its source before replacing a previous build.
    with TemporaryDirectory(dir=BUILD) as tmp:
        dest = Path(tmp) / name
        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            if readme:
                z.writestr("Open me.txt", readme)
                z.writestr(
                    "SHA256SUMS", "".join(f"{digest(path)}  {key}\n" for key, path in files.items())
                )
            for key, path in files.items():
                z.write(path, key)
        with zipfile.ZipFile(dest) as z:
            for key, path in files.items():
                with z.open(key) as f:
                    if sha256_file(f) != digest(path):
                        raise ValueError(f"archive mismatch for {key}")
        print(name, dest.stat().st_size, "bytes", digest(dest))
        dest.replace(BUILD / name)


def main():
    archive("web-demo.zip", {p.name: p for p in sorted(SITE.iterdir())})
    offline = {name: BUILD / name for name in ("map.html", "ch_kernel.wasm")}
    for region in ("TO", "NYC", "SF"):
        for name in ("roads.ch01", "roads.co01"):
            offline[f"{region}/{name}"] = BUILD / "regions" / region / name
    for name in ("NOTICE.txt", "toronto-data.zip", "new-york-data.zip", "bay-area-data.zip"):
        offline[name] = SITE / name
    archive(
        "route-atlas.zip",
        offline,
        """Offline route atlas

Extract this archive first. Open map.html in Chromium.
Choose ch_kernel.wasm. Then select both files inside TO, NYC or SF.
Pick two points, drag to pan and scroll to zoom. In Toronto, try the
one-way street example, then reverse the trip to see the detour.

TO covers Toronto, NYC covers New York and SF covers the central Bay Area.
Typical daytime estimates account for road type, urban congestion
and intersection delays.
No driving directions, live traffic or turn restrictions.
See NOTICE.txt for sources and licensing.

Maps © OpenStreetMap contributors
https://www.openstreetmap.org/copyright
""".strip()
        + "\n",
    )


if __name__ == "__main__":
    main()
