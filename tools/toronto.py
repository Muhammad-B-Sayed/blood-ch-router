"""Build pinned public-car networks. Only re-extraction needs pyosmium."""

from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys

PBF = Path("build/toronto/Toronto.osm.pbf")
PBF_SHA = "a40fc4370260532c7f83f6db4c9fbcd8b753c3fc7e42d394e58c49d38075dd7b"
DATA = Path("data/toronto")
REGION = Path("build/regions/TO")
# Coordinates in millionths of a degree. Clip by breaking runs, never by
# joining the two sides of a missing, restricted or out-of-area vertex.
BOX = (-79680000, 43560000, -79080000, 43865000)
CITIES = {
    "TO": ("toronto", BOX, {"Toronto": PBF_SHA}),
    "NYC": (
        "new-york",
        (-74260000, 40490000, -73690000, 40920000),
        {"NewYork": "b127711d1c16caea1e21a6ac49c5a5ec6d2e96cab2ca401db3f1806282c89faa"},
    ),
    "SF": (
        "bay-area",
        (-122535000, 37545000, -122100000, 37925000),
        {
            "SanFrancisco": "a6ba5f921ff87542eaca87cc3b676e374aaf9c67bbbd88e82895a94c6d03db7e",
            "Berkeley": "a1ff7c6e46ce604cff7c0c73002849adb1ebaf9215453bba0e1cc8c582e44745",
        },
    ),
}


def directory(city):
    return Path("data") / CITIES[city][0], Path("build/regions") / city


SPEEDS = dict(
    motorway=100,
    trunk=80,
    primary=50,
    secondary=50,
    tertiary=40,
    unclassified=40,
    residential=30,
    living_street=10,
)
SPEEDS.update(
    {
        name + "_link": speed
        for name, speed in zip(
            ("motorway", "trunk", "primary", "secondary", "tertiary"), (50, 50, 40, 40, 30)
        )
    }
)
ACCESS = ("motorcar", "motor_vehicle", "vehicle", "access")
OPEN = {"yes", "permissive", "designated", "official"}


def access(tags, direction=""):
    for key in ACCESS:
        for suffix in (direction, "") if direction else ("",):
            if key + suffix in tags:
                return tags[key + suffix] in OPEN
    return True


def directions(tags):
    road = tags.get("highway")
    if road not in SPEEDS or tags.get("area") == "yes" or tags.get("construction"):
        return False, False
    oneway = next(
        (
            tags[key]
            for key in ("oneway:motorcar", "oneway:motor_vehicle", "oneway:vehicle", "oneway")
            if key in tags
        ),
        None,
    )
    if oneway is None:
        oneway = "yes" if tags.get("junction") == "roundabout" or road == "motorway" else "no"
    return (
        oneway in ("yes", "1", "true", "no", "0", "false") and access(tags, ":forward"),
        oneway in ("-1", "reverse", "no", "0", "false") and access(tags, ":backward"),
    )


def speed(tags, direction):
    for key in ("maxspeed:" + direction, "maxspeed"):
        match = re.fullmatch(r"(\d+)(?:\s*(mph|km/h|kph))?", tags.get(key, "").strip().lower())
        if match:
            v = int(match[1]) * (1.609344 if match[2] == "mph" else 1)
            if 1 <= v <= 130:
                return v
    return SPEEDS[tags["highway"]]


def metres(a, b):
    dx = (a[0] - b[0]) * math.cos(math.radians((a[1] + b[1]) / 2e6))
    return math.hypot(dx, a[1] - b[1]) * (math.pi * 6371008.8 / 180e6)


def shape(points, lo, hi):
    """Split curves at deviations over 4 m. Keep extra points on long blocks."""
    todo = [(lo, hi)]
    while todo:
        i, j = todo.pop()
        if i + 1 < j:
            x, y = points[i]
            dx = (points[j][0] - x) * 0.0804
            dy = (points[j][1] - y) * 0.1112
            length2 = dx * dx + dy * dy
            best = 16
            split = (i + j) // 2 if points[i] == points[j] else None
            for k in range(i + 1, j):
                u = (points[k][0] - x) * 0.0804
                v = (points[k][1] - y) * 0.1112
                t = max(0, min(1, (u * dx + v * dy) / length2)) if length2 else 0
                diff = (u - t * dx) ** 2 + (v - t * dy) ** 2
                if diff > best:
                    best, split = diff, k
            if split is None and length2 > 180**2:
                split = (i + j) // 2
            if split is not None:
                todo.extend([(split, j), (i, split)])
                continue
        yield i, j


