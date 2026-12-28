# Exact directed routing, milestones 1 and 2

This plan starts at [6ac7974](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/6ac7974764bdfa4daef25ae23b07a278e4cc86f2).
It covers the first two milestones in [ARCHITECTURE.md](../ARCHITECTURE.md) and the interfaces needed for the rest of [v0.1](../SPEC.md).
The baseline has a forward graph, a scan-based Dijkstra, a query that calls it, and a WebAssembly magic check. It does not route through a hierarchy yet.

**Acceptance rule.** For every valid source and target, match the exact distance on the original directed graph. A finite route must follow original directed edges whose costs sum to that distance.

- Require the same route for a fixed index and query mode across repeated calls, before and after loading, and on native and WebAssembly builds. Shuffling the input or adding equal or heavier parallel edges must preserve canonical IDs, ranks, shortcuts, rows, packed bytes and routes with the same build settings.
- Require the same cost and independently validate each route after relabeling nodes, adding a dominated non-parallel alternative, changing witness limits or changing contraction order. On a fixed complete hierarchy, strict non-propagating stalling preserves the entire answer including tied routes. Map IDs back when relabeling. Equal-cost routes can differ in these comparisons.

## Milestone 1. Build an independent reference for every route

### 1. Canonical graph in `graph_csr`

- Use dense `u32` node IDs in `0..n` and positive `u32` costs, including `4294967295`. Validate endpoints and costs before dropping self-loops. Return an input error for an invalid endpoint or zero cost. Migrate baseline callers together so they cannot silently lose bad edges.
- Sort by source, target, then weight. Keep the first edge per ordered pair. Give each retained edge its position in this order as a stable ID. Build forward and reverse compressed sparse rows, or CSR, from this one list. Each row holds neighbors in ascending order. Reverse entries point to the same original directed edge.
- Make `CsrGraph` fields private and expose read-only accessors. A row table has `n + 1` nondecreasing offsets, starts at zero and ends at the retained edge count. An empty graph has offsets `[0]` and no valid query.
- Reserve `NO_ID = 4294967295` for absent parents, meeting nodes and heap positions. Require `n` and the total stored edge count to be strictly below `NO_ID`. Include all appended shortcuts, even superseded ones. Check the resulting count **before** each append. Compute lengths, prefix sums and byte sizes with checked `u64` arithmetic. Reject capacity violations before allocating, indexing or narrowing to `u32`. This ID limit never restricts edge weights.
- Use `u64` for every distance, distance key, shortcut cost and sum. Reserve `INF_DIST = 18446744073709551615` for unreachable. For finite operands add only if `a < INF_DIST - b`. Ignore larger walk candidates during search or contraction and reject invalid stored sums. Positive costs make a shortest path simple. Its cost is at most `(n - 1) * u32.MAX`, strictly below infinity for every nonempty graph.

### 2. Exact Dijkstra in `graph_csr`

Use an indexed binary min-heap keyed by `(distance, node_id)`. Keep one live entry per node and update positions on every swap. Pop the smallest key, settle once, relax outgoing edges only on strict improvement and stop when the target settles or the heap empties. Save the predecessor edge ID. Bound reconstruction by `n - 1` edges and check continuity in the original direction.

| Request | Expected result |
|---|---|
| Valid node to itself | Cost zero, one node and no edges |
| Valid unreachable pair | Infinity and no route |
| Reachable, different nodes | Finite cost, endpoints included and at most `n` nodes |
| Invalid ID, malformed graph or insufficient capacity | Distinct error, no partial route |

### 3. Compare independent implementations

Keep the scan-based `dijkstra_simple` as a distance check. Both Dijkstra implementations and the package adapter must reject invalid IDs before testing equality or consulting distances. Update the scan's current invalid-ID behavior. Reserve infinity for valid unreachable pairs.

In `ch_query` tests, use the existing test-only dependency on [the locked graph package](../package.lock). Insert all nodes and **raw valid directed edges** into `graph.DiGraph<(), u64>`, including duplicates and loops. This avoids sharing a CSR construction bug. Widen costs exactly and run `dijkstra_u64` once per source. Compare every target's reachability and exact cost. An unexpected package error fails the run. Independently check each emitted hop against raw input and sum the retained minimum costs.

**Exit for M1.** Require zero disagreements among heap, scan and package results on the small and generated suites below. Check both row tables, heap order, decrease-key, positions against a sorted list, and complete heap routes against raw edges. Exercise the CLI with the heap oracle. Keep the native tests and freestanding build green.

