# What the regional graphs measure

The [9th DIMACS Challenge](https://www.diag.uniroma1.it/~challenge9/download.shtml) lists NY and BAY with two sets of costs. We use the travel-time graphs and their matching coordinate files. The organizers describe these inputs as public domain and warn about gaps, including missing bridges. The [TIGER/Line construction notes](https://www.diag.uniroma1.it/challenge9/data/tiger/) assign relative speeds by road class. The cost is a travel-time **score**. There is no documented conversion to seconds. Show the exact integer total and zero milliseconds per unit in metadata. Never display it as an arrival estimate.

## Where the bytes came from

The challenge server timed out during retrieval. I used this [pinned copy of the four DIMACS files](https://github.com/lbwang95/RSP/tree/759fe271012e2407220da9c8811e1e141ca278ff/data). Every plain file matches the Git blob of at least one independent repository. That establishes agreement among the mirrors. The organizers' page supplies the node and arc counts but no authoritative digest used here. Download these four files only. Do not substitute the distance graph, a variance file, an undirected conversion or a different road extract.

| Plain file | SHA-256 | Matching copy |
|---|---|---|
| USA-road-t.NY.gr | `948377c7f0a974bdb0a9be76fd5b7ceff95bb78c2a011fa6661bde2f2f06f732` | [NY graph](https://github.com/EVR-1/CH_Research/blob/d72db19212ddb80a9d2019f8bb91f9950c85c09d/data/USA-road-t.NY.gr) |
| USA-road-d.NY.co | `c39ec9b87c66d6e254f80cd3cfe20c7eb3c5ce4aca4063dc2efc228ab12fa95f` | [NY coordinates](https://github.com/skiswoto/CSCI323_Project/blob/2949fbbbf665cc40a00cb8c82889a37a270497b3/data/USA-road-d.NY.co) |
| USA-road-t.BAY.gr | `272f13715fa70a0d029193fa8cac70f4510fa4cadfd8d96b14198f19df20ac75` | [BAY graph](https://github.com/Peachie-Codinson/MultilevelDijkstras/blob/d0ca77c10ae7551515164c59ec05abb8f9e144b6/resources/dataset/USA-road-t.BAY.gr) |
| USA-road-d.BAY.co | `5446a3b07e99a6fbf2aa091bd7095b55e4ba77bb94ac9865133b6b9af98af153` | [BAY coordinates](https://github.com/100522234/p2_heuristica_optimizacion/blob/9f688b4c95ccfadbbadbe273f1140daea8d40c4b/parte-2/USA-road-d.BAY.co) |

## Check the adapters

Map vertex i to i minus one. Keep the minimum travel cost per ordered pair. Both files contain positive weights, no loops and exactly one valid coordinate pair per vertex. No rounding or repairs are needed.

| Region | Nodes | Raw arcs | Duplicate arcs removed | Retained arcs | Minimum | Maximum |
|---|---:|---:|---:|---:|---:|---:|
| NY | 264,346 | 733,846 | 3,746 | 730,100 | 2 | 92,366 |
| BAY | 321,270 | 800,172 | 5,342 | 794,830 | 2 | 235,763 |

After normalization **every retained arc in both regions has an equal-cost reverse arc**. These benchmarks cannot expose an adapter that accidentally mirrors every road. Exercise one-way arcs, unequal reverse costs and unreachable pairs in separate adapter checks.

The reference scan produced these SHA-256 values. Hash only the sorted directed triples as three little-endian u32 values per record. Separately hash signed little-endian i32 longitude and latitude pairs in node order.

| Region | Directed triples | Coordinates |
|---|---|---|
| NY | `427c551ab05d5616f629df231cba873e1935856b95b4f6b8da81256bc6df0591` | `664b8d3ef94919216e514eaf6409b7fbfe5ace89911c2e60daf7ed6a2be6a8c0` |
| BAY | `501c3b1482e105387798a0fdde34f5ef9ca8b7a4af1929ac52417c2f8e2a4e40` | `8332b8c55fcc9fa51fd92fead71f50e578025adfbf58d6cbfe0b7ee2a8df4903` |

## Bound every finite shortest cost

Both canonical graphs are connected and symmetric. I ran Dijkstra from external node 0 on the raw directed inputs. Every vertex was reachable. The largest distance was 1,916,421 in NY and 3,480,192 in BAY. Reversing a path preserves its cost here. Concatenating a route to 0 with a route from 0 bounds every shortest cost by 3,832,842 in NY and 6,960,384 in BAY. Both fit below [RoutingKit's infinity](https://github.com/RoutingKit/RoutingKit/blob/a413c4647b4c0663d95e1f08ecedc011689ea6c0/include/routingkit/constants.h). This argument bounds final distances only. Check the rival's internal weight arithmetic separately.

## Check the node numbering

The [Princeton NYC copy](https://algs4.cs.princeton.edu/44sp/NYC.txt) uses vertex i modulo n. The DIMACS adapter uses i minus one. The 733,846 raw triples agreed in order after this change. Only four rows differed before applying it. Both graphs describe the same roads, but ID tie-breaking changes the contraction order.

An independent feasibility test on the [M2 code](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/276f93854eab6b9ee8550c3c81aca5f5e12f742e) ran the default 8/256/4096 builder on the full inputs. For each run it compared queries from node 0 to the 64 external IDs given by floor of i times (n minus one) divided by 63 for i from 0 through 63. All matched a complete CSR Dijkstra row. No build reported a storage stop. These are construction checks, separate from the final timing and correctness workloads.

| Input | Shortcuts | Witness searches | Maximum shortcut depth |
|---|---:|---:|---:|
| NY, DIMACS numbering minus one | 859,380 | 1,747,508 | 91 |
| NY, Princeton numbering | 859,382 | 1,747,512 | 91 |
| BAY, DIMACS numbering minus one | 751,519 | 1,262,218 | 65 |
