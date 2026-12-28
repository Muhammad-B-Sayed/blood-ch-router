# Packing the router and testing it on real roads

This plan extends the [M1 and M2 contracts](PLAN.md) at [276f938](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/276f93854eab6b9ee8550c3c81aca5f5e12f742e). Keep the existing builder and query as independent checks through the transition. First freeze the file and test rules. Review the implementation of each milestone and the benchmark evidence separately.

## M3. What a query reads

Today each relaxation loads an ID, looks up a 32-byte unpack record and then looks up the neighbor's rank. The validator has already checked the direction, endpoints and rank. Put the target rank, original or shortcut ID and exact weight next to each other in a 16-byte row entry. Reserve the unpack records for load and path expansion. An edge ID is never a pointer.

- Use contraction rank as the internal node number, lowest first. The two upward row tables and the search buffers use this numbering. Keep both maps between the external dense IDs and ranks. Translate the endpoints once, return external node IDs and keep canonical edge IDs throughout.
- Keep the public tie rule. Order heaps and side choice by distance then **external** ID. Resolve equal meeting costs by external ID too. Read the inverse map only for ties or output. The same strict improvements and side stopping rules as M2 yield the same unstalled paths. Sorting each packed row by target rank changes scan order, but a row offers each target once and the heap key is total.
- In native code, `ch_format` owns a borrowed, validated view with private fields. Use checked little-endian loads directly from immutable bytes. Do not cast to a record type or build a second graph. Use static calls for packed reads. Preserve the M2 typed query for differential tests. Share checked arithmetic and expansion rules. The packed distance loop must never read unpack records or the external-to-rank table per edge.
- Start with an indexed binary heap. Compare it with four children per heap node on identical queries. Try separating frequently read distance, position and epoch from the parent ID. Measure each change on its own before choosing a release layout. Keep a single live key per rank and no heap allocation during a query. Use the existing private native allocation wrappers and a failing allocation control.
- Count settled nodes, stalled nodes, inspected edges, insertions and decreases in a diagnostic run. Exclude instrumentation from timed runs. Require identical answers with diagnostics on and off.

### CH01 version 1

All numbers are little-endian. Counts and IDs are unsigned 32-bit unless marked otherwise. Every byte is specified. The header is 192 bytes.

| Offset | Meaning |
|---|---|
| 0 | Literal bytes `43 48 30 31` |
| 4, 6 | Version 1 and header size 192, both u16 |
| 8 | Flags. Bit 0 means coordinates are supplied. All other bits zero. |
| 12, 16, 20 | Node count n, original count m, stored arc count a including superseded records |
| 24, 28 | Forward and backward entry counts f and b |
| 32 | Total file bytes, u64 |
| 40 through 103 | Eight absolute u64 section starts in the order below |
| 104 through 135 | Dataset SHA-256 |
| 136 through 167 | Coordinate body SHA-256, or 32 zero bytes when absent |
| 168 | IEEE CRC-32 of the entire file with bytes 168 through 171 treated as zero |
| 172 | Milliseconds per integer cost unit, zero for unspecified units |
| 176 through 191 | Zero |

Start at 192. Before each section round the cursor up to a multiple of eight, inserting only zero padding. Empty sections can share a start. End exactly at the end of section 8. No trailer.

| Section | Count | Bytes per record | Fields in order |
|---|---:|---:|---|
| 1 | n | 4 | Rank indexed by external ID |
| 2 | n | 4 | External ID indexed by rank |
| 3 | n + 1 | 4 | Forward row offsets in entries |
| 4 | n + 1 | 4 | Backward row offsets in entries |
| 5 | f | 16 | Target rank, edge ID, weight u64 |
| 6 | b | 16 | Target rank, edge ID, weight u64 |
| 7 | m | 12 | External source, external target, positive u32 weight |
| 8 | a − m | 32 | Weight u64, external source, external target, external midpoint, left child ID, right child ID, zero u32 |

Original IDs are positions in section 7. Shortcut IDs start at m. For a forward row the stored arc runs from owner to target. For a backward row it runs from target to owner. Both climb strictly. Every row has strictly increasing target ranks. Offsets start at zero, never decrease and end at the section count.

Identity covers the graph the query sees, independent of the chosen contraction order. Hash the literal eight ASCII bytes `CH01DATA`, then little-endian u32 fields n, m, flags and milliseconds per unit, the 32 coordinate digest bytes and the exact unpadded section 7. External IDs are canonical table positions. DIMACS vertex i maps to i minus one. Any derived subregion must publish its explicit source-ID mapping with the dataset. An index without coordinates must remain usable natively.

The matching CO01 file has literal ASCII `CO01`, u16 version 1, u16 header size 48, u32 n, u32 zero, the 32-byte dataset hash, then n pairs of signed i32 longitude and latitude in millionths of a degree in external order. Reject invalid ranges, count, length, header or identity. Hash the exact coordinate body and compare with CH01. Recalculate the CH01 dataset hash from its own fields and originals. Allow callers to require an expected digest independently. These checks catch mixups and damaged files. They cannot certify a builder or authenticate a source.

### Load once

