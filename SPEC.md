# Specification — blood-ch-router (v0.1)

## Goal

Build a Contraction Hierarchies (Geisberger et al., 2008) road-network routing engine in pure Blood (`0.0.25`) that preprocesses real directed OpenStreetMap road graphs natively into a compact binary index and answers exact shortest-path + unpacked route queries in sub-millisecond time both natively and in WebAssembly.

## Explicit v0.1 Scope

1. **Graph model (`crates/graph_csr`):**
   - Directed weighted Compressed Sparse Row (CSR) graph (`u32` node IDs, `u32` positive integer travel weights, forward + reverse adjacency lists).
   - Reference exact Dijkstra (and cross-check against Blood's `pkg/graph` Dijkstra/A*).
2. **Contraction Hierarchies preprocessor (`crates/ch_prep`):**
   - Lazy-updating priority queue using edge difference + contracted neighbors + search-space depth heuristic.
   - Bounded hop-limited / stall-safe witness search preserving exact shortest paths.
   - Parallel/independent-set batch contraction option (after sequential exactness is 100% locked!).
   - Deterministic packed read-only binary format (`CH01` magic + version + header + forward/backward upward CSR + shortcut middle-node table + node coordinates for map display).
3. **Zero-allocation query engine (`crates/ch_query`):**
   - Upward bidirectional Dijkstra with stall-on-demand pruning.
   - Timestamp/epoch-stamped scratch buffer (O(1) reset per query, zero heap allocations per query).
   - Iterative or bounded-recursion shortcut unpacking returning the exact original edge sequence.
4. **WebAssembly browser kernel (`crates/wasm_kernel`):**
   - Freestanding `wasm32-unknown-unknown` `@export` API to load packed `CH01` bytes and answer `(src, dst) -> distance + unpacked path`, plus a lightweight standalone HTML/JS map demo page.
5. **Benchmarks:**
   - Reproducible benchmarks on a real regional OpenStreetMap road network (e.g., Greater Toronto Area / Luxembourg / Monaco / regional PBF extract), comparing against `pkg/graph` Dijkstra, RoutingKit, and OSRM.

## Explicitly Deferred (Out of Scope for v0.1)

- Turn restrictions / edge-based CH (save for v0.2 once node-based directed CH is rock-solid)
- Live traffic customizable CH (CCH)
- Full worldwide planet-scale preprocessing on a single laptop
