"""Replay every pass from the archived nanosecond samples, without a router."""

from collections import defaultdict
import gzip
import json
from pathlib import Path
import statistics
import struct
import sys

from freeze import MODES, REGION_NAMES, ROOT, SIZES, load, require
from measure import summary, workload
from qualify import digest
from tune import TRIALS, decision, evaluate, orders


def records(folder):
    with (
        gzip.open(folder / "samples.bin.gz", "rb") as raw,
        (folder / "passes.jsonl").open() as rows,
    ):
        for line in rows:
            row = json.loads(line)
            count = SIZES[row["group"]]
            data = struct.unpack(f"<{count}Q", raw.read(8 * count))
            require(
                count == row["count"] and min(data) > 0 and sum(data) <= row["wall"], "time range"
            )
            require(all(row[k] == v for k, v in summary(data).items()), "wrong pass statistics")
            yield row, data
        require(raw.read(1) == b"", "unaccounted samples")


def replay_trial(tag, candidate):
    path = ROOT / "trials" / tag
    rows = records(path)

    def replay(region, kind, attempt):
        paired = []
        for i, sequence in enumerate(orders()):
            values = {}
            for j, label in enumerate(sequence):
                row, _ = next(rows)
                require(
                    [
                        row[k]
                        for k in (
                            "region",
                            "kind",
                            "group",
                            "attempt",
                            "repeat",
                            "position",
                            "label",
                            "name",
                        )
                    ]
                    == [
                        region,
                        kind,
                        "tune",
                        attempt,
                        i,
                        j,
                        label,
                        candidate if label == "C" else "blood",
                    ],
                    "wrong trial order",
                )
                values[label] = row["median"]
            paired.append(values)
        return evaluate(paired)

    cells = {}
    for region in REGION_NAMES:
        for kind in MODES:
            cell = replay(region, kind, 0)
            if -4 <= cell["gain"] <= -2:
                cell["repeat"] = replay(region, kind, 1)
                cell["accept"] = False
                cell["gain"] = min(cell["gain"], cell["repeat"]["gain"])
            cells[region + "-" + kind] = cell
    require(next(rows, None) is None and cells == load(path / "cells.json"), "trial mismatch")
    return decision(cells)


def verify_trials():
    accepted = [tag for tag in TRIALS if replay_trial(tag, "blood-" + tag)]
    candidate = "blood-off" if "off" in accepted else "-".join(["blood", *accepted])
    confirmed = replay_trial("confirmation", candidate)
    selected = candidate if confirmed else "blood"
    require(
        load(ROOT / "selection.json")
        == dict(accepted=accepted, candidate=candidate, confirmed=confirmed, selected=selected),
        "wrong selection",
    )
    return selected


def replay_region(frozen, region):
    folder = ROOT / "final" / region
    files = load(folder / "complete.json")
    require(
        set(files) == {"engines.json", "passes.jsonl", "samples.bin.gz"}
        and all(digest(folder / key) == value for key, value in files.items()),
        "changed trace",
    )
    require(
        set(load(folder / "engines.json")) == set(frozen["main"] + frozen["shared"]),
        "missing engine",
    )
    rows = records(folder)
    ranks = [
        tuple(map(int, line.split()))
        for line in Path(f"tests/packed/{region}.ranks").read_text().splitlines()
    ]
    from hashlib import sha256

    def key(row):
        pair = struct.pack("<II", *row[:2])
        return sha256(pair).digest(), pair

    buckets = [rank for _, _, rank in sorted(ranks, key=key)]
    require(len(buckets) == 768, "rank count")
    results = defaultdict(list)
    for expected in workload(frozen):
        row, data = next(rows)
        actual = tuple(row[k] for k in ("category", "kind", "group", "repeat", "position", "name"))
        require(actual == expected and row["batch"] > 0, "incomplete or reordered run")
        category, kind, group, _, _, name = actual
        if group == "final":
            results[category, kind, name, group].append(
                dict(summary(data), batch=row["batch"] / len(data))
            )
        else:
            for rank in (64, 4096, 65536):
                sample = [v for v, r in zip(data, buckets) if r == rank]
                require(len(sample) == 256, "rank frequency")
                results[category, kind, name, str(rank)].append(summary(sample))
    require(next(rows, None) is None, "additional passes")
    return results


def report(region, results):
    for (category, kind, name, group), passes in results.items():
        aggregate = {key: statistics.median_low([s[key] for s in passes]) for key in passes[0]}
        medians = [row["median"] for row in passes]
        yield dict(
            region=region,
            category=category,
            kind=kind,
            name=name,
            group=group,
            passes=len(passes),
            low=min(medians),
            high=max(medians),
            **aggregate,
        )


if __name__ == "__main__":
    selected = verify_trials()
    if sys.argv[1:] == ["tune"]:
        print("Reproduced tuning selection", selected)
    else:
        frozen = load(ROOT / "final.json")
        require(frozen["selection"] == selected, "wrong measured build")
        for region in REGION_NAMES:
            for row in report(region, replay_region(frozen, region)):
                print(json.dumps(row))
