# Exact directed routing, milestones 1 and 2

This proposal starts at [6ac7974](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/6ac7974764bdfa4daef25ae23b07a278e4cc86f2).
It covers the first two milestones in [ARCHITECTURE.md](../ARCHITECTURE.md) and the interfaces needed for the rest of [v0.1](../SPEC.md).
The baseline has a forward graph, a scan-based Dijkstra, a query that calls it, and a WebAssembly magic check. It does not route through a hierarchy yet.

**Acceptance rule.** For every valid source and target, the hierarchy must give the exact distance on the original directed graph. A finite answer must include a route made of original edges whose costs add up to that answer. An alternative shortest route is fine. The same engine must reproduce its route across runs, input permutations and native or WebAssembly builds.

## Milestone 1. Build an independent reference for every route

### 1. Canonical graph in `graph_csr`

- Use dense `u32` node IDs in `0..n` and positive `u32` costs, including `4294967295`. Validate endpoints and costs before dropping self-loops. Return an input error for an invalid endpoint or zero cost. Migrate baseline callers together so they cannot silently lose bad edges.
- Sort by source, target, then weight. Keep the first edge per ordered pair. Give each retained edge its position in this order as a stable ID. Build forward and reverse compressed sparse rows, or CSR, from this one list. Each row holds neighbors in ascending order. Reverse entries point to the same original directed edge.
- Check counts, prefix sums, byte sizes and narrowing conversions before allocation or indexing. A row table has `n + 1` nondecreasing offsets, starts at zero and ends at the retained edge count. Reject unsupported sizes explicitly. An empty graph has offsets `[0]` and no valid query.
- Use `u64` for every distance, heap key, shortcut cost and sum. Reserve `INF_DIST = 18446744073709551615` for unreachable. For finite operands add only if `a < INF_DIST - b`. Ignore larger walk candidates during search or contraction and reject invalid stored sums. Positive costs make a shortest path simple, so at most `n - 1` edges of cost `u32.MAX` fit strictly below infinity for any nonempty `u32` node count.

### 2. Exact Dijkstra in `graph_csr`

Use an indexed binary min-heap keyed by `(distance, node_id)`. Keep one live entry per node and update positions on every swap. Pop the smallest key, settle once, relax outgoing edges only on strict improvement and stop when the target settles or the heap empties. Save the predecessor edge ID. Bound reconstruction by `n - 1` edges and check continuity in the original direction.

| Request | Expected result |
|---|---|
| Valid node to itself | Cost zero, one node and no edges |
| Valid unreachable pair | Infinity and no route |
| Reachable, different nodes | Finite cost, endpoints included and at most `n` nodes |
| Invalid ID, malformed graph or insufficient capacity | Distinct error, no partial route |

### 3. Compare independent implementations

Keep the existing `dijkstra_simple` as a small-graph check. In `ch_query` tests, use the existing test-only dependency on [the locked graph package](../package.lock). Insert all nodes and **raw valid directed edges** into `graph.DiGraph<(), u64>`, including duplicates and loops. This avoids sharing a CSR construction bug. Widen costs exactly and run `dijkstra_u64` once per source. Compare every target's reachability and exact cost. A package error fails the run. Independently check each emitted hop against raw input and sum the retained minimum costs.

**Exit for M1.** Check both row tables and edge IDs after shuffling inputs. Test heap order, decrease-key and the position map against a sorted list. Require zero disagreements among heap, scan and package results on the small graph suite below. Exercise the CLI with the heap oracle. Keep the native tests and freestanding build green before using this reference for M2.

## Milestone 2. Build the hierarchy and prove route equivalence

### 1. Contract nodes in native `ch_prep`

Keep a mutable working graph over uncontracted nodes, plus an append-only table of directed edges. Start the table with canonical originals. A shortcut stores endpoints, a `u64` weight, midpoint and **two immutable child edge IDs** in travel order. Replacing an active edge never changes a child that an older shortcut references.

