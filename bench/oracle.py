"""Reproduce independent costs using raw DIMACS arcs, including duplicates."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys

from qualify import BUILD, REGIONS, SPEC, digest, expected


def evaluate(job):
    region, group = job
    raw = REGIONS / f"USA-road-t.{region}.gr"
    if digest(raw) not in Path("docs/REGIONS.md").read_text():
        raise ValueError("unrecognized raw DIMACS graph")
    pairs = REGIONS / region / (group + ".bin")
    if digest(pairs) not in SPEC:
        raise ValueError("unrecognized pair list")
    query = "".join(f"{u} {v}\n" for u, v in struct.iter_unpack("<II", pairs.read_bytes()))
    answer = subprocess.run(
        [BUILD / "raw_check", raw, region, "pairs"],
        text=True,
        input=query,
        capture_output=True,
        check=True,
    )
    rows = [tuple(map(int, row.split())) for row in answer.stdout.splitlines()]
    if b"".join(struct.pack("<II", u, v) for u, v, _ in rows) != pairs.read_bytes():
        raise ValueError("missing or reordered pairs")
    costs = b"".join(struct.pack("<Q", cost) for _, _, cost in rows)
    checksum = sha256(costs).hexdigest()
    print(region, group, len(rows), checksum, flush=True)
    return checksum


if __name__ == "__main__":
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["c++", "-O3", "-std=c++17", "tests/packed/raw_check.cpp", "-o", BUILD / "raw_check"],
        check=True,
    )
    groups = sys.argv[1:] or ["warm", "tune", "rank", "final"]
    with ThreadPoolExecutor(3) as pool:
        jobs = [(region, group) for group in groups for region in ("NY", "BAY")]
        for key, value in zip(jobs, list(pool.map(evaluate, jobs))):
            if value != expected(*key):
                raise ValueError(f"{key} distance digest differs")
