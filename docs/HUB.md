# Native hub labels

This optional engine spends extra time and memory after CH01 preparation. It builds one forward and one reverse list for each vertex, then answers arbitrary point-to-point queries by intersecting two lists. The engine reads no pair file until the caller sends a command. It keeps no pair results. It adds no exports to the WebAssembly kernel.

## Build and check

Run from the repository root with the pinned Blood 0.0.25 toolchain on PATH. The last command assumes the comparison driver has prepared its tiny fixture.

```sh
gate=../_coord/gate.py
python3 "$gate" status
python3 "$gate" run --project blood-ch-router --profile blood -- env BLOOD_CPU=native blood --frozen build cli.hub.main --release --opt 3 -o build/hub
python3 "$gate" status
python3 "$gate" run --project blood-ch-router --profile blood -- blood test crates/cli/hub_tests.blood crates/ch_query/hub_tests.blood --engine native
python3 "$gate" status
printf 'check test distance\ncheck test path\nquit\n' | python3 "$gate" run --project blood-ch-router --profile blood -- build/hub build/m4/tiny hub build/tiny.hub check
```

Use the same validated, complete CH01 for the packed and hub engines. Structural validation alone cannot prove that a producer added every required shortcut. The CLI checks the node count and every original record against the canonical graph file. Only the packed hierarchy enters `ch_query.build_hubs`. The returned index owns its data. Share it read-only and provide each caller a separate `ch_query.HubScratch`. A distance-only call accepts zero-length scratch. A path call needs scratch sized for the node count. A failed query clears both output lengths.

## Why the answers match

For each root and direction, run the packed upward search to exhaustion. Use the same heap order by distance then external ID. The first predecessor wins an equal-distance relaxation. Positive costs imply that every possible tied predecessor of an optimal label settles before that label. Stopping the usual point-to-point search once the frontier exceeds the winning distance cannot change those parents.

An opposite-row edge from an already settled vertex can prove a strictly cheaper walk to the current vertex. Keep the stalled vertex available as a witness but omit it from the stored list and skip its expansion. A strictly beaten prefix cannot be part of a shortest path. Every optimal upward prefix and reverse suffix therefore remains available, including all equal-cost alternatives. This argument requires a **strict** improvement. Equality could change which peak or path wins.

Sort retained ranks and store each selected arc and its predecessor's position within the row. Each parent has smaller rank, so following a chain always moves toward the root. A merge scan adds two full-width distances at each common rank. Overflow and the infinity sentinel cannot win. The lowest external ID wins equal finite totals. For a path, reverse the forward chain and follow the backward chain in travel order.

The builder counts original-edge occurrences in CH01 record order before expanding any shortcut. Each shortcut concatenates its already validated left and right children into one contiguous span of destination node and original edge ID pairs. The query copies those pairs, rejects repeated nodes, checks the final destination and sums the arc weights. It allows at most `n-1` chain arcs and `n` nodes. Unused shortcuts may describe longer walks. Their expansion still counts against the build limits.

## Costs and limits

Let `n` be the number of vertices, `a` the CH01 record count, `l` the total directional label count and `k` the total original-edge occurrences across all record expansions. Live index data occupies `12n + 4 + 20l + 16a + 8k` bytes of vector payload. The builder also needs `32n` bytes for its temporary labels, heap and sorting row. Each caller needs `16n` bytes of path scratch. These formulas exclude allocator overhead, unused capacity, input files and test or driver buffers. Report peak RSS separately.

The default `HubLimits` allow 3 GiB of build vector payload, 150 million labels, 64 million expanded entries and 10 billion row entries. Charge each inspected row at its full length, including a stall check that exits early. The builder reserves label space up to the smallest of the memory limit, label limit, rank bound and usable 32-bit range. The actual label count depends on the hierarchy and can grow quadratically. If any limit is exceeded the build fails with `Capacity`. No row is truncated. The CLI caps each graph and CH01 file at 512 MiB and each pair file at 128 MiB.

## Driver protocol

Run `build/hub ROOT hub OUT check` for qualification. Run the same command with `bench` under the coordinator's exclusive bench profile for timing. The CLI reads `ROOT/graph.bin` and `ROOT/roads.ch01`. In benchmark mode, `stage build NS` covers CH01 reading, validation, checking the graph, preparing the labels and expansions, and allocating query scratch. Report the original graph-to-CH01 preparation cost separately. Snapshot writing and pair-file I/O are outside the measured work.

After the snapshot is complete, `ready COUNT` reports directional **labels**, including roots. Each command line has the form `OP GROUP distance` or `OP GROUP path`. The pair file is `ROOT/GROUP.bin` with little-endian u32 endpoint pairs. Send `quit` to exit.

* `check` compares the complete answer against packed search. Path mode also compares both output arrays and checks direction, original edge IDs and cost against the raw network. It writes little-endian u64 costs to `OUT.costs` and prints `checked COUNT`.
* In benchmark mode, `first` measures only the first pair. `time` measures every pair. Both write little-endian u64 nanoseconds to `OUT.times`. The `warm` and `batch` operations run the whole group with no per-query timestamps and write an empty times file. All four print `done NS COUNT`.
* `clock warm distance` in benchmark mode prints `clock NS`, the lower median of 1,024 back-to-back clock deltas. No clock cost is subtracted.

The deterministic audit snapshot at `OUT` begins with ASCII `HUB1`, SHA-256 of the entire CH01, and four little-endian u32 counts `n,l,a,k`. Next come `n` triples of external ID at rank i and the two row ends for external vertex i, `l` labels of rank, u64 distance, parent slot and arc ID, `a` spans of u64 weight, begin and exclusive end, then `k` destination and edge ID pairs. All unspecified integers are little-endian u32. The snapshot records the complete derived index for digest and size checks. The engine always rebuilds it from CH01.
