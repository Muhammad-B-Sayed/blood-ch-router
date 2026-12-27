# Architecture — blood-ch-router

## Crate Boundaries

```text
crates/graph_csr    (caps: [])      Directed weighted CSR + exact Dijkstra reference
crates/ch_prep      (caps: [])      Node ordering, witness search, shortcut builder, CH01 serializer
crates/ch_query     (caps: [])      Upward bidirectional query, stall-on-demand, path unpacking
crates/wasm_kernel  (caps: [])      Freestanding wasm32-unknown-unknown @export query kernel
crates/cli          (caps: Stdio/Fs) Native preprocessor, OSM/DIMACS loader, benchmark harness
```

## Intermediate Checkpoints

1. `csr_build`: raw directed edge list -> canonical forward/backward CSR (parallel-edge dedup keeping min weight)
2. `dijkstra_oracle`: exact shortest distance + path on original CSR (cross-checked with `pkg/graph`)
3. `ch_contract`: contracted ranks + upward forward/backward graphs + shortcut `(mid_node)` metadata
4. `ch_query`: distance + meeting node + unpacked original node/edge path
5. `wasm_abi`: `CH01` bytes loaded into `wasm32` linear memory producing byte-identical routes to native

## Milestones

- **M1:** Directed weighted CSR + binary min-heap + exact Dijkstra + `pkg/graph` parity tests.
- **M2:** Sequential Contraction Hierarchies builder + upward bidirectional query + recursive shortcut unpacking, fuzz-tested against exact Dijkstra on thousands of random directed graphs (including disconnected, zero-outdegree, parallel edges, cycles, and equal-weight ties).
- **M3:** Stall-on-demand pruning + epoch-stamped zero-alloc query scratch (`@budget` verified natively) + `CH01` packed binary format.
- **M4:** Real OpenStreetMap/DIMACS road graph loader + native benchmarks vs `pkg/graph` Dijkstra and RoutingKit/OSRM.
- **M5:** Freestanding `wasm32-unknown-unknown` export kernel + interactive local HTML/Canvas/Leaflet browser demo.
