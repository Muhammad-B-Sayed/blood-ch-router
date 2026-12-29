# blood-ch-router

Find an exact shortest route on a directed road graph in Blood 0.0.25. Prepare the road network once, then ask for a cost or the full route in native code or a browser. The route lists the original directed edges, even when the search used shortcuts.

## Try the web demo

[Open Route atlas](https://blood-ch-router.muhammadsayed.workers.dev). Search for a street, choose a popular trip or tap the map. Drag either pin to reroute. The browser calculates the route locally. Map tiles come from OpenFreeMap and online place search uses Photon.

Run `./tools/build_web --verify` to build the static site in `build/web-demo/`. See [build and preview instructions](docs/WEB.md) for prerequisites, coverage, attribution and the browser checks.

[Toronto](data/toronto/README.md), [New York](data/new-york/README.md) and the [central Bay Area](data/bay-area/README.md) use December 2026 roads from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Driving times use road lengths and speeds. They exclude traffic, signals and turn restrictions.

## Try the offline map

Extract `build/route-atlas.zip` and open `map.html` in Chromium. Select `ch_kernel.wasm` and both road files from TO, NYC or SF. This separate tool works without a server or internet connection. See the [offline instructions](docs/MAP.md) for the file checks and detailed timer.

## How fast is a trip?

The new native Blood CCH returned the fastest median distances and full routes in our five-engine comparison on the New York and Bay Area DIMACS graphs. Full routes took **8.355 microseconds in New York** and **7.124 microseconds in the Bay Area**. That was 47% and 42% less time than RoutingKit CH, the next fastest full-route engine.

Median microseconds per query on one AMD Ryzen 9 8945HS core. Each region used the same 10,000 pairs across engines. Lower is faster.

| Native engine | NY distance | NY path | BAY distance | BAY path |
|---|---:|---:|---:|---:|
| Blood CCH | 4.328 | 8.355 | 3.236 | 7.124 |
| RoutingKit CH | 10.279 | 15.629 | 7.013 | 12.363 |
| Rust KIT directed perfect | 7.875 | 16.891 | 4.719 | 13.976 |
| Rust KIT perfect, symmetric only | 7.774 | 16.961 | 4.839 | 14.167 |
| Blood CH, four-way heap | 18.975 | 33.052 | 11.462 | 27.792 |

The [tree search](docs/TREE.md) uses an order prepared by RoutingKit and KIT. Its index uses more space than RoutingKit CH. The browser still uses the compact CH01 engine. See the [verified results](docs/TREE_RESULTS.md) for setup time, memory, shorter trips and raw samples. These figures cover local native queries on prepared graphs.

### Earlier comparison

The original comparison below used a broader set of engines and a separate timing run. It predates the native Blood CCH.

The [four-way heap build](bench/candidates.py) won the native Blood tuning trial. The default library and the offline WebAssembly module still use the binary heap. A separate native option, hub labels, uses much more storage and had the fastest median full routes in this experiment.

### CH and CCH

Median microseconds per query on one AMD Ryzen 9 8945HS core, using the same 10,000 distinct trips per region. Lower is faster. A path includes the original nodes. Blood also returns original edge IDs.

| Engine | NY distance | NY path | BAY distance | BAY path |
|---|---:|---:|---:|---:|
| Blood packed CH, four-way heap | 19.527 | 34.996 | 12.704 | 29.765 |
| Blood Wasm in Node, binary heap | 22.722 | 44.033 | 14.888 | 39.013 |
| RoutingKit CH | 10.620 | 15.780 | 7.905 | 12.884 |
| RoutingKit CCH | 10.971 | 38.192 | 7.003 | 33.753 |
| RoutingKit CCH perfect | 20.388 | 26.489 | 13.836 | 19.406 |
| Rust fast_paths | n/a | 24.045 | n/a | 19.126 |
| Rust faster_paths CH | 39.244 | 51.768 | 28.583 | 39.824 |
| Rust Rodeapps cch | n/a | 39.654 | n/a | 34.975 |
| Rust cch-rs | 17.203 | 28.954 | 9.418 | 21.330 |
| Rust KIT CCH | 10.960 | 21.481 | 7.133 | 17.903 |
| Rust KIT perfect, symmetric only | 7.834 | 16.921 | 5.310 | 14.787 |
| Rust KIT directed perfect | 8.045 | 16.892 | 5.230 | 14.688 |

### Optional hub labels

Both engines precompute lists of reachable hubs for every vertex. Blood also pre-expands shortcuts. Blood won for full routes, while Rust won for distance alone. The New York and Bay Area snapshots were 828 and 711 MB for Blood, or 695 and 620 MB for Rust. Peak process memory during setup and queries was 869 and 757 MiB for Blood, or 1,923 and 1,736 MiB for Rust.

| Engine | NY distance | NY path | BAY distance | BAY path |
|---|---:|---:|---:|---:|
| Blood native hub labels | 0.752 | 3.076 | 0.671 | 3.066 |
| Rust faster_paths hub labels | 0.692 | 10.790 | 0.642 | 12.564 |

### What the results cover

The benchmarks use the original DIMACS graphs, separate from the web maps. Both benchmark graphs have an equal-cost reverse for every arc. We used Toronto and a synthetic New York graph to test one-way streets and unreachable pairs outside the timed runs. Each program had to reproduce Dijkstra costs and supply valid paths before timing. Rodeapps returns nodes alone. No comparable standalone distance call qualified for that row or stock fast_paths.

New York needed 20.23 seconds to contract and 0.29 seconds to pack. Building the optional hub index then took another 4.67 seconds including loading and validation. The Bay Area took 9.27 seconds to contract, 0.29 seconds to pack and another 3.36 seconds for hub labels. The Bay Area snapshots take 63 MB packed or 711 MB with hub labels. These are decimal file sizes. See [memory, first calls, means, tails and trip lengths](docs/MEASUREMENTS.md) for all engines.

The [reproduction guide](docs/BENCHMARK.md) covers the [native hub index](docs/HUB.md), [rival versions](docs/RIVALS.md), [Rust patches](docs/RUST_BENCH.md), [raw observations](bench/results) and the independent [Dijkstra sample](crates/cli/reference_timing_tests.blood). The [first New York attempt](bench/results/interrupted) lost its reservation. Its 596 incomplete pass records are excluded. The complete replacement used the same frozen programs and inputs. The comparison measures local queries on historical data. It cannot establish how a live service such as Google Maps would perform on a different road network.

## Milestone 1

- `graph_csr.build_csr` rejects invalid endpoints and zero weights, drops valid loops and keeps the lightest edge for each ordered pair. Forward and reverse rows refer to the same stable edge IDs. The default budget for array payloads is 4 GiB minus one byte. It excludes allocator overhead and other process memory. Sorting happens in place. Use `build_with_budget` to choose a different limit.
- `graph_csr.dijkstra` returns cost, node IDs and original edge IDs. `distances` returns a complete distance row. The scan-based `dijkstra_simple` checks the heap search on the same CSR. The package and raw-edge checks use the original inputs independently. Maximum `u32` weights are legal. Only `u64.MAX` denotes unreachable.
- The shared `ch_format` crate keeps the browser target independent of `ch_prep`. Both native and WebAssembly targets use the same in-memory arc layout.

## Milestone 2

1. Build a validated graph with `graph_csr.build_csr`. Pass it to `ch_prep.build(g, ch_prep.Options {}, [])` for lazy node ordering. Supply a full permutation instead of the empty list to force an order. The builder records the limits, counts actual witness searches and validates the index before returning it.
2. Keep the returned index alive. Allocate `ch_query.Scratch.new(g.node_count())` once per caller. Call `ch_query.query(built.index.view_of(), mut scratch, src, dst)` for a route, or `ch_query.distance` for a cost alone.
3. On success, read the distance and meeting node from the answer. Read `scratch.nodes()` and `scratch.edges()` before the next call. Unreachable pairs have infinite cost and empty output. Errors also clear published output lengths.

The [native example](crates/cli/main.blood) uses a forced order so that the route `0 → 2 → 1 → 3` at cost 8 expands two nested shortcuts. The [WebAssembly check](tools/check_kernel.mjs) supplies typed arrays from JavaScript, then replays the exact calls and initial bytes through the native library. It exercises real routing on a fixed in-memory index. M3 adds full regional coverage below.

## Milestone 3

The packed query reads a target rank, an edge ID and a 64-bit weight together. It loads the shortcut records only when unpacking a path. Both query modes preserve external IDs and tied routes. See the [file format](docs/PACKED_PLAN.md) and [regional checks](docs/RESULTS.md#milestone-3-packed-routing).

Run `./tools/verify_regions` to prepare and check New York, the Bay Area and a synthetic one-way New York variant. Use `./tools/verify_regions NY` for just New York. The tool retrieves [pinned inputs](docs/REGIONS.md) on first use, then works with the local copies. Generated files stay under `build/regions`. The native command `build/blood-ch-router prepare build/regions/NY` rebuilds the CH01 and CO01 files from normalized inputs.

The DIMACS networks use integer travel-time scores without a reliable conversion to minutes. The two published graphs are symmetric and contain known gaps. Keep the synthetic one-way checks separate from comparisons on real networks.

## Running checks

Run `./tools/verify` from the repository root. It checks the workspace, runs native tests, builds and runs the CLI, checks the kernel's dependencies and loads the zero-import WebAssembly build in Node.

For the full offline browser check, run `./tools/verify`, `./tools/verify_regions NY BAY directed TO NYC SF` and `./tools/verify_map` in order. The [setup notes](docs/MAP.md#verify-offline) list the needed browser and Playwright versions. The [verification design](docs/PACKED_VERIFICATION.md) specifies which cases must agree across native and browser code.

Run `./tools/check_faults` to exercise the test suite against temporary copies with a deliberately broken rule. Each case runs the original test first and requires an assertion failure after the change. The checkout stays untouched.

The full M1 campaign uses seed `20261227` to select 4,166 unit graphs, 46 weighted masks, 2,000 fixed generated graphs and six larger graphs. The verifier also runs 1,200 development cases. Use `./tools/verify --evaluate` for milestone sign-off, which adds 400 integration and 400 held-out cases.

The M2 campaign repeats every contraction order through four nodes at default and zero witness budgets. It tests generated graphs at four budget settings and samples grids, hubs and a linked hub. The command prints the coverage directory under `build/` with separate counts for each graph family and budget. Both campaigns use the same independent raw-edge certificates and reference costs.

The evaluator freezes each group on first use. Generator version `directed-v3` stores each group's seed range, private 128-bit salt and input digest under `$XDG_STATE_HOME/blood-ch-router`, defaulting to `~/.local/state/blood-ch-router`. Keep the files with the evaluator until the cases are retired. The log reports SHA-256 over the salt, generator version, little-endian group count and original serialized graph bytes. The earlier `split-v1` cases count as regression data because ordinary runs exposed them.

`ch_format.validate` checks an in-memory hierarchy once before use. It verifies ranks, row coverage, child references, costs and replacements. A structurally valid hierarchy can still lack a necessary shortcut. Compare route results against the original graph before trusting a builder.

See [verification results](docs/RESULTS.md) for the measured coverage and limits of the M1 and M2 runs.

## License

Code in this repository is dual-licensed under either of:

- [MIT License](LICENSE-MIT)
- [Apache License, Version 2.0](LICENSE-APACHE)

at your option.

Map data uses separate data licenses:

- The bundled [Toronto](data/toronto/NOTICE.txt), [New York](data/new-york/NOTICE.txt) and [Bay Area](data/bay-area/NOTICE.txt) road networks and their derived indexes are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- The 9th DIMACS Challenge New York and Bay Area road networks are public-domain reference datasets.
