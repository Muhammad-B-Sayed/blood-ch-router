# How to verify exact routes

These checks define the exit criteria for [M1 and M2](PLAN.md). The examples specify expected answers. Each milestone must pass them in Blood.

## Check the answer independently

The native test driver reads the raw directed edge list once. Feed the same list to the builder and to the test-only `graph.DiGraph<(), u64>` adapter. Preserve parallel edges and loops on the package side. The path checker must use the raw input, never the router's reverse rows or shortcut table as its source of truth.

1. Build a separate raw-edge table. Discard valid loops, take the minimum for each ordered pair and assign IDs in source then target order. Compare every forward and reverse CSR entry to this table. Require strict neighbor order and identical original IDs in both orientations. Check the heap position map after each swap and compare completed heap operations with a sorted list.
2. Compare scan, heap and package distances on all small-graph pairs. Add the unstalled hierarchy in M2. Never substitute a reference answer. For each finite route require one more node than edges, exact endpoints and no repeated nodes. Check each returned ID against the independent table, both adjacent nodes in travel order and the checked `u64` sum. A self-route has one node and cost zero. Unreachable pairs have no route or meeting node.
3. **Assert** the reported source label equals zero. For every raw edge `u -> v` of cost `w` leaving a finite `u`, require finite `d[v]`. If `d[v] > d[u]`, require `d[v] - d[u] <= w`. This avoids overflow. Along any path, the inequalities prove the cost cannot be lower than the label. For every finite non-source vertex require a raw predecessor with smaller distance and difference exactly its edge weight. Strict descent to the source proves attainability. Find such edges in one raw scan, independently of the router's parent arrays.
4. Reject deliberately wrong rows with a changed source, a false infinity, an overestimate or an underestimate without a tight predecessor. Also reject a valid node sequence with a mismatched edge ID. On larger graphs certify every full reference row for sampled sources. Compare sampled router answers against those rows and check their routes separately.
5. A fixed graph, order, budget and query mode must reproduce its output after edge shuffles and equal or heavier parallel additions. Compare canonical bytes, node IDs and edge IDs. Strict non-propagating stalling on a fixed complete hierarchy must preserve the meeting node, node IDs and edge IDs as well as cost. Relabeling and different orders or budgets may change tied routes. Compare distances after mapping back and revalidate every route.

## Inputs and accounting

| Family | Construction | Required coverage |
|---|---|---|
| Exhaustive | For `n = 0..=4`, list all non-loop ordered pairs in source then target order. Bit zero represents the first pair. Enumerate masks from zero upward with every included weight one. | 4,166 graphs and 66,129 pairs including self. In M2 force every contraction order, giving 98,698 builds and 1,576,353 ordered-pair queries per budget, including 4,096 four-node graphs with 24 orders each. |
| Weighted | Group four-node masks by edge count from 0 to 12. In each group of size `m` sorted numerically, select zero-based indices `floor(k * (m - 1) / 3)` for `k = 0..=3`, dropping repeats. Give included bit `i` cost `1 + ((7 * i + mask) mod 11)`. | 46 masks, all 24 orders each in M2, giving 1,104 builds and 17,664 ordered-pair queries per budget. |
| Generated | At least 2,000 distinct raw graphs with 2 to 12 nodes. Vary density, parallel order, cycles, sinks, tied diamonds, isolated nodes, disconnected components and asymmetric weights. Include 1, 2, arbitrary positive values and `u32.MAX`. | All pairs. Freeze the generator version, seeds and case digests before implementation evaluation. Split 60% development, 20% integration and 20% held out outside worker checkouts. Promote minimized failures to regressions and replace exposed held-out cases. |
| Larger | One sparse directed grid and one high-degree hub graph at each of 200, 500 and 2,000 nodes. Pick 32 seeded vertices per graph, including at least 17 in one strongly connected component and a one-way attachment. | Certify 32 full reference rows. Compare all 1,024 ordered pairs in the selected set at default limits. Require at least 256 reachable non-self pairs and one pair reachable in only one direction per graph. |

In M2, after every contraction on the exhaustive, weighted and small generated graphs, compare distances between surviving vertices with the original graph. Count heuristic builds separately from the forced orders above.

After certifying individual pairs, check the exhaustive generator. Concatenate the original distance matrices in the order above, source then target, using one byte per entry and 255 for unreachable. The empty matrix contributes no bytes. The expected SHA-256 of the 66,129 bytes is `87220c3a812d2ac57de8a1db3d960be83ccb7fac662c28a31b28fabf3632fce7`. This encoding applies only to the unit-weight fixture.

