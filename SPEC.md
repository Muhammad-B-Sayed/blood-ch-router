# Specification — blood-ch-router (v0.1)

## Goal

Build a Contraction Hierarchies (Geisberger et al., 2008) road-network routing engine in pure Blood (`0.0.25`) that preprocesses directed OpenStreetMap road graphs natively into a compact read-only binary index (`CH01`) and answers exact shortest-path + unpacked route queries in sub-millisecond time natively and in freestanding WebAssembly.

## Explicit v0.1 Scope

1. **Graph & Cost Domain (`crates/graph_csr`):**
   - Directed weighted CSR (`u32` node IDs, `u32` edge weights, **`u64` accumulated path/shortcut distances**, `INF_DIST: u64 = u64::MAX`).
   - Parallel edges deduplicated by minimum weight; self-loops dropped; deterministic tie-breaking by `(dist, node_id)`.
   - Exact binary-heap Dijkstra reference oracle cross-checked against Blood `pkg/graph`.
2. **Contraction Hierarchies Preprocessor (`crates/ch_prep`):**
   - Lazy-updating priority queue (edge difference + contracted neighbors + depth heuristic).
   - Bounded hop-limited witness search preserving exact shortest distances over remaining uncontracted nodes.
   - Shortcut edges carry `(mid_node: u32, weight: u64)` (or validated `u32` when bounded) and deterministic `CH01` binary serialization with strict validation on load.
3. **Zero-Allocation Query Engine (`crates/ch_query`):**
   - Upward bidirectional Dijkstra with optional stall-on-demand pruning (verified against unstalled CH and exact Dijkstra).
   - Epoch-stamped preallocated scratch buffers (O(1) query reset, zero heap allocations per query).
   - Bounded iterative shortcut unpacking (explicit stack cap so corrupt/cyclic shortcut tables fail cleanly instead of overflowing the call stack).
4. **Freestanding WebAssembly Kernel (`crates/wasm_kernel`):**
   - `wasm32-unknown-unknown` `@export` API loading packed `CH01` bytes and returning exact distance + unpacked node IDs, paired with a lightweight local HTML/JS map demo.
5. **Benchmarks:**
   - Reproducible benchmarks on a real regional OSM/DIMACS graph comparing against `pkg/graph` Dijkstra, RoutingKit, and OSRM under `--profile bench`.

## Explicitly Deferred (Out of Scope for v0.1)

- Turn restrictions / edge-based CH (planned for v0.2)
- Customizable CH (CCH) for live traffic updates
- Planet-scale preprocessing on a single laptop
