# blood-ch-router

Find an exact shortest route on a directed road graph in Blood 0.0.25. Prepare the road network once, then ask for a cost or the full route in native code or an offline browser. The route lists the original directed edges, even when the search used shortcuts.

## Try the offline map

With the pinned Blood toolchain and Node on the shared Linux host, run these commands from the project root.

```sh
./tools/verify_regions NY
./tools/verify_map --build-only
```

Open `build/map.html` directly in Chromium. Select `build/ch_kernel.wasm`, then select `roads.ch01` and `roads.co01` together from `build/regions/NY`. Click two points on the map. Drag to pan, scroll to zoom, or reverse the route to try the other direction. Substitute `BAY` for the Bay Area. The first preparation may download the [pinned DIMACS inputs](docs/REGIONS.md). Once built, the page needs no server or map service.

The map shows the cost in the source data's units. It cannot give an arrival time. The timer repeats the selected query with a warm cache. See the [browser checks](docs/MAP.md) for file validation, route comparisons and timer limits.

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

Run `./tools/verify_regions` to prepare and check New York, the Bay Area and a synthetic one-way New York variant. Use `./tools/verify_regions NY` for just New York. The tool retrieves [pinned inputs](docs/REGIONS.md) on first use, then works with the local copies. Generated files stay under `build/regions`. The native command `build/blood-ch-router prepare build/regions/NY` rebuilds the CH01 and CO01 files from normalized inputs. Run that command under the shared host coordinator.

The DIMACS networks use integer travel-time scores without a reliable conversion to minutes. The two published graphs are symmetric and contain known gaps. Keep the synthetic one-way checks separate from comparisons on real networks.

## Regional comparisons

The [benchmark protocol](docs/BENCHMARK.md) separates cost queries, materialized routes and Dijkstra references. The [optional native hub index](docs/HUB.md) stores two lists per vertex and pre-expands shortcuts. It trades more preparation and memory for less work on each trip. The browser uses the smaller packed CH01.

## Running checks

Run `./tools/verify` from a normal shell on the shared host. It checks load, obtains the coordinator's Blood slot, then checks the workspace, runs native tests, builds and runs the CLI, checks the kernel's dependencies and loads the zero-import WebAssembly build in Node. The wrapper already uses the coordinator. Do not wrap it a second time.

For the full offline browser check, run `./tools/verify`, `./tools/verify_regions` and `./tools/verify_map` in order. The [setup notes](docs/MAP.md#verify-offline) list the needed browser and Playwright versions. The [verification design](docs/PACKED_VERIFICATION.md) specifies which cases must agree across native and browser code.

Run `./tools/check_faults` to exercise the test suite against temporary copies with a deliberately broken rule. Each case runs the original test first and requires an assertion failure after the change. The checkout stays untouched.

The full M1 campaign uses seed `20261227` to select 4,166 unit graphs, 46 weighted masks, 2,000 fixed generated graphs and six larger graphs. The verifier also runs 1,200 development cases. Use `./tools/verify --evaluate` for milestone sign-off, which adds 400 integration and 400 held-out cases.

The M2 campaign repeats every contraction order through four nodes at default and zero witness budgets. It tests generated graphs at four budget settings and samples grids, hubs and a linked hub. The command prints the coverage directory under `build/` with separate counts for each graph family and budget. Both campaigns use the same independent raw-edge certificates and reference costs.

The evaluator freezes each group on first use. Generator version `directed-v3` stores each group's seed range, private 128-bit salt and input digest under `$XDG_STATE_HOME/blood-ch-router`, defaulting to `~/.local/state/blood-ch-router`. Keep the files with the evaluator until the cases are retired. The log reports SHA-256 over the salt, generator version, little-endian group count and original serialized graph bytes. The earlier `split-v1` cases count as regression data because ordinary runs exposed them.

`ch_format.validate` checks an in-memory hierarchy once before use. It verifies ranks, row coverage, child references, costs and replacements. A structurally valid hierarchy can still lack a necessary shortcut. Compare route results against the original graph before trusting a builder.

See [verification results](docs/RESULTS.md) for the measured coverage and limits of the M1 and M2 runs.
