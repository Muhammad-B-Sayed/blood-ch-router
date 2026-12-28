# Packing the router and testing it on real roads

This plan extends the [M1 and M2 contracts](PLAN.md) at [276f938](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/276f93854eab6b9ee8550c3c81aca5f5e12f742e). Keep the existing builder and query as independent checks through the transition. First freeze the file and test rules. Review the implementation of each milestone and the benchmark evidence separately.

## M3. What a query reads

Today each relaxation loads an ID, looks up a 32-byte unpack record and then looks up the neighbor's rank. The validator has already checked the direction, endpoints and rank. Put the target rank, original or shortcut ID and exact weight next to each other in a 16-byte row entry. Reserve the unpack records for load and path expansion. An edge ID is never a pointer.

- Use contraction rank as the internal node number, lowest first. The two upward row tables and the search buffers use this numbering. Keep both maps between the external dense IDs and ranks. Translate the endpoints once, return external node IDs and keep canonical edge IDs throughout.
- Keep the public tie rule. Order heaps and side choice by distance then **external** ID. Resolve equal meeting costs by external ID too. Read the inverse map only for ties or output. Use a rank heap with its own comparator. Calling the M2 heap directly on ranks would break this rule. During expansion use the forward map to find parent labels and external IDs to mark emitted nodes. The same strict improvements and side stopping rules as M2 yield the same unstalled paths. Sorting each packed row by target rank changes scan order, but a row offers each target once and the heap key is total.
- In native code, `ch_format` owns a borrowed, validated view with private fields. Use checked little-endian loads directly from immutable bytes. Do not cast to a record type or build a second graph. Use static calls for packed reads. Preserve the M2 typed query for differential tests. Share checked arithmetic and expansion rules. The packed distance loop must never read unpack records or the external-to-rank table per edge.
- Start with an indexed binary heap. Compare it with four children per heap node on identical queries. Try separating frequently read distance, position and epoch from the parent ID. Measure each change on its own before choosing a release layout. Keep a single live key per rank and no heap allocation during a query. Use the existing private native allocation wrappers and a failing allocation control.
- Count settled nodes, stalled nodes, outgoing edge reads, stall-test edge reads, insertions and decreases in a diagnostic run. Exclude instrumentation from timed runs. Require identical answers with diagnostics on and off.

### CH01 version 1

All numbers are little-endian. Widen every count to u64 before any sum, product, alignment or subtraction. Counts and IDs are unsigned 32-bit unless marked otherwise. Every byte is specified. The header is 192 bytes.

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

Start at 192. Align the start of **every** section to eight bytes, even an empty last section. Insert and verify only zero padding. Empty sections may share a start. End exactly at the aligned start of section 8 plus its record bytes. With two nodes and one original arc but no shortcuts, section 7 ends at 268, four zero bytes follow and the file ends at 272. No trailer.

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

The dataset digest identifies the bundle of canonical graph, flags, units and coordinate digest. It is independent of the chosen contraction order. Record a separate SHA-256 of the complete index bytes for each benchmark. Hash the literal eight ASCII bytes `CH01DATA`, then little-endian u32 fields n, m, flags and milliseconds per unit, the 32 coordinate digest bytes and the exact unpadded section 7. External IDs are canonical table positions. DIMACS vertex i maps to i minus one. For a subregion, also publish the source IDs as little-endian u32 in external order and verify their separate SHA-256 against the manifest. An index without coordinates must remain usable natively.

The matching CO01 file has literal ASCII `CO01`, u16 version 1, u16 header size 48, u32 n, u32 zero, the 32-byte dataset hash, then n pairs of signed i32 longitude and latitude in millionths of a degree in external order. Require longitude in [-180000000, 180000000] and latitude in [-90000000, 90000000], inclusive. Require matching counts and exactly 48 + 8n bytes, computed in u64. Reject an invalid header or identity. A clear coordinate flag requires a zero coordinate digest and forbids attaching CO01. Hash the exact coordinate body and compare with CH01. Recalculate the CH01 dataset hash from its own fields and originals. Allow callers to require an expected digest independently. These checks catch mixups and damaged files. They cannot certify a builder or authenticate a source.

