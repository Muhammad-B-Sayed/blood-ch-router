# Native compact routing results

Blood CCH had the lowest warm median for both distance and full routes on both [DIMACS networks](REGIONS.md) in this five-engine comparison. Each cell used the same 10,000 ordered pairs, repeated ten times. The new tree search beat each rival's pass median in every rotation. The claim concerns local queries on a prepared index. It excludes large hub-label indexes, live services, web maps and setup time.

Blood uses the same vertex order as the directed KIT run. [RoutingKit and KIT prepared that order](../bench/v2-results/release/order.json) in 4.61 seconds for New York and 4.47 seconds for the Bay Area. Blood's build times below start after ordering. The replay measured each ordering command once, including process startup, input and output. The KIT step includes its topology construction. The project has no independent Blood separator orderer.

## How to read the results

All query times are microseconds on one AMD Ryzen 9 8945HS core. Lower is better. The tables use the lower median of the ten per-pass statistics. Each block starts with 1,024 warmup pairs. The batch column uses a second pass with a single timer for the whole batch. The wins column counts how often the tree beat that row's median on the corresponding pass. The first-call measurements are single observations, sensitive to run order and cache state. The symmetric KIT engine recorded the shortest first distance call in both regions.

A full query materializes all original nodes. Blood also returns original edge IDs and uses preallocated caller buffers. RoutingKit and KIT return newly allocated node vectors. The symmetric KIT variant cannot handle the separate one-way fixture. Both timed inputs are symmetric. The other KIT row supports directed travel.

The rank table gives medians for a separate set of 256 pairs at each distance rank. Rank 64 means Dijkstra reached the target as its 64th settled vertex. These shorter trips help check whether long routes dominate the result.

The memory table uses decimal MB for serialized indexes and MiB for process memory. Resident memory includes the driver and working data. Peak memory includes preprocessing. The KIT serialization excludes some path data, so its snapshot alone cannot reconstruct the live query process. Blood CCH uses more memory than RoutingKit CH and less than directed KIT. Its complete audit snapshot includes the path expansion tables.

### New York

| Distance | Median | Mean | p95 | p99 | Batch mean | Blood wins |
|---|---:|---:|---:|---:|---:|---:|
| Blood CCH | 4.328 | 4.548 | 7.183 | 9.037 | 4.527 |  |
| RoutingKit CH | 10.279 | 10.813 | 17.082 | 21.290 | 10.870 | 10/10 |
| KIT directed perfect | 7.875 | 8.116 | 12.423 | 14.698 | 8.166 | 10/10 |
| KIT symmetric perfect | 7.774 | 8.013 | 12.262 | 14.517 | 7.926 | 10/10 |
| Blood four-way CH | 18.975 | 19.257 | 28.493 | 33.813 | 19.325 | 10/10 |

| Full route | Median | Mean | p95 | p99 | Batch mean | Blood wins |
|---|---:|---:|---:|---:|---:|---:|
| Blood CCH | 8.355 | 8.577 | 12.193 | 15.269 | 8.502 |  |
| RoutingKit CH | 15.629 | 15.905 | 23.243 | 28.103 | 16.063 | 10/10 |
| KIT directed perfect | 16.891 | 16.979 | 23.664 | 27.501 | 17.075 | 10/10 |
| KIT symmetric perfect | 16.961 | 17.081 | 23.814 | 27.963 | 16.980 | 10/10 |
| Blood four-way CH | 33.052 | 32.678 | 45.675 | 52.328 | 32.856 | 10/10 |

| Distance rank | Query | Blood CCH | RoutingKit CH | KIT directed | KIT symmetric | Blood CH |
|---:|---|---:|---:|---:|---:|---:|
| 64 | distance | 1.453 | 2.324 | 2.003 | 2.003 | 2.845 |
| 64 | path | 1.763 | 2.765 | 2.905 | 2.806 | 3.958 |
| 4,096 | distance | 3.747 | 6.483 | 5.470 | 5.531 | 9.628 |
| 4,096 | path | 5.691 | 8.276 | 9.227 | 9.027 | 15.138 |
| 65,536 | distance | 5.340 | 10.660 | 8.636 | 8.646 | 18.314 |
| 65,536 | path | 9.488 | 14.537 | 16.080 | 15.920 | 29.315 |

| Engine | Index MB | Resident MiB | Peak MiB | First distance | First route |
|---|---:|---:|---:|---:|---:|
| Blood CCH | 40.50 | 159.3 | 191.9 | 21.060 | 31.339 |
| RoutingKit CH | 27.56 | 99.2 | 129.1 | 39.103 | 36.729 |
| KIT directed perfect | 19.72 | 255.6 | 255.6 | 21.531 | 32.982 |
| KIT symmetric perfect | 19.72 | 158.7 | 180.3 | 20.298 | 32.401 |
| Blood four-way CH | 65.90 | 99.6 | 99.6 | 57.157 | 53.250 |

