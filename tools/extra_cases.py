"""Run inside tools/verify. Keep integration and held-out seeds outside the checkout."""
from hashlib import sha256
import os
from pathlib import Path
import secrets
import subprocess
import sys

state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "blood-ch-router"
state.mkdir(parents=True, exist_ok=True)
seed_file = state / "split-v1"
if not seed_file.exists():
    # One frozen 60/20/20 split in addition to the public 2,000-case digest.
    # Disjoint ranges exclude the special seed that triggers the public suite.
    seeds = [start + secrets.randbelow(100_000_000)
             for start in (100_000_000, 300_000_000, 500_000_000)]
    with seed_file.open("x") as out:
        out.write(" ".join(map(str, seeds)) + "\n")
starts = list(map(int, seed_file.read_text().split()))
if len(starts) != 3:
    raise SystemExit("Invalid split-v1. Expected three starting seeds.")
for i, (kind, start, count) in enumerate(zip(("development", "integration", "held-out"),
                                             starts, (1200, 400, 400))):
    if not (2*i+1)*100_000_000 <= start < (2*i+2)*100_000_000:
        raise SystemExit("Out-of-range starting seed in split-v1")
    digest = sha256(f"v1:{start}:{count}".encode()).hexdigest()
    pairs = sum((2 + s % 11)**2 for s in range(start, start + count))
    print(f"{kind}: {count} graphs, {pairs} base pairs, seed range SHA-256 {digest}", flush=True)
    target = sys.argv[1] if len(sys.argv) > 1 else "M1 generated"
    subprocess.run(["blood", "--frozen", "test", "--release", "--engine", "native",
                    "--seeds", f"{start}:{count}", "-k", target], check=True)