### Load once

1. Read only the fixed header. Check version, flags and counts. Require n and a below u32.MAX, m at most a, and f + b at most a after widening **both** counts. Zero nodes require m, a, f and b all zero. Derive all section boundaries in checked u64. Compare every offset and the exact real length. Check target addressability before narrowing. In wasm32 reject a length or end address above u32.MAX.
2. **Check budgets before allocation.** Limit the file and workspace independently. Check the peak sum of input, host copies, alignment, module memory, validation space, scratch and outputs before reserving them. Inspect the first 192 bytes and reported length before allocating the full input. Allocate or map that input only after its size and the workspace budget pass. Check actual length again after reading. Reject nonzero reserved bytes and padding, including shortcut padding. Check the checksum and identity before allocating the representative array.
3. Check CRC, identity, both maps, arcs and rows without count-dependent allocation. For every external ID u check rank r is below n and inverse[r] equals u. This proves both maps without a bitmap. Validate original order, positive costs, both child IDs strictly below their parent, midpoint rank below both endpoints, child joins in travel order and exact checked sums below infinity. Check offsets before accessing entries. Require each target strictly above its row rank and below n. Check strict target order, edge ID below a, both external endpoints via the inverse map, orientation and exact weight.
4. Only now allocate the representative array. For each stored record, binary search its row for the representative. Require the last and strictly cheapest record for that pair. Track previous IDs per representative in a bounded array of a u32 values. Reject missing, duplicated and obsolete entries. Only an independent original-graph comparison can detect a missing necessary shortcut. Publish no view on failure. Distinguish parse, identity, bad structure, insufficient space, trap, invalid node and unreachable outcomes.
5. Native callers obtain a private view only after full validation. A separately named constant-time entry for the kernel checks header bounds on each call. It is restricted to previously validated, immutable bytes. The trusted host owns the instance and arena. Return an opaque handle with fixed offsets and lengths only after successful validation. Never retain Blood borrows across calls or expose raw memory via the handle. Check ranges before Blood constructs slices. Retain language bounds checks. Refresh JavaScript views after allocations and validation, either of which can grow memory. A caller controlling and rewriting raw module memory is outside this contract.

### Stall-on-demand

After a pop, consider its meeting cost before deciding to skip outgoing edges. For forward settlement of u, scan the backward row of u for arcs v to u with v higher. Stall only if a current forward label at v plus that weight is **strictly** below the forward distance at u. Reverse both directions for a backward settlement. Use checked addition. A cheaper predecessor necessarily has a smaller key with positive weights. Use settled labels for the first implementation. A stalled node keeps its settled label. It remains a meeting candidate and evidence for a later stall. Do not propagate stalls, clear a label, change a parent or prune on equality. Keep each side's independent stop rule.

The strict test constructs a cheaper walk to the same point. Following the old suffix cannot be optimal. Replacing low points on a shortest walk yields an upward then downward path, and every prefix and suffix of that path is shortest, so none can stall. Require a positive stall count in both directed stall fixtures. Test both orientations, equality, epoch wrap and an improving arc that is visible only in the opposite row. Keep off and on modes independently callable. For a fixed complete index require identical costs, meeting IDs, node lists and edge IDs across modes and interleavings. Every tied predecessor of an optimal prefix can follow the same suffix, so it too lies on a shortest path and cannot stall. Changing the order or graph may still change a tied path. Plant a stall-on-equality fault and verify both stall counts and output.

Check all four cases below with stalling off and on. Triples are source, destination and weight. Order lists the first contraction first. Run the indicated fault in isolation. For equality the wrong route has the correct cost.