## M1 failure cases

- Reject zero weight and invalid endpoints before discarding loops. Include `(0,n,1)`, `(n,0,1)`, `(n,n,1)` and `(0,0,0)`. Accept a singleton with a positive loop. On a nonempty graph reject queries `(0,n)`, `(n,0)` and `(n,n)`. On an empty graph reject `(0,0)`. Require distinct input errors and empty output in every adapter.
- Insert `0 -> 1` with weights 1 and 10 in both orders, a positive loop at 1 and `1 -> 2` of weight 5. The package retains both duplicates. CSR has one arc for that pair at cost 1. Require cost 6 forward and unreachable backward. Two maximum-weight edges must cost 8589934590.
- Pin the tie on a unit diamond with routes `0 -> 1 -> 3` and `0 -> 2 -> 3`. The heap must return `[0,1,3]`. With `(0,1,9) (0,2,1) (2,1,1) (0,3,5) (1,3,1)`, require decreases for nodes 1 and 3 and route `[0,2,1,3]` at cost 3. Require a positive decrease-key count across the weighted and generated suites.
- With `I = u64.MAX`, accept `(I - 2) + 1` and `(I - 1) + 0`. Reject `(I - 2) + 2`, `(I - 2) + 3` and infinite operands. Test both operand orders. With an exclusive count limit of four, three distinct original arcs fit and a fourth fails before narrowing. Exercise oversized row and byte counts without allocating them.

## M2 witness and query checks

Write limits as hops/settlements. Record `max_pending` separately. Its default is 4,096 live queue keys. Stop that search on the first refused insertion and treat the bypass as unproven. Run exhaustive and weighted graphs at 8/256 and 0/0. With at most three active vertices after excluding the pivot, a useful bypass needs at most two hops. Do not require cutoff hits at 2/4 or 3/4 on this family. Exercise 8/1 and 0/256 separately on the forced star below to catch each stop incorrectly claiming a witness.

Run generated graphs at 8/256, 2/4, 3/4 and 0/0. Log actual contractions separately from priority estimates. Require positive hop and settlement hits in both small nonzero runs. Record random and targeted coverage separately. Require targeted default-limit hits too. Check for a settled target before any cutoff. Count a settlement hit if another eligible pop is prevented.

Count one hop hit per popped label if depth blocks at least one eligible extension, including at the last permitted settlement. Exclude extensions over the cost bound and those already matched or beaten in both cost and hop count by a settled or queued arrival. A hit alone says nothing about whether the search finds a bypass. Separately, compare 2/256 and 8/256 on equal-cost paths `0 -> 1 -> 2` and `0 -> 3 -> 4 -> 2`. Contract 1 first. Only the first setting should create a shortcut. Check all 25 distances under both settings.

For each targeted contraction example, force node 1 first followed by all other nodes in ascending ID order unless another order is specified. Each triple gives source, target and cost. Inspect the new records before removing another node.

At both 2/4 and 3/4 use `(0,1,1) (1,2,4)` plus a unit chain `0 -> 3 -> 4 -> 5 -> 6`. Require one hop stop. The candidate costs 5 so the distance bound does not hide the stop. Separately replace the chain with five unit edges from 0 to nodes 3 through 7 and require one settlement stop. Both need a cost-5 shortcut.

