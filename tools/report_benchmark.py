"""Render result tables from verified raw passes. Run inside one Blood slot."""

from pathlib import Path
import statistics
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from audit import replay_region, report, verify_trials, verify_inputs
from freeze import MODES, REGION_NAMES, REGIONS, ROOT, load, require
from measure import summary
from tune import TRIALS


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|---|" + "---:|" * (len(head) - 1))
    for row in rows:
        require(len(row) == len(head), "table length")
        print("| " + " | ".join(map(str, row)) + " |")
    print()


def us(ns):
    return f"{ns / 1000:,.3f}"


def seconds(ns):
    return f"{ns / 1e9:.4f}"


def timings(rows, names):
    for key in names:
        info = rows[key, "final"]
        yield [
            key,
            *(us(info[k]) for k in ("median", "mean", "p95", "p99", "batch")),
            f"{us(info['low'])} to {us(info['high'])}",
            info["passes"],
        ]


def buckets(rows, names):
    for name in names:
        yield [
            name,
            *(
                us(rows[name, str(rank)][k])
                for rank in (64, 4096, 65536)
                for k in ("median", "p95")
            ),
        ]


def stage_rows(engines):
    for name, data in engines.items():
        costs = data["ns"]
        stages = ", ".join(
            key + " " + seconds(n) for key, n in costs.items() if key != "layout-call"
        )
        yield [
            name,
            stages,
            f"{data['snapshotBytes']:,}",
            f"{data['residentKiB']['VmRSS'] / 1024:.1f}",
            f"{data['endKiB']['VmHWM'] / 1024:.1f}",
            data["clockNs"],
            *(us(data["first"][kind]) if kind in data["first"] else "n/a" for kind in MODES),
        ]


def region_results(frozen, region):
    results = list(report(region, replay_region(frozen, region)))
    print(f"## {region}\n")
    for group, label in [("main", "Per-engine order"), ("shared", "Common CCH order")]:
        for kind in MODES:
            rows = {
                (r["name"], r["group"]): r
                for r in results
                if r["kind"] == kind and r["category"] == group
            }
            names = [name for name in frozen[group] if (name, "final") in rows]
            print(f"### {label}, {kind}\n")
            table(
                ["Engine", "Median", "Mean", "p95", "p99", "Batch mean", "Median range", "Passes"],
                timings(rows, names),
            )
            table(
                [
                    "Engine",
                    "64 median",
                    "64 p95",
                    "4,096 median",
                    "4,096 p95",
                    "65,536 median",
                    "65,536 p95",
                ],
                buckets(rows, names),
            )
    print("### Preparation and first calls\n")
    engines = load(ROOT / "final" / region / "engines.json")
    table(
        [
            "Engine",
            "Stages in seconds",
            "Snapshot bytes",
            "Ready MiB",
            "Peak MiB",
            "Clock ns",
            "First distance µs",
            "First path µs",
        ],
        stage_rows(engines),
    )
    print("The Wasm layout call took", engines["wasm"]["ns"]["layout-call"], "ns on average.\n")
    reference = load(ROOT / "reference" / region / "raw.json")
    print(
        f"Blood CH preparation took {seconds(reference['buildNs'])} seconds. "
        f"Packing took {seconds(reference['packNs'])} seconds.\n"
    )
    data = (REGIONS / region / "final.bin").read_bytes()[: 128 * 8]
    sources = len({s for s, _ in struct.iter_unpack("<II", data)})
    print(f"### Reference sample of 128 trips from {sources} distinct sources\n")
    rows = []
    for j, name in enumerate(
        ["Target-terminating Dijkstra", "Packed CH baseline", "Full-row pkg/graph"], 1
    ):
        stats = summary([r[j] for r in reference["rows"]])
        rows.append([name, us(stats["median"]), us(stats["p95"])])
    table(["Engine", "Median µs", "p95 µs"], rows)


def main():
    frozen = load(ROOT / "final.json")
    selected = verify_trials()
    verify_inputs(frozen, selected)
    print("# Regional measurements\n")
    print(
        f"CPU {frozen['cpu']}. Linux {frozen['kernel']}. "
        f"The selected native CH configuration was `{selected}`.\n"
    )
    print(" / ".join(frozen["tools"]) + "\n")
    print(
        "All query times are microseconds unless marked otherwise. Each statistic is the lower median "
        "of the same statistic across balanced passes. Batch mean uses separate whole-pass clocks. "
        "The trip groups have 10,000 random pairs or 256 at each Dijkstra rank.\n"
    )
    print(
        "The two hub rows use additional per-vertex indexes. The KIT perfect row applies only to "
        "symmetric graphs. Rodeapps returns nodes alone. See the [method](BENCHMARK.md), "
        "[engine names](RIVALS.md), [Rust build notes](RUST_BENCH.md) and [samples](../bench/results/).\n"
    )
    print("## Tuning\n")
    print(
        "Each cell shows the median paired saving in percent and the number of wins out of nine. "
        "Negative values mean the candidate took longer. See the raw passes for repeated borderline losses.\n"
    )
    columns = [r + "-" + m for r in REGION_NAMES for m in MODES]
    rows = []
    for tag in (*TRIALS, "confirmation"):
        if tag == "confirmation" and not load(ROOT / "selection.json")["accepted"]:
            continue
        cells = load(ROOT / "trials" / tag / "cells.json")
        rows.append(
            [tag, *[f"{cells[key]['gain']:.2f}% / {cells[key]['wins']}" for key in columns]]
        )
    table(["Change", *columns], rows)
    for region in REGION_NAMES:
        region_results(frozen, region)


if __name__ == "__main__":
    main()