| Planted fault | Arcs | Order | Trip | Required result | Faulty result |
|---|---|---|---|---|---|
| Forward equality | 0,2,2 / 0,3,1 / 2,1,4 / 3,2,1 | 0,2,1,3 | 0 to 1 | 0,2,1 cost 6 | 0,3,2,1 |
| Backward equality | 0,2,4 / 2,1,3 / 2,3,2 / 3,1,1 | 1,2,0,3 | 0 to 1 | 0,2,1 cost 7 | 0,2,3,1 |
| Forward uses wrong rows | 1,0,3 / 1,2,1 / 3,1,3 / 3,2,1 | 3,1,2,0 | 3 to 0 | 3,1,0 cost 6 | Unreachable |
| Backward uses wrong rows | 1,0,1 / 1,2,1 / 2,0,4 / 3,2,1 | 0,2,1,3 | 3 to 0 | 3,2,0 cost 5 | Unreachable |

### First regional trial

The [full inputs](REGIONS.md) passed an initial M2 feasibility check. Keep the default limits of 8 hops, 256 settlements and 4,096 pending keys. Any other setting requires a named configuration and separate exactness run. Report progress more often in the last 5,000 contractions. Record progress by contraction count, live degree, candidate pairs, maximum pending labels, cutoffs, depth, shortcut growth and peak memory. Avoid all-pairs survivor matrices on regional data. Limit each feasibility run by elapsed time and memory. A stopped run is incomplete. Profile before changing anything. Reusing the winning frozen evaluation or skipping inactive neighbors must preserve index bytes and M2 counts. Periodic key refresh, sharing searches between targets or changing budgets defines a new configuration. Audit it separately against Dijkstra and the original policy on complete workloads. Lower limits can cause shortcut growth and more work. Never truncate a required batch.

## M4. Comparison on the same problem

