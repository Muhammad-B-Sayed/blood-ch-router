"""Validate the same pair lists and freeze each engine's exact index before timing."""

from pathlib import Path
import json
import hashlib
import os
import struct
import subprocess
import sys
import shutil

BUILD = Path("build/m4")
REGIONS = Path("build/regions")
NATIVE = {"blood", "rk", "rk-cch", "rk-perfect"}
CH = [
    "blood",
    "wasm",
    "rk",
    "rk-cch",
    "rk-perfect",
    "fast",
    "faster",
    "rode",
    "rs",
    "kit",
    "kit-perfect",
    "kit-directed",
]
COMMON = ["rode-common", "rs-common", "rk-cch-common", "rk-perfect-common"]
VARIANTS = [
    "blood-off",
    "blood-four",
    "blood-split",
    "blood-lean",
    "blood-four-split",
    "blood-four-lean",
    "blood-split-lean",
    "blood-four-split-lean",
]
ENGINES = CH + COMMON + ["faster-hub"]
ORDERS = {
    "NY": "daea64e1e1c614e5f6aa63c5e12fcff8ab757eedd55a9cb175a0fe9e50784853",
    "BAY": "4d087a8e97e57140a51af9f2630d21bb94f93cb61a316e15f45f5c4d6d366c05",
}
SHARED_ORDER = {
    "NY": "8af46fe676faf83e16a08e8f7a698b93a1bd1a2605580d9edf6404d40126fb8c",
    "BAY": "4fbed85df5f4368a8ef414a60db8c6ad56f6f084a43b13d4db40c4c53ce43e44",
}
SPEC = Path("docs/PACKED_VERIFICATION.md").read_text()


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def index_hash(engine, path):
    # RoutingKit writes a native struct with four bytes of unspecified
    # tail padding after the three u32 counts. No arc bytes are skipped.
    if engine in {"rk", "rk-perfect", "rk-perfect-common"}:
        with path.open("rb") as f:
            header = f.read(24)
            if header[:8] != struct.pack("<Q", 0x436F6E7448696572):
                raise ValueError("unknown RoutingKit file")
            h = hashlib.sha256(header[:20] + bytes(4))
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
            return h.hexdigest()
    return digest(path)


def types(engine):
    return ["path"] if engine in ("fast", "rode", "rode-common") else ["distance", "path"]


def program(engine, profile):
    if engine == "tree":
        return ["build/v2/tree"]
    if engine == "hub":
        return ["build/hub"]
    if "split" in engine:
        return [str(BUILD / "native-split")]
    if engine.startswith("wasm"):
        return ["node", "bench/wasm.mjs"]
    if engine.removesuffix("-common") in NATIVE or engine.startswith("blood"):
        return [str(BUILD / ("native-" + profile))]
    return [str(BUILD / "cargo" / profile / "router-comparison")]


def env(engine="blood"):
    variant = engine.removeprefix("blood-").removesuffix("-off")
    kernel = (
        BUILD / variant / "kernel.so" if variant not in ("blood", "off") else BUILD / "kernel.so"
    )
    if not engine.startswith("blood"):
        kernel = BUILD / "kernel.so"
    return dict(
        os.environ,
        ROUTER_KERNEL=str(kernel.resolve()),
        ROUTER_WASM="build/ch_kernel.wasm",
        OMP_NUM_THREADS="1",
        RAYON_NUM_THREADS="2",
    )


def fixture():
    # 1 is isolated. Vertex 4 still occurs as a real endpoint, so libraries
    # that infer n from the largest ID receive all five nodes.
    root = BUILD / "tiny"
    root.mkdir(parents=True, exist_ok=True)
    raw = [(0, 2, 9), (0, 2, 2), (0, 3, 5), (2, 3, 3), (3, 2, 7), (2, 4, 4), (3, 4, 1)]
    n = 5
    edges = {}
    dist = [[0 if i == j else 2**60 for j in range(n)] for i in range(n)]
    for u, v, w in raw:
        dist[u][v] = edges[u, v] = min(dist[u][v], w)
    for k in range(n):
        for u in range(n):
            for v in range(n):
                dist[u][v] = min(dist[u][v], dist[u][k] + dist[k][v])
    (root / "graph.bin").write_bytes(
        struct.pack("<II", n, len(edges))
        + b"".join(struct.pack("<III", u, v, w) for (u, v), w in sorted(edges.items()))
    )
    (root / "coords.bin").write_bytes(
        b"".join(struct.pack("<ii", i * 100, i % 2 * 100) for i in range(n))
    )
    (root / "order.bin").write_bytes(struct.pack("<5I", 1, 0, 4, 2, 3))
    (root / "test.bin").write_bytes(
        b"".join(struct.pack("<II", u, v) for u in range(n) for v in range(n))
    )
    (root / "expected.bin").write_bytes(
        b"".join(struct.pack("<Q", d if d != 2**60 else 2**64 - 1) for row in dist for d in row)
    )
    return root


