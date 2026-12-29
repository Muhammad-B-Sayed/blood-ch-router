# San Francisco Bay Area road data

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See NOTICE.txt for the December 2026 BBBike sources and checksums.

The window covers San Francisco, the airport, Oakland, Berkeley and nearby roads. The source rectangles overlap. The importer combines coordinates and barriers from both extracts, then reads each way once by OSM ID. Coverage ends south of the airport and does not include San Jose or the southern peninsula. See source.json for the exact west, south, east and north clipping bounds in millionths of a degree. The importer selects public motor vehicle roads and skips service ways, private access and roads under construction.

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

The typical daytime model limits moving speed by road class and uses a fraction of the limit above. It slows each original segment near downtown San Francisco, Oakland and the Bay Bridge. The effect tapers with distance and can double moving time. The importer adds average delays for mapped traffic lights and stop signs, plus a smaller delay for other junctions outside motorways. It excludes live traffic and turn restrictions.

The importer rounds each directed edge to the nearest millisecond, with a minimum of one, and keeps the least costly edge for each ordered pair. See the [model and constants](https://github.com/Muhammad-B-Sayed/blood-ch-router/blob/main/tools/toronto.py).

## Reproduction

The four compressed files contain the normalized inputs. See source.json for their uncompressed SHA-256 hashes and a one-way street with its original OSM way and node IDs. The first two checks route along the street and back.

To reproduce the extraction with Python 3.12 and pyosmium 4.4.0, put the exact source snapshots in `build/atlas/` under the names in source.json with the suffix `.osm.pbf`. The provider replaces these files periodically. Run `python3 tools/toronto.py extract --city SF` from the repository root. Compare the manifest in `build/atlas/bay-area/` and the hashes of the decompressed files with this snapshot. Run `./tools/verify_regions SF` to check the included inputs.
