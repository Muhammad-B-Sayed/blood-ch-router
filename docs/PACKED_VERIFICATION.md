# Verification for packed routes, regional runs and the offline map

Use [the shared plan](PACKED_PLAN.md) and [input fingerprints](REGIONS.md). Keep all M1 and M2 checks. The acceptance threshold for incorrect distance, wrong reachability, invalid edge, silent fallback, unexpected allocation and trap is zero. A stopped or skipped trial cannot count as a pass.

## M3 files and scratch

- The [frozen bytes](../tests/packed/bytes.json) come from an [independent Python fixture](../tests/packed/golden.py) written before the Blood serializer. The script packs constants by hand, never calls the builder and imports no router code. The chain `0 -> 1 -> 2 -> 3` costs u32.MAX, u32.MAX and 1. Force order 1, 2, 0, 3. The two shortcuts append IDs 3 and 4. Require every one of the 456 index bytes and 80 coordinate bytes to match. Check all four rows in each direction, all 16 pairs, exact node and edge IDs, both query modes and a forward total of 8,589,934,591.
- Require exact bytes with and without coordinates for six fixtures. The empty, singleton, one-arc and nested files use 208, 224, 272 and 456 bytes respectively. The one-arc file ends with four zero bytes before its empty final section. Their CO01 sizes are 48, 56, 64 and 80. The fifth case stores a superseded arc and uses 376 and 72 bytes. The sixth stores a superseded shortcut and a two-entry row in rank order. It uses 512 and 80 bytes. Test IEEE CRC-32 on ASCII `123456789` against `0xcbf43926` and SHA-256 on ASCII `abc` against `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad` in native code and Wasm. Generate identical bytes after shuffling or adding parallel ties. Alter a coordinate, unit or original cost and require a different bundle ID. Alter only the forced order and require the same bundle ID. Verify the whole-file checksum with a second implementation.
- Replacement fixture. Use arcs (0,1,1), (0,2,5), (1,2,1), in order 1,0,2. Require shortcut 3 with midpoint 1, left 0, right 2, cost 2. Keep original ID 1 in the cold table. Point the row back to ID 1 with matching cost to check obsolescence. Separately include both IDs to check strict row order. Test 100 milliseconds per unit on the single-arc fixture by recomputing its identity and checksum. The new file must load with the right identity and reject the old one.
- Flip each byte of each golden file separately, truncate at each length, append bytes, and swap coordinate files. For deeper cases recompute the file checksum and any affected identities. Record and require the intended failing rule for each rechecksummed case. Rejection for an unrelated reason fails the test. Mutate version, flags, section offsets, padding, count sums, row endpoints, duplicate entry weights, targets, directions, missing representatives, superseded IDs, order, maps, original weights, midpoint, children and sums separately. Reject zero-cost arcs and sums at infinity. Reject a patched but structurally valid file lacking a required shortcut by differential routing, not by claiming the checksum proves shortest paths.
- Test just-fitting and one-byte-short budgets, huge declared counts on a tiny file, limits near u32.MAX and disjoint empty ranges. Fail before allocation from suspect counts. Keep one immutable validated view alive across queries. A failed load must leave no usable query handle. Verify zero allocation for both modes, distance and path, under a private native budget. Retain one explicit allocation failure control. Recheck wrap, mixed reachable and unreachable calls, bad endpoints, repeated node, stack, output and visit limits.
- Build the freestanding module without imports. Check both standard hashes against external vectors. Reject invalid ranges before Blood borrows them. Test nonzero success, typed failures, scratch isolation, detached views after load, no page growth or changes to frozen bytes across queries, correct release and rejection after release. Test a value above 2^53 with an ABI-only synthetic header, with no claim that a small road graph can yield such a shortest path.

## M3 query comparisons

Use M2's fixed unit and weighted graphs, all orders and both witness budgets. Reuse the M2 reference distances and independent raw edge tables. Also run the public generated cases, large samples and a fresh directed-v3 60/20/20 split of 2,000 graphs. Keep seeds and salts outside the checkout. Record the digests, case counts, exact comparisons, stalls and zero-allocation checks. Match the typed unstalled route byte for byte including meeting ID, nodes and edges. Require the same meeting, nodes and edge IDs with stalling on and off as well. Check every stalled result against the independent costs and edge table. Run all four [direction and equality regressions](PACKED_PLAN.md#stall-on-demand) and fail each matching fault independently. Check that varying which side goes first preserves results in each mode.

