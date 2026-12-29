# Route atlas for the web

The site opens on Toronto. Enter a place or address, tap the map, or choose a popular trip. Drag A or B to reroute. The arrow between the fields reverses the trip. The target button frames the route or recenters the city. The initial colors follow the device setting. The sun or moon changes the entire map.

## Layout and design references

The route should stay visible when a panel opens. Like the [OSRM vector frontend](https://github.com/Project-OSRM/osrm-frontend), this map reserves the area beside the desktop panel or between the mobile search box and bottom sheet when it frames a trip. The [Valhalla demo](https://github.com/valhalla/web-app) puts many travel modes and settings around its map. This app only supports driving, so it leaves the map visible and keeps the routing details under About.

[Organic Maps](https://organicmaps.app/) and [CoMaps](https://www.comaps.app/) pair place search with on-device routing. The atlas keeps its small landmark list in the page so visitors can choose a trip even when online search fails. It checks for a nearby road point reachable in both directions for those landmarks. A pin dropped by hand always uses the nearest road vertex inside the snap limit.

After comparing OpenFreeMap's [Positron, Bright, Liberty and Dark styles](https://openfreemap.org/quick_start/) and [Protomaps layer guidance](https://docs.protomaps.com/basemaps/layers), we wrote a [custom style](../demo/streets.js). Street names and building outlines appear as you zoom in. The light and dark palettes use the same roads, place labels and camera. A white or navy outline keeps the blue route distinct from water and highways.

## Build and preview

Use Blood 0.0.25, `wasm-ld`, Node, Python 3.11 or newer, Chromium and [Playwright](MAP.md#verify-offline). Run from the repository root.

```sh
./tools/build_web --verify
python3 -m http.server 8080 --bind 127.0.0.1 --directory build/web-demo
```

Open [the local preview](http://127.0.0.1:8080/). Use HTTPS outside localhost. The browser needs WebGL 2, WebAssembly, Web Crypto, BigInt, fetch streams and gzip decompression. The first build downloads two [pinned npm archives](../tools/web_vendor.py) for MapLibre GL JS and Inter. The build checks their SHA-512 hashes and copies the browser files and licenses. No npm install scripts run. The public map and place search require internet access.

Use `./tools/build_web` to skip browser checks. Both commands produce the following files.

- `build/web-demo/` contains the site. `build/web-demo.zip` contains the same files with `index.html` at the root.
- `build/route-atlas.zip` contains the [offline tool](MAP.md), the Wasm engine, all three road networks, credits and source downloads. Extract it before opening `map.html`.

Check the planned upload with `cf deploy ./build/web-demo --dry-run`. Publish only the contents of the web directory. Serve the `.bin` files as binary data. They contain independent gzip streams, so leave HTTP Content-Encoding unset for the stored bytes. Each site file must be smaller than 24,000,000 bytes. The build splits the road index and coordinate files into 8 MiB blocks before compression.

The HTML refers to the application script, stylesheet, Wasm and road data by version or content hash. The browser verifies each engine and road download by size and SHA-256, bounds decompression, and validates the full index and matching coordinates. Switching regions closes the previous router. The tab keeps verified compressed parts for later visits. An interrupted load cannot replace a newer selection.

## Coverage and estimates

All three networks use the same public-car importer, one-way handling and integer millisecond weights. Each snapshot includes a road database, OpenStreetMap IDs, coordinates, source hashes, a named one-way example and the expected results for 10,000 trips.

| Region | Roads and source | Distance |
|---|---|---|
| TO | [Toronto and nearby municipalities](../data/toronto/README.md) | km |
| NYC | [New York City and adjacent roads](../data/new-york/README.md) | mi |
| SF | [San Francisco, Oakland, Berkeley and the airport](../data/bay-area/README.md) | mi |

The map can show streets outside the selected road network. Both endpoints must fall inside the selected region, within 1.2 km of a road vertex. The nearest vertex may be across a barrier. The router can only travel on roads in the snapshot. Distance sums great-circle lengths along the returned polyline. Simplifying curves can shorten this displayed distance slightly.

The timing badge measures one browser call that returns the full route, including the path copy. It excludes map drawing, geocoding and distance formatting. The browser can round very short calls to zero. The host headers request cross-origin isolation for better timer precision where supported. The [DIMACS measurements](MEASUREMENTS.md) use separate historical graphs and fixed query lists. The badge is not a benchmark.

## How the map estimates driving time

The [importer](../tools/toronto.py) estimates a typical daytime drive before the router chooses a path. A road with many lights can lose to a longer road with fewer stops. Repeating a trip on the same map gives the same estimate at any hour.

- **Moving speed.** Each road class has a speed cap and uses a fraction of the posted or assumed limit, whichever gives the lower speed. For example, a motorway with a 100 km/h limit starts at 86 km/h. A primary road with a 50 km/h limit starts at 42 km/h.
- **Congestion.** The importer measures each original line segment and samples congestion at its midpoint. Moving time can double downtown. The effect fades smoothly with distance. Overlapping zones share the same twofold ceiling. The zones cover Toronto and the 401 corridor, Manhattan, downtown Brooklyn and Queens, and the downtown cores and bridge approaches in San Francisco and Oakland.
- **Intersections.** Each arrival at a mapped signal adds 10 seconds on average. A stop sign adds 4.5 seconds. The importer respects forward and backward tags and counts controls even when the display omits a point. Other junctions with at least three distinct neighbours add 1.5 seconds outside motorways. A bend or a change in street name alone adds nothing.

These are fixed assumptions for the demo. The estimates exclude live traffic, actual light cycles, turn restrictions and lane choices. The route checks below verify the shortest path under those assumptions. They do not measure accuracy against observed trips.

## Map and search services

[MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/) draws [OpenFreeMap](https://openfreemap.org/quick_start/) vector tiles. Both palettes use the same OpenMapTiles layer names. Keep the attribution visible and the road data downloads under About. The road databases and derived indexes are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Built-in places and sample trips work locally. After a pause in typing, address search sends the query and region bounds to [Photon](https://github.com/komoot/photon/blob/master/docs/api-v1.md). A click or completed drag sends the snapped point for reverse lookup. Moving the pin does not stream its position to Photon. The browser keeps a small cache of results. If the service is unavailable, local places and coordinate labels still work.

Photon's [public demo server](https://github.com/komoot/photon#demo-server) is for occasional searches. For sustained traffic, use a dedicated instance and update the search URL and the page's allowed network hosts together. Map and search services receive requests directly from the browser. No route calculation uses a remote server.

## Browser checks

The browser build uses scalar WebAssembly. With SIMD128 enabled, Linux WebKit 26.4 rejected valid map indexes with error 28. The scalar build runs the same integrity checks and routing code. Native benchmarks keep their existing compiler flags.

With Playwright WebKit installed, run `MAP_WEBKIT=1 ./tools/build_web --verify` to include a mobile WebKit check. You can also run `node tests/map/webkit.mjs` against the built files with Playwright on the Node module path. It loads each city and opens a sample trip. Set `WEBKIT` to override the browser executable.

Run `./tools/verify_regions TO NYC SF` for the full road verification. It needs a C++17 compiler for the independent reference search. The native tests check all trips against Dijkstra on the original graph. A second implementation reads the raw directed edges. The WebAssembly replay checks distance, meeting vertex, all nodes and edge IDs across both search modes. The first two queries in each region test a one-way street and its detour back.

The [Playwright suite](../tests/map/hosted.mjs) serves the generated site on a temporary loopback port under a subdirectory. It checks that a popular trip in each city shows the rounded route cost within a plausible daytime range. It also checks that suburban trips on Highway 407, the West Shore Expressway and the Bayshore Freeway average between 55 and 90 km/h. It checks the map, location suggestions, native route bytes, drawn geometry, units, reversal, dragging, cache reuse, cancelled loads and error recovery. It uses live map tiles. Routine runs use local responses for Photon. Set `MAP_LIVE_SEARCH=1` for a small live address and reverse lookup check. Set `MAP_SCREENSHOTS=1` to save the screen captures in `build/screenshots/`.

### Three-city verification

For each region, all 10,000 trips agreed across native code, both reference searches and WebAssembly. The table counts directed road links with no direct reverse. The last column counts unreachable trips in the test set.

| Network | Vertices | Directed links | Without reverse | Unreachable |
|---|---:|---:|---:|---:|
| [Toronto](../data/toronto/verification.json) | 120,863 | 245,504 | 38,186 | 72 |
| [New York](../data/new-york/verification.json) | 203,984 | 407,626 | 118,540 | 76 |
| [Bay Area](../data/bay-area/verification.json) | 94,876 | 194,210 | 33,454 | 153 |

The Adelaide Street West example uses nine links eastbound and twelve on the return. The West 43rd Street example takes one link out and six back. The Bush Street example takes one link out and five back. The verifier checks each link against the public road graph and sums its weight.
