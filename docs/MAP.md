# Offline route atlas

Open `build/map.html` directly in Chromium. Choose `build/ch_kernel.wasm` in the first picker. In the second, select both `roads.ch01` and `roads.co01` from the same directory under `build/regions`. Use NY for New York or BAY for the Bay Area. The directed directory contains a synthetic New York network with one-way trips and unreachable pairs.

Click within 12 screen pixels of a vertex, then click a destination. The map labels the snapped external node IDs. A third click starts another trip. The arrow button swaps the endpoints and runs a new search. Clear route keeps the current view. Reset clears the route and fits the full region. Drag to pan. Zoom with the wheel or the plus and minus buttons. With the map focused, arrow keys pan and plus and minus zoom.

The orange line follows every original route edge. Each segment joins two recorded coordinates. The data has no street shapes between those points. The [historical DIMACS networks](REGIONS.md) can omit roads and bridges. They have no turn restrictions or live traffic. The exact integer total is a travel-time score. Neither region specifies a conversion to seconds. The query timer measures computation on this device.

## Prepare the page

Run these commands from the repository root on the shared host. The scripts call the coordinator themselves. The first regional preparation needs either the [four pinned input files](REGIONS.md) in `build/regions` or access to their mirror. After preparation, the page and the browser checks work offline.

```sh
./tools/verify_regions
./tools/verify_map --build-only
```

A single region works too. Run `./tools/verify_regions NY` for New York alone. The wrapper rebuilds the release Wasm module at optimization level 3 before generating the page. The full check also rebuilds the native library at the same level. It combines the HTML, CSS, map code and the [same loader](../demo/router.mjs) used by the ABI tests. It embeds the module's size and SHA-256. Rebuild the page after changing the Wasm file. To use another device, copy the page, the exact Wasm file and the selected pair of road files. The generated files stay outside Git.

The page has no external resources. Its content security policy blocks connections. It checks the selected executable against the build hash before compilation. It reads the 192-byte header and checks the section layout, sizes and memory allowance before reading the full index. The router and the map's coordinate and original edge arrays share a 384 MiB allowance. Each canvas has an eight-million-pixel limit. These limits exclude browser overhead. The loader rejects imports, checks the full index, and verifies that the coordinate body belongs to it. A new selection releases the previous handle. A failed load or query discards the map. Use files from a trusted builder. Matching hashes alone cannot prove every shortcut is correct.

Longitude uses the cosine of the midpoint latitude, with equal scale along both axes. The map draws original edges on one canvas and the trip on a second. While dragging or zooming it moves the cached road image, then draws the visible roads at the new scale. Snapping uses CSS pixels at any display density. Equal distances favor the lower external ID.

## Read the timer

The first full query supplies the route. The page then calls the same full query in batches of 16 until at least 20 milliseconds have elapsed or it has made 65,536 calls. The displayed mean includes the JavaScript call, Wasm search, path expansion, copying the returned arrays and checking the repeated result. It excludes drawing and file loading. The page flags a single call below clock resolution and withholds the mean if the cap arrives before 20 milliseconds. A warm repeat on a chosen trip does not predict latency for the frozen regional workloads.

## Verify offline

Use Linux with cgroup v2, Python 3, Node, Chromium and Playwright. Set `CHROMIUM` if the executable is elsewhere than `/usr/bin/chromium`. The wrapper accepts Playwright on Node's normal search path, in `build/map-tools/node_modules`, or in the local npx cache at version 1.65.1. If needed, provision it before going offline with `npm install --prefix build/map-tools --ignore-scripts playwright@1.65.1`.

Run `./tools/verify` to produce the native shared library and `./tools/verify_regions` to prepare all three regions and native answers. Then run the following command. Set `MAP_SCREENSHOTS=1` to retain local screenshots under `build/`.

```sh
./tools/verify_map
```

The [browser suite](../tests/map/offline.mjs) opens the generated page with networking disabled. It accepts only the initial file navigation and one reload. It drives the file inputs and pointer, records Canvas path calls and compares each drawn vertex against an independent projection of native node IDs. It checks the displayed total and segment count, direction reversal, unreachable and self trips, pan, zoom, reset, device pixel ratio two, a phone viewport, release, failed loads and recovery.

The [native replay](../tests/map/native.py) calls the packed C ABI in `build/ch_kernel.so`. It emits status, all four 64-bit header fields, nodes and edge IDs in little-endian order. The test compares the browser's bytes with that stream, then checks full routes against the native regional test output in `final.answers`. Node drives the browser and compares bytes. All Wasm queries run in Chromium. The suite uses the first 128 final pairs in each region, with stalling off and on in both distance and route modes. It separately tests invalid endpoints, a directed chain, an unresolved clock and a synthetic 64-bit header containing 9,007,199,254,740,993. The last value tests ABI precision only.

## Browser evidence

The verification run used the coordinator's Blood profile with exclusive admission. The default wrapper uses a regular Blood slot. The final offline run used Chromium 159.0.8154.112, Playwright 1.65.1 and Node v26.13.0. The standalone page was 33,780 bytes with SHA-256 `f46757359a8621444e0aaba3533b7fd3e29ad621be4e5a45ec2f995ca2730e8d`. The 75,321-byte Wasm module had SHA-256 `e81ef503c348949f7aaa47bda3422e5ffac1357e82319cae7e61cf45eefed77a`. The coordinator reported a peak of 381,378,560 bytes for the whole test scope, including Chromium, native replay and test drivers. This figure includes browser overhead and test data. It is separate from the page's load allowance.

| Map | CH01 bytes | CO01 bytes | Clicked IDs | Cost | Drawn vertices |
|---|---:|---:|---|---:|---:|
| New York | 65,903,744 | 2,114,816 | 17437 to 137996 | 341,862 | 226 |
| Bay Area | 63,458,808 | 2,570,208 | 185659 to 59849 | 1,321,111 | 402 |
| Synthetic New York | 59,790,192 | 2,114,816 | 61577 to 95536 | Unreachable | 0 |

All 1,536 regional calls and 28 chain calls matched the native ABI across 2,498,032 result bytes. A separate two-node fixture with no edges displayed an unreachable trip. With one edge costing 7 and an explicit 100 milliseconds per unit, the page showed 700 milliseconds. A reachable trip on the synthetic graph had a different cost in reverse. Replacing a drawn trip with either a damaged index or a mismatched coordinate file cleared the route and discarded the rejected selection. The page made zero external requests. No checks were skipped.