**Before M2.** Add `crates/ch_format` with `caps: []` to the workspace. It owns the common hierarchy records, `CH01` constants, read-only view and validator. Both `ch_prep` and `ch_query` depend on it. Remove `ch_prep` from `ch_query` and `wasm_kernel`, including the magic export. Add `graph` and `verify` as test-only Blood dependencies in `crates/cli/package.blood`. The native CLI owns comparisons involving the builder. Check [the target dependency table](../ARCHITECTURE.md) before writing the builder.

## Milestone 2. Build the hierarchy and prove route equivalence

### 1. Contract nodes in native `ch_prep`

Keep a mutable working graph over uncontracted nodes and an append-only edge table, starting with canonical originals. A shortcut stores endpoints, a `u64` weight, midpoint and **two immutable child edge IDs** in travel order. Keep superseded records in creation order, including in `CH01`. Only the best active arc for an ordered pair can enter a query row.

1. Accept a validated forced order or use a lazy queue keyed by `(score, node_id)`. The checked `i64` score is new ordered pairs minus removed incident arcs, plus distinct contracted neighbors and depth. Replacements add no new pair. Start depth at zero. Rescore only on pop, using the same limits as construction. Requeue if another queued key now wins.
2. Freeze the active graph for one contraction of `v`. Visit incoming `u -> v` and outgoing `v -> w` in endpoint order. Skip `u == w`. Compute checked cost `c`. Skip a pair if an active arc already costs at most `c`. Otherwise run one search per pair, excluding `v`, contracted vertices and the entire pending batch. Earlier shortcuts between active endpoints are legal. A bypass costing **at most** `c` is a witness. Prune costs strictly above `c`.
3. Make `max_hops`, `max_settled` and `max_pending` builder inputs, defaulting to 8, 256 and 4,096. Track labels by node and hops used, ordered by distance, node, then hops. Skip stale entries and states already settled at that node with no more hops. They spend no settlement budget. Count the source as a settlement. Check the target on settlement, including the last allowed settlement or hop. At the hop limit stop expanding that label and continue other eligible labels. At the settlement limit stop the search. With no proven witness, **add the shortcut**, even with zero budget.
4. Apply the batch in endpoint order. Keep the cheapest candidate, breaking ties by child IDs. Discard tied or dominated candidates before appending. Save the pivot's incident arcs, assign the next rank starting at zero and remove it. For each distinct surviving neighbor, increment its contracted-neighbor count once, even for a two-way road. Raise its depth to at least the pivot's depth plus one. Leave queue keys alone until popped.

Record all three limits with the build settings. The settlement budget does not bound the queue. For `max_pending`, count distinct queued `(node, hops)` keys, including the source until popped. Use indexed decrease-key so updates consume no new slot. Pending keys count until removed, even if later dominated. Remove a popped key before expanding it. Visit outgoing arcs by ascending neighbor ID. On the first refused insertion stop that search and add the shortcut. A builder that cannot store the required shortcut must fail the build.

**Why this preserves distances.** On any shortest route between survivors, replace the two edges through `v` with a witness or a shortcut. Each shortcut expands to an existing walk of the same cost, so it cannot invent a cheaper route. Replacing local low points in increasing rank order leaves a shortest route that climbs to a peak and descends. Check survivor distances after each removal on tiny graphs.

### 2. Search upward in `ch_query`

Build two CSR tables of edge IDs. Sort each typed M2 row by strictly ascending external neighbor ID. M3 packed rows sort by target rank, while the heap and meetings retain external-ID ties. From the source, follow arcs of increasing rank. From the target, reverse decreasing-rank arcs. Keep original orientation for reconstruction. Validate both IDs first. Return the singleton route for equal endpoints before starting either search.

Use two indexed heaps. Pop the smaller `(distance, node_id)` key, forward first on an exact tie. At settlement, before any pruning, compare against the opposite side's current finite label. Minimize the checked pair `(total, meeting_node)`. Relax only on strict improvement. Stop **each side separately** when empty or its minimum exceeds the best finite cost. Keep its labels visible to the other side. Process equality for deterministic ties. Positive costs put each half of any better route within that bound.

Do not stop at first contact or on the sum of the minima. Take ranks `s < t < r < p < q` and arcs `s -> p:1`, `p -> r:1`, `r -> t:8`, `s -> q:7`, `q -> t:6`. After both starts and forward `p` settle, the minima are 7 and 6. Popping backward `q` gives a route of 13. The two minima now sum to 15. Backward search still needs to visit `r` and then `p` to find the true cost of 10.

### 3. Unpack and reuse storage