1. Equal parents with reversed rank order. Unit arcs 0 to 1, 0 to 2, 1 to 3 and 2 to 3. Contract in order 0, 2, 1, 3. Both parents cost one. The external-ID tie must return nodes 0, 1, 3. Also recheck both endpoint equality examples and the late peak from M2.
2. Directed stall. Use arcs (0,1,5), (0,2,1), (2,1,1), (1,3,8) with rank equal to ID. The shortcut 2 to 3 costs 9. For 0 to 3 require a forward stall at 1 and the expanded route 0, 2, 1, 3 at cost 10. Reverse every arc and the query for a backward stall. Change cost 5 to 2 for equality controls. Neither should stall at 1 on equality. Require nonzero stall counts in the regional checks too.
3. Meeting tie. Use arcs (0,2,1), (1,0,1), (1,2,2) and order 2,1,0. For 1 to 2 require meeting 0 and route 1,0,2 at cost 2. Comparing meetings by rank instead chooses 1 and direct route 1,2. Run each stall example across wrap in both modes.
4. Plant failures one at a time. Reverse the equal-distance heap tie, compare meetings by rank, read the wrong stall row, allow equal stalls, ignore a stale stamp, suppress all stalls, omit a row or weight check, skip checksum verification and accept a swapped coordinate body. Each unmodified control passes and each change fails the intended assertion.

## Regional correctness

- Build complete NY, BAY and the synthetic directed NY input specified in [the plan](PACKED_PLAN.md). Recheck the fingerprints in [REGIONS.md](REGIONS.md) first. Match the directed test graph's 663,437 arcs, 64,197 missing reverses and 581,694 differently weighted reverse arcs. Do not assume the synthetic graph is connected. Use the same 10,000 NY pairs for its correctness run and require both reachable and unreachable answers. Record diagnostic stalls in each direction, outgoing reads and stall reads separately.
- On real graphs compare each frozen pair to original-graph Dijkstra, with the M2 typed query, both packed modes, native and Wasm, and every qualified [CH and CCH rival](RIVALS.md). Include every rank pair. Require exact reachability, distance, original edge continuity and checked costs. For a fixed index require identical meeting, node and edge results between Blood modes and platforms. Rival ties can differ. Count expected failures on malformed data separately. A skipped engine, missing digest or incomplete comparison prevents a head-to-head claim.

### Frozen regional answers

