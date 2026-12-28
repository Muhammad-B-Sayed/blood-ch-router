# How to verify exact routes

This is the proposed test design for [M1 and M2](PLAN.md). The examples specify expected answers. Passing an example in a reference script does not establish that the Blood router passes.

## Check the answer independently

The native test driver reads the raw directed edge list once. Feed the same list to the builder and to the test-only `graph.DiGraph<(), u64>` adapter. Preserve parallel edges and loops on the package side. The path checker must use the raw input, never the router's reverse rows or shortcut table as its source of truth.

1. Check each canonical row against an independent minimum per ordered pair. Require strictly increasing neighbors, no loops and identical original IDs in both orientations. Check heap positions after every swap against a sorted reference list.
2. For every small-graph source, compare the scan, heap and package distances for all targets. Add the unstalled hierarchy in M2. Do not substitute any reference result on failure. For every finite route, look up each original edge ID, check its directed endpoints and minimum raw weight, and sum in checked `u64`. Check start, end, simplicity and cost. An unreachable answer has no route.
3. Independently certify each complete distance row. Set `d[source] = 0`. For each raw arc `u -> v` of weight `w` leaving a finite `u`, require a finite `v` and `d[v] <= d[u] + w`. Compute the bound without wrapping. Applied along any path, these inequalities show no path costs less than the reported distance. The returned route proves the cost is attainable. The finite-set check also catches false claims of unreachability. Use full reference rows even when sampling targets on larger graphs.
4. A fixed graph, order, budget and query mode must reproduce its output after edge shuffles and heavier parallel additions. Compare canonical bytes, node IDs and edge IDs. Relabeling, stalling and different orders or budgets may change tied routes. Compare distances after mapping back and revalidate every route.

## Inputs and accounting

| Family | Construction | Required coverage |
|---|---|---|
| Exhaustive | For `n = 0..4` inclusive, list all non-loop ordered pairs in source then target order. Bit zero represents the first pair. Enumerate masks from zero upward with every included weight one. | 4,166 graphs and 66,129 pairs including self. In M2 also force every permutation as the contraction order, giving 1,576,353 ordered-pair queries per budget, including 4,096 four-node graphs with 24 orders each. |
| Weighted | Repeat every order on the four-node masks divisible by 127. Give included bit `i` cost `1 + ((7 * i + mask) mod 11)`. | Check each contraction against the pre-contraction survivor distances as well as the final result. |
| Generated | At least 2,000 distinct raw graphs with 2 to 12 nodes. Vary density, parallel order, cycles, sinks, tied diamonds, isolated nodes, disconnected components and asymmetric weights. Include 1, 2, arbitrary positive values and `u32.MAX`. | All pairs. Freeze the generator version, seeds and case digests before implementation evaluation. Split 60% development, 20% integration and 20% held out outside worker checkouts. Promote minimized failures to regressions and replace exposed held-out cases. |
| Larger | At least one sparse directed grid and one graph with a high-degree hub at each of 200, 500 and 2,000 nodes. | Use 16 seeded sources and 32 targets per source, including self and reverse-direction checks. Run default limits and record actual cutoff hits. |

For the exhaustive family, concatenate the original distance matrices in the order above, source then target, using one byte per entry and 255 for unreachable. The empty matrix contributes no bytes. Expected SHA-256 is `87220c3a812d2ac57de8a1db3d960be83ccb7fac662c28a31b28fabf3632fce7`. This encoding applies only to the unit-weight fixture. Check individual pairs before comparing the digest.

## M1 failure cases

- Reject endpoint `n`, zero weight, `(n,n,1)` and `(0,0,0)` before discarding loops. Accept a singleton with a positive loop and return the one-node route at cost zero. Reject equal invalid IDs, including `(0,0)` on an empty graph, in every adapter.
- Insert `0 -> 1` with weights 1 and 10 in both orders, a positive loop at 1 and `1 -> 2` of weight 5. Require cost 6 forward and unreachable backward. Separately require two maximum-weight edges to cost 8589934590. Assert the package retains both duplicates.
- With `I = u64.MAX`, accept `(I - 2) + 1` and reject `(I - 2) + 2`, `(I - 2) + 3` and infinite operands. Construct the operands separately. Inject an exclusive count limit of four. Three stored edges fit. The fourth must fail before any narrowing, even if an earlier shortcut has been replaced. Exercise oversized row and byte counts without allocating them.

## M2 witness and query checks

