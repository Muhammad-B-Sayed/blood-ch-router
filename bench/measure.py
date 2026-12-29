"""Measure frozen engines. Each process owns just one index for all passes."""

import contextlib
import gzip
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

from freeze import BUILD, MODES, REGION_NAMES, REGIONS, ROOT, SIZES, create, load, require, verify
from qualify import digest, env, expected, index_hash, index_path, program, types

_AVAIL = sorted(os.sched_getaffinity(0))
CORE = int(os.environ.get("ROUTER_QUERY_CORE", 4 if 4 in _AVAIL else _AVAIL[0]))
PREP_CORES = (
    {4, 6}
    if {4, 6} <= set(_AVAIL) and "ROUTER_QUERY_CORE" not in os.environ
    else {CORE, next((c for c in _AVAIL if c != CORE), CORE)}
)


def pin():
    """Enforce the shared machine's reservation when present, then pin CPU affinity."""
    if (Path.cwd().parent / "_coord/gate.py").exists():
        require(os.environ.get("COORD_GATE_ACTIVE") == "1", "run under the coordinator")
        slots = Path.cwd().parent / "_coord/slots"
        for i in (0, 1):
            job = load(slots / f"slot-{i}.json")
            require(
                job["project"] == "blood-ch-router" and job["profile"] == "bench" and job["exclusive"],
                "requires exclusive bench reservation",
            )
            pid = os.getpid()
            while pid != job["pid"] and pid > 1:
                pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
            require(pid > 1, "unrelated reservation")
    require(PREP_CORES <= os.sched_getaffinity(0), "check CPU affinity")
    os.sched_setaffinity(0, PREP_CORES)


def rotation(engines):
    for sequence in (engines, engines[::-1]):
        for i in range(len(sequence)):
            yield sequence[i:] + sequence[:i]


def workload(frozen):
    for category in ("main", "shared"):
        for kind in MODES:
            names = [name for name in frozen[category] if kind in types(name)]
            for group in ("final", "rank"):
                for repeat, order in enumerate(rotation(names)):
                    for position, name in enumerate(order):
                        yield category, kind, group, repeat, position, name


