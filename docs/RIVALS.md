# Which routers to compare

The target is to beat the fastest qualifying engine on both NY and BAY, in both distance-only and fully expanded path queries. A win in one cell says nothing about another. Keep the two regions, two workloads, rank buckets and preprocessing cost visible even when the router loses. Report a lead over the tested versions only. Do not infer a language-wide ranking.

## Candidate versions and calls

| Engine | Source | Distance | Full path |
|---|---|---|---|
| RoutingKit CH | [a413c46](https://github.com/RoutingKit/RoutingKit/blob/a413c4647b4c0663d95e1f08ecedc011689ea6c0/include/routingkit/contraction_hierarchy.h) | Reuse a ContractionHierarchyQuery and call get_distance after run | Also request get_node_path |
| fast_paths | [cf92263](https://github.com/easbar/fast_paths/blob/cf922636fbafe2e3aa23795e6c5ccb05f8758e66/src/path_calculator.rs) | No separate stock call | Reuse PathCalculator and call calc_path |
| faster_paths CH | [60140a4](https://github.com/christianstaib/faster_paths/blob/60140a494ca352193dcfb3a61bf04b0062285383/src/contraction_hierarchy/pathfinder.rs) | Reuse ContractionHierarchyPathfinder and call distance | Call path on the same type |
| Rodeapps cch | [c264976](https://github.com/Rodeapps/cch/tree/c2649766ffcd4224181975a5f165310d7ebeb99e/src) | One-shot cost only, outside the ranking | Reuse PathQuery and call path |
| KIT rust_road_router CCH | [f7da6d1](https://github.com/kit-algo/rust_road_router/blob/f7da6d1e1f0f317042dd0198ca8b062ebd215694/engine/src/bin/test_cch_paths.rs) | Reuse Server and request the distance | Also request node_path |

Also qualify the two [RoutingKit CCH variants](https://github.com/RoutingKit/RoutingKit/blob/a413c4647b4c0663d95e1f08ecedc011689ea6c0/include/routingkit/customizable_contraction_hierarchy.h) separately. Query the customized hierarchy directly and query the CH produced by perfect witness search. Test KIT perfect customization separately with assertions on, including its directed version. If only symmetric NY and BAY pass, describe that restriction. Include [cch-rs 0.2.1](https://crates.io/crates/cch-rs/0.2.1) subject to source and build checks. For floating-point costs, check every output, every original edge and the largest finite sum. Do not silently round to make an answer pass.

Freeze the exact source revision, compatibility patch, toolchain, flags and all built index digests before collecting comparative timings. Report order generation, structure construction and customization separately. Use recommended settings for each engine in the main comparison. Run a second comparison with the same nested-dissection permutation for all CCH engines that support it. Separate these results. Reuse a single built index per configuration across passes. Publish all qualifying results including losses. Give an explicit pre-timing reason for every exclusion.

Use the recommended parallel contractor for faster_paths and disclose the number of preparation threads. Include its per-query map reset costs in the measurement. Enable overflow checks during qualification. Record any difference in equal-cost stalling. Validate the exact sum and original edges even if the routes differ. Test its distinct hub-labeling method as an additional distance-only comparison if feasible. Charge its extra preprocessing and memory separately. Do not put a distance table, batch matrix query or pre-pinned target list into the single-pair row. The Rust routingkit-cch binding wraps the C++ implementation. It is not a second independent algorithm.

Use coordinates for the CCH nested dissection order. Archive the permutation and its construction cost. Record each engine's actual final order or digest when accessible. Different engines can choose different orders while preserving external vertex IDs. Check whether rank renumbering changes which tied route wins. Tie differences are allowed across engines only after the original-edge check.

The Rodeapps [distance function](https://github.com/Rodeapps/cch/blob/c2649766ffcd4224181975a5f165310d7ebeb99e/src/query.rs) uses a one-by-one distance matrix. The exposed ElimTreeQuery supports repeated sources for a fixed target list. It cannot be repinned for a new destination on every query. Keep that setup-heavy call outside distance rankings. If measured, label it a one-shot convenience call. The [path implementation](https://github.com/Rodeapps/cch/blob/c2649766ffcd4224181975a5f165310d7ebeb99e/src/path.rs) provides a reusable calculator. Check the returned nodes and sum costs outside the timed section. If the API only yields nodes, disclose that it does not return a cost alongside the path.

## Qualification before measuring

The same sorted triples and external IDs must cross every adapter. Require all-pairs agreement on a tiny one-way graph with unequal reverse costs before the regional tests. For every comparable engine require exact reachability and cost on each of the 10,000 frozen trips in each region and the rank cases. Validate original paths too. A failed comparison disqualifies that configuration from speed claims until explained and corrected. Report compiler, flags, dependency lock, source patches and exclusions.

Apply the same processor target for native compilers where possible. Run one active query thread. Report index and scratch memory, initialization, first call and steady state separately. Rotate the order over complete blocks for each workload. Warm each engine on separate inputs. Keep the clock around the public call through the returned result, without path validation or rendering. Include any required conversion of ranks back to external IDs.

## Tuning and stopping

Measure the baseline on the tuning set. Inspect instructions and work counts first. Test one change at a time, including stalling, the four-way heap and the split parent array. Keep a change only with matching answers and an improvement that survives paired repetitions. Report any regression or extra memory. Freeze the selected configuration before reading final timings. Repeat experiments only when a measured bottleneck suggests a specific change. If a compiler or hardware limit is claimed, show the code generation or counters behind it. A slower result without evidence of such a limit is simply a slower result.

## Small compatibility check before implementation

The full 4 by 4 matrix on the five directed arcs (0,1,2), (0,2,8), (1,2,3), (2,1,7), (2,3,1) tested reachable, self, unequal reverse and unreachable cases. All five engines returned the expected distances and valid node paths on this fixture. This establishes small input compatibility only. It does not qualify any engine for the regional speed comparison.

Rust road router at the commit above did not compile unchanged with nightly-2026-08-15. A disposable source copy enabled impl_trait_in_assoc_type and renamed group_by_mut to chunk_by_mut in its unrelated hub module. Neither change touches CCH queries. Its perfect customization step hit a debug assertion about an infinite backward weight. Basic customization passed all 16 cases with assertions enabled. Publish the exact patch, toolchain and configuration before including this engine. Do not silently drop assertions or report this as an unmodified stock build.