The separate order replay took 4.436 seconds in RoutingKit and 0.174 seconds in KIT. Blood took 0.245 seconds to build the tree using that order and 0.021 seconds to write its snapshot.

### Bay Area

| Distance | Median | Mean | p95 | p99 | Batch mean | Blood wins |
|---|---:|---:|---:|---:|---:|---:|
| Blood CCH | 3.236 | 3.416 | 5.300 | 6.773 | 3.383 |  |
| RoutingKit CH | 7.013 | 7.264 | 10.820 | 13.115 | 7.186 | 10/10 |
| KIT directed perfect | 4.719 | 4.930 | 7.494 | 8.947 | 4.915 | 10/10 |
| KIT symmetric perfect | 4.839 | 5.037 | 7.674 | 9.087 | 5.002 | 10/10 |
| Blood four-way CH | 11.462 | 11.644 | 16.692 | 19.897 | 11.616 | 10/10 |

| Full route | Median | Mean | p95 | p99 | Batch mean | Blood wins |
|---|---:|---:|---:|---:|---:|---:|
| Blood CCH | 7.124 | 7.293 | 10.299 | 12.984 | 7.234 |  |
| RoutingKit CH | 12.363 | 12.461 | 17.443 | 20.027 | 12.428 | 10/10 |
| KIT directed perfect | 13.976 | 14.234 | 20.859 | 23.704 | 14.091 | 10/10 |
| KIT symmetric perfect | 14.167 | 14.358 | 20.899 | 23.885 | 14.181 | 10/10 |
| Blood four-way CH | 27.792 | 27.906 | 40.165 | 45.245 | 27.975 | 10/10 |

| Distance rank | Query | Blood CCH | RoutingKit CH | KIT directed | KIT symmetric | Blood CH |
|---:|---|---:|---:|---:|---:|---:|
| 64 | distance | 1.393 | 2.014 | 1.663 | 1.623 | 2.335 |
| 64 | path | 1.643 | 2.464 | 2.444 | 2.424 | 3.487 |
| 4,096 | distance | 3.046 | 4.779 | 3.817 | 3.837 | 6.573 |
| 4,096 | path | 4.759 | 6.432 | 6.903 | 6.943 | 11.682 |
| 65,536 | distance | 3.857 | 6.563 | 5.109 | 5.110 | 10.249 |
| 65,536 | path | 7.403 | 10.349 | 11.682 | 11.862 | 22.062 |

| Engine | Index MB | Resident MiB | Peak MiB | First distance | First route |
|---|---:|---:|---:|---:|---:|
| Blood CCH | 38.83 | 120.4 | 173.3 | 12.653 | 25.307 |
| RoutingKit CH | 27.15 | 107.7 | 134.9 | 16.420 | 28.965 |
| KIT directed perfect | 18.77 | 233.7 | 233.7 | 13.095 | 42.951 |
| KIT symmetric perfect | 18.77 | 168.9 | 168.9 | 12.062 | 30.007 |
| Blood four-way CH | 63.46 | 102.4 | 102.4 | 30.777 | 55.454 |

The separate order replay took 4.274 seconds in RoutingKit and 0.192 seconds in KIT. Blood took 0.192 seconds to build the tree using that order and 0.021 seconds to write its snapshot.

## Verification and replay

[The release manifest](../bench/v2-results/release/tree.json) pins the inputs, program versions, source files, executable hashes and complete index fingerprints. Blood used 0.0.25, native CPU targeting and release optimization level 3. The [original C++ and Rust build](../bench/build) used native CPU targeting too. No competitor binary changed. The main and rank streams were held out of timing decisions. The [confirmation](../bench/v2-results/release/trials/confirmation/cells.json) used only the 2,048 tuning trips and two copies of the original binary-heap control.

Before timing, the native implementation matched reference costs and produced valid original-edge routes on the two DIMACS regions, synthetic one-way New York, a small asymmetric graph and three real OpenStreetMap networks. Debug and release builds produced identical snapshots for all seven. Additional tests covered all four-node directed masks with both unit and nonuniform weights under all 24 orders, 2,048 generated multigraph seeds, a path over 32-bit range, an overflowing detour with a cheaper direct route, tied costs, disconnected components and depth limits. The query ran within its zero-allocation test budget.

The [New York](../bench/v2-results/release/final/NY) and [Bay Area](../bench/v2-results/release/final/BAY) archives include raw nanoseconds, exact run order, build and serialization times, memory observations and file hashes. Run `./tools/tree audit` to recompute the pass summaries from the archive. See the [algorithm and reproduction instructions](TREE.md) for rerunning the comparison.
