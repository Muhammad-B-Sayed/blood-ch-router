# Pitfalls Ledger — blood-ch-router

Record every subtle Blood 0.0.25, WASM ABI, or Contraction Hierarchies bug here in the same commit that solves it.

1. **Witness search off-by-one (`<=` vs `<`):** When checking whether a witness path `u -> ... -> w` makes shortcut `(u, w)` unnecessary, a witness path of length `<= dist(u, v) + dist(v, w)` is sufficient for exact distances, ONLY if the witness does NOT pass through already-contracted nodes or `v` itself!
2. **Parallel edges & self-loops:** Real OSM extracts contain parallel edges (different weights between the same `(u, v)`) and self-loops (`u == v`). Deduplicate parallel edges by keeping the minimum weight and discard self-loops during CSR construction.
3. **Stall-on-demand safety:** Stall-on-demand checks incoming downward edges from higher-rank neighbors; verify stall-on-demand on random graphs against unstalled CH AND exact Dijkstra before enabling it by default.
4. **`@budget` inhibits inlining & VM bugs (#2358, #9075):** Keep `@budget(max_heap_allocs: 0)` on private test wrappers and verify natively.
5. **SoA caveats (#7898, #9094):** Avoid borrowed fields inside `@derive(std.SoA)` structs.
6. **WASM builds need `wasm-ld` and explicit `--emit cdylib`:** Build the browser kernel with `blood build wasm_kernel --target wasm32-unknown-unknown --emit cdylib -o build/ch_kernel.wasm`.
