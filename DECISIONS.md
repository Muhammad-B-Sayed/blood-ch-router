# Router decisions

| ID | Decision | Rationale |
|---|---|---|
| D1 | Pin Blood `0.0.25` in `workspace.blood` | Prevents pre-alpha compiler drift across agents. |
| D2 | Use positive `u32` original edge weights and `u64` distances and shortcuts. | The same integer costs work on native and WebAssembly targets, even when a route exceeds 32 bits. |
| D3 | Separate `ch_prep` (native) from `wasm_kernel` (read-only query) | Keeps browser `.wasm` tiny and avoids browser memory limits during preprocessing. |
| D4 | Cross-check CH against both `graph_csr` Dijkstra and Blood `pkg/graph` | Eliminates single-oracle blind spots before tackling real road graphs. |
| D5 | Start with node-based directed CH. | Each query state needs one node ID. Turn restrictions require a separate model of the incoming edge. |
| D6 | Reserve `u64.MAX` for infinity. In ID and position fields, `u32.MAX` means absent. Reject invalid IDs separately. | A maximum-weight edge remains reachable and a missing parent cannot alias a stored edge. |
| D7 | Share immutable records and validated read-only views through `ch_format`. | The builder and both query targets use one layout without linking preprocessing into the browser. |
| D8 | Store midpoint, two earlier child edge IDs and `u64` cost. Keep superseded records in append order. | Expansion stays unambiguous when a cheaper shortcut replaces an active arc. |
| D9 | Deliver iterative unpacking and epoch-stamped, preallocated query scratch in M2. | Check correctness and memory use before adding stalling in M3. |
| D10 | Require identical routes with strict non-propagating stalling on or off for a fixed complete index. | No optimal prefix can be strictly beaten. Relabeling or changing the order can still change ties. |
| D11 | Carry a dataset digest and a whole-file checksum in `CH01`. | Detect mismatched coordinates and accidental corruption. Separately test structural validity and missing shortcuts. |
| D12 | Use ascending external neighbors in M2 and ascending target ranks in CH01. Break heap and meeting ties by external ID in both. | Packed search reads the target, edge ID and cost inline. |
| D13 | Identify the external-ID bundle separately from the source-ID mapping and whole-file digest. | Different orders can share a dataset but produce different file bytes. |
| D14 | Report only equivalent workloads in speed comparisons. | The DIMACS files are symmetric, so check direction separately. Stock fast_paths returns a full path. OSRM normally solves a different problem. |