1. Check minimum header size, version, flags and counts. Require n and a below u32.MAX, m at most a, and f + b at most a. Use checked u64 lengths before narrowing, allocating or indexing. Derive all section boundaries solely from counts and compare to every offset and the real length. Reject nonzero reserved bytes and padding, including shortcut padding. Check the checksum and identity.
2. Check both maps are inverse permutations. Reuse the M2 invariants for original order, positive costs, child IDs strictly below their parent, child joins in travel order, lower midpoint rank and exact non-overflowing cost sums below infinity. Check every row entry against its arc, including duplicated weight and endpoint ranks.
3. For every stored record, find its representative by binary search in the relevant row. Require the last and strictly cheapest record for that pair. Track previous IDs per representative in a bounded array of a u32 values. Reject missing, duplicated and obsolete entries. This verifies structure. Only a separate original-graph comparison can detect a missing necessary shortcut.
4. Before publication, account for peak bytes including input, temporary validation space, capacities, alignment, module memory, outputs and host copies. Bound file and workspace bytes separately. Validate budgets before count-driven allocations. Keep parsing errors, wrong dataset, unsupported format, bad structure, insufficient space, traps, invalid queries and unreachable destinations distinct. Publish nothing on failure.
5. For WebAssembly the trusted host owns the instance and validated, immutable arena. Export a checked byte loader and query with borrowed slices. Expose only a closure over fixed offsets and lengths after successful validation. Reconstruct the private packed view in constant time from this validated region. Never retain a borrowed slice across calls. Do not expose raw memory via the application handle. Check all ranges in the host before the call and retain language bounds checks. A caller that controls the raw module and rewrites memory is outside this contract.

### Stall-on-demand

After a pop, consider its meeting cost before deciding to skip outgoing edges. For forward settlement of u, scan the backward row of u for arcs v to u with v higher. Stall only if a current forward label at v plus that weight is **strictly** below the forward distance at u. Reverse both directions for a backward settlement. Use checked addition. A cheaper predecessor necessarily has a smaller key with positive weights. Use settled labels for the first implementation. Do not propagate stalls, clear a label, change a parent or prune on equality. Keep each side's independent stop rule.

The strict test constructs a cheaper walk to the same point. Following the old suffix cannot be optimal. Replacing low points on a shortest walk yields an upward then downward path, and every prefix and suffix of that path is shortest, so none can stall. Test both orientations, equality, epoch wrap and an improving arc that is visible only in the opposite row. Keep off and on modes independently callable. Reject any cost mismatch and certify every returned edge in either mode.

### First regional trial

Check the current builder on both complete regions before tuning. Record progress by contraction count, live degree, candidate pairs, maximum pending labels, cutoffs, depth, shortcut growth and peak memory. Avoid all-pairs survivor matrices on regional data. Limit each feasibility run by elapsed time and memory. A stopped run is incomplete. If rescoring dominates, try deterministic periodic key refresh or reuse the final frozen evaluation for the winning pivot. If high degree dominates, measure bounded work per source and retiring inactive adjacency. Never truncate a required batch. Recheck exactness and reproducibility after any change.

## M4. Comparison on the same problem

Use the [9th DIMACS Challenge travel-time and coordinate files](https://www.diag.uniroma1.it/~challenge9/download.shtml) for NY and BAY. Record source URLs, raw file hashes, units, mapping and normalization. Check header counts, one coordinate per node, directed endpoints, weight bounds, duplicates, loops and zero weights. Investigate actual zero costs before deciding whether the documented rounding rule applies. Never silently drop an edge or infer seconds without a source. These historical networks contain known gaps.

- Export a single sorted graph and exact query list to Blood native, the freestanding module, Blood's graph package, [fast_paths](https://github.com/easbar/fast_paths), [RoutingKit](https://github.com/RoutingKit/RoutingKit) and [OSRM](https://github.com/Project-OSRM/osrm-backend). Pin upstream commits and compiler flags. Check each adapter's directed edge digest, integer range, turn model, node mapping and reachable costs. Do not measure HTTP. Exclude an incompatible engine from speed claims and publish the exact reason. Never label a full-route API distance-only.
- Freeze 10,000 distinct, non-self ordered pairs per region plus separate short, medium and long sets chosen by Dijkstra settlement rank. Use independent tuning pairs. Validate exact reachability and distance for every timed pair against original-graph Dijkstra. Check every route edge and sum. Validate adapters on adversarial directed inputs too. Report package single-source work separately when its API returns a full row.
- Time in-process with a persistent calculator per thread. Use the same pair order, warmup, output requirements and one query thread per engine. Include endpoint mapping and path materialization. Separate preprocessing, loading, first call, warm distance and warm path. Record raw observations, mean, median, p95, p99, settled work where available, shortcut counts, peak RSS, input and index bytes, Wasm size and any failed runs. Report run variability and harness overhead. Use only the coordinator's exclusive bench profile for timing.
- Use one focused optimization pass on identified bottlenecks. Keep exactness, compare on both regions and retest outside the tuning sample. Publish regressions as well as wins. A speed claim names the graph, mode, metric and competitor. No inferred leaderboard from someone else's machine.

## M5. Offline map

Ship local HTML, Canvas, zero-import Wasm, a real builder-generated CH01 and matching CO01 through reproducible local preparation. Use a local file picker or local static files, with no map tiles or external services. Render the original road lines, map clicks to actual vertices and show the selected endpoints, route, segment count, measured query time, verified travel-time unit and module size. Support pan, zoom, reset, and a clear unreachable state. Distinguish routing time from drawing. Label the limits of historical data, including missing roads, no live traffic and no turn restrictions.

Validate before enabling clicks. One live query per scratch, fixed ranges, no epoch-only reset, no memory growth during queries, refresh views after allocation, release once, discard the instance after a trap. Compare actual native and browser calls, including invalid IDs, self, unreachable and a cost above JavaScript's exact range. Read u64 as BigInt. Exercise reload, corrupted bytes, mismatched coordinates, repeated clicks and offline operation. Record artifact sizes and reproduction commands in the README.

## Review gates

Review the shared plan and then the verification design independently before implementation. Review each milestone's implementation diff and the benchmark and optimization evidence on their own commits. In each gate use two independent first reports, exchange them in full with Astra's critique in round two and close with evidence. While a gate is pending, keep work to independent fixtures, local checks and documentation. Stop after two failed fixes in the same category and reduce the graph or file to the first divergent decision.
