# blood-ch-router

Exact shortest paths on directed road graphs in Blood 0.0.25. The native CLI builds a graph and checks a route. The browser target is a freestanding WebAssembly module.

## Milestone 1

- `graph_csr.build_csr` rejects invalid endpoints and zero weights, drops valid loops and keeps the lightest edge for each ordered pair. Forward and reverse rows refer to the same stable edge IDs. The default construction budget is 4 GiB minus one byte for array payloads. Use `build_with_budget` to choose a different limit.
- `graph_csr.dijkstra` returns cost, node IDs and original edge IDs. `distances` returns a complete distance row. The scan-based `dijkstra_simple` remains an independent reference for small inputs. Maximum `u32` weights are legal. Only `u64.MAX` denotes unreachable.
- The shared `ch_format` crate keeps the browser target independent of `ch_prep`. The kernel currently checks the format magic. The hierarchy builder, real query and WebAssembly route test belong to M2.

## Running checks

Run `./tools/verify` from a normal shell on the shared host. It checks load, obtains the coordinator's Blood slot, then checks the workspace, runs native tests, builds and runs the CLI, checks the kernel's dependencies and loads the zero-import WebAssembly build in Node. The wrapper already uses the coordinator. Do not wrap it a second time.

The [plan](docs/PLAN.md) and [verification design](docs/VERIFICATION.md) distinguish the M1 and M2 checks from packed file loading, stalling, regional benchmarks and the map demo. Sub-millisecond routing is a target pending measurements.

Run `./tools/check_faults` to exercise the test suite against temporary copies with a deliberately broken rule. Each case runs the original test first and requires an assertion failure after the change. The checkout stays untouched.