- At load, reserve one scratch area per caller. Borrow its disjoint slices in each query. Each direction gets one indexed heap, positions, distances, parent edge IDs, settled flags and epochs. Also reserve a forward chain, expansion stack, emitted-node stamps, route nodes and route edges. For nonempty graphs allow `n` slots per node array, heap, stack and node output, and `n - 1` per chain or edge buffer. Empty graphs need no query storage.
- Reset lengths and advance the epoch in constant time. Check the stamp before reading any per-node state. On first touch initialize every field before publishing the stamp. On epoch wrap clear stamps in place before reusing epoch one. Never fall back to Dijkstra.
- Reverse the saved forward chain. Stream backward parents in travel order. Check rank progress and cap **both chains combined** at `n - 1` arcs. Expand one arc at a time, pushing right then left. Check capacity **before every write**, including space for both children after popping a parent. Validate IDs, direction, midpoint, child costs and continuity.
- Expanding `k` arcs into `L` original edges takes `2L - k` visits. Use checked wide counters and bound the entire query to `2 * (n - 1)` visits, `n - 1` emitted edges and `n` nodes. Emit the source once, then each edge's destination. Reject a repeated output node or final cost mismatch. Clear output lengths on every error. An unused shortcut may describe a non-simple walk. Only a final shortest route must be simple.

**Exit for M2.** Require a rank permutation, strictly upward rows, valid shortcut children and weights, and zero distance or route failures against the M1 references. Record shortcut counts, depth, cutoff hits and allocations. Keep stalling off. Require the native allocation tests and an actual route through a freestanding WebAssembly export, with identical native results, zero imports and no direct or transitive dependency on `ch_prep`.

## Evidence for both milestones