def summary(samples):
    ordered = sorted(samples)

    def quantile(p):
        return ordered[(len(ordered) * p - 1) // 100]

    stats = {"mean": sum(samples) / len(samples), "median": quantile(50), "p95": quantile(95)}
    if len(samples) == 10000:
        stats["p99"] = quantile(99)
    return stats


def rss(pid):
    status = Path(f"/proc/{pid}/status").read_text().splitlines()
    return {
        line.split(":")[0]: int(line.split()[1])
        for line in status
        if line.startswith(("VmHWM:", "VmRSS:"))
    }


def bind_threads(pid, initial=False):
    # The Linux scheduler pins individual threads. Include compiler,
    # collector and thread-pool workers, even if they are currently idle.
    tasks = Path(f"/proc/{pid}/task")
    for tid in tasks.iterdir():
        try:
            if initial:
                os.sched_setaffinity(int(tid.name), {CORE})
            require(os.sched_getaffinity(int(tid.name)) == {CORE}, "server CPU affinity changed")
        except ProcessLookupError:
            if int(tid.name) == pid:
                raise


def seal(folder):
    create(folder / "complete.json", {x.name: digest(x) for x in folder.iterdir()})


class Engine:
    def __init__(self, region, engine, folder, stack, info):
        self.name = engine
        self.region = region
        root = REGIONS / region
        self.output = folder / "index"
        args = [*program(engine, "release"), str(root), engine, str(self.output), "bench"]
        log = stack.enter_context((folder / "stderr").open("w"))
        self.p = subprocess.Popen(
            args,
            env=env(engine),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            stderr=log,
        )
        stack.callback(self.stop)
        stages = {}
        while True:
            line = self.response()
            if line[0] != "stage":
                break
            stages[line[1]] = int(line[2])
        require(line == ["ready", str(info["arcs"])], f"{engine} wrong size {line}")
        bind_threads(self.p.pid, True)
        bind_threads(self.p.pid)
        index = index_path(root, engine, self.output)
        require(
            index_hash(engine, index) == info["index"], f"{region} {engine} rebuilt index changed"
        )
        self.meta = {
            "ns": stages,
            "snapshotBytes": index.stat().st_size,
            "residentKiB": rss(self.p.pid),
            "first": {},
        }
        self.output.unlink(missing_ok=True)
        reply = self.ask("clock", "warm", types(engine)[0])
        require(reply[0] == "clock", "clock protocol")
        self.meta["clockNs"] = int(reply[1])
        for kind in types(engine):
            _, first = self.run("first", "warm", kind)
            self.meta["first"][kind] = first[0]

    def stop(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()

    def response(self):
        line = self.p.stdout.readline().split()
        require(line, f"{self.region} {self.name} server ended unexpectedly")
        return line

    def ask(self, op, group, kind):
        bind_threads(self.p.pid)
        print(op, group, kind, file=self.p.stdin, flush=True)
        return self.response()

    def run(self, op, group, kind):
        times = self.output.with_suffix(".times")
        times.unlink(missing_ok=True)
        count = 1 if op == "first" else SIZES[group]
        line = self.ask(op, group, kind)
        require(
            len(line) == 3 and line[0] == "done" and int(line[2]) == count and int(line[1]) > 0,
            f"{self.name} {op} {group} {kind}: {line}",
        )
        samples = ()
        if op in ("time", "first"):
            samples = struct.unpack(f"<{count}Q", times.read_bytes())
            require(min(samples) > 0 and sum(samples) <= int(line[1]), "invalid clock interval")
        return int(line[1]), samples

    def block(self, group, kind, batch=True):
        self.run("warm", "warm", kind)
        elapsed, samples = self.run("time", group, kind)
        row = {
            "group": group,
            "kind": kind,
            "name": self.name,
            "wall": elapsed,
            "count": len(samples),
            **summary(samples),
        }
        if batch:
            self.run("warm", "warm", kind)
            row["batch"] = self.run("batch", group, kind)[0]
        return row, samples

    def finish(self, groups):
        self.meta["endKiB"] = rss(self.p.pid)
        for group in groups:
            for kind in types(self.name):
                costs = self.output.with_suffix(".costs")
                costs.unlink(missing_ok=True)
                line = self.ask("check", group, kind)
                require(
                    line == ["checked", str(SIZES[group])]
                    and digest(costs) == expected(self.region, group),
                    f"post-check failed for {self.name} {group} {kind}",
                )
        print("quit", file=self.p.stdin, flush=True)
        self.p.stdin.close()
        require(self.p.wait(timeout=30) == 0, f"{self.name} did not exit cleanly")


@contextlib.contextmanager
def servers(region, engines, frozen, folder):
    with contextlib.ExitStack() as stack:
        pool = {}
        for label, name in engines.items():
            work = folder / label
            work.mkdir(parents=True)
            print(region, label, "starting", flush=True)
            pool[label] = Engine(
                region, name, work, stack, frozen["regions"][region]["indexes"][name]
            )
        yield pool


class Trace:
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=False)
        self.folder = folder

    @contextlib.contextmanager
    def write(self):
        with (
            (self.folder / "passes.jsonl").open("x") as rows,
            (self.folder / "samples.bin.gz").open("xb") as f,
            gzip.GzipFile(fileobj=f, mode="wb", compresslevel=2, mtime=0) as raw,
        ):

            def emit(row, samples):
                raw.write(struct.pack(f"<{len(samples)}Q", *samples))
                print(json.dumps(row, separators=(",", ":")), file=rows, flush=True)

            yield emit


def final(region, frozen):
    dest = ROOT / "final" / region
    trace = Trace(dest)
    # Only the three KIT processes are reused across both categories.
    meta = {}
    pool = {}
    with contextlib.ExitStack() as stack, trace.write() as emit:
        for category in ("main", "shared"):
            for name in frozen[category]:
                if name in pool:
                    continue
                folder = BUILD / "run" / region / name
                folder.mkdir(parents=True)
                print(region, name, "starting", flush=True)
                pool[name] = Engine(
                    region, name, folder, stack, frozen["regions"][region]["indexes"][name]
                )
            for block, kind, group, repeat, position, name in workload(frozen):
                if block != category:
                    continue
                if position == 0:
                    print(region, category, kind, group, repeat, flush=True)
                row, samples = pool[name].block(group, kind)
                row.update(category=category, repeat=repeat, position=position)
                emit(row, samples)
            for name in list(pool):
                if category == "main" and name in frozen["shared"]:
                    continue
                server = pool.pop(name)
                server.finish(["warm", "final", "rank"])
                meta[name] = server.meta
    create(dest / "engines.json", meta)
    seal(dest)


def reference(region):
    root = REGIONS / region
    dest = ROOT / "reference" / region
    dest.mkdir(parents=True, exist_ok=False)
    for name in ("sample.times", "prepare.times"):
        (root / name).unlink(missing_ok=True)
    # Build/test orchestration and serialization are outside query clocks.
    args = [
        "taskset",
        "-c",
        str(CORE),
        "blood",
        "--frozen",
        "test",
        "--engine",
        "native",
        "--release",
        "--seed",
        "20261227",
        "-k",
        "reference comparison sample",
    ]
    subprocess.run(
        args,
        env=dict(
            os.environ,
            ROUTER_REFERENCE=str(root.resolve()),
            BLOOD_CPU="native",
            BLOOD_NO_VERDICT_CACHE="1",
        ),
        check=True,
    )
    sample = (root / "sample.times").read_bytes()
    require(len(sample) == 4096, "missing sample")
    rows = list(struct.iter_unpack("<QQQQ", sample))
    require(all(min(row[1:]) > 0 for row in rows), "bad reference timer")
    data = (root / "final.answers").read_bytes()
    offset = 0
    for cost, *_ in rows:
        expected_cost, _, n = struct.unpack_from("<QII", data, offset)
        require(expected_cost == cost, "reference changed")
        offset += 16 + 4 * (n + max(0, n - 1))
    times = struct.unpack("<QQQ", (root / "prepare.times").read_bytes())
    create(dest / "raw.json", dict(rows=rows, buildNs=times[0], packNs=times[1], clockNs=times[2]))
    seal(dest)


if __name__ == "__main__":
    pin()
    frozen = verify(ROOT / "final.json")
    for region in sys.argv[2:] or REGION_NAMES:
        require(region in REGION_NAMES, "unknown region")
        if sys.argv[1] == "final":
            final(region, frozen)
        elif sys.argv[1] == "reference":
            reference(region)
        else:
            raise ValueError("specify final or reference")