| Failure to expose | Fixture | Expected observation |
|---|---|---|
| Last permitted step ignored | `(0,1,1) (1,2,2) (0,3,1) (3,2,2) (0,4,1)` | Settlements 0, 3, 4, 2. The equal bypass reaches 2 on hop two and settlement four. At 2/4 add no shortcut. At 1/4 or 2/3 add the cost-3 shortcut. |
| Pending shortcut used as a witness | `(0,1,1) (1,2,1) (1,3,2) (2,3,1)` | Add both `0 -> 2` and `0 -> 3`. Using the first pending arc would wrongly suppress the second without changing the final distance. |
| Settlement or storage stop treated as success | `(0,1,1) (1,2,2)` plus unit edges from 0 to distinct leaves, starting at node 3 | At 257 leaves with defaults, require one settlement stop and no storage stop. At 4,096 leaves with `max_pending = 256`, require one storage stop and no settlement stop. Also test 256 leaves at cap 256 and 257 at the same cap. Only the latter exceeds capacity. Always add the cost-3 shortcut. |
| Hop stop treated as success | `(0,1,1) (1,2,9)` plus a unit chain from 0 through nodes 3 to 11 | Reaching node 10 at hop eight must not suppress the cost-10 shortcut. |
| Ignoring hops in dominance | `(0,1,2) (1,2,2) (0,3,1) (3,4,1) (0,4,3) (4,2,1)` at 2/5 | Settle 0, 3, 4, 4, 2. Only the second arrival at 4 has a hop left. The cost-4 witness suppresses the shortcut. |
| Charging a dominated pop | `(0,1,1) (1,2,3) (0,3,1) (3,4,1) (0,4,1) (4,2,3)` at 2/4 | Settle 0, 3, 4, 2. Skip the second arrival at 4 without spending a settlement. The fourth settlement proves a cost-4 bypass. |
| Decrease-key at capacity | `(0,1,5) (1,5,7) (0,2,1) (0,3,2) (2,5,10) (3,4,2) (3,5,1)` at 2/4, pending cap 2 | Pop 0, 2, 3, 5. Node 3 queues node 4 before reaching 5. Both slots are full when the two-hop key for 5 decreases from 11 to 3. No storage stop or shortcut. |
| Replacing an original arc | `(0,1,1) (1,2,1) (0,2,5)` at 8/256 | The cost-2 replacement is record four. Exclusive limit 4 must reject it even though the number of active arcs falls. |
| Replacing a shortcut | `(0,1,5) (1,3,5) (0,2,1) (2,3,1)`, order `[1,2,0,3]` at 0/0 | Store the cost-10 shortcut as record five. The cost-2 replacement must fail at exclusive count limit 6. With limit 7 keep both records unchanged and only the cheaper arc in the query row. At 8/256 the cost-2 bypass suppresses the first shortcut entirely. |
| Nested replacement at defaults | `(0,1,1) (1,2,5) (1,3,1) (3,2,1)`, order `[1,3,0,2]` | Removing 1 adds costs 6 and 2 to nodes 2 and 3. Removing 3 replaces the first with cost 3. Exclusive limit 7 must reject record seven. Limit 8 keeps both versions and exposes only the cheaper one in the row. |
| Reusing a contracted node | Unit diamond from M1, order `[1,2,0,3]` at 8/256 | Removing 1 adds no shortcut. When removing 2, node 1 is no longer eligible. Require `0 -> 3` at cost 2. |
| Dominated candidate appended | `(0,1,1) (1,2,2)` plus `0 -> 2` of weight 2 or 3 at 0/0 | Retain the original and append nothing, even when searches are disabled. |

Check a two-way pair directly. After removing one node the survivor's contracted-neighbor count must be one. Contract 1 first on two consecutive maximum edges and require the stored, queried and unpacked shortcut to cost 8589934590.

### Query order and ties

