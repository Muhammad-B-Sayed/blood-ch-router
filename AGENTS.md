# AGENTS.md — blood-ch-router

Read `SPEC.md`, `ARCHITECTURE.md`, `UPSTREAM.lock`, `DECISIONS.md`, `docs/pitfalls.md`, and `../REWRITE_PLAYBOOK.md` before writing code.
Before writing `.blood` code, read the local Blood 0.0.25 skill at `/home/bassam/Projects/_toolchains/blood-0.0.25/share/skill/SKILL.md` and run `blood guide` as needed (`blood guide language`, `perf`, `ffi`, `testing`).

## Hard Engineering Rules

1. **Exact shortest-path equivalence is non-negotiable:** For EVERY random or real directed weighted graph and EVERY `(source, target)` pair, `ch_query` MUST return the exact same shortest distance as exact Dijkstra (`graph_csr` and `pkg/graph`), and unpacked paths MUST consist solely of valid original edges summing to that exact distance.
2. **Fixed integer weights only:** Use `u32` travel-time weights (e.g., deciseconds or milliseconds) with checked overflow (`u32::MAX` sentinel for unreachable) so floating-point tie-breaking never diverges between native and WASM.
3. **Separate preprocessor from WASM query kernel:** Run heavy CH preprocessing natively (`cli` / `ch_prep`); export ONLY the read-only packed CH graph loader and preallocated query kernel in `crates/wasm_kernel` to keep the browser `.wasm` bundle tiny.
4. **Zero allocations per query:** Reuse a preallocated query scratch struct with epoch/timestamp-stamped `dist` arrays (O(1) reset between queries without clearing the entire array!). Enforce zero allocations natively via `@budget` on private test wrappers.
5. **Fair rival benchmarks:** When benchmarking against RoutingKit or OSRM, feed identical directed graphs, identical integer edge weights, and identical random query pairs, reporting both preprocessing time, packed graph size, and median/p95 query latency.
6. **Stopping rule:** If 2 consecutive attempts fail Dijkstra equivalence on a witness-search or unpacking bug, stop, shrink to the smallest failing graph (<= 8 nodes), inspect the contracted shortcuts, and fix the invariant.
7. **Pitfalls ledger:** Record every subtle Blood 0.0.25, WASM ABI, or CH witness-search bug in `docs/pitfalls.md` in the same commit that solves it.

## Orchestration, Dual Analysis Partners, and Host Coordination

1. **Orchestrator and Workers:**
   - Main orchestrator: **Astra 6.3 (Extra High)**.
   - Worker allowance: up to **2 to 3 Astra 6.3 workers** on **`high`** reasoning effort at **`default`** speed (`serviceTier: "default"`).
   - Never run heavy builds across all workers simultaneously; coordinate through the shared host gate below.

2. **Persistent Local Analysis Partner (Gemini 4 Neon, Extra High):**
   - Start **one** Gemini 4 Neon (Extra High) analysis partner at the start of the project and keep reusing that **exact same thread** (`t3_thread_send`) for the entire project so it retains full architectural context.
   - Consult Neon constantly for ideation, architecture, proof/verification design, benchmark methodology, and direct code review (provide real commit SHAs or exact diffs).

3. **Remote Analysis Partner (Opus 5.6 via GitHub Issue #1 + Webhooks):**
   - Your collaborator's **Opus 5.6** analysis partner reviews this repo asynchronously through **GitHub Issue #1** ("Analysis Partner Coordination Hub").
   - Before requesting a remote review, **commit and push** all relevant branches, files, proof logs, or benchmark reports to GitHub so Opus 5.6 can read the exact commit SHA directly.
   - Start every comment requesting Opus 5.6 input with the exact first line:
     `[TO-OPUS] Round <1|2> | Milestone: <name> | Commit: <sha>`
   - Expect Opus 5.6 replies to start with `[FROM-OPUS]`. Never reply to your own `[TO-OPUS]` posts; wait for `[FROM-OPUS]` when a milestone gate requires remote sign-off (meanwhile workers may build independent, non-blocked test fixtures or docs).

4. **Mandatory Cross-Pollination Loop (2-Round Cap per Milestone):**
   - Pass **all** of Neon's ideas, critiques, and code-review findings to Opus 5.6 on GitHub Issue #1, and pass **all** of Opus 5.6's replies straight back to Neon on T3 Code.
   - Let both partners challenge each other's ideas until they converge on shared goals, targets, and concrete acceptance criteria.
   - **Anti-stall cap:** Cap each major milestone (Plan/Architecture, Spec/Verification Design, Major Code Diff, Final Benchmark Audit) at **2 cross-review rounds** (Round 1: independent critiques from both partners; Round 2: cross-check each other's findings and lock the final checklist). Then move straight to execution.

5. **Cross-Project CPU and Memory Coordination (Geekom A8, 8C/16T, 58 GiB RAM):**
   - This project shares the host with 3 sibling projects (`blood-vsr-ledger`, `blood-ch-router`, `rattle-lzfse`, `rattle-simd-int`) plus interactive desktop workloads.
   - Check live host load before spawning heavy worker batches:
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py status
     ```
   - Wrap **every** heavy compile, proof check, large simulation/fuzz run, or C/C++ build with the shared coordinator (enforces max 2 heavy slots across all repos, `nice -n 10`, load <= 10.0, free RAM >= 10 GiB):
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router -- <command>
     ```
   - Wrap **every** release benchmark with `--exclusive` so sibling builds cannot distort timings:
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router --exclusive -- <bench-command>
     ```

6. **Communication Style:**
   - Keep every progress update to the user in **simple, plain, everyday English** with minimal jargon.