Hash all distances in pair order as little-endian u64, using u64.MAX for unreachable. Independent local Dijkstra on the raw edge lists matched [the external first review](https://github.com/Muhammad-B-Sayed/blood-ch-router/issues/1#issuecomment-8139197609) for all five digests and the mixed pair lists. A distance mismatch must be resolved before sign-off. These are expected answers for tests. Never load them in a router or timed process.

| Workload | Unreachable | Largest finite cost | SHA-256 of distances |
|---|---:|---:|---|
| NY final | 0 | 2,027,758 | `1d30c432dfb32d3b161c9c01356b8f5f3ad306a87e493c558d91c6ee5df2850b` |
| BAY final | 0 | 4,025,139 | `dfb5d9c36142218072b975b9499e5d16d5a699d486c0113df95ce1e3f05ffb49` |
| Synthetic NY final | 1,482 | 2,868,263 | `95c6d341e0184829a04b78a6d2e4126bd8a6b906244c725c33a03519168c73b0` |
| NY rank | 0 | 1,100,172 | `1e3e397dbc656243b4eba05fa6095e21d753c1fc0a20da0d007e0cf16d8e4a98` |
| BAY rank | 0 | 2,326,868 | `fc098159b8defeeffa8b267b9c29119e9c08efa00d79e25d6d6e41fc37a8ab2d` |

The [raw Dijkstra calculator](../tests/packed/raw_check.cpp) also computed the following checksums directly from the challenge files, keeping every parallel arc. These cover the warmup and tuning trips before any performance comparisons.

| Workload | SHA-256 of distances |
|---|---|
| NY warm | `0163d9d301aa949091cf00452aec5fec28952118d4d2d10d5c546488eb0a522a` |
| BAY warm | `6a71f8856ee673c02d1626b08806f7fcc67329e1f4bbce069ef48eb23a59f6a6` |
| NY tune | `72b00be751ca9c4c72a6b5e81876e3caa6b39e350a67f289ae4a4912cbbbe821` |
| BAY tune | `c60c14be818c2b553786650dc1ac58649a1caa5dedd2be223802861ec29a0eae` |

The 768 mixed pairs use the same pair encoding as the final set. The NY digest is `d5791ef3188284ca48dfe7df6d7082d1693e0f7474a24299f43a59898a728330`. BAY is `3de17b7b4da287bf2e0a751f32a073f300ae8d98c87fe66b6edfc919849d8f54`.

The following are the independent reference predictions for the agreed default order, limits and zero milliseconds per unit. Resolve differences by locating the first differing file section, search decision or path. The text of the specification decides which implementation needs a fix. Settled counts include stalled nodes. Work and path lengths cover the 10,000 final pairs only.

| Region | Max edges | Settled off / on | Outgoing reads off / on | Stalls forward / backward |
|---|---:|---:|---:|---:|
| NY | 871 | 3,159,296 / 1,872,183 | 25,979,334 / 9,127,872 | 316,663 / 321,725 |
| BAY | 1,277 | 1,901,505 / 1,218,790 | 11,804,400 / 4,965,370 | 174,626 / 174,797 |
| Synthetic NY | 1,135 | 2,835,724 / 1,706,537 | 23,549,192 / 7,999,117 | 277,639 / 278,705 |

| Region | Bytes | CH01 SHA-256 without coordinates | CH01 SHA-256 with coordinates |
|---|---:|---|---|
| NY | 65,903,744 | `7cbfe501dee03485b405019ffa80b33aafb63a113b1dc35890d68abd4bb8527b` | `0c7c2618d073e252af854eae76d0bbf9d8e75ddb3a5d50801ef6ab62fc63b3c8` |
| BAY | 63,458,808 | `b314ee44194ed28df40de832255663dbb333ba5d216f51c8bcbd4fdae644ea94` | `3abf968e32d9f74ae8c3a2001592bd6d6e6f68557a8c6ca0a6037913ffc03760` |
| Synthetic NY | 59,790,192 | `70a0b42e337131abbff33a3906af63627a2530ebd3db206531124913b3968756` | `02e83dc63fea11c6016551b5c397f3185e3a6b21590de9bd21189faffa197f3a` |

## M4 input and timing rules

The KIT construction step fixes the order before any comparison. Hash the external IDs in ascending rank order as little-endian u32. Check the same SHA-256 at every load. NY uses `8af46fe676faf83e16a08e8f7a698b93a1bd1a2605580d9edf6404d40126fb8c` and BAY uses `4fbed85df5f4368a8ef414a60db8c6ad56f6f084a43b13d4db40c4c53ce43e44`.

Compare the canonical edge stream on both regions before building. The graphs happen to be symmetric after deduplication. Also test every adapter on a one-way diamond with a cheaper parallel arc, unequal reverse costs and an isolated vertex. Require exact valid-domain answers. Prove rival sums fit their sentinel ranges or exclude those results.

Use the [pair generator](../tests/packed/pairs.py) with disjoint warmup, tuning and final cases in that order. The SHA-256 stream uses the exact labels in the script and a zero-based little-endian u64 block number. Skip values at or above the last full multiple to avoid bias. Retain the random draw order. The digest covers consecutive external source and target IDs encoded as two little-endian u32 values per pair. Do not include a count or any header. Require these exact counts and fingerprints.

| Region | Set | Pairs | Distinct sources | SHA-256 |
|---|---|---:|---:|---|
| NY | warm | 1024 | 1020 | ccd340479986efcaf755d622db0f46f4e14b06fb5b88fe2d2433dfd0220adf74 |
| NY | tune | 2048 | 2044 | bf9b0a0aaa2aaaf8aaa28abdb0e9329e62e3033f33c27ec653d787c942af4396 |
| NY | final | 10000 | 9813 | c74f63ba347d704ce0d67cb8cf1742e2b76777259400c54b5f38fd08f19e82f4 |
| BAY | warm | 1024 | 1021 | 8896cb96772b52e936009bab3cd8c1550da3a8dab45380cc29705dce51475129 |
| BAY | tune | 2048 | 2046 | 8c7bf5bec4efcfaa36f125ddd4369936139130101f08f31917e42521fe729378 |
| BAY | final | 10000 | 9844 | aa6fee0c13d894252407e11b162291f0748d5beb5f6a273fafcda5bb0314a177 |

Use 10,000 distinct ordered pairs per region sampled without self pairs. Keep the same order across engines. Draw rank cases from additional independent sources using deterministic (distance, external ID) Dijkstra settlement order with the source at rank zero. Take ranks 64, 4096 and 65536 for each of 256 sources in a component large enough. Draw distinct sources from the same generator with label `router-v1/REGION/rank`, replacing REGION by NY or BAY. If any of a source's three pairs overlaps the existing sets, skip that source. Publish the ordered rank-pair digests before timing. Mix trips by sorting the 768 records by SHA-256 of the eight pair bytes, breaking any tie by the pair bytes. Save the exact pair bytes, digest and chosen source counts. Report any unreachable pairs separately. Validate exact distance and every full returned path outside the timing window. Do not cache answers. Include unreachable results in the workload.

- Use one query thread pinned to one allowed physical core and a monotonic clock. Report the exact CPU, compiler, flags, optimization levels, runtime and instruction set. Use comparable CPU targets. Run the coordinator's exclusive bench profile for each timing run. Include pair order and machine-readable raw samples. Time no network or file reads in the warm query loop.
- For each region and mode, record preparation, serialization, loading and peak memory separately. Separate Wasm compilation, instantiation, validation and boundary overhead. Use all 1,024 warmup pairs before measuring warm latency and report first call separately without pretending it estimates a cold p99. Time full passes and cyclically rotate the engines in each workload until every engine has run in every position equally often. Run two complete cycles, reversing the starting sequence before the second cycle. With k engines this takes 2k passes. Run all 1,024 warmups on each engine immediately before its timed block. Report the mean, nearest-rank median, p95 and p99 per pass and the range across pass medians. Publish p99 only for the 10,000-pair set. Report each rank separately after timing the mixed stream. Use median and p95 for the 256 and 128 samples. Consume the output and time real work. Never subtract a timer baseline.
- Compare path queries through materialized original nodes for every engine. Include the cost of collecting the path from the calculator. Reuse scratch where supported. Keep path verification, graph generation, formatting, file output and drawing outside the measured interval. Measure distance-only through genuine distance APIs. Stock fast_paths exposes a path, so it has no distance-only result. Keep it unmodified.
- Keep target-terminating Blood Dijkstra and full-row pkg/graph separate. Full-row and point-to-point Dijkstra may use a separately labeled reference sample for timing, the first 128 final pairs per region. Time the identical reference sample on the router and use only these paired samples for ratios. This exception does not reduce the 10,000-pair correctness check or the warm CH comparison. Record source count and workload for each reference. Verify the package through the pinned native test dependency. Keep graph and query lists identical across engines for any ratio. Report unavailable counters, adapter limitations and failures. Avoid speed claims for engines that perform different work.
- Check costs and work counts at any time. Freeze a release candidate before collecting any final or rank timings. Use the disjoint tuning set for the four primary cells, NY and BAY crossed with distance and path. Each of stalling, heap arity and split labels gets one trial, then confirm the combined candidate once. Compare answers and work counts before timing. Include the baseline twice under different labels. For each trial run nine paired repetitions with balanced order. Compute each gain as 100 times one minus the candidate median divided by the paired baseline median. Require at least eight wins, a median paired gain of at least 3% and more than twice the absolute median paired difference between the identical controls. Reject a median loss of 3% or more in any other primary cell. Repeat a borderline loss once and keep both results. Freeze even if a rival is faster. Run the final and rank suite once after freeze, retaining all passes. If a measurement defect requires a repeat, publish the fault and keep both datasets. Document tradeoffs across regions and modes. Re-run the full suite after changes.

| Same-pair ratio | Eligible engines |
|---|---|
| Distance | Native Blood, Wasm, qualified RoutingKit variants, faster_paths CH, cch-rs and qualified KIT variants |
| Full node route | The qualified distance group plus stock fast_paths and Rodeapps PathQuery. Blood also writes edge IDs. |
| First 128 final pairs only | Point-to-point Dijkstra versus the same router sample. Label the sample size. |
| Full-row pkg/graph | Report separately, without a point-to-point ratio. |

## M5 browser checks

Exercise the actual local page with networking disabled. Use only locally generated assets. Confirm a second load after release. Click a known pair, compare the snapped IDs, sum, segment count and drawn vertices with native output and test reset, reversed selection, zoom, pan and high pixel density. Reject clicks away from roads. Exercise a disconnected fixture, a damaged file and a mismatched coordinate body. Confirm invalid loads leave no stale route active. Compare native and browser result bytes across the first 128 final pairs of the displayed region in both modes. Never mix Node results with browser results. Report browser and runtime versions, data size, module size, peak memory and any skipped checks. A single click below timer resolution must be labeled accordingly.