Use the [9th DIMACS Challenge travel-time and coordinate files](https://www.diag.uniroma1.it/~challenge9/download.shtml) for NY and BAY. Record source URLs, raw file hashes, units, mapping and normalization. Check header counts, one coordinate per node, directed endpoints, weight bounds, duplicates, loops and zero weights. Investigate actual zero costs before deciding whether the documented rounding rule applies. Never silently drop an edge or infer seconds without a source. The [input checks](REGIONS.md) found no zero costs. The time scores lack physical units, so write zero milliseconds per unit. These historical networks contain known gaps. Both normalized networks are symmetric. Test a separate synthetic directed NY graph for correctness only. Let u and v be zero-based DIMACS IDs, each source-file ID minus one. For each canonical arc u to v, drop it if (31u + 17v) mod 11 is zero. Otherwise add (7u + 3v) mod 13 to the cost in widened arithmetic and check that the result fits u32. Include unreachable pairs. The symmetry-based cost bound does not apply to this graph. Keep it out of all speed comparisons.

The synthetic NY graph must have 663,437 arcs, including 64,197 without a reverse and 581,694 with a different reverse cost. Its sorted little-endian u32 triples must hash to SHA-256 `5f4c698a0e8c80699e980bdcee20c3c65f17c16ea99b214a0458e69bd1e955cc`. Every engine must preserve external IDs and match the exact edge digest for its input. Record each whole CH01 file's SHA-256 too.

- Export a single sorted graph and exact query list to Blood native, the freestanding module, the point-to-point CSR Dijkstra, the pinned test-only graph package, [fast_paths](https://github.com/easbar/fast_paths) and [RoutingKit](https://github.com/RoutingKit/RoutingKit). Run the package through a native release test target with package.lock unchanged. The [OSRM API](https://project-osrm.org/docs/v5.24.0/api/) snaps coordinates on a separately prepared map with a turn model. Exclude OSRM from raw DIMACS speed claims. Compare the [stock fast_paths API](https://github.com/easbar/fast_paths/blob/cf922636fbafe2e3aa23795e6c5ccb05f8758e66/src/path_calculator.rs) only for full routes. Record 64-bit Blood costs and the [RoutingKit u32 infinity limit](https://github.com/RoutingKit/RoutingKit/blob/a413c4647b4c0663d95e1f08ecedc011689ea6c0/include/routingkit/constants.h) of 2147483647. Check internal additions as well as final shortest costs before accepting a rival. Pin upstream commits and compiler flags. Check each adapter's directed edge digest, integer range, turn model, node mapping and reachable costs. Do not measure HTTP. Exclude an incompatible engine from speed claims and publish the exact reason. Never label a full-route API distance-only.
- Freeze 10,000 distinct, non-self ordered pairs per region plus separate short, medium and long sets chosen by Dijkstra settlement rank. Use independent tuning pairs. Validate exact reachability and distance for every timed pair against original-graph Dijkstra. Check every route edge and sum. Validate adapters on adversarial directed inputs too. Report package single-source work separately when its API returns a full row.
- Time in-process with a persistent calculator per thread. Pin comparable CPU instruction sets and runtime versions. Separate Wasm compilation, instantiation and validation. Warm up the JIT and report host-call overhead. Record clock overhead. Use the same randomized pair order, warmup, output requirements and one query thread per engine. Include endpoint mapping and path materialization. Separate preprocessing, loading, first call, warm distance and warm path. Record raw observations, mean, median, p95, p99, settled work where available, shortcut counts, peak RSS, input and index bytes, Wasm size and any failed runs. Report run variability and harness overhead. Use only the coordinator's exclusive bench profile for timing.
- Use one focused optimization pass on identified bottlenecks. Keep exactness, compare on both regions and retest outside the tuning sample. Publish regressions as well as wins. A speed claim names the graph, mode, metric and competitor. No inferred leaderboard from someone else's machine.

## M5. Offline map

Ship local HTML, Canvas, zero-import Wasm, a real builder-generated CH01 and matching CO01 through reproducible local preparation. Open a self-contained page directly from disk. Select all three files, including Wasm, via a local picker. Never fetch file URLs. There are no external requests or map tiles. Keep large generated artifacts outside Git. Project longitude with the cosine of the center latitude, use equal scale in both axes and a bounded pixel-space selection radius. Cache the static road layer separately from the route. Render the original road lines, map clicks to actual vertices and show the selected endpoints, route, segment count, measured query time, total integer cost in DIMACS cost units and module size. Use BigInt for exact costs. A zero milliseconds field means cost units only. Show physical time only for a sourced nonzero unit. Repeat in bounded batches for at least 20 ms, reporting the mean, count and "repeated query, warm cache". If the cap is reached before 20 ms, report that the timer cannot resolve the measurement. Never treat a zero tick as a zero-time route. Use frozen pairs for published measurements. Support pan, zoom, reset, and a clear unreachable state. Distinguish routing time from drawing. Label the limits of historical data, including missing roads, no live traffic and no turn restrictions.

Validate before enabling clicks. One live query per scratch, fixed ranges, no epoch-only reset, no memory growth during queries, refresh views after allocation, release once, discard the instance after a trap. Compare actual native and browser calls, including invalid IDs, self and unreachable. Test costs above JavaScript's exact range with a separate synthetic ABI fixture. Read u64 as BigInt. Exercise reload, corrupted bytes, mismatched coordinates, repeated clicks and offline operation. Record artifact sizes and reproduction commands in the README.

## Review gates

Review the shared plan and then the verification design independently before implementation. Freeze the exact golden bytes using a separate Python fixture assembled from hand-specified fields, without invoking the serializer under test. Review each milestone's implementation diff and the benchmark and optimization evidence on their own commits. In each gate use two independent first reports, exchange them in full with Astra's critique in round two and close with evidence. While a gate is pending, keep work to independent fixtures, local checks and documentation. Stop after two failed fixes in the same category and reduce the graph or file to the first divergent decision.
