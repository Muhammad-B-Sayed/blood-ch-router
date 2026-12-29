"""Copy the pinned browser distributions and their licenses. No package scripts."""

import base64
import hashlib
from pathlib import Path
import tarfile
from urllib.request import urlopen

PACKAGES = {
    "maplibre": (
        "maplibre-gl/-/maplibre-gl-5.24.2.tgz",
        "DDk/s+91kHQ7FTz967meLpVdb1+H0g8Sn6izPaT7Mlm2LUcOk+VqcMjiTxoMuWsnvTnrkcIEgDSx7hIVAcqWWQ==",
        {
            "dist/maplibre-gl.js": "maplibre-5.24.2.js",
            "dist/maplibre-gl.css": "maplibre-5.24.2.css",
            "LICENSE.txt": "MapLibre.txt",
            "dist/LICENSE.txt": "MapLibre-dependencies.txt",
        },
    ),
    "inter": (
        "@fontsource-variable/inter/-/inter-6.0.1.tgz",
        "VFakf7imBMTVCdtuReS2pq/Bg7oD+aN6iEl50LgA9Xtw8+IiI94JDRfTNhzbtSrOB5a30GddSB0xLOxqvaa8Hw==",
        {"files/inter-latin-wght-normal.woff2": "inter-6.0.1.woff2", "LICENSE": "Inter.txt"},
    ),
}


def vendor(out):
    cache = Path("build/atlas")
    cache.mkdir(exist_ok=True, parents=True)
    for package, (url, digest, members) in PACKAGES.items():
        archive = cache / (package + ".tgz")
        if not archive.exists():
            with urlopen("https://registry.npmjs.org/" + url, timeout=90) as response:
                data = response.read(16 * 1024 * 1024)
            if hashlib.sha512(data).digest() != base64.b64decode(digest):
                raise ValueError(f"unexpected download for {package}")
            archive.write_bytes(data)
        with archive.open("rb") as f:
            if hashlib.file_digest(f, "sha512").digest() != base64.b64decode(digest):
                raise ValueError(f"unexpected archive for {package}")
        with tarfile.open(archive) as tgz:
            for src, name in members.items():
                with tgz.extractfile("package/" + src) as f:
                    (out / name).write_bytes(f.read())