1. Order candidates by a signed score, then node ID. Start with predicted new arcs minus removed active arcs, plus distinct contracted neighbors and depth. Depth starts at zero. Raise each surviving neighbor's depth to at least the removed node's depth plus one. Recompute a popped candidate on the current graph and requeue it if another key wins. Use deterministic neighbor order and identical witness limits when estimating and contracting.
2. Freeze the active graph for one contraction of `v`. For each incoming `u -> v` and outgoing `v -> w` with `u != w`, form a checked candidate cost `c`. Search from `u` to `w` excluding `v` and contracted vertices. Existing shortcuts between active endpoints are legal. A path costing **at most** `c` proves this candidate unnecessary.
3. Start with a distance cutoff of `c`, eight hops and 256 settled states per search. Track bounded-search labels by node and hops used, since a cheaper arrival may have no hops left. Order by distance, node, then hops. A budget stop without a proven witness means **add the shortcut**. Limits affect work and index size only. Never use another pending shortcut through `v` as a witness.
4. Apply the batch in endpoint order. Keep the cheapest active arc per ordered pair, preferring an existing arc on ties, then stable child IDs. Assign `v` the next unique rank, starting at zero. Save its incident active arcs for queries, remove it and update its neighbors. Ranks only increase. Each child ID precedes its parent and the midpoint ranks below both endpoints.

**Why this preserves distances.** A shortest route between survivors that uses `v` can replace the two incident edges with a witness or a shortcut. Each shortcut expands to an existing walk of the same cost, so it cannot invent a cheaper route. Repeat at every contraction. In the saved graph, replacing a local low point on a shortest route removes that low rank. Repeating leaves a route that climbs to a peak and descends. Check survivor distances after every removal on tiny graphs.

### 2. Search upward in `ch_query`

Build two CSR tables of edge IDs. Forward search follows original-direction arcs of increasing rank from the source. Backward search starts at the target and reverses decreasing-rank arcs, so it also climbs. Store original edge orientation for reconstruction. Keep the query view and its records independent of the builder. Remove the production dependency of `ch_query` on `ch_prep` and put builder-to-query integration tests in a native consumer, such as `cli`.

Use two indexed heaps. Expand the smaller live key, forward first on an exact tie. Whenever a node has finite labels in both searches, consider their checked sum and keep the best pair `(total, meeting_node)`. Stop **each side separately** when empty or its minimum exceeds the best finite cost. Keep its labels visible while the other side runs. Process equality for deterministic ties. With positive edges any better peak must still be reachable on each unfinished side within that bound.

Do not stop at first contact or when the two minima sum to the best cost. For example, take ranks `s < t < r < p < q` and arcs `s -> p:1`, `p -> r:1`, `r -> t:8`, `s -> q:7`, `q -> t:6`. After both starts and forward `p` settle, the minima are 7 and 6. Meeting at `q` costs 13. Backward search still needs to visit `r` to find the cost of 10 via `p`.

### 3. Unpack and reuse storage

- Follow forward parents back to the source and reverse that chain. Follow backward parents from the peak toward the target. Check rank progress and cap each chain at `n - 1`. Expand one edge at a time with an explicit stack. Push the right child before the left. Check IDs, direction, midpoint, child sums and continuity. Emit the source once, then each original edge's destination.
- A shortest nonempty route with `L` original edges has at most `2L - 1` expansion visits across its binary trees. Limit total visits to `2 * (n - 1)`, stack size and emitted nodes to `n`, and original edges to `n - 1`. Use wide checked counters. Handle equal endpoints before expansion. Fail cleanly on bad references, limit breaches or a final cost mismatch. Iteration replaces the recursive approach in the original roadmap.
- Allocate both heaps, positions, distances, parent IDs, settled flags, expansion stack and route buffers at load time. Stamp all per-node state by direction and epoch. Treat stale entries as absent. Advance the epoch and reset lengths in constant time. On wrap clear stamps once before reusing epoch one. Keep one scratch area per concurrent caller. Never fall back to Dijkstra in a production query.
- Exercise distance and complete route calls under private native `@budget(max_heap_allocs: 0)` wrappers with allocation outside the measured call. Force wrap, repeat long then short queries, alternate reachable and unreachable pairs and reuse buffers after errors. Keep stall-on-demand off until M3 compares both modes against exact Dijkstra.

**Exit for M2.** Require a rank permutation, strictly upward rows, valid shortcut children and weights, and zero distance or route failures on the suite below. Compare the unstalled hierarchy with both M1 references. Repeat with zero witness budget and with the normal cap. Test forced orders that actually create nested shortcuts. Record shortcut counts, maximum depth and query allocations. Block release on any allocation or mismatch.

## Evidence for both milestones

