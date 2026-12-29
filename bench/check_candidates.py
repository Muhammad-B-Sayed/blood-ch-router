"""Prove zero allocations, bounded failure and exact one-way paths for the trial binaries."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from candidates import four_way, separate_parents, reuse_validation
from freeze import TRIALS, create
from qualify import BUILD, artifacts, validate, digest


def exercise(engine):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in ("workspace.blood", "package.lock"):
            shutil.copy(name, folder)
        root = folder / "crates"
        shutil.copytree(
            "crates", root, ignore=shutil.ignore_patterns("*hub*.blood", "*_tests.blood")
        )
        source = Path("bench/candidate_test.blood").read_text()
        fixture = bytes.fromhex(
            json.loads(Path("tests/packed/bytes.json").read_text())["chain.ch01"]
        )
        source = source.replace("FIXTURE", ",".join(map(str, fixture)))
        if "lean" in engine:
            reuse_validation(root)
        if "four" in engine:
            four_way(root / "ch_query/rank_heap.blood")
        if "split" in engine:
            separate_parents(root)
            source = source.replace("graph_csr.Label", "Hot").replace(
                "graph_csr.empty_label()",
                "Hot { distance: std.u64.MAX, epoch: 0, position: std.u32.MAX }",
            )
        (root / "ch_query/candidate_tests.blood").write_text(source)
        subprocess.run(
            [
                "blood",
                "--frozen",
                "test",
                "--engine",
                "native",
                "--release",
                "-k",
                "isolated candidate",
            ],
            env=dict(os.environ, BLOOD_CPU="native", BLOOD_NO_VERDICT_CACHE="1"),
            cwd=folder,
            check=True,
        )
    validate("directed", engine, "release")
    directory = BUILD / "release/directed" / engine
    path = directory / "gate.json"
    path.unlink(missing_ok=True)
    create(
        path,
        dict(
            artifacts=artifacts(engine, "release"),
            directed=digest(directory / "ok.json"),
            test=digest(Path("bench/candidate_test.blood")),
        ),
    )


if __name__ == "__main__":
    for name in sys.argv[1:] or TRIALS:
        print("checking", name, flush=True)
        exercise(name)
