"""Check the shared road profile, pinned bytes and an independent raw edge search."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from toronto import (
    CITIES,
    DAYTIME,
    SPEEDS,
    ZONES,
    access,
    congestion,
    directions,
    directory,
    moving_ms,
    network,
    sha,
    speed,
)

INF = 2**64 - 1


def profile():
    road = {"highway": "residential"}
    assert directions(road) == (True, True)
    for flag in ("yes", "true", "1"):
        assert directions(dict(road, oneway=flag)) == (True, False)
    assert directions(dict(road, oneway="-1")) == (False, True)
    assert directions(dict(road, oneway="reversible")) == (False, False)
    assert directions(dict(road, junction="roundabout")) == (True, False)
    assert directions(dict(road, junction="roundabout", oneway="no")) == (True, True)
    assert directions(dict(road, oneway="no", **{"motor_vehicle:backward": "no"})) == (True, False)
    assert directions(dict(road, access="private")) == (False, False)
    assert not access({"vehicle": "no"})
    assert directions({"highway": "motorway"}) == (True, False)
    assert directions({"highway": "footway"}) == (False, False)
    assert speed(dict(road, maxspeed="30 mph"), "forward") == 30 * 1.609344
    rules = dict(road, maxspeed="40", **{"maxspeed:forward": "50 km/h"})
    assert speed(rules, "forward") == 50 and speed(rules, "backward") == 40
    # Collinear internal shape point collapses, but a shared intersection cannot.
    points = [(i, (0, 100 * i)) for i in range(4)]
    a = (7, "A", 1, 40, 0, "primary")
    b = (8, "B", 0, 20, 0, "residential")
    ways = [(points, a), (points, b)]
    counts = {0: 1, 1: 1, 2: 2, 3: 1}
    _, arcs = network(ways, counts, {}, "TO")
    assert list(arcs) == [(0, 2), (2, 3)] and arcs[0, 2][1] == 7
    assert arcs[0, 2][0] == 2383  # 22.24 m at 33.6 km/h, no junction
    assert network(ways[::-1], counts, {}, "TO")[1] == arcs
    assert DAYTIME.keys() == SPEEDS.keys()
    for kind, limit in SPEEDS.items():
        assert moving_ms(kind, limit, 1000) > 3600000 / limit
    assert moving_ms("motorway", 100, 1000) < moving_ms("motorway_link", 100, 1000)
    for city, zones in ZONES.items():
        x, y = zones[0][:2]
        assert congestion(city, (x, y)) == 2
        assert 1 < congestion(city, (x, y - 200000)) < congestion(city, (x, y - 10000)) < 2

    # One signal inside a simplified line and one stop at a shared endpoint.
    # Splitting at the stop must not charge again on the next departure.
    through = [(points, (7, "A", 1, 40, 40, "primary"))]
    controls = {1: ("traffic_signals", "forward"), 2: ("stop", "both")}
    _, plain = network(through, counts, {}, "TO")
    _, timed = network(through, counts, controls, "TO")
    assert timed[0, 2][0] - plain[0, 2][0] == 14500
    assert timed[2, 0] == plain[2, 0] and timed[2, 3] == plain[2, 3]
    assert timed[3, 2][0] - plain[3, 2][0] == 4500
    _, split = network(through, counts | {1: 2}, controls, "TO")
    assert abs(split[0, 1][0] + split[1, 2][0] - timed[0, 2][0]) <= 1
    branch = ([points[2], (4, (100, 200))], b)
    _, junction = network(through + [branch], counts | {4: 1}, {}, "TO")
    assert junction[0, 2][0] - plain[0, 2][0] == 1500
    _, controlled = network(through + [branch], counts | {4: 1}, controls, "TO")
    assert controlled[0, 2] == timed[0, 2]
    motorway = [(points, (9, "M", 2, 100, 0, "motorway"))]
    _, ramp = network(motorway + [branch], counts | {4: 1}, {}, "TO")
    _, straight = network(motorway, counts, {}, "TO")
    assert ramp[0, 2] == straight[0, 2]

    # A signal can make a longer parallel road faster. A stop tagged for the
    # opposite direction should not change the forward winner.
    direct = [points[0], points[1], points[2]]
    longer = [points[0], (4, (30, 100)), points[2]]
    alternatives = [(direct, a), (longer, (8, "B", 1, 40, 0, "primary"))]
    shared = {0: 2, 1: 1, 2: 2, 4: 1}
    for control, winner in [({}, 7), ({1: ("stop", "backward")}, 7), (controls, 8)]:
        _, choices = network(alternatives, shared, control, "TO")
        assert choices[0, 2][1] == winner
    print("Road profile passed")


def oracle():
    # Convert the frozen directed input to the challenge format. Reuse the
    # independent C++ Dijkstra, which knows nothing about hierarchical routing.
    graph = (REGION / "graph.bin").read_bytes()
    n, m = struct.unpack_from("<II", graph)
    queries = list(struct.iter_unpack("<II", (REGION / "final.bin").read_bytes()))
    assert len(queries) == len(set(queries)) == 10000 and all(u != v for u, v in queries)
    assert queries[0] == queries[1][::-1]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with (base / "roads.gr").open("w") as f:
            print("p sp", n, m, file=f)
            for u, v, w in struct.iter_unpack("<III", memoryview(graph)[8:]):
                print("a", u + 1, v + 1, w, file=f)
        subprocess.run(
            ["c++", "-O3", "-std=c++17", "tests/packed/raw_check.cpp", "-o", base / "raw"],
            check=True,
        )
        run = subprocess.run(
            [base / "raw", base / "roads.gr", "TO", "pairs"],
            text=True,
            check=True,
            input="".join(f"{a} {b}\n" for a, b in queries),
            stdout=subprocess.PIPE,
        )
        rows = [tuple(map(int, line.split())) for line in run.stdout.splitlines()]
        assert [(a, b) for a, b, _ in rows] == queries
        data = b"".join(struct.pack("<Q", d) for _, _, d in rows)
        (REGION / "oracle.bin").write_bytes(data)
        print(
            "Raw directed Dijkstra",
            sha(data),
            "unreachable",
            sum(d == INF for _, _, d in rows),
            rows[:2],
        )


def evidence():
    def digest(name):
        with (REGION / name).open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()

    with (REGION / "roads.ch01").open("rb") as f:
        header = f.read(192)
    assert struct.unpack_from("<I", header, 172)[0] == 1
    spec = json.loads((DATA / "source.json").read_text())
    answers = (REGION / "final.answers").read_bytes()
    raw = (REGION / "oracle.bin").read_bytes()
    pairs = (REGION / "final.bin").read_bytes()
    assert len(raw) == len(pairs) == 80000
    pos = 0
    missing = 0
    routes = []
    for i in range(10000):
        d, meet, count = struct.unpack_from("<QII", answers, pos)
        assert d == struct.unpack_from("<Q", raw, i * 8)[0]
        assert bool(count) == (d != INF)
        missing += int(not count)
        if i < 2:
            nodes = struct.unpack_from(f"<{count}I", answers, pos + 16)
            assert (nodes[0], nodes[-1]) == struct.unpack_from("<II", pairs, i * 8)
            routes.append({"ms": d, "segments": len(nodes) - 1, "nodes": nodes})
        pos += 16 + 4 * (count + max(0, count - 1))
    assert pos + 112 == len(answers)
    outbound = routes[0]["nodes"]
    assert [outbound[0], outbound[-1]] == spec["example"]["nodes"]
    assert list(outbound) == spec["example"]["forward"]
    ids = (REGION / "osm-ids.bin").read_bytes()
    assert [struct.unpack_from("<Q", ids, i * 8)[0] for i in (outbound[0], outbound[-1])] == spec[
        "example"
    ]["osmNodes"]
    assert routes[0]["ms"] < routes[1]["ms"] < INF
    assert routes[0]["nodes"] != routes[1]["nodes"][::-1]
    graph = (REGION / "graph.bin").read_bytes()
    n, m = struct.unpack_from("<II", graph)
    edges = {(u, v): w for u, v, w in struct.iter_unpack("<III", memoryview(graph)[8:])}
    assert n == spec["nodes"] and m == len(edges) == spec["arcs"]
    assert sum((v, u) not in edges for u, v in edges) == spec["noReverse"]
    for route in routes:
        nodes = route["nodes"]
        assert sum(edges[p, q] for p, q in zip(nodes, nodes[1:])) == route["ms"]
    assert all((v, u) not in edges for u, v in zip(outbound, outbound[1:]))
    result = {
        "index": digest("roads.ch01"),
        "bare": digest("bare.ch01"),
        "coordinates": digest("roads.co01"),
        "identity": header[104:136].hex(),
        "pairs": sha(pairs),
        "costs": sha(raw),
        "answers": sha(answers),
        "unreachable": missing,
        "example": [{k: v for k, v in r.items() if k != "nodes"} for r in routes],
    }
    print("Example nodes", routes[0]["nodes"], routes[1]["nodes"])
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument("--city", choices=CITIES, default="TO")
    args = parser.parse_args()
    DATA, REGION = directory(args.city)
    profile()
    if args.oracle:
        oracle()
    assert evidence() == json.loads((DATA / "verification.json").read_text()), "OSM release differs"