| Check | Minimum before sign-off |
|---|---|
| Input errors | Reject zero cost and out-of-range endpoints even on loops such as `(0,0,0)` and `(n,n,1)`. Reject bad query IDs on empty and nonempty graphs. Inject low storage limits and test counts before narrowing, including superseded arcs. |
| Arithmetic | Test additions just below, at and above infinity without overflowing the test itself. Check high-degree score arithmetic. Test raw `pkg/graph` duplicates in both orders, a positive loop and two maximum edges costing `8589934590`. |
| Small inputs | Empty and singleton graphs, all loop-free directed unit-cost topologies through four nodes, all ordered pairs including self. For M2 force every contraction order, including all 24 on each of 4,096 four-node graphs. Repeat on an unequal-cost sample. |
| Generated | At least 2,000 seeded directed graphs of 2 to 12 nodes, all pairs. Include ties, cycles, sinks, separate components, parallel and asymmetric edges. Repeat with relabeling and dominated alternatives. Sample pairs on graphs of 200 to 2,000 nodes. |
| Witness limits | Run the generated suite at 8 hops/256 settlements, 2/4, 3/4 and 0/0. Log each cutoff separately and require positive hit counts for both in the small nonzero runs. Exercise the default limits with a nine-hop dead end and a source with 257 cheaper dead ends. Check that a fully explored equal-cost bypass adds zero shortcuts. |
| Contraction and query | Test two-way neighbors counted once, replacement, nested shortcuts, one empty frontier and the late peak. Offer 4,096 neighbors on the first expansion and check storage exhaustion separately from settlement limits. Randomize side selection while preserving each heap's order and require the same cost and route. |
| Planted faults | Require each [planted fault](VERIFICATION.md#planted-faults) to fail an assertion. Inspect witness traces as well as final distances. |
| Allocation and recovery | Put private `@budget(max_heap_allocs: 0)` wrappers around distance and full-route calls under `--engine native`. An allocating control must trap. Test wrap, long then short, reachable then unreachable, corrupt references and repeated-node rejection on a five-node shortcut. Test each capacity limit separately. Require zero allocations, empty outputs after errors and a correct next nontrivial query on the same storage. |
| Reproducibility | Reserve 60% for development, 20% for integration and 20% held out outside worker checkouts. Log the split, seeds or withheld corpus digests, limits, graph and pair counts, mismatches, errors, timeouts and fallbacks |

Compare the first divergent step, starting with CSR rows, then reference labels, active graph, ranks and shortcuts, meeting point and expanded edges. After two consecutive failed fixes for a witness or unpacking mismatch, stop. Reduce it to at most eight nodes while preserving the failure, inspect contractions and add the minimized regression. Record subtle Blood, CH or ABI bugs in [the pitfalls ledger](pitfalls.md) in the fixing commit.

## What the first two milestones must leave ready

The later milestones in [the roadmap](../ARCHITECTURE.md) own the packed loader, regional data, performance measurements and demo.

### M3. Packed, read-only CH01

Write **literal bytes** `43 48 30 31` for `CH01`. Writing today's numeric `CH_MAGIC` as a little-endian integer would produce `10HC`. Follow with fixed-width little-endian version, flags, counts, total byte length and section offsets. Use the [bundle digest](PACKED_PLAN.md) of canonical external-ID triples, counts, flags, units and coordinate hash, shared with the coordinate file, and a whole-file checksum computed with its own field zeroed. Pin source-ID remapping separately in the manifest. Record the complete file digest too. Fix exact offsets, algorithms and golden bytes before coding the format.

Store ranks, forward and backward row offsets and edge IDs, canonical originals with `u32` weights, then shortcuts with endpoints, midpoint, child IDs and `u64` weights. Originals precede shortcuts in one ID space. The native serializer belongs to `ch_prep`. Use static dispatch through a read-only `ChView` defined by `ch_format`. M2 reads typed arrays. M3 reads validated bytes with explicit little-endian loads, without unsafe casts or a second decoded graph.

Validate before publishing a view. Check exact length, sizes, alignment, overlap, version, flags, padding, checksum and memory limits. Reject unknown versions or flags and nonzero padding. Require a rank permutation, valid sorted rows, in-range endpoints, no original loops and positive costs. Each forward row must own the arc's source and climb in rank. Each backward row must own its target and climb in reverse. Require both child IDs below their parent ID, midpoint rank below both endpoints, matching child endpoints and exact checked sums.

Flip each byte of a tiny golden file separately and require rejection. Also recalculate checksums on crafted malformed inputs to reach structural and unpacking checks. Verify repeatable bytes and matching answers after load. An intact checksum cannot prove shortcut completeness. Compare against original-graph Dijkstra, including with stalling enabled and disabled.

### M4. Regional input and timing

Record the extract's source, license, digest, node mapping, coordinates and integer cost rule. Raise positive travel times that round to zero to one unit before exporting to all engines. Reject invalid raw costs. Freeze one directed graph and query list for Blood, `pkg/graph`, fast_paths and RoutingKit. Include OSRM only if the identical costs, endpoints and routing model can be proved. Use a native test target for the locked test-only `graph` package. Verify direction, pair IDs and costs. Check RoutingKit's selected version and keep comparable totals strictly below its infinity value. Exclude an incompatible configuration from speed claims.

Compare routes with M1 before timing. Report preprocessing, loading, distance and full route costs separately, with cold and warm median, p95, peak memory, build settings and failures. Sub-millisecond routing remains a target until measured.

### M5. Freestanding browser map

Build a `wasm32-unknown-unknown` cdylib with zero imports. The JavaScript loader returns an opaque handle tied to one instance. It owns the module allocations and passes offsets and lengths for immutable index bytes and disjoint mutable scratch and result buffers on each call. Use explicit slices, with no global mutable state or retained Blood borrows. Release once and invalidate the handle.

Before allocation, check the peak sum of resident memory, index, validation workspace, scratch, output and alignment overhead in `u64` against the configured memory limit. Require eight-byte alignment for index and result header. The JavaScript loader must validate byte ranges, alignment and disjointness before calling any slice-based export. Blood constructs slices on entry. Inside the query check logical capacities before writing. Refresh JavaScript views after loading. Use nonzero success and a distinct unreachable status. Zero is never success. After a trap discard the instance. Check that memory never grows during queries.

Read the exact unsigned cost with `DataView.getBigUint64` in little-endian order and a bounded slice of `u32` node IDs valid until the next call.

A local HTML and Canvas page loads the module, index and matching coordinate file. Select two mapped nodes, draw the unpacked polyline and show the cost or an unreachable message. Reject mismatched datasets. Compare native and browser status, full costs and route bytes on the same pairs, including invalid IDs, repeated queries, malformed files and a cost above JavaScript's exact integer range using a separate ABI fixture.

## Review and execution order

1. Obtain independent Plan/Architecture reviews on one pushed commit. Exchange complete findings in Round 2 and record both final positions and the resolution on Issue #1. Report unresolved correctness concerns before implementation.
2. Review Spec/Verification Design separately before dependent implementation. Apply the same two-round process to Implementation Diff and Benchmark Audit at their own commits. While a review is open, limit work to independent fixtures, local checks and documentation.
3. Check shared host load before heavy work. Use the coordinator's `blood` profile for builds, tests, preprocessing and fuzzing, and its exclusive `bench` profile for release timing. Never nest runs. Keep the pinned compiler, package lock and upstream versions unchanged.