def collect(inputs, bounds, city):
    import osmium

    blocked = set()
    seen = set()
    counts = Counter()
    roads = []
    places = {}
    display = {
        "Toronto",
        "North York",
        "Etobicoke",
        "Scarborough",
        "East York",
        "Markham",
        "Vaughan",
        "Thornhill",
        "Mississauga",
        "Weston",
        "The Beaches",
        "Leaside",
        "Leslieville",
        "Parkdale",
        "Rexdale",
        "Mimico",
        "Agincourt",
        "Willowdale",
        "Forest Hill",
        "High Park",
        "Cabbagetown",
        "Kensington Market",
        "Chinatown",
        "Financial District",
        "Distillery District",
        "St. Lawrence",
        "Little Italy",
        "Liberty Village",
    }

    if city != "TO":
        display = set()

    class Roads(osmium.SimpleHandler):
        def node(self, node):
            tags = node.tags
            if not tags:
                return
            if tags.get("place") in (
                "city",
                "town",
                "suburb",
                "neighbourhood",
                "quarter",
                "borough",
            ):
                name = tags.get("name")
                if name in display and node.location.valid():
                    x, y = round(node.location.x / 10), round(node.location.y / 10)
                    if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                        places.setdefault(name, [x, y])
            if not access(tags) or (
                tags.get("barrier")
                in {
                    "bollard",
                    "block",
                    "bus_trap",
                    "cycle_barrier",
                    "gate",
                    "lift_gate",
                    "swing_gate",
                    "jersey_barrier",
                }
                and not any(tags.get(k) in OPEN for k in ACCESS)
            ):
                blocked.add(node.id)

        def way(self, way):
            if way.tags.get("highway") not in SPEEDS:
                return
            # The two Bay Area extracts overlap. Count a way only once so
            # shared shape points do not turn into spurious junctions.
            if len(inputs) > 1:
                if way.id in seen:
                    return
                seen.add(way.id)
            tags = dict(way.tags)
            forward, reverse = directions(tags)
            if not forward and not reverse:
                return
            road = tags["highway"].split("_")[0]
            level = 2 if road in ("motorway", "trunk") else int(road in ("primary", "secondary"))
            info = (
                way.id,
                tags.get("name", ""),
                level,
                speed(tags, "forward") if forward else 0,
                speed(tags, "backward") if reverse else 0,
            )
            run = []
            for node in way.nodes:
                pos = node.location
                if pos.valid() and node.ref not in blocked:
                    x, y = round(pos.x / 10), round(pos.y / 10)
                    if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                        if not run or node.ref != run[-1][0]:
                            counts[node.ref] += 1
                            run.append((node.ref, (x, y)))
                        continue
                if len(run) > 1:
                    roads.append((run, info))
                run = []
            if len(run) > 1:
                roads.append((run, info))

    handler = Roads()
    if len(inputs) == 1:
        handler.apply_file(str(inputs[0]), locations=True, idx="flex_mem")
    else:
        # Read *all* coordinates and barriers before following any ways.
        # A way in one extract may reference a point in another.
        locations = osmium.NodeLocationsForWays(osmium.index.create_map("flex_mem"))
        locations.ignore_errors()
        for kind in (osmium.osm.osm_entity_bits.NODE, osmium.osm.osm_entity_bits.WAY):
            for pbf in inputs:
                with osmium.io.Reader(str(pbf), kind) as reader:
                    osmium.apply(reader, locations, handler)
    return roads, counts, places


def network(roads, counts):
    coords = {}
    arcs = {}
    for run, (way, name, level, forward, reverse) in roads:
        points = [p for _, p in run]
        start = 0
        for end in range(1, len(run)):
            if end + 1 < len(run) and counts[run[end][0]] == 1:
                continue
            for i, j in shape(points, start, end):
                u, v = run[i][0], run[j][0]
                if u == v:
                    continue
                coords[u], coords[v] = points[i], points[j]
                distance = sum(metres(points[k - 1], points[k]) for k in range(i + 1, j + 1))
                for a, b, kph in ((u, v, forward), (v, u, reverse)):
                    if not kph:
                        continue
                    ms = max(1, round(distance * 3600 / kph))
                    if ms > 0xFFFFFFFF:
                        raise ValueError("oversized road weight")
                    entry = (ms, way, level, name, kph, not (forward and reverse))
                    if (a, b) not in arcs or entry < arcs[a, b]:
                        arcs[a, b] = entry
            start = end
    return coords, arcs


def largest(arcs):
    adjacency = defaultdict(list)
    for u, v in arcs:
        adjacency[u].append(v)
        adjacency[v].append(u)
    result = set()
    while adjacency:
        component = set()
        stack = [next(iter(adjacency))]
        while stack:
            u = stack.pop()
            if u in component:
                continue
            component.add(u)
            stack.extend(adjacency.pop(u))
        if len(component) > len(result):
            result = component
    return sorted(result)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def downtown(keys, arcs, dense, coords):
    # Anchor the example to a continuous eastbound series of OSM ways.
    # Do not infer a one-way street from the direction of a computed trip.
    street = "Adelaide Street West"
    candidates = defaultdict(list)
    for u, v in keys:
        ms, way, _, name, _, oneway = arcs[u, v]
        if name == street and oneway and (v, u) not in arcs and coords[u][0] < coords[v][0]:
            candidates[u].append(v)
    starts = sorted(candidates, key=lambda u: metres(coords[u], (-79393600, 43647800)))
    for start in starts:
        if not -79399000 < coords[start][0] < -79385000:
            continue
        route = [start]
        while route[-1] in candidates and coords[route[-1]][0] - coords[start][0] < 9000:
            route.append(min(candidates[route[-1]]))
        if coords[route[-1]][0] - coords[start][0] >= 8000:
            links = [arcs[u, v] for u, v in zip(route, route[1:])]
            return dict(
                street=street,
                nodes=[dense[start], dense[route[-1]]],
                osmNodes=[start, route[-1]],
                forward=[dense[u] for u in route],
                osmWays=list(dict.fromkeys(link[1] for link in links)),
            )
    raise ValueError("no connected downtown example")


