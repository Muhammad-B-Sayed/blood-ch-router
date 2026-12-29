"""Predeclared experiments with two copies of the same control program."""

from statistics import median

from freeze import BUILD, MODES, REGION_NAMES, ROOT, create, require, verify
from measure import Trace, pin, servers, seal

TRIALS = ("off", "four", "split", "lean")


def orders():
    labels = ["A", "B", "C"]
    for block in range(3):
        for offset in range(3):
            row = labels[offset:] + labels[:offset]
            yield row[::-1] if block == 1 else row


def evaluate(rows):
    def gains(label):
        return [100 * (1 - row[label] / row["A"]) for row in rows]

    require(len(rows) == 9 and all(set(r) == set("ABC") for r in rows), "need nine paired passes")
    control = abs(median(gains("B")))
    delta = gains("C")
    wins = sum(value > 0 for value in delta)
    gain = median(delta)
    return {
        "wins": wins,
        "control": control,
        "gain": gain,
        "accept": wins >= 8 and gain >= 3 and gain > 2 * control,
    }


def decision(cells):
    require(len(cells) == 4, "both regions and modes required")
    return any(q["accept"] for q in cells.values()) and all(q["gain"] > -3 for q in cells.values())


def experiment(frozen, tag, candidate):
    trace = Trace(ROOT / "trials" / tag)
    cells = {}
    metadata = {}
    with trace.write() as emit:
        for region in REGION_NAMES:
            engines = {"A": "blood", "B": "blood", "C": candidate}
            with servers(region, engines, frozen, BUILD / "trials" / tag / region) as pool:
                for kind in MODES:
                    name = region + "-" + kind

                    def collect(attempt):
                        paired = []
                        for repeat, order in enumerate(orders()):
                            row = {}
                            for position, label in enumerate(order):
                                stats, samples = pool[label].block("tune", kind, batch=False)
                                stats.update(
                                    region=region,
                                    label=label,
                                    attempt=attempt,
                                    repeat=repeat,
                                    position=position,
                                )
                                emit(stats, samples)
                                row[label] = stats["median"]
                            paired.append(row)
                        return evaluate(paired)

                    result = collect(0)
                    if -4 <= result["gain"] <= -2:
                        repeated = collect(1)
                        # Do not discard an unfavorable first observation.
                        result["accept"] = False
                        result["repeat"] = repeated
                        result["gain"] = min(result["gain"], repeated["gain"])
                    cells[name] = result
                    print(tag, name, result, flush=True)
                for server in pool.values():
                    server.finish(["tune"])
                metadata[region] = {label: server.meta for label, server in pool.items()}
    create(trace.folder / "engines.json", metadata)
    create(trace.folder / "cells.json", cells)
    seal(trace.folder)
    return cells


def main():
    pin()
    frozen = verify(ROOT / "tune.json")
    accepted = []
    for tag in TRIALS:
        if decision(experiment(frozen, tag, "blood-" + tag)):
            accepted.append(tag)
    # Default stall-on remains in use unless disabling it wins. Only
    # individually qualified changes enter the single combined confirmation.
    if "off" in accepted:
        candidate = "blood-off"
    else:
        candidate = "-".join(["blood", *accepted])
    confirmed = bool(accepted) and decision(experiment(frozen, "confirmation", candidate))
    selected = candidate if confirmed else "blood"
    create(
        ROOT / "selection.json",
        dict(accepted=accepted, candidate=candidate, confirmed=confirmed, selected=selected),
    )
    print("selected", selected)


if __name__ == "__main__":
    main()
