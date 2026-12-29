# Native directed routing with an elimination tree

See [timings, memory and the raw samples](TREE_RESULTS.md). This experiment uses the same directed graph and cost units as the [original comparisons](MEASUREMENTS.md). It adds a second native router. The deployed browser kernel and the original CH01 reader keep their existing algorithm and format.

## Building the index

The method follows [Dibbelt, Strasser and Wagner's customizable contraction hierarchies](https://arxiv.org/abs/1402.0402). The optional native API takes a canonical `graph_csr.CsrGraph`, an array of external vertex IDs in increasing rank and a maximum number of undirected edges after filling. The [builder](../crates/ch_query/tree_build.blood) rejects an invalid permutation or a fill count above the limit. It accepts any permutation, but the order can make a large difference to both time and memory.

We use the [existing common order](PACKED_VERIFICATION.md), including the final KIT separator reordering. It comes from RoutingKit and KIT. Generating that input costs extra time. We compare query latency here and make no claim about faster end-to-end preprocessing. For the synthetic graph we supply the original New York permutation. For the three OpenStreetMap checks we use RoutingKit's separator order on each city's own graph.

1. Remove vertices in rank order, connecting all remaining neighbors of each removed vertex. Each vertex points to its lowest higher neighbor, or has no parent. Passing the rest of its neighbors to this parent builds the same filled rows. All higher neighbors are ancestors in this forest. Keep the parent links even when shortcut pruning subsequently removes an edge.
2. Store independent weights for each direction. Missing directions start at infinity. Visit triangles in increasing order of their lowest vertex. Relax the two directions between the higher vertices through the lower one. Each improvement records ordered child links for unpacking.
3. Visit triangles in descending order of their lowest vertex. At each vertex the distances between all its higher neighbors are already exact. Relax each direction through each other higher neighbor. A strict improvement marks the old arc redundant. A retained shortest shortcut cannot depend on a strictly dominated child, since replacing the child would shorten it. Equal weights keep the earlier witness. The builder rejects a missing child when remapping the surviving edges.
4. Store the final rows in increasing rank. Each searchable edge contains only the depth of its target and a weight. A separate table holds either two child positions or an original edge ID and the external destination vertex. An extra full-width table handles shortcuts larger than 32 bits. The binary snapshot fingerprints every array and the input graph. It is an audit record. The query API accepts only an index constructed in memory.

## Query and arithmetic

Each search can only move up its own ancestor chain. There is exactly one ancestor at each depth on that chain. This lets the [query](../crates/ch_query/tree_query.blood) index the cost and predecessor by depth instead of allocating a label for every vertex. The two chains advance independently until they meet. On the common chain the query checks both distances before deciding whether to relax each row. It keeps the lower external meeting ID on a tie. Every edge has positive weight, so a direction already as costly as the best answer cannot improve that answer at a higher vertex.

Distances and shortcuts use unsigned 64-bit arithmetic. The [short label implementation](../crates/ch_query/tree_fast.blood) runs only when the following conditions hold.

- The tree has at most 1,024 levels. The combined directed index has at most 4,194,304 edges.
- A linear pass over both upward graphs proves every upward path costs strictly less than 4,294,967,295. It starts each vertex at zero and propagates maxima in rank order. This also bounds tentative additions. The final sum of the two arms still uses 64 bits.

In this case a single unsigned word stores the 32-bit cost, 22-bit incoming edge position and 10-bit predecessor depth. The three fields cannot overlap. An unsigned minimum chooses the cheaper path. For ties, edge positions increase with the processed rank, so it picks the same first predecessor as the wide search. Other inputs take the general 64-bit path, including an original edge weighing exactly 4,294,967,295. Both modes return the same external units.

Full queries expand the winning parent chains into caller-owned node and original edge buffers. The decoder processes the first child immediately and stacks the second. Each chain step must strictly increase depth in reverse. The limits on stack, visits and output follow from a positive-weight shortest path having at most one visit per vertex. The caller prepares one set of scratch buffers per active query slot. The native test wrapper enforces zero heap allocations inside a query.

## Using the native library

Pass the canonical graph, the external IDs in ascending rank order and the maximum structural edge count to `ch_query.build_tree`. Keep the resulting index alive and prepare `ch_query.TreeScratch.new(index)` once per concurrent caller. Call `ch_query.query_tree(index, mut scratch, source, target, false)` for a full path. Read `scratch.nodes()` and `scratch.edges()` before the next query. Use `true` for distance only. Unreachable trips return `graph_csr.INF_DIST` with empty slices. Invalid endpoints fail and clear the published path.

## Reproduction

Prepare the regional inputs, reference costs and rival executables using [the existing benchmark procedure](BENCHMARK.md). Also prepare the three real directed networks with `./tools/verify_regions TO NYC SF`. Keep existing releases separate. To run the native experiment on the coordinated benchmark host, use the following commands from the repository root with a clean checkout.

```sh
export ROUTER_RESULTS=bench/v2-results/reproduction
./tools/tree check
./tools/tree freeze
git add "$ROUTER_RESULTS/tree.json"
git commit -m "Freeze the native tree comparison"
./tools/tree final
./tools/tree audit
```

To verify the published samples without rebuilding any engine, use `ROUTER_RESULTS=bench/v2-results/release ./tools/tree audit`. To regenerate the separate order timings, run `python3 tools/tree_order.py` in an exclusive benchmark reservation with the new output directory still selected. This comparison pins the original rival executable hashes. A different compiler or a fresh linker build ID can require a new baseline and qualification.

The driver checks both debug and optimized builds on the same inputs, compares complete index fingerprints, validates every materialized path against the original graph and compares distance digests to independent reference costs. The release freeze binds the checked binaries, sources, inputs, orders and rival versions. The timing pass refuses to run if they change.

The disjoint 2,048-trip tuning set screened an initial depth-based design and the packed label refinement. The confirmation uses nine balanced rotations against two unchanged copies of the original binary-heap Blood router. Every primary cell must pass the original control-noise and win-count rules before any final timing. The final panel includes the selected four-way Blood CH, RoutingKit CH, KIT directed perfect and KIT symmetric perfect. The last engine is eligible only on the two symmetric graphs. We exclude both memory-heavy hub indexes.

The five engines each run in every position twice. Each timed block follows the same 1,024 warmup trips. The host measures the 10,000 final pairs and a separate 768-pair distance-rank stream, including a second pass without per-query timers. The audit reconstructs every pass from the raw nanosecond samples. We report the lower median of pass medians and retain every pass, including slower ones. A win here concerns those local workloads on the tested hardware. It says nothing about live navigation services.