def one_way(city, keys, arcs, dense, coords):
    # Pick a short named downtown one-way link with a proven longer return.
    import heapq

    focus = (-73982400, 40754800) if city == "NYC" else (-122408000, 37790000)
    graph = defaultdict(list)
    choices = []
    for u, v in keys:
        ms, way, level, name, kph, oneway = arcs[u, v]
        graph[u].append((v, ms))
        if name and oneway and (v, u) not in arcs and 5000 < ms < 20000:
            choices.append((metres(coords[u], focus), u, v))

    def cost(a, b):
        q = [(0, a)]
        seen = set()
        while q:
            d, n = heapq.heappop(q)
            if n == b:
                return d
            if n in seen or d > 180000:
                continue
            seen.add(n)
            for t, w in graph[n]:
                if t not in seen:
                    heapq.heappush(q, (d + w, t))
        return 0

    for _, u, v in sorted(choices):
        ms, way, _, name, *_ = arcs[u, v]
        if cost(u, v) == ms and cost(v, u) > 2 * ms:
            return dict(
                street=name,
                nodes=[dense[u], dense[v]],
                osmNodes=[u, v],
                forward=[dense[u], dense[v]],
                osmWays=[way],
            )
    raise ValueError("no one-way example")


def extract(city):
    name, bounds, sources = CITIES[city]
    scratch = PBF.parent if city == "TO" else Path("build/atlas") / name
    scratch.mkdir(parents=True, exist_ok=True)
    inputs = []
    for source, pin in sources.items():
        path = PBF if city == "TO" else scratch.parent / (source + ".osm.pbf")
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != pin:
                raise ValueError(source)
        inputs.append(path)
    roads, counts, places = collect(inputs, bounds, city)
    coords, arcs = network(roads, counts)
    del roads, counts
    ids = largest(arcs)
    dense = {u: i for i, u in enumerate(ids)}
    keys = sorted(k for k in arcs if k[0] in dense)
    files = {
        "graph.bin": struct.pack("<II", len(ids), len(keys))
        + b"".join(struct.pack("<III", dense[u], dense[v], arcs[u, v][0]) for u, v in keys),
        "coords.bin": b"".join(struct.pack("<ii", *coords[u]) for u in ids),
        "osm-ids.bin": b"".join(struct.pack("<Q", u) for u in ids),
        "classes.bin": bytes(arcs[k][2] for k in keys),
    }
    info = {
        "source": PBF_SHA if city == "TO" else sources,
        "bounds": bounds,
        "nodes": len(ids),
        "arcs": len(keys),
        "noReverse": sum((v, u) not in arcs for u, v in keys),
        "excludedNodes": len(coords) - len(ids),
        "files": {k: {"size": len(v), "sha256": sha(v)} for k, v in files.items()},
    }
    for name, data in files.items():
        (scratch / (name + ".gz")).write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    info["places"] = dict(sorted(places.items()))
    info["example"] = (
        downtown(keys, arcs, dense, coords)
        if city == "TO"
        else one_way(city, keys, arcs, dense, coords)
    )
    (scratch / "source.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info), flush=True)


def prepare(city, *, candidate=None):
    DATA, REGION = directory(city)
    if candidate is not None:
        DATA = candidate
    info = json.loads((DATA / "source.json").read_text())
    if (
        info["source"] != (PBF_SHA if city == "TO" else CITIES[city][2])
        or tuple(info["bounds"]) != CITIES[city][1]
    ):
        raise ValueError("source pin")
    REGION.mkdir(exist_ok=True, parents=True)
    for name in ("graph.bin", "coords.bin", "classes.bin", "osm-ids.bin"):
        pin = info["files"][name]
        with gzip.open(DATA / (name + ".gz")) as f:
            data = f.read(pin["size"] + 1)
        if len(data) != pin["size"] or sha(data) != pin["sha256"]:
            raise ValueError(name)
        (REGION / name).write_bytes(data)
    sys.path.insert(0, str(Path("tests/packed").resolve()))
    from pairs import take_pairs

    example = info["example"]["nodes"]
    pairs = [tuple(example), tuple(reversed(example))]
    pairs += take_pairs(info["nodes"], city, "final", 9998, set(pairs))
    stream = b"".join(struct.pack("<II", *p) for p in pairs)
    checks = DATA / "verification.json"
    if candidate is None and sha(stream) != json.loads(checks.read_text())["pairs"]:
        raise ValueError("unexpected trip order")
    (REGION / "final.bin").write_bytes(stream)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", nargs="?", default="prepare", choices=("prepare", "extract"))
    parser.add_argument("--city", choices=CITIES, default="TO")
    args = parser.parse_args()
    if args.action == "extract":
        extract(args.city)
    else:
        prepare(args.city)