- Force `[s,t,r,p,q]` for the [late peak](PLAN.md#2-search-upward-in-ch_query). Require cost 10 via `p`, improving on 13. On a unit path `0 -> 1 -> 2`, use orders `[0,1,2]` and `[2,1,0]` so each search can run alone. Also reverse the query and require unreachable.
- For unit paths `0 -> 2 -> 1` and `0 -> 3 -> 1`, order `[0,1,2,3]`, require meeting 2 and route `[0,2,1]`.
- For `(0,1,2) (0,2,1) (2,1,1)`, order `[1,0,2]`, query 0 to 1. Normal side selection meets at 2 first. The backward pop of 0 at exactly the best cost wins the tie. Require meeting 0 and route `[0,1]`. Randomize side selection separately, preserving each heap's internal order. Require the same final distance, meeting node and route.

### Planted faults

Run each fault alone in a disposable build. Require a passing unmodified control and a failing assertion with the first failing case recorded. A compilation failure does not count.

| Area | Separate changes to test |
|---|---|
| Heap and meeting ties | Reverse the heap's node tie. Keep the first tied meeting. Prefer the largest tied meeting ID. |
| Query stopping | Stop on the sum of minima. Stop one side at equality. |
| Witness limits | Treat a hop stop, settlement stop or storage stop as proof of a bypass, one at a time. |
| Witness eligibility | Permit the pivot. Permit a retired node. Read the pending batch. Prune by node alone. Demand a strictly cheaper witness. |
| Scratch reuse | Reuse old distances and parents. Honor stale settled flags. Leave old heap entries live. Repeat each fault across epoch wrap. |

Check intermediate records and traces as well as answers. Reading a pending shortcut, dropping useful hop labels and refusing an equal bypass can leave every final distance intact.

## Expansion, allocation and browser checks

Use ranks 0 through 4 in ID order. Assign original unit edges IDs 0 through 5 in this order, `0 -> 1`, `0 -> 2`, `0 -> 4`, `1 -> 0`, `2 -> 0`, `3 -> 0`. Give shortcuts 6 through 12 the following left and right child IDs in order.

```text
(3,1) (3,2) (4,0) (5,0) (8,7) (9,6) (11,10)
```

Place each arc in its upward row according to direction. The damaged index offers only shortcut 12 for the query from 3 to 4. The true cost is 2. Full unchecked expansion would visit 15 records and emit eight edges. Require a repeated-node error on visit seven, when the route would return to 0. Expose no partial output and allocate nothing.

### Recovery across calls

- Repeat the failed `3 -> 4` call immediately before each follow-up on the same scratch. Require `4 -> 0` unreachable. Require `3 -> 1`, `1 -> 4` and `1 -> 2` each to cost 2 through node 0. The failed query exhausts both heaps, so this case alone cannot establish heap cleanup.
- On a healthy line `0 <-> 1 <-> 2 <-> 3` with all costs one and order `[1,2,0,3]`, run `0 -> 1` then `3 -> 0`. Expect costs 1 and 3. Under the specified pop order, the first search stops with node 3 queued at cost 3 forward and 2 backward. Check this before cleanup. Both logical heap lengths must be zero before seeding the second query.
- On each index separately, run every ordered pair of non-self queries, allowing the same query twice. That gives 400 sequences on the damaged index and 144 on the line. Start each sequence clean and reuse scratch within it. Compare both results with fresh scratch on the same index, including status, distance, meeting point, edge and node output. On damaged data this tests reuse only. Check route correctness independently on healthy data.
- Repeat each sequence with epoch wrap between calls. Preload stale epoch-one stamps in both directions and the emitted-node table. Require every planted stale-state fault to fail a recovery assertion.

### Individual limits and allocation

Test each guard separately with test-only limits. On the unit chain `0 -> 1 -> 2 -> 3` with order `[1,2,0,3]`, the nested shortcut needs three stack slots, five visits, three output edges and four nodes. Verify success at those limits. Lower one limit at a time by one and require its specific error before an excess write. For the combined parent limit, use `0 -> 1 -> 2` with order `[0,2,1]`. Each side contributes one parent so a combined cap of one fails. Check empty results, untouched buffer guards and scratch reuse on every failure.

Reject cyclic references, incorrect sums and a parent that fails to advance in rank. Break the left source, left destination, right source and right destination independently to check the parent endpoints and both midpoint links. In M3 refresh checksums on malformed fixtures to test the reader beyond its integrity check.

Exercise private zero-allocation wrappers under the native engine. Compare one push into reserved storage with a push into an empty vector that must raise `heap_budget_exceeded`. Isolate the deliberate trap from the regular suite and require both a failing exit and the exact cause. Check distance and path calls, self-query, invalid IDs, reachable then unreachable, long then short, repeated-node rejection, recovery after errors and forced wrap.

### WebAssembly boundary

In M2, `ch_query` borrows caller-owned scratch slices. JavaScript places the fixed test index, scratch and results in separate regions of module memory. The loader checks ranges **before calling the export** because Blood constructs slices on entry. Reject a mutable range overlapping any other range, nonempty null ranges, misalignment, ranges outside module memory and overflow in byte lengths or 32-bit pointer addition. Require eight-byte alignment for the index, result header and `u64` buffers and four bytes for `u32` buffers. Count calls and prove that invalid ranges never reach the export.

With valid disjoint ranges compare native and module status, `u64` cost and node bytes. Success is nonzero. On the nested chain above, set the three costs to `u32.MAX`, `u32.MAX` and 1. Expect 8589934591 and `[0,1,2,3]`. Include self, unreachable, asymmetric invalid IDs, a valid but short output slice and a valid query after each error.

Require zero imports and no transitive preprocessing dependency. Check unchanged memory pages over at least 1,000 calls. A stable page count cannot detect allocations inside a page, so keep the native allocation tests. Defer full file loading and map interactions to the later [browser checks](PLAN.md#m5-freestanding-browser-map).

## Evidence to retain

Record the exact commit, compiler, reference lock, seeds or held-out digests, input and pair counts, orders, budgets, cutoff hits, mutation detections, allocations, mismatches, unsupported cases, fallbacks, crashes and timeouts. Missing references or lost coverage fail the run. Follow [the stopping rule](PLAN.md#evidence-for-both-milestones) after two failed fixes. Gate native builds, tests and campaigns under the shared `blood` profile. Reserve `bench` for release timing.
