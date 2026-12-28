# Pitfalls Ledger — blood-ch-router

Record every subtle Blood 0.0.25, WASM ABI, or Contraction Hierarchies bug here in the same commit that solves it.

1. **Witness search off-by-one (`<=` vs `<`):** When checking whether a witness path `u -> ... -> w` makes shortcut `(u, w)` unnecessary, a witness path of length `<= dist(u, v) + dist(v, w)` is sufficient for exact distances, ONLY if the witness does NOT pass through already-contracted nodes or `v` itself!
2. **Parallel edges & self-loops:** Real OSM extracts contain parallel edges (different weights between the same `(u, v)`) and self-loops (`u == v`). Deduplicate parallel edges by keeping the minimum weight and discard self-loops during CSR construction.
3. **Stall-on-demand safety:** Stall-on-demand checks incoming downward edges from higher-rank neighbors; verify stall-on-demand on random graphs against unstalled CH AND exact Dijkstra before enabling it by default.
4. **`@budget` inhibits inlining & VM bugs (#2358, #9075):** Keep `@budget(max_heap_allocs: 0)` on private test wrappers and verify natively.
5. **SoA caveats (#7898, #9094):** Avoid borrowed fields inside `@derive(std.SoA)` structs.
6. **WASM builds need `wasm-ld` and explicit `--emit cdylib`:** Build the browser kernel with `blood build wasm_kernel --target wasm32-unknown-unknown --emit cdylib -o build/ch_kernel.wasm`.
7. **Blood 0.0.25 native test output.** A seeded native run rejects `--show-output`. Export the original fixture bytes into a temporary directory via test-only Fs and Env, then digest the bytes before running that split. Hashing only the seed range misses changes to the generator.
8. **Sort storage and ties.** Blood's stable `Vec.sort_by` uses heap index arrays above 256 records. The CSR comparator includes both endpoints and the cost, so equal entries are identical. In-place `sort_unstable_by` produces the same canonical IDs without the auxiliary allocation.
9. **Allocation controls.** Run the intentionally allocating wrapper separately under both native dev and release settings. A passing dev control alone cannot check whether release optimization preserved the allocation budget.
10. **Early termination and scratch reuse.** The four-node line search leaves both heaps nonempty only if every improving key from the last expansion is kept. Pruning relaxations above the current best silently removed the pending backward key used by the recovery test. Apply the cost bound when choosing the next heap to pop. Reset both logical lengths even if the prior search stopped with pending work.
11. **Typed WebAssembly buffers.** Blood 0.0.25 treats `type Label = graph_csr.Label` as a refinement missing its `where` clause. Use the original `graph_csr.Label` in the export. Both C records have four bytes of tail padding. Check the 32-byte Arc and 24-byte Label strides and eight-byte alignment on each target. Blood borrows slices on entry, so reject invalid byte ranges and overlap in the host before calling either export.
