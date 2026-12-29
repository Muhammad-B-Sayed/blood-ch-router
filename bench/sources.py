"""Fetch the two C++/KIT source trees at reviewed commits into ignored build space."""

import hashlib
import io
from pathlib import Path
import tarfile
import urllib.request

ROOT = Path("build/m4")
SOURCES = [
    (
        "RoutingKit/RoutingKit",
        "a413c4647b4c0663d95e1f08ecedc011689ea6c0",
        "6fbe003fe7fd3a9a5835086c3ad9c374d4379537c4d1fe71f2238ed587c78d63",
        "rk",
        "",
    ),
    (
        "kit-algo/rust_road_router",
        "f7da6d1e1f0f317042dd0198ca8b062ebd215694",
        "23023f72cba205b430ea8f1ec7786c3376ccb670a0dd077eb5adaf33c262767a",
        "kit",
        "engine/",
    ),
]


def extract(repo, rev, expected, name, part):
    archive = ROOT / f"{name}.tgz"
    if not archive.exists():
        with urllib.request.urlopen(
            f"https://codeload.github.com/{repo}/tar.gz/{rev}", timeout=60
        ) as src:
            data = src.read(16 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"unexpected archive for {name}")
        archive.write_bytes(data)
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"unexpected cached bytes for {name}")
    folder = ROOT / name
    prefix = f"{repo.split('/')[1]}-{rev}/{part}"
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tree:
        for member in tree:
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            relative = Path(member.name[len(prefix) :])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("invalid archive member")
            dest = folder / relative
            dest.parent.mkdir(exist_ok=True, parents=True)
            contents = tree.extractfile(member).read()
            if dest == ROOT / "kit/src/lib.rs":
                contents = b"#![feature(impl_trait_in_assoc_type)]\n" + contents
            if dest == ROOT / "kit/src/algo/hl.rs":
                contents = contents.replace(b"dir.group_by_mut(", b"dir.chunk_by_mut(")
            if not dest.exists() or dest.read_bytes() != contents:
                dest.write_bytes(contents)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    for spec in SOURCES:
        extract(*spec)
