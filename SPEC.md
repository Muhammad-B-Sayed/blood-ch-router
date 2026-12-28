# Exact directed routing in Blood 0.0.25

Build a node-based Contraction Hierarchies router for regional road networks. The native CLI prepares the graph once. Native and freestanding WebAssembly queries must return the exact shortest cost and a route made of original directed edges. Sub-millisecond queries are a performance target.

## Graph and answer contracts

- Use dense `u32` node IDs and positive `u32` edge weights. Validate IDs and weights before dropping loops. Keep the minimum weight per ordered pair. Assign original edge IDs in source, then target order. Expose validated forward and reverse CSR through read-only accessors.
- All distances and shortcut weights are `u64`. Only `u64.MAX` means unreachable. Keep `u32.MAX` available as an edge cost. As an ID or heap position it means absent. Keep node and stored edge counts strictly below `u32.MAX`, including all superseded shortcuts. Reject oversized inputs before narrowing or allocating.
- Invalid input, invalid query IDs, malformed indexes and capacity errors must be distinguishable from unreachable. A valid self-query costs zero and returns one node. Unreachable pairs return infinity and no path. Failures expose no partial result.
- For every valid ordered pair, compare reachability and exact cost to Dijkstra on the original graph. Validate endpoints, continuity, direction and the checked sum of original edges on every finite route. For a fixed complete index, reproduce the same route across builds, platforms and both strict stalling modes. Relabeling nodes can change a tied route.

## Required behavior for v0.1

1. Build an indexed binary min-heap Dijkstra keyed by `(distance, node_id)`. Cross-check it against the scan implementation and the pinned `pkg/graph` using raw input edges.
2. Order contractions deterministically. Search a frozen graph excluding the pivot and contracted nodes. Only a proven bypass of equal or lower cost permits skipping a needed shortcut. Store endpoints, midpoint, immutable left and right child edge IDs and exact `u64` cost.
3. Search upward from both ends. Preallocate scratch and route output, reset by epoch and check every write. Unpack iteratively with hard limits on work, stack and output. Require zero heap allocations per query under native tests. Check optional stall-on-demand against the unstalled search and Dijkstra.
4. Serialize deterministic `CH01` bytes natively. Validate structure, file integrity, dataset identity and memory requirements before publishing the read-only index. The zero-import `wasm32-unknown-unknown` module loads the index and answers queries for a local browser map.
5. Measure on a real regional OSM or DIMACS graph. Use identical directed edges, costs and query pairs for Blood, `pkg/graph`, RoutingKit, fast_paths and any comparable OSRM configuration under the coordinator's exclusive `bench` profile.

See [the milestone plan](docs/PLAN.md) for delivery order, [the verification design](docs/VERIFICATION.md) for acceptance checks and [architecture](ARCHITECTURE.md) for ownership. Turn restrictions, edge-based CH, live traffic customization and planet-scale preprocessing are outside v0.1.
