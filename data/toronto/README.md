# Toronto road data

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See NOTICE.txt for attribution. This extract uses a 26 December 2026 [BBBike Toronto snapshot](https://download.bbbike.org/osm/bbbike/Toronto/). The download address changes content over time. The exact SHA-256 of the original .osm.pbf and hashes of the uncompressed derived files are in source.json.

The rectangle covers 79.68° W to 79.08° W and 43.56° N to 43.865° N. It contains Toronto and portions of nearby municipalities. This is a selection of roads for a public passenger car. It omits private, destination-only, service and restricted roads. It cannot represent time-dependent access, live traffic, turn restrictions or lane guidance.

## Reading the files

Decompress each .gz independently. All numbers are little-endian. Node IDs start at zero in ascending order of OpenStreetMap node ID.

- graph.bin starts with two unsigned 32-bit counts, vertices then arcs. Each arc contains three unsigned 32-bit integers, the source, destination and estimated travel time in milliseconds. Rows are sorted by source then destination. A reverse arc exists only where the selected network permits that direction.
- coords.bin holds signed 32-bit longitude and latitude, in millionths of a degree, for each vertex.
- osm-ids.bin holds the original unsigned 64-bit OpenStreetMap node ID for each vertex.
- classes.bin holds one byte per directed arc in graph order. A value of 2 marks motorways and trunk roads, 1 marks primary and secondary roads, and 0 marks the remaining roads. Links use the associated road class.

## How distances and times work

The importer splits ways at missing, excluded and out-of-bounds nodes. It keeps shared junctions, direction changes between ways, and points needed to trace curves within roughly four metres. Very long blocks keep additional intermediate vertices where available. Length includes the original intermediate geometry even when the map draws a straighter line. The importer retains the largest weakly connected component. One-way streets can still make a trip unreachable.

Explicit motorcar and motor vehicle access and direction tags take precedence over broader tags. Roundabouts and motorways default to forward travel unless marked otherwise. A value of -1 allows travel opposite to the node order. Reversible and alternating ways are excluded. Conditional tags and relations are not evaluated.

For each direction the importer uses the numeric directional speed limit, then the general speed limit, converting mph to km/h. If neither is usable, the assumed speeds in km/h are 100 for motorways, 80 for trunks, 50 for primary and secondary roads, 40 for tertiary and unclassified roads, 30 for residential streets and 10 for living streets. Link defaults are 50, 50, 40, 40 and 30 for motorway through tertiary.

The typical daytime model limits moving speed by road class and uses a fraction of the limit above. It slows each original segment near downtown Toronto and the 401 corridor. The effect tapers with distance and can double moving time. The importer adds average delays for mapped traffic lights and stop signs, plus a smaller delay for other junctions outside motorways. It excludes live traffic and turn restrictions.

The importer rounds each directed edge to the nearest millisecond, with a minimum of one, and keeps the least costly edge for each ordered pair. See the [model and constants](https://github.com/Muhammad-B-Sayed/blood-ch-router/blob/main/tools/toronto.py).

## Verify or re-extract

The project builds directly from the four normalized files. No current API or Python OSM package is needed for the regular build. To compare the extraction with the same source PBF, use Python 3.12 and pyosmium 4.4.0. Put the exact snapshot at `build/toronto/Toronto.osm.pbf`. The [provider's rolling URL](https://download.bbbike.org/osm/bbbike/Toronto/Toronto.osm.pbf) may have moved on. The extractor checks the pinned SHA-256 before reading any roads.

```sh
uv venv --python 3.12 build/toronto/env
uv pip install --python build/toronto/env/bin/python --only-binary :all: osmium==4.4.0
build/toronto/env/bin/python tools/toronto.py extract
cmp build/toronto/source.json data/toronto/source.json
```

Compare hashes of the decompressed contents in source.json. Gzip headers can differ across platforms. The source manifest also includes the projected map label inputs, the example's original node IDs and the OpenStreetMap way IDs that supply its nine eastbound segments. In particular [this segment of Adelaide Street West](https://www.openstreetmap.org/way/314651045) has no direct reverse edge in the snapshot.

The 120,863 retained vertices form 245,504 directed arcs, 38,186 of which have no direct reverse. The importer removed 498 vertices outside the largest weak component. Travel times model this specific graph. Routes near the boundary cannot leave the selected area and come back.
