"""Run under tools/verify. Version 3 binds the actual Blood-generated input bytes."""
from hashlib import sha256
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "blood-ch-router"
COMMAND = ["blood", "--frozen", "test", "--release", "--engine", "native"]
VERSION = "directed-v3"


def input_digest(start, count, salt):
    # Both tests call generated_edges. Each graph contains its node/edge
    # counts and the raw directed triples in order, all little-endian u32.
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run([*COMMAND, "--seed", str(start), "-k", "M1 split digest"],
                                env={**os.environ, "ROUTER_CASE_DIR": tmp},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise SystemExit("The native fixture export failed")
        h = sha256(salt + VERSION.encode() + count.to_bytes(4, "little"))
        with (Path(tmp) / "cases.bin").open("rb") as src:
            while block := src.read(65536):
                h.update(block)
        return h.hexdigest()


def run_split(kind, lower, count, target):
    path = STATE / f"{VERSION}-{kind}"
    if path.exists():
        raw, private, expected = path.read_text().split()
        start, salt = int(raw), bytes.fromhex(private)
        if not lower <= start < lower + 900_000_000 or len(salt) != 16:
            raise SystemExit(f"Invalid {kind} split metadata")
        digest = input_digest(start, count, salt)
        if digest != expected:
            raise SystemExit(f"{kind} generator inputs changed")
    else:
        start = lower + secrets.randbelow(900_000_000)
        salt = secrets.token_bytes(16)
        digest = input_digest(start, count, salt)
        with path.open("x") as out:
            out.write(f"{start} {salt.hex()} {digest}\n")
    pairs = sum((2 + s % 11)**2 for s in range(start, start + count))
    print(f"{VERSION} {kind}: {count} graphs, {pairs} base pairs, salted input SHA-256 {digest}", flush=True)
    result = subprocess.run([*COMMAND, "--seeds", f"{start}:{count}", "-k", target])
    if result.returncode:
        raise SystemExit(f"{kind} graph checks failed")


if __name__ == "__main__":
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    target = sys.argv[1] if len(sys.argv) > 1 else "M1 generated"
    run_split("development", 1_000_000_000, 1200, target)
    if os.environ.get("ROUTER_EVALUATE") == "1":
        run_split("integration", 2_000_000_000, 400, target)
        run_split("held-out", 3_000_000_000, 400, target)
