"""Time rebuilding the shared order outside the timed query processes."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from freeze import ROOT, create, load, require
from measure import pin
from qualify import REGIONS, artifacts, digest, env, program


def timed(args, engine):
    begin = monotonic_ns()
    subprocess.run(args, check=True, env=env(engine), stdout=subprocess.DEVNULL)
    return monotonic_ns() - begin


def order(region, spec):
    root = REGIONS / region
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for name in ("graph.bin", "coords.bin"):
            require(digest(root / name) == spec["files"][name], "input drift")
            (work / name).symlink_to((root / name).resolve())
        native = program("rk", "release")
        rust = program("kit", "release")
        initial = timed([*native, work, "order", "-", "check"], "rk")
        final = timed([*rust, work, "kit", work / "common.bin", "order"], "kit")
        for name in ("order.bin", "common.bin"):
            require(digest(work / name) == spec["files"][name], "order drift")
        return dict(inertialNs=initial, reorderNs=final, totalNs=initial + final)


if __name__ == "__main__":
    pin()
    require("ROUTER_RESULTS" in os.environ, "set a dedicated output directory")
    snapshot = ROOT / "tree.json"
    frozen = load(snapshot)
    info = {"manifest": digest(snapshot), "driver": digest(Path(__file__)), "regions": {}}
    for name, region in frozen["regions"].items():
        for engine in ("rk", "kit-directed"):
            require(artifacts(engine, "release") == region["indexes"][engine]["artifacts"], "changed executable")
        info["regions"][name] = order(name, region)
    create(ROOT / "order.json", info)
    print(info)
