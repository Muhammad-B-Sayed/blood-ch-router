# Offline route atlas

Open `build/map.html` directly in Chromium. Choose `build/ch_kernel.wasm` in the first picker. In the second, select both `roads.ch01` and `roads.co01` from the same directory under `build/regions`. Choose NYC for New York, SF for the Bay Area or TO for Toronto. The separate NY, BAY and directed directories are historical and synthetic test fixtures.

Click within 12 screen pixels of a vertex, then click a destination. The map labels the snapped external node IDs. A third click starts another trip. The arrow button swaps the endpoints and runs a new search. Clear route keeps the current view. Reset clears the route and fits the full region. Drag to pan. Zoom with the wheel or the plus and minus buttons. With the map focused, arrow keys pan and plus and minus zoom.

The orange line follows every original route edge. Each segment joins two recorded coordinates. The three OpenStreetMap networks keep extra points along bends. Their [typical daytime estimates](WEB.md#how-the-map-estimates-driving-time) use full street lengths, road type, urban congestion and intersection delays. They exclude live traffic and turn restrictions. The [historical DIMACS networks](REGIONS.md) can omit roads and bridges. They have no turn restrictions or live traffic. The exact integer total is a travel-time score. Neither region specifies a conversion to seconds. The query timer measures computation on this device.

## Prepare the page

Run these commands from the repository root. The road data is included. After preparation, the page and the browser checks work offline.

```sh
./tools/verify_regions TO NYC SF
./tools/verify_map --build-only
```

A single region works too. Run `./tools/verify_regions NYC` for New York alone. The [hosted build](WEB.md) also prepares all three regions. The wrapper rebuilds the release Wasm module at optimization level 3 before generating the page. The full check also rebuilds the native library at the same level. It combines the HTML, CSS, map code and the [same loader](../demo/router.mjs) used by the ABI tests. It embeds the module's size and SHA-256. Rebuild the page after changing the Wasm file. To use another device, copy the page, the exact Wasm file and the selected pair of road files. The generated files stay outside Git.

The page has no external resources. Its content security policy blocks connections. It checks the selected executable against the build hash before compilation. It reads the 192-byte header and checks the section layout, sizes and memory allowance before reading the full index. The router and the map's coordinate and original edge arrays share a 384 MiB allowance. Each canvas has an eight-million-pixel limit. These limits exclude browser overhead. The loader rejects imports, checks the full index, and verifies that the coordinate body belongs to it. A new selection releases the previous handle. A failed load or query discards the map. Use files from a trusted builder. Matching hashes alone cannot prove every shortcut is correct.

Longitude uses the cosine of the midpoint latitude, with equal scale along both axes. The map draws original edges on one canvas and the trip on a second. While dragging or zooming it moves the cached road image, then draws the visible roads at the new scale. Snapping uses CSS pixels at any display density. Equal distances favor the lower external ID.

## Read the timer

The first full query supplies the route. The page then calls the same full query in batches of 16 until at least 20 milliseconds have elapsed or it has made 65,536 calls. The displayed mean includes the JavaScript call, Wasm search, path expansion, copying the returned arrays and checking the repeated result. It excludes drawing and file loading. The page flags a single call below clock resolution and withholds the mean if the cap arrives before 20 milliseconds. A warm repeat on a chosen trip does not predict latency for the frozen regional workloads.

## Verify offline

Use Linux with cgroup v2, Python 3, Node, Chromium and Playwright. Set `CHROMIUM` if the executable is elsewhere than `/usr/bin/chromium`. The wrapper accepts Playwright on Node's normal search path, in `build/map-tools/node_modules`, or in the local npx cache at version 1.65.1. If needed, provision it before going offline with `npm install --prefix build/map-tools --ignore-scripts playwright@1.65.1`.

Run `./tools/verify` to produce the native shared library. Run `./tools/verify_regions NY BAY directed TO NYC SF` to prepare all six maps and their native answers. The suite always tests both DIMACS regions and synthetic New York. It also tests each OpenStreetMap network when its index is present. The historical fixtures require the [four pinned DIMACS files](REGIONS.md) or access to their mirror. Then run the following command. Set `MAP_SCREENSHOTS=1` to retain local screenshots under `build/`.

```sh
./tools/verify_map
```

The [browser suite](../tests/map/offline.mjs) opens the generated page with networking disabled. It accepts only the initial file navigation and one reload. It drives the file inputs and pointer, records Canvas path calls and compares each drawn vertex against an independent projection of native node IDs. It checks the displayed total and segment count, direction reversal, unreachable and self trips, pan, zoom, reset, device pixel ratio two, a phone viewport, release, failed loads and recovery.

The [native replay](../tests/map/native.py) calls the packed C ABI in `build/ch_kernel.so`. It emits status, all four 64-bit header fields, nodes and edge IDs in little-endian order. The test compares the browser's bytes with that stream, then checks full routes against the native regional test output in `final.answers` for the three DIMACS-based networks. For the three OpenStreetMap cities, `./tools/verify_regions TO NYC SF` checks each set of 10,000 native answers against both reference searches and WebAssembly. Node drives the browser and compares bytes. All Wasm queries run in Chromium. The suite uses the first 128 final pairs in each region, with stalling off and on in both distance and route modes. It separately tests invalid endpoints, a directed chain, an unresolved clock and a synthetic 64-bit header containing 9,007,199,254,740,993. The last value tests ABI precision only.

## Three-city offline check

The 41,227-byte page with SHA-256 `11f0449066b30549690a72853c2f19163a3a437a52b5ed8ff60c46221dde4d58` matched the native library in 3,100 calls. The suite checked all three OpenStreetMap cities, the three historical and synthetic fixtures and a small chain. It made no external requests and skipped no cases.

## Earlier offline results

Before the three-city OpenStreetMap release, Chromium 159.0.8154.112, Playwright 1.65.1 and Node v26.13.0 ran under the coordinator's Blood profile. The standalone page was 40,927 bytes with SHA-256 `2bc645e3d682e0f6ae0f51d1a7402fcd7c3388e8917b9e0365580a96dd1799fd`. The 75,321-byte Wasm module had SHA-256 `e81ef503c348949f7aaa47bda3422e5ffac1357e82319cae7e61cf45eefed77a`. Only Toronto's costs in this table are milliseconds. The [hosted test](WEB.md#browser-checks) also checked every drawn vertex of the Toronto example in both directions.

| Map | CH01 bytes | CO01 bytes | Selected IDs | Cost | Route vertices |
|---|---:|---:|---|---:|---:|
| Toronto | 21,017,920 | 966,952 | 3919 to 3950 | 80,963 | 10 |
| Toronto, reverse | 21,017,920 | 966,952 | 3950 to 3919 | 109,902 | 13 |
| New York | 65,903,744 | 2,114,816 | 17437 to 137996 | 341,862 | 226 |
| Bay Area | 63,458,808 | 2,570,208 | 185659 to 59849 | 1,321,111 | 402 |
| Synthetic New York | 59,790,192 | 2,114,816 | 61577 to 95536 | Unreachable | 0 |

All 2,048 regional calls and 28 chain calls matched the native ABI across 3,009,008 result bytes. A separate two-node fixture with no edges displayed an unreachable trip. With one edge costing 7 and an explicit 100 milliseconds per unit, the page showed 700 milliseconds. A reachable trip on the synthetic graph had a different cost in reverse. Replacing a drawn trip with either a damaged index or a mismatched coordinate file cleared the route and discarded the rejected selection. The page made zero external requests. No checks were skipped.
