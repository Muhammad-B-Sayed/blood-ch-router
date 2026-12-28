# Router architecture

## Crate dependencies

The six crates share one hierarchy layout in `ch_format`. All library crates have `caps: []`. Only the native CLI uses Stdio, Fs and Clock in production.

| Crate | Direct production dependencies in this workspace | Responsibility |
|---|---|---|
| `graph_csr` | None | Validated directed CSR, indexed min-heap and reference Dijkstra |
| `ch_format` | None | Hierarchy records, rank and row layout, `CH01` constants, read-only access and validation |
| `ch_prep` | `graph_csr`, `ch_format` | Native ordering, witness search, shortcut construction and serialization |
| `ch_query` | `graph_csr`, `ch_format` | Heap reuse, upward searches, bounded unpacking and optional stalling |
| `wasm_kernel` | `ch_format`, `ch_query`, `graph_csr` | Freestanding exports use the same in-memory records and heap labels as native queries |
| `cli` | `graph_csr`, `ch_format`, `ch_prep`, `ch_query` | Regional input, native preparation, integration tests and timing |

The M1 parity tests started in `ch_query`. M2 runs both parity suites in `cli` to keep one copy of the raw graph generator and independent result checks. Only tests use `graph` and `verify`. Neither the kernel nor the query library links the builder. The kernel names `graph_csr.Label` directly for its mutable work buffers because the pinned compiler rejects a plain type alias. Production queries cannot call a Dijkstra fallback.

## Checkpoints and delivery order

1. **M1.** Compare the two CSR row tables and stable edge IDs, then compare all reference distances. Check every returned path against raw edges. Finish the crate changes above before starting M2.
2. **M2.** Check survivor distances after each small contraction. Verify ranks, ascending neighbor rows and immutable shortcuts with midpoint, two earlier child IDs and `u64` cost. Compare the unstalled bidirectional query with the M1 references, including the meeting node's two parent chains and iterative expansion. Test epoch-stamped scratch with native allocation checks. Run a real query through a zero-import WebAssembly build.
3. **M3.** Use static dispatch through `ch_format` for in-memory records and validated little-endian bytes. Require matching pre-load and post-load results. Require strict stall-on-demand to preserve route and meeting IDs on a complete index. See the [packed design](docs/PACKED_PLAN.md).
4. **M4.** Normalize a regional OSM or DIMACS extract. Check adapters and pair lists before timing Blood, `pkg/graph`, RoutingKit and fast_paths. Exclude OSRM unless the adapter proves identical routing semantics.
5. **M5.** Load once and pass an opaque instance-local handle into queries. Verify native and browser results byte for byte for a fixed index and mode. Display the route on a local HTML and Canvas map.

[The plan](docs/PLAN.md) specifies tie rules, buffer limits and evidence for each checkpoint.