Write limits as hops/settlements. Run the exhaustive and generated small graphs at 8/256, 2/4, 3/4 and 0/0. Track hop, settlement and storage stops separately for actual contractions. Exclude priority estimates. Require nonzero hop and settlement hits in each small nonzero campaign and targeted hits at the default limits. A cutoff without a witness must preserve the candidate.

Count a hop hit when the limit prevents an otherwise eligible expansion, and a settlement hit when it prevents the next eligible pop. Check for a settled target first. At 3/4, the fourth settlement can also be the first arrival at depth three. Count a blocked expansion there even if no more settlements remain. Include a four-edge dead-end chain and a five-leaf star in that run. Zero-budget cases alone cannot establish that searches stop correctly partway through.

In the following fixtures contract node 1 first. Each triple is source, target, cost. Inspect the new records for that contraction before removing another node.

| Failure to expose | Fixture | Expected observation |
|---|---|---|
| Last permitted step ignored | `(0,1,1) (1,2,2) (0,3,1) (3,2,2) (0,4,1)` | Settlements 0, 3, 4, 2. The equal bypass reaches 2 on hop two and settlement four. At 2/4 add no shortcut. At 1/4 or 2/3 add the cost-3 shortcut. |
| Pending shortcut used as a witness | `(0,1,1) (1,2,1) (1,3,2) (2,3,1)` | Add both `0 -> 2` and `0 -> 3`. Using the first pending arc would wrongly suppress the second without changing the final distance. |
| Settlement or storage stop treated as success | `(0,1,1) (1,2,2)` plus 257 unit edges from 0 to distinct dead ends, starting at node 3 | With default limits the bypass search exhausts its settlements. With 4,096 leaves and a 256-entry pending table it hits storage first. Both cases need the cost-3 shortcut. |
| Hop stop treated as success | `(0,1,1) (1,2,9)` plus a unit chain from 0 through nodes 3 to 11 | Reaching node 10 at hop eight must not suppress the cost-10 shortcut. |

Also require at least one two-way neighbor counted once, a replaced active shortcut, nested children, the [late peak](PLAN.md#2-search-upward-in-ch_query) costing 10 instead of 13, and a query with only one nonempty frontier. Randomize which live side goes next without changing either heap's internal order. Require identical distance, meeting node and route on the fixed unstalled index. For an unreachable pair, require no meeting node.

Run one planted fault at a time in disposable test builds. Require the suite to detect treating either limit as a witness, permitting the pivot, reading the pending batch, using strict inequality for an equal witness, and stopping at the sum of the two minima. Record the first failing case for each. A build failure does not count as detection.

## Expansion, allocation and browser checks

Use ranks 0 through 4 in ID order. Assign original unit edges IDs 0 through 5 in this order, `0 -> 1`, `0 -> 2`, `0 -> 4`, `1 -> 0`, `2 -> 0`, `3 -> 0`. Give shortcuts 6 through 12 the following left and right child IDs in order.

```text
(3,1) (3,2) (4,0) (5,0) (8,7) (9,6) (11,10)
```

Place each arc in its upward row according to direction. The damaged index offers only shortcut 12 for the query from 3 to 4. The true cost is 2. Full unchecked expansion would visit 15 records and emit eight edges. Require a bounded error, no partial output, no allocations and a successful subsequent self-query. Separately test a too-small stack, a cyclic reference and an incorrect sum. In M3 refresh checksums on malformed fixtures to test the reader beyond its integrity check.

Exercise private zero-allocation wrappers under the native engine. Compare one push into reserved storage with a push into an empty vector that must raise `heap_budget_exceeded`. Run the deliberate trap separately and match its cause. Check distance and path calls, forced epoch wrap, reachable then unreachable, long then short and reuse after an error.

For M2 export a real fixed-index query with caller-selected endpoints. Compare status, cost and route to native, check zero imports, verify no preprocessing dependency and check unchanged memory pages after repeated calls. Defer full file loading and map interactions to the later [browser checks](PLAN.md#m5-freestanding-browser-map).

## Evidence to retain

Record the exact commit, compiler, reference lock, seeds or held-out digests, input and pair counts, orders, budgets, cutoff hits, mutation detections, allocations, mismatches, unsupported cases, fallbacks, crashes and timeouts. Missing references or lost coverage fail the run. Follow [the stopping rule](PLAN.md#evidence-for-both-milestones) after two failed fixes. Gate native builds, tests and campaigns under the shared `blood` profile. Reserve `bench` for release timing.
