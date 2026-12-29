"""Render result tables from verified raw passes. Run inside one Blood slot."""

from pathlib import Path
import hashlib
import json
from collections import defaultdict
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from audit import replay_region, report, verify_trials, verify_inputs
from freeze import MODES, REGION_NAMES, ROOT, load, require
from measure import summary
from tune import TRIALS, evaluate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/packed"))
from pairs import take_pairs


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
            available = [name for name in frozen[group] if (name, "final") in rows]
            for hubs in (False, True):
                names = [n for n in available if (n in {"hub", "faster-hub"}) == hubs]
                if not names:
                    continue
                title = "Optional hub labels" if hubs else "CH and CCH, " + label.lower()
                print(f"### {title}, {kind}\n")
                table(
                    [
                        "Engine",
                        "Median",
                        "Mean",
                        "p95",
                        "p99",
                        "Batch mean",
                        "Median range",
                        "Passes",
                    ],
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
    order = sorted(engines[e]["ns"]["order"] for e in ["rk-cch", "rk-perfect"])
    print(
        f"KIT reads a precomputed RoutingKit order. Its order-input time excludes computing it. "
        f"RoutingKit spent {seconds(order[0])} to {seconds(order[1])} seconds on that step here. "
        f"Shared-order rows also use a prepared permutation. The hub build adds to the "
        f"{seconds(reference['buildNs'] + reference['packNs'])} seconds for Blood contraction and packing.\n"
    )
    # Reconstruct the sample from the published generator in a clean checkout.
    used = set()
    for label, count in (("warm", 1024), ("tune", 2048), ("final", 10000)):
        pairs = take_pairs({"NY": 264346, "BAY": 321270}[region], region, label, count, used)
        data = b"".join(struct.pack("<II", u, v) for u, v in pairs)
        require(
            hashlib.sha256(data).hexdigest() == frozen["regions"][region]["files"][label + ".bin"],
            "reference pair order differs",
        )
    sources = len({u for u, _ in pairs[:128]})
    print(f"### Reference sample of 128 trips from {sources} distinct sources\n")
    print(
        f"The reference clock measured {reference['clockNs']} ns. The packed CH here uses "
        "the original binary heap. It is a separate sample from the four-way trial.\n"
    )
    rows = []
    for j, name in enumerate(
        ["Target-terminating Dijkstra", "Packed CH baseline", "Full-row pkg/graph"], 1
    ):
        stats = summary([r[j] for r in reference["rows"]])
        rows.append([name, us(stats["median"]), us(stats["p95"])])
    table(["Engine", "Median µs", "p95 µs"], rows)


def trial_rows(tag, columns):
    # cells.json contains the worst gain for the rejection rule but keeps
    # the first attempt's win count. Pair each statistic with its own attempt.
    attempts = defaultdict(lambda: defaultdict(dict))
    with (ROOT / "trials" / tag / "passes.jsonl").open() as f:
        for line in f:
            row = json.loads(line)
            key = (row["region"] + "-" + row["kind"], row["attempt"])
            attempts[key][row["repeat"]][row["label"]] = row["median"]
    for attempt in sorted({i for _, i in attempts}):
        values = []
        for column in columns:
            if (column, attempt) not in attempts:
                values.append("n/a")
                continue
            samples = attempts[column, attempt]
            stats = evaluate([samples[i] for i in range(9)])
            values.append(f"{stats['gain']:.2f}% / {stats['wins']}")
        yield [tag + (" repeat" if attempt else ""), *values]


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
    print(
        "Some late passes took longer, especially the NY full routes grouped by rank and the "
        "BAY common-order routes. All passes remain in the aggregates. The median range shows "
        "the spread on the 10,000-trip set. "
        "The [interrupted run](../bench/results/interrupted) contributes no samples.\n"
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
        rows.extend(trial_rows(tag, columns))
    table(["Change", *columns], rows)
    for region in REGION_NAMES:
        region_results(frozen, region)


if __name__ == "__main__":
    main()
