"""Independent native candidate. Keep tuning data separate from historical runs."""

from pathlib import Path
import subprocess
import sys
import tempfile

import measure
import qualify
from freeze import load, require, create
from qualify import digest, expected, SHARED_ORDER

WORK = Path("build/v2")
PROGRAM = WORK / "tree"
FROZEN = Path("bench/results/final.json")
REGIONS = ("NY", "BAY")


def check(region):
    root = qualify.BUILD / "tiny" if region == "tiny" else qualify.REGIONS / region
    groups = (
        ["test"]
        if region == "tiny"
        else ["final"]
        if region == "directed"
        else ["tune", "warm", "rank", "final"]
    )
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        folder = Path(folder)
        if region == "directed":
            for file in ("graph.bin", "final.bin"):
                (folder / file).symlink_to((root / file).resolve())
            (folder / "common.bin").symlink_to((root.parent / "NY/common.bin").resolve())
            root = folder
        if region != "tiny":
            require(
                digest(root / "common.bin")
                == SHARED_ORDER["NY" if region == "directed" else region],
                "order",
            )
        out = folder / "index"
        with subprocess.Popen(
            [PROGRAM, root, "tree", out, "check"],
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as p:
            try:
                ready = p.stdout.readline().split()
                require(ready[:1] == ["ready"], f"{region} startup failed")
                result = {
                    "index": digest(out),
                    "size": out.stat().st_size,
                    "arcs": int(ready[1]),
                    "binary": digest(PROGRAM),
                    "graph": digest(root / "graph.bin"),
                    "order": digest(root / "common.bin"),
                    "checks": {},
                }
                for group in groups:
                    for mode in ["distance", "path"]:
                        costs = out.with_suffix(".costs")
                        costs.unlink(missing_ok=True)
                        print("check", group, mode, file=p.stdin, flush=True)
                        count = (root / (group + ".bin")).stat().st_size // 8
                        require(
                            p.stdout.readline().split() == ["checked", str(count)],
                            f"{region} {group} {mode} route check",
                        )
                        require(
                            digest(costs) == expected(region, group),
                            f"{region} {group} {mode} cost check",
                        )
                        result["checks"][group + "-" + mode] = count
                print("quit", file=p.stdin, flush=True)
                require(p.wait(timeout=10) == 0, "exit code")
                print(region, result, flush=True)
                return result
            finally:
                if p.poll() is None:
                    p.terminate()


if __name__ == "__main__" and sys.argv[1:] == ["check"]:
    path = WORK / "checks.json"
    path.unlink(missing_ok=True)
    create(path, {name: check(name) for name in ("tiny", "directed", *REGIONS)})


def trial(name):
    """Screen only on the disjoint tuning stream, with all timing modes pinned."""
    measure.pin()
    run = WORK / name
    run.mkdir(exist_ok=False)
    frozen = load(FROZEN)
    checked = load(WORK / "checks.json")
    require(set(checked) == {"tiny", "directed", "NY", "BAY"}, "incomplete qualification")
    require(
        all(record["binary"] == digest(PROGRAM) for record in checked.values()), "unchecked build"
    )
    engines = ["tree", "rk", "kit-directed"]
    create(run / "checks.json", checked)
    for region in REGIONS:
        spec = frozen["regions"][region]
        root = qualify.REGIONS / region
        for file in ("graph.bin", "coords.bin", "order.bin", "common.bin", "tune.bin", "warm.bin"):
            require(digest(root / file) == spec["files"][file], "changed " + file)
        require(checked[region]["graph"] == spec["files"]["graph.bin"], "graph changed")
        require(checked[region]["order"] == spec["files"]["common.bin"], "order changed")
        for engine in engines[1:]:
            require(
                qualify.artifacts(engine, "release") == spec["indexes"][engine]["artifacts"],
                "changed " + engine,
            )
        spec["indexes"]["tree"] = checked[region]
        dest = run / region
        trace = measure.Trace(dest)
        with (
            trace.write() as emit,
            measure.servers(
                region, dict(zip(engines, engines)), frozen, run / ("live-" + region)
            ) as pool,
        ):
            for kind in ("distance", "path"):
                totals = {k: [] for k in pool}
                for repeat, order in enumerate(measure.rotation(engines)):
                    for pos, engine in enumerate(order):
                        row, samples = pool[engine].block("tune", kind)
                        row.update(repeat=repeat, position=pos)
                        emit(row, samples)
                        totals[engine].append(row["median"])
                print(
                    region,
                    kind,
                    {k: sorted(v)[2] for k, v in totals.items()},
                    "ns",
                    totals,
                    flush=True,
                )
            for engine in pool.values():
                engine.finish(["warm", "tune"])
            create(dest / "engines.json", {k: v.meta for k, v in pool.items()})
        measure.seal(dest)


if __name__ == "__main__" and sys.argv[1:2] == ["trial"]:
    trial(sys.argv[2])
