"""Bind each timed run to checked programs, index fingerprints and pair order."""

from pathlib import Path
import hashlib
import json
import os
import platform
import struct
import subprocess
import sys

from qualify import (
    BUILD,
    CH,
    COMMON,
    ORDERS,
    SHARED_ORDER,
    REGIONS,
    SPEC,
    VARIANTS,
    artifacts,
    digest,
    index_hash,
    index_path,
    types,
)

SIZES = {"final": 10000, "rank": 768, "warm": 1024, "tune": 2048}
REGION_NAMES = ("NY", "BAY")
MODES = ("distance", "path")
TRIALS = ["blood", *VARIANTS]
SHARED = [*COMMON, "kit", "kit-perfect", "kit-directed"]
ROOT = Path(os.environ.get("ROUTER_RESULTS", "bench/results"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text())


def create(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def inputs(region):
    root = REGIONS / region
    files = {
        name: digest(root / name)
        for name in [
            "roads.ch01",
            "final.answers",
            "graph.bin",
            "coords.bin",
            "common.bin",
            "order.bin",
            "rank-groups.bin",
            *(f"{g}.bin" for g in SIZES),
        ]
    }
    regions = Path("docs/REGIONS.md").read_text()
    graph = (root / "graph.bin").read_bytes()
    n, m = struct.unpack_from("<II", graph)
    require(
        len(graph) == 8 + 12 * m
        and hashlib.sha256(graph[8:]).hexdigest() in regions
        and files["coords.bin"] in regions,
        "regional identity",
    )
    require(files["roads.ch01"] in SPEC and files["order.bin"] == ORDERS[region], "index/order")
    order = (root / "common.bin").read_bytes()
    require(
        files["common.bin"] == SHARED_ORDER[region]
        and len(order) == n * 4
        and sorted(x[0] for x in struct.iter_unpack("<I", order)) == list(range(n)),
        "common order is not a permutation",
    )
    used = set()
    for group, count in SIZES.items():
        name = group + ".bin"
        data = (root / name).read_bytes()
        pairs = set(struct.iter_unpack("<II", data))
        require(
            files[name] in SPEC
            and len(data) == 8 * count
            and len(pairs) == count
            and not pairs.intersection(used)
            and all(a < n and b < n and a != b for a, b in pairs),
            f"bad {name}",
        )
        used.update(pairs)
    ranks = {
        (a, b): r
        for a, b, r in (
            map(int, line.split())
            for line in Path(f"tests/packed/{region}.ranks").read_text().splitlines()
        )
    }
    rank_order = [ranks[p] for p in struct.iter_unpack("<II", (root / "rank.bin").read_bytes())]
    require(
        struct.pack("<768I", *rank_order) == (root / "rank-groups.bin").read_bytes(), "rank mix"
    )
    answers = (root / "final.answers").read_bytes()
    costs = bytearray()
    p = 0
    for _ in range(SIZES["final"]):
        d, _, count = struct.unpack_from("<QII", answers, p)
        costs.extend(struct.pack("<Q", d))
        p += 16 + 4 * (count + max(0, count - 1))
    from qualify import expected

    require(
        p + 112 == len(answers) and hashlib.sha256(costs).hexdigest() == expected(region, "final"),
        "wrong reference answers",
    )
    files["sampleCosts"] = hashlib.sha256(costs[: 128 * 8]).hexdigest()
    return files


def checked(region, engine, profile):
    folder = BUILD / profile / region / engine
    info = load(folder / "ok.json")
    groups = {"test": 25} if region == "tiny" else SIZES
    require(
        info["checks"] == {g + "-" + kind: n for g, n in groups.items() for kind in types(engine)},
        f"{region} {engine} incomplete qualification",
    )
    require(info["artifacts"] == artifacts(engine, profile), f"{engine} was rebuilt")
    root = BUILD / "tiny" if region == "tiny" else REGIONS / region
    index = index_path(root, engine, folder / "index")
    require(info["index"] == index_hash(engine, index), f"{region} {engine} stale index")
    return info


def manifest(phase, selected):
    engines = (
        TRIALS
        if phase == "tune"
        else list(dict.fromkeys([selected, *CH, *COMMON, "hub", "faster-hub"]))
    )
    main = [selected if e == "blood" else e for e in CH]
    if phase == "final":
        main.extend(["hub", "faster-hub"])
    sources = [
        "crates",
        "workspace.blood",
        "package.lock",
        "bench",
        "demo/router.mjs",
        "tests/packed",
        "docs/PACKED_VERIFICATION.md",
        "docs/REGIONS.md",
    ]
    paths = command("git", "ls-files", "--", *sources).splitlines()
    paths = [p for p in paths if not p.startswith("bench/results/")]
    require(not command("git", "diff", "HEAD", "--name-only", "--", *paths), "commit changes first")
    require(
        not command(
            "git",
            "ls-files",
            "--others",
            "--exclude-standard",
            "--",
            "crates",
            "bench",
            ":(exclude)bench/results",
            "tests/packed",
        ),
        "uncommitted input",
    )
    meta = {
        "kind": phase,
        "engines": engines,
        "main": main if phase == "final" else [],
        "shared": SHARED if phase == "final" else [],
        "selection": selected,
        "sources": {p: digest(Path(p)) for p in paths},
        "cpu": next(
            x.split(":", 1)[1].strip()
            for x in Path("/proc/cpuinfo").read_text().splitlines()
            if x.startswith("model name")
        ),
        "kernel": platform.release(),
        "tools": [
            command(*args).splitlines()[0]
            for args in [
                ["blood", "--version"],
                ["rustc", "+nightly-2026-08-15", "--version"],
                ["c++", "--version"],
                ["clang", "--version"],
                ["node", "-v"],
                ["python3", "--version"],
            ]
        ],
        "regions": {},
    }
    for region in REGION_NAMES:
        files = inputs(region)
        indexes = {}
        for e in engines:
            profile = "release"
            info = checked(region, e, profile)
            if e != "kit-perfect":
                checked("tiny", e, profile)
            if not e.startswith(("blood", "wasm")) and e != "hub":
                debug = checked(region, e, "qualify")
                if e != "kit-perfect":
                    checked("tiny", e, "qualify")
                require(debug["index"] == info["index"], f"{region} {e} debug/release differ")
            if e.startswith("blood"):
                directory = BUILD / "release/directed" / e
                gate = load(directory / "gate.json")
                require(
                    gate["artifacts"] == info["artifacts"]
                    and gate["directed"] == digest(directory / "ok.json")
                    and gate["test"] == digest(Path("bench/candidate_test.blood")),
                    "missing candidate safety and directed checks",
                )
                info["directed"] = gate["directed"]
            if e.startswith("blood-"):
                base = indexes.get("blood") or checked(region, "blood", "release")
                for key, (cert, work) in info["certificates"].items():
                    original, counters = base["certificates"][key]
                    require(
                        cert == original and (e.endswith("-off") or work == counters),
                        f"{region} {e} {key} changed ties or work",
                    )
            if e.startswith("kit") or e.endswith("-common"):
                with (BUILD / "release" / region / e / "index").open("rb") as snapshot:
                    shared = (REGIONS / region / "common.bin").read_bytes()
                    if e.startswith(("rk-perfect", "rk-cch")):
                        if e.startswith("rk-perfect"):
                            snapshot.seek(24)
                            n = len(shared) // 4
                            ranks = struct.unpack(f"<{n}I", snapshot.read(len(shared)))
                            require(
                                all(
                                    ranks[u] == r
                                    for r, (u,) in enumerate(struct.iter_unpack("<I", shared))
                                ),
                                "different RK perfect order",
                            )
                        else:
                            require(snapshot.read(len(shared)) == shared, "different RK order")
                    else:
                        require(
                            snapshot.read(8) == struct.pack("<Q", len(shared) // 4)
                            and snapshot.read(len(shared)) == shared,
                            "different Rust order",
                        )
            indexes[e] = info
        meta["regions"][region] = {"files": files, "indexes": indexes}
    return meta


def verify(path):
    frozen = load(path)
    commit = frozen.pop("commit")
    require(
        not subprocess.call(["git", "merge-base", "--is-ancestor", commit, "HEAD"]),
        "unknown freeze",
    )
    require(
        manifest(frozen["kind"], frozen["selection"]) == frozen,
        "inputs or code changed since freeze",
    )
    require(
        not command("git", "diff", "HEAD", "--name-only", "--", str(path))
        and command("git", "ls-files", "--", str(path)),
        "commit freeze before measurement",
    )
    return frozen


if __name__ == "__main__":
    phase = sys.argv[1]
    require(phase in ("tune", "final"), "specify tune or final")
    selected = "blood" if phase == "tune" else load(ROOT / "selection.json")["selected"]
    require(selected in TRIALS, "unknown candidate")
    frozen = manifest(phase, selected)
    frozen["commit"] = command("git", "rev-parse", "HEAD")
    create(ROOT / (phase + ".json"), frozen)
