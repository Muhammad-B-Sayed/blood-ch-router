"""Stop a Linux timing run if its exclusive coordinator exits early.

Invoke under gate.py, never as a substitute for a reservation. Process file
descriptors let the supervisor sleep throughout the measured work.
"""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys


def owner():
    if os.getenv("COORD_GATE_ACTIVE") != "1":
        raise RuntimeError("missing coordinator")
    slots = Path.cwd().parent / "_coord/slots"
    jobs = [json.loads((slots / f"slot-{i}.json").read_text()) for i in (0, 1)]
    if not all(job["pid"] == jobs[0]["pid"] and job["project"] == "blood-ch-router"
               and job["profile"] == "bench" and job["exclusive"] for job in jobs):
        raise RuntimeError("missing bench reservation")
    return jobs[0]["pid"]


def supervise(command):
    # Standalone hosts without the local shared-machine coordinator run directly.
    if not (Path.cwd().parent / "_coord/gate.py").exists():
        if subprocess.run(command).returncode != 0:
            raise RuntimeError("measurement failed")
        return
    # The driver also checks both reservations and its ancestry at entry.
    pid = owner()
    gate = os.pidfd_open(pid)
    if owner() != pid:
        raise RuntimeError("reservation changed")
    proc = subprocess.Popen(command, start_new_session=True)
    try:
        child = os.pidfd_open(proc.pid)
        try:
            ready, _, _ = select.select([gate, child], [], [])
            if gate in ready:
                raise RuntimeError("reservation ended during run")
            if proc.wait() != 0:
                raise RuntimeError("measurement failed")
        finally:
            os.close(child)
    finally:
        os.close(gate)
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()


def stop(signum, _frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
    for command in sys.argv[2:]:
        if command not in ("final", "reference"):
            raise ValueError("expected final or reference")
        supervise([sys.executable, "-u", "bench/measure.py", command, sys.argv[1]])
