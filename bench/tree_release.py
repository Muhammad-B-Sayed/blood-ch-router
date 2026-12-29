"""Freeze, replay and audit the native tree experiment without touching the v1 data."""

import json
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile

import audit
import freeze
import measure
import qualify
import tune
from freeze import command, create, load, require
from qualify import digest
from tree import FROZEN, PROGRAM, REGIONS, WORK, OSM

# Only the directed-qualified competitors determine success. Include KIT's
# symmetric variant as a separate check on these particular graphs.
ENGINES = ["tree", "rk", "kit-directed", "kit-perfect", "blood-four"]


def sources():
    paths = [
        "crates",
        "bench",
        "package.lock",
        "workspace.blood",
        "tests/packed",
        "tools/tree",
        "tools/reservation.py",
        "docs/PACKED_VERIFICATION.md",
        "docs/REGIONS.md",
        "data",
        ":(exclude)bench/results",
        ":(exclude)bench/v2-results",
    ]
    files = command("git", "ls-files", "--", *paths).splitlines()
    files = [f for f in files if not f.startswith(("bench/results/", "bench/v2-results/"))]
    require(
        not command("git", "diff", "HEAD", "--name-only", "--", *files),
        "commit changes before freezing",
    )
    require(
        not command("git", "ls-files", "--others", "--exclude-standard", "--", *paths),
        "untracked source",
    )
    return {k: digest(Path(k)) for k in files}


def manifest(revision):
    previous = load(FROZEN)
    checked = load(WORK / "checks.json")
    require(set(checked) == {"tiny", "directed", *REGIONS, *OSM}, "missing qualification")
    for region, info in checked.items():
        require(info["binary"] == digest(PROGRAM), "binary changed")
        require(info["debug"] == digest(WORK / "tree-dev"), "qualification binary changed")
        counts = {"tiny": {"test": 25}, **{k: {"final": 10000} for k in ("directed", *OSM)}}.get(
            region, freeze.SIZES
        )
        require(
            info["checks"] == {g + "-" + k: n for g, n in counts.items() for k in freeze.MODES},
            "missing check",
        )
    data = {
        "commit": revision,
        "baseline": digest(FROZEN),
        "main": ENGINES,
        "shared": [],
        "sources": sources(),
        "tools": [
            command("blood", "--version").splitlines()[0],
            platform.release(),
            command("c++", "--version").splitlines()[0],
            command("rustc", "+nightly-2026-08-15", "--version"),
        ],
        "cpu": next(
            x.split(":", 1)[1].strip()
            for x in Path("/proc/cpuinfo").read_text().splitlines()
            if x.startswith("model name")
        ),
        "checks": checked,
        "regions": {},
    }
    for region in REGIONS:
        files = freeze.inputs(region)
        require(
            files == previous["regions"][region]["files"],
            "changed graph, order, reference or pairs",
        )
        tree = checked[region]
        require(
            tree["graph"] == files["graph.bin"] and tree["order"] == files["common.bin"],
            "different tree input",
        )
        indexes = {"tree": tree}
        for name in [*ENGINES[1:], "blood"]:
            info = previous["regions"][region]["indexes"][name]
            require(info["artifacts"] == qualify.artifacts(name, "release"), "rival binary changed")
            indexes[name] = info
        data["regions"][region] = {"files": files, "indexes": indexes}
    return data


def replay(frozen):
    require(frozen["main"] == ENGINES and frozen["shared"] == [], "engine list")
    require(frozen["baseline"] == digest(FROZEN), "baseline changed")
    require(audit.replay_trial("confirmation", "tree"), "failed confirmation")
    base = load(FROZEN)
    for region in REGIONS:
        entry = frozen["regions"][region]
        previous = base["regions"][region]
        require(entry["files"] == previous["files"], "different datasets")
        require(
            all(entry["indexes"][e] == previous["indexes"][e] for e in ENGINES[1:]),
            "different rivals",
        )
        require(entry["indexes"]["tree"] == frozen["checks"][region], "different tree")
        require(entry["indexes"]["blood"] == previous["indexes"]["blood"], "different control")
        results = audit.replay_region(frozen, region)
        metadata = load(freeze.ROOT / "final" / region / "engines.json")
        require(
            metadata["tree"]["snapshotBytes"] == frozen["checks"][region]["size"],
            "snapshot accounting",
        )
        print(json.dumps(dict(region=region, metadata=metadata)))
        for row in audit.report(region, results):
            if row["group"] != "final":
                print(json.dumps(row))
        for kind in freeze.MODES:
            cells = {e: results["main", kind, e, "final"] for e in ENGINES}
            stats = {
                e: {k: statistics.median_low([row[k] for row in runs]) for k in runs[0]}
                for e, runs in cells.items()
            }
            wins = {
                e: sum(
                    a["median"] < b["median"] for a, b in zip(cells["tree"], cells[e], strict=True)
                )
                for e in ENGINES[1:]
            }
            print(json.dumps(dict(region=region, kind=kind, stats=stats, wins=wins)))


if __name__ == "__main__":
    require(
        "ROUTER_RESULTS" in os.environ and freeze.ROOT.resolve() != FROZEN.parent.resolve(),
        "choose a separate result directory",
    )
    target = freeze.ROOT / "tree.json"
    if sys.argv[1:] == ["freeze"]:
        create(target, manifest(command("git", "rev-parse", "HEAD")))
    elif sys.argv[1:] == ["audit"]:
        replay(load(target))
    elif sys.argv[1:2] == ["final"]:
        measure.pin()
        frozen = load(target)
        require(
            command("git", "rev-parse", "HEAD:" + target.as_posix())
            == command("git", "hash-object", str(target)),
            "commit the manifest first",
        )
        require(manifest(frozen["commit"]) == frozen, "input drift")
        regions = sys.argv[2:] or REGIONS
        require(all(k in REGIONS for k in regions), "unknown region")
        with tempfile.TemporaryDirectory(dir=WORK) as scratch:
            measure.BUILD = tune.BUILD = Path(scratch)
            if not (freeze.ROOT / "trials" / "confirmation").exists():
                tune.experiment(frozen, "confirmation", "tree")
            require(audit.replay_trial("confirmation", "tree"), "control trial failed")
            cells = load(freeze.ROOT / "trials" / "confirmation" / "cells.json")
            require(all(cell["accept"] for cell in cells.values()), "unconfirmed timing")
            for region in regions:
                measure.final(region, frozen)
    else:
        raise ValueError("expected freeze, final [NY|BAY] or audit")
