# blood-ch-router

A Contraction Hierarchies (CH) road-network routing engine written in pure Blood (`0.0.25`), combining a native preprocessor with a freestanding WebAssembly (`wasm32-unknown-unknown`) query kernel for sub-millisecond offline browser routing.

## Current Status (Day-0 Baseline)

- **Implemented & verified today:**
  - Workspace pinned to Blood `0.0.25` with `verify` and `graph` locked in `package.lock`.
  - Pure (`caps: []`) directed weighted CSR graph + `u64`-distance exact Dijkstra oracle (`crates/graph_csr`), starter `ch_prep` / `ch_query` / `cli`, and a verified **2.8 KB** freestanding WebAssembly kernel (`crates/wasm_kernel` -> `build/ch_kernel.wasm`) with zero imports.
- **Planned v0.1 Roadmap (not yet built):**
  - CSR parallel-edge min-weight deduplication + binary-heap exact Dijkstra cross-checked against Blood `pkg/graph`.
  - Full Contraction Hierarchies preprocessor (edge-difference ordering, bounded witness search, shortcut edge creation, packed read-only `CH01` binary serializer).
  - Preallocated zero-allocation upward bidirectional CH query engine + stall-on-demand pruning + bounded iterative/recursive shortcut path unpacking.
  - Real regional OpenStreetMap/DIMACS road-graph loader, interactive browser map demo, and reproducible benchmarks against `pkg/graph`, RoutingKit, and OSRM.

## Quick Commands

```sh
python3 /home/bassam/Projects/_coord/gate.py status
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router --profile blood -- sh -c 'blood check && blood test'
python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router --profile blood -- sh -c 'blood build cli.main -o build/blood-ch-router && blood build wasm_kernel --target wasm32-unknown-unknown --emit cdylib -o build/ch_kernel.wasm'
```
