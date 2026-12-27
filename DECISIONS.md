# Decisions — blood-ch-router

| ID | Decision | Rationale |
|---|---|---|
| D1 | Pin Blood `0.0.25` in `workspace.blood` | Prevents pre-alpha compiler drift across agents. |
| D2 | Use `u32` fixed integer travel costs | Avoids floating-point rounding nondeterminism between native x86-64 and `wasm32`. |
| D3 | Separate `ch_prep` (native) from `wasm_kernel` (read-only query) | Keeps browser `.wasm` tiny and avoids browser memory limits during preprocessing. |
| D4 | Cross-check CH against both `graph_csr` Dijkstra and Blood `pkg/graph` | Eliminates single-oracle blind spots before tackling real road graphs. |
| D5 | Start with node-based directed CH before turn-restricted edge-based CH | Fastest path to exact, provably equivalent country/regional routing + live demo. |
