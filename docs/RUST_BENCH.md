# Rust comparison server

Use [bench/build](../bench/build) and the [locked manifest](../bench/rust/Cargo.lock). The isolated check used Cargo 1.99.0-nightly `eb98b54bc` and rustc 1.99.0-nightly `d453bdd8f`, LLVM 23.1.0, on x86_64 Linux. The toolchain selector is `+nightly-2026-08-15`. The lockfile SHA-256 is `3963dda68afce2a6735a2afd35d517a2e54597f289fd47c06274432249865527`.

Both builds use `--locked`, optimization level 3, thin LTO, one codegen unit and `RUSTFLAGS="-C target-cpu=native"`. The `qualify` profile enables debug assertions and overflow checks. Release disables both. Ordinary assertions stay on in both profiles. Use two Cargo jobs, `RAYON_NUM_THREADS=2` for preparation and `OMP_NUM_THREADS=1`. Each server reuses one calculator on one query thread.

Freeze the exact executable with each run. The main and isolated builds had identical `.text` sections within each profile, but their ELF build IDs and symbol tables differed. Compare snapshot hashes separately.

## What each call does

| Engine | Source and public call | Limits |
|---|---|---|
| `fast` | fast_paths `cf92263`, stock `PathCalculator::calc_path` | Path only. The original result has 64-bit `usize` weights and nodes. Only verification copies IDs to `u32`. |
| `faster` | faster_paths `60140a4`, `ContractionHierarchyPathfinder::distance` or `path` | Parallel contractor, `u64` costs. Each query includes clearing the queue and both search maps. Both Rust CH engines stall only for a strictly cheaper alternative. |
| `faster-hub` | Same contractor, then [hub labels](https://github.com/christianstaib/faster_paths/blob/60140a494ca352193dcfb3a61bf04b0062285383/src/hub_labeling/pathfinder.rs) with integer epsilon zero | `distance` intersects two labels. `path` also follows hub predecessors and expands CH shortcuts. Charge both the CH and labels. Keep this row separate from CH. |
| `rode` | Rodeapps cch `c264976`, `PathQuery::path` | Returns nodes only. Sum original costs during verification. Exclude its one-shot distance matrix. |
| `rs` | cch-rs 0.2.1, `Cch::query` and, for paths, `query_path` | Reuse `Query`. Check the native float result before converting to an integer, outside timing. |
| `kit`, `kit-perfect`, `kit-directed` | rust_road_router `f7da6d1`, `Server::query`, `distance` and optional `node_path` | Basic, perfect and directed perfect customization respectively. Use `cch-disable-par`. [Source setup](../bench/sources.py) enables `impl_trait_in_assoc_type` and renames `dir.group_by_mut` to `dir.chunk_by_mut` in KIT's unused hub code. |

The directed five-node fixture fails KIT's non-directed perfect assertion at `customization.rs:408` on an infinite link. Restrict that configuration to symmetric NY and BAY, outside any ranking requiring directed qualification. Keep `kit-directed` distinct even if the two symmetric snapshot hashes agree.

## Arithmetic and order

[Regional bounds](REGIONS.md#bound-every-finite-shortest-cost) put every shortest cost at or below 3,832,842 in NY and 6,960,384 in BAY. KIT and Rodeapps use `u32` infinity 2,147,483,647. The adapter rejects original costs at or above it. Relaxations retain minima, so even two infinities sum to at most 4,294,967,294. This matters for Rodeapps' explicit `wrapping_add`, which compiler overflow checks cannot catch.

The largest original costs are 92,366 and 235,763. Each fits exactly in `f32`. Every nonnegative integer sum through 16,777,216 is exact. Larger candidates cannot round below that threshold or improve a regional shortest route. Check every finite `rs` answer for an integer in range. For all engines, verify directed edges, endpoints and checked `u64` sums against the original graph, then compare the entire cost stream with [Dijkstra](PACKED_VERIFICATION.md#frozen-regional-answers). Different tied routes can pass.

Run `kit` in order mode during the build, before the common-order comparisons. All checks read the frozen file without changing it. Its `fix_order_and_build` rearranges RoutingKit's coordinate order for separator cells. The server saves that final permutation in `common.bin`, one little-endian external node ID per rank. Rodeapps normally uses inertial ordering with latitude then longitude. The METIS call in `rs` normally returns inverse ranks. For `rs-common`, invert the file before contraction. Check length, range and uniqueness in both profiles. Each CCH snapshot starts with a little-endian `u64` length and the final permutation. The `fast` snapshot stores ranks. The `faster` API exposes the two upward graphs without a total order.

## Reproduction checks

The isolated builds matched the frozen distances and original-edge checks for `faster-hub` on all 25 directed fixture pairs and each region's 10,000 final and 768 rank pairs. Both profiles produced identical snapshot bytes. The CH prefix matched each saved `faster` index byte for byte. The assertion build also passed 10,000 synthetic directed NY pairs, including 1,482 unreachable trips.

| Region | CH bytes | Extra label bytes | SHA-256 of complete hub snapshot |
|---|---:|---:|---|
| NY | 33,254,734 | 661,334,492 | `63053d227766cb7f2a990adae461bde61acc46a5dbcd2ef74d75cbd3526988c4` |
| BAY | 32,820,047 | 587,307,342 | `60a09ee8464ea566f8de2705ba04ce01646d89646514c861485ed602a60aac09` |

Rehashing both saved profiles matched their manifests and each other for `fast`, `faster`, `rode`, `rs`, all three KIT variants, `rode-common` and `rs-common` in both regions. All saved `rs` weights were positive integers. Their maxima were 1,421,535 in NY and 2,678,719 in BAY with METIS, or 1,694,700 and 2,758,555 with the shared order.

The three KIT variants, `rode-common` and `rs-common` used identical final orders. SHA-256 of the permutation alone was `8af46fe676faf83e16a08e8f7a698b93a1bd1a2605580d9edf6404d40126fb8c` in NY and `4fbed85df5f4368a8ef414a60db8c6ad56f6f084a43b13d4db40c4c53ce43e44` in BAY. Exclude the stale qualification-only `kit-common` snapshots. They contain the original RoutingKit permutations, with hash prefixes `daea64e1` and `4d087a8e`. The old `kit-perfect-common` attempts failed the contiguous-cell assertion at `separator_decomposition.rs:99` in both regions.

## Protocol and snapshots

In bench mode, collect `stage serialize <ns>` through buffered flush and, for `faster-hub`, a separate `stage labels <ns>` after `build`. The hub server reports CH arcs in `ready`. Its bincode snapshot starts with the complete `faster` snapshot followed by both label tables. CCH snapshots fingerprint the order, topology and weights. They omit auxiliary unpacking tables. Report snapshot bytes separately from resident memory. The server builds once and queries that live index, so it has no snapshot reload stage.

`clock warm distance` reports `clock <ns>`, the 512th sorted value from 1,024 back-to-back clock pairs. Never subtract it. Send `first warm <kind>` before other queries for that server. It writes one little-endian `u64` sample to `.times` and replies `done <ns> 1`. Then run all 1,024 warmups. Each sample includes materializing the native result through external node IDs. Validation and file writes happen outside the interval.
