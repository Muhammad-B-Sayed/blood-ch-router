# blood-ch-router

A Contraction Hierarchies (CH) road-network routing engine in pure Blood (`0.0.25`) with a native preprocessor and a freestanding WebAssembly (`wasm32-unknown-unknown`) query kernel for sub-millisecond offline routing in the browser.

## What Makes This Project Distinct

- **True Contraction Hierarchies (not basic A*):** Implements directed weighted CSR graphs, edge-difference contraction ordering, bounded witness searches, shortcut edge creation, upward bidirectional queries, and recursive shortcut path unpacking.
- **Exact correctness oracle:** Every CH query is checked against textbook Dijkstra (plus Blood's first-party `pkg/graph`) over synthetic and real OpenStreetMap road graphs to guarantee exact shortest-path distance equivalence.
- **Zero-allocation query hot path + browser WASM:** Native preprocessing outputs a compact read-only binary CH graph that runs with preallocated scratch buffers natively and inside a tiny zero-import WebAssembly module (`wasm32-unknown-unknown`).
- **Direct benchmark rivals:** Compared head-to-head against RoutingKit and OSRM on identical directed graphs and integer travel-cost weights.

## Workspace Layout

- `crates/graph_csr`: Pure (`caps: []`) directed weighted Compressed Sparse Row (CSR) graph + exact Dijkstra reference oracle.
- `crates/ch_prep`: Pure (`caps: []`) Contraction Hierarchies preprocessor (node ordering, witness search, shortcut generation, packed binary CH serializer).
- `crates/ch_query`: Pure (`caps: []`) preallocated zero-allocation upward bidirectional CH query engine + shortcut path unpacking + `pkg/verify` differential tests against `pkg/graph`.
- `crates/wasm_kernel`: Freestanding `wasm32-unknown-unknown` `@export` query kernel for the interactive browser map demo.
- `crates/cli`: Native OSM/graph loader, CH preprocessor CLI, and reproducible benchmark runner.

## Quick Commands

```sh
# Check host load
python3 /home/bassam/Projects/_coord/gate.py status

# Type-check and test
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router -- blood check
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router -- blood test

# Build native CLI and freestanding browser WASM kernel
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router -- blood build cli.main -o build/blood-ch-router
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router -- blood build wasm_kernel --target wasm32-unknown-unknown --emit cdylib -o build/ch_kernel.wasm
```