| Check | Proposed minimum before sign-off |
|---|---|
| Small inputs | Empty and singleton graphs, all loop-free directed topologies through four nodes at unit cost, all ordered pairs including self |
| Cost and order | Two consecutive maximum edges cost `8589934590`. Cover cheaper duplicates in both orders, asymmetric reverse costs, equal-cost diamonds, cycles, sinks, isolated nodes and disconnected components |
| Contraction | Equal-cost bypass, witness only through the excluded node, hop and settlement cutoffs, active arc replacement, one empty frontier, late better peak, long chains and corrupt child references |
| Generated | At least 2,000 distinct seeded directed graphs of 2 to 12 nodes, all pairs. Vary density, input order, costs and parallel edges. Recheck after relabeling nodes and adding dominated edges |
| Reproducibility | Reserve 60% for development, 20% for integration and 20% held out outside worker checkouts. Log the split, seeds or withheld corpus digests, limits, graph and pair counts, mismatches, errors, timeouts and fallbacks |

Compare the first divergent step, starting with CSR rows, then reference labels, active graph, ranks and shortcuts, meeting point and expanded edges. After two consecutive failed fixes for a witness or unpacking mismatch, stop. Reduce it to at most eight nodes while preserving the failure, inspect contractions and add the minimized regression. Record subtle Blood, CH or ABI bugs in [the pitfalls ledger](pitfalls.md) in the fixing commit.

## What the first two milestones must leave ready

These are interface decisions for review. The later milestones in [the roadmap](../ARCHITECTURE.md) still own the packed loader, regional data, performance measurements and demo.

### M3. Packed, read-only CH01

Write **literal bytes** `43 48 30 31` for `CH01`. Writing today's numeric `CH_MAGIC` as a little-endian integer would produce `10HC`. Follow the magic with fixed-width little-endian version, flags, counts, total byte length and section offsets. Use checked `u64` byte arithmetic, `u32` IDs and counts, and a fixed section order with zeroed padding. Define exact field offsets and a golden byte fixture before coding the format.

Store ranks, forward and backward row offsets and edge IDs, canonical originals with `u32` weights, then shortcuts with endpoints, midpoint, child IDs and `u64` weights. Originals precede shortcuts in one ID space. Use a shared read-only query interface over either M2 arrays or validated bytes. The native serializer belongs to `ch_prep`. Keep the reader and record definitions available to `ch_query` without linking preprocessing into WebAssembly.

Validate before publishing a view. Check header, exact extent, section sizes, alignment, overlap and memory limits before allocating. Check rank permutation, row bounds and order, edge direction, IDs, positive costs, decreasing child IDs, midpoint ranks, endpoints and checked sums. Reject truncated, cyclic or inconsistent data. Structural checks cannot prove a builder included every necessary shortcut. Verify that separately by differential testing. Require repeatable bytes and the same answers before and after loading. Test malformed sections and oversized inputs without traps.

### M4. Regional input and timing

Use the native CLI to normalize a regional OSM or DIMACS extract, save its source, license, digest, node mapping, coordinates and integer cost rule. Compare real routes with M1 before timing. Freeze one directed graph and query list for Blood, `pkg/graph`, RoutingKit and OSRM. Verify each adapter preserves costs, direction and pair IDs. Report an incompatible configuration separately and exclude it from speed claims. Separate preprocessing, loading, distance and full route costs. Report cold and warm median, p95, peak memory, build settings and failures. Sub-millisecond routing remains a target until measured.

### M5. Freestanding browser map

Remove the direct `wasm_kernel` dependency on `ch_prep`, including the magic export's dependency. Build a `wasm32-unknown-unknown` cdylib with zero imports. Load once into module-owned memory, validate and reserve scratch before querying. Check pointer ranges, capacities, overlap and total linear memory before access. Use a status code, an exact unsigned 64-bit cost read with `DataView.getBigUint64` and a bounded slice of `u32` node IDs valid until the next call. Do not grow memory during a query.

A local HTML and Canvas page loads the module, index and matching coordinate file. Select two mapped nodes, draw the unpacked polyline and show the cost or an unreachable message. Reject mismatched datasets. Compare native and browser status, full costs and route bytes on the same pairs, including invalid IDs, repeated queries, malformed files and a cost above JavaScript's exact integer range using a separate ABI fixture.

## Review and execution order

1. Obtain independent Plan/Architecture reviews on one pushed commit. Exchange complete findings in Round 2 and record both final positions and the resolution on Issue #1. Report unresolved correctness concerns before implementation.
2. Review Spec/Verification Design separately before dependent implementation. Apply the same two-round process to Implementation Diff and Benchmark Audit at their own commits. While a review is open, limit work to independent fixtures, local checks and documentation.
3. Check shared host load before heavy work. Use the coordinator's `blood` profile for builds, tests, preprocessing and fuzzing, and its exclusive `bench` profile for release timing. Never nest runs. Keep the pinned compiler, package lock and upstream versions unchanged.
