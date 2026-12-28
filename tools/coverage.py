"""Summarize only reports emitted by this run of the public M2 campaign."""
from pathlib import Path
import sys

directory = Path(sys.argv[1])
expected = {(kind, h, s) for kind in ("unit", "weighted") for h, s in [(8, 256), (0, 0)]}
expected.update((kind, h, s) for kind in ("generated", "forced", "shuffled", "dominated", "relabeled")
                for h, s in [(8, 256), (2, 4), (3, 4), (0, 0)])
expected.update((f"{kind}-{n}", 8, 256) for n in (200, 500, 2000) for kind in ("grid", "hub"))
expected.add(("linked-200", 8, 256))
totals = dict.fromkeys(("builds", "pairs", "randomized_nonself", "shortcuts", "searches",
                        "hop_hits", "settlement_hits", "storage_hits"), 0)
depth = 0
for path in sorted(directory.glob("m2-*.txt")):
    data = dict(item.split("=", 1) for item in path.read_text().split())
    name = data.pop("group")
    values = {k: int(v) for k, v in data.items()}
    key = name, values["hops"], values["settlements"]
    if key not in expected or values["pending"] != 4096:
        raise SystemExit(f"unexpected group or limits in {path}")
    expected.remove(key)
    depth = max(depth, values["max_shortcut_depth"])
    for metric in totals:
        totals[metric] += values[metric]
if expected:
    raise SystemExit(f"missing verification groups: {sorted(expected)}")
if (totals["builds"], totals["pairs"], totals["randomized_nonself"]) != (237523, 5513250, 8886960):
    raise SystemExit(f"coverage counts changed: {totals}")
print("M2 public:", *(f"{k}={v}" for k, v in totals.items()), f"max_shortcut_depth={depth}")