def expected(region, group):
    if region == "tiny":
        return digest(BUILD / "tiny" / "expected.bin")
    if region == "directed":
        region = "Synthetic NY"
    line = next(x for x in SPEC.splitlines() if x.startswith(f"| {region} {group} |"))
    return line.split("`")[1]


def index_path(root, e, out):
    return root / "roads.ch01" if e.startswith(("blood", "wasm")) else out


def artifacts(engine, profile):
    files = [Path(shutil.which(program(engine, profile)[0]))]
    if engine.startswith("blood"):
        files.append(Path(env(engine)["ROUTER_KERNEL"]))
    if engine.startswith("wasm"):
        files.extend(map(Path, ["bench/wasm.mjs", "demo/router.mjs", "build/ch_kernel.wasm"]))
    return {file.name: digest(file) for file in files}


def validate(region, engine, profile="qualify"):
    root = BUILD / "tiny" if region == "tiny" else REGIONS / region
    groups = ["test"] if region == "tiny" else ["final", "rank", "warm", "tune"]
    if region == "directed":
        groups = ["final"]
    folder = BUILD / profile / region / engine
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "index"
    (folder / "ok.json").unlink(missing_ok=True)
    args = [*program(engine, profile), str(root), engine, str(out), "check"]
    checks = [(group, kind) for group in groups for kind in types(engine)]
    # One process keeps the exact same hierarchy for all pairs and both modes.
    with (
        (folder / "stderr").open("w") as err,
        subprocess.Popen(
            args,
            env=env(engine),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            stderr=err,
        ) as p,
    ):
        try:
            response = p.stdout.readline().split()
            if response[:1] != ["ready"]:
                raise ValueError(f"startup failed: {response}")
            info = {
                "arcs": int(response[1]),
                "index": index_hash(engine, index_path(root, engine, out)),
                "checks": {},
            }
            info["artifacts"] = artifacts(engine, profile)
            info["certificates"] = {}
            for group, kind in checks:
                costs = folder / "index.costs"
                costs.unlink(missing_ok=True)
                print("check", group, kind, file=p.stdin, flush=True)
                line = p.stdout.readline().split()
                count = (root / f"{group}.bin").stat().st_size // 8
                if line != ["checked", str(count)] or digest(costs) != expected(region, group):
                    raise ValueError(f"{engine} {group} {kind} failed {line}")
                info["checks"][group + "-" + kind] = count
                if engine.startswith("blood"):
                    cert = folder / "index.routes"
                    work = list(struct.unpack("<7Q", (folder / "index.work").read_bytes()))
                    if kind == "path" and group in ("final", "rank"):
                        known = (root / (group + ".answers")).read_bytes()
                        if not work[0] or cert.read_bytes() != known[:-112]:
                            raise ValueError(f"{engine} {group} path certificate")
                        offset = 0 if engine.endswith("-off") else 56
                        if work != list(
                            struct.unpack_from("<7Q", known, len(known) - 112 + offset)
                        ):
                            raise ValueError(f"{engine} {group} search counts")
                    info["certificates"][group + "-" + kind] = [digest(cert), work]
                    cert.unlink()
            print("quit", file=p.stdin, flush=True)
            p.stdin.close()
            if p.wait(timeout=30):
                raise ValueError("nonzero exit")
        finally:
            if p.poll() is None:
                p.terminate()
    (folder / "ok.json").write_text(json.dumps(info, indent=2) + "\n")
    print(region, engine, info["arcs"], info["index"], info["checks"], flush=True)


def shared_order(region):
    root = BUILD / "tiny" if region == "tiny" else REGIONS / region
    target = root / "common.bin"
    candidate = root / "common.tmp"
    candidate.unlink(missing_ok=True)
    subprocess.run(
        [*program("kit", "qualify"), root, "kit", candidate, "order"], env=env("kit"), check=True
    )
    if region != "tiny" and digest(candidate) != SHARED_ORDER[region]:
        raise ValueError(f"unexpected common order for {region}")
    candidate.replace(target)


if __name__ == "__main__":
    region = sys.argv[1]
    if sys.argv[2:] == ["--order"]:
        shared_order(region)
        sys.exit(0)
    profile = os.getenv("BENCH_BUILD", "qualify")
    engines = sys.argv[2:] or ENGINES + (VARIANTS + ["hub"] if profile == "release" else [])
    if region == "tiny":
        fixture()
        subprocess.run(["build/blood-ch-router", "prepare", str(BUILD / "tiny")], check=True)
        subprocess.run(
            [str(BUILD / "native-qualify"), str(BUILD / "tiny"), "order", "-", "check"], check=True
        )
        shared_order("tiny")
    else:
        from freeze import inputs

        inputs(region)
    failed = []
    for e in engines:
        try:
            if e == "kit-perfect" and region == "tiny":
                print("UNSUPPORTED KIT perfect on asymmetric inputs, use kit-directed", flush=True)
                continue
            validate(region, e, profile)
        except Exception as error:
            failed.append(e)
            print("FAILED", region, e, error, flush=True)
    if failed:
        raise SystemExit("failed: " + ",".join(failed))
