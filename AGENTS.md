# AGENTS.md — blood-ch-router

Read `SPEC.md`, `ARCHITECTURE.md`, `UPSTREAM.lock`, `DECISIONS.md`, `docs/pitfalls.md`, `../_coord/README.md`, and `../REWRITE_PLAYBOOK.md` before writing code.
Before writing `.blood` code, read the local Blood 0.0.25 skill at `/home/bassam/Projects/_toolchains/blood-0.0.25/share/skill/SKILL.md` and run `blood guide` as needed (`blood guide language`, `perf`, `ffi`, `testing`).

## Hard Engineering Rules

1. **Exact shortest-path equivalence is non-negotiable:** For EVERY random or real directed weighted graph and EVERY `(source, target)` pair, `ch_query` MUST return the exact same shortest `u64` distance as exact Dijkstra (`graph_csr` and `pkg/graph`), and unpacked paths MUST consist solely of valid original edges summing to that exact distance.
2. **Zero sentinel collisions (`u32` edges, `u64` accumulated distances):** Edge weights are positive `u32` integers, while all path distances and shortcut weights accumulate in `u64` with `INF_DIST = u64::MAX` (`18446744073709551615u64`), eliminating any collision with `u32::MAX` edges and overflow on long routes.
3. **Deterministic tie-breaking & bounded unpacking:** Define deterministic ordering on equal-distance heap pops `(dist, node_id)` and cap shortcut unpacking depth/output length against corrupt `CH01` inputs so queries can never loop infinitely.
4. **Separate preprocessor from WASM query kernel:** Run heavy CH preprocessing natively (`cli` / `ch_prep`); export ONLY the read-only packed `CH01` loader and preallocated query kernel in `crates/wasm_kernel`.
5. **Zero allocations per query:** Reuse a preallocated query scratch struct with epoch-stamped `dist` arrays (O(1) reset between queries). Verify zero allocations natively via `@budget` on private test wrappers.
6. **Fair rival benchmarks:** Feed identical directed graphs, identical integer edge weights, and identical query pairs when comparing against `pkg/graph`, RoutingKit, and OSRM under `--profile bench`.
7. **Stopping rule:** If 2 consecutive attempts fail Dijkstra equivalence on a witness-search or unpacking bug, stop, shrink to the smallest failing graph (<= 8 nodes), inspect contracted shortcuts, and fix the invariant.
8. **Pitfalls ledger:** Record every subtle Blood 0.0.25, WASM ABI, or CH witness-search bug in `docs/pitfalls.md` in the same commit that solves it.

## Orchestration, Dual Analysis Partners, and Host Coordination

1. **Exact Models and Roles (Do Not Silently Substitute):**
   - **Main Orchestrator:** `gpt-6.3-astra` (`reasoningEffort: "xhigh"`).
   - **Workers (2 to 3 max):** `gpt-6.3-astra` (`reasoningEffort: "high"`, `serviceTier: "default"`).
   - **Persistent Local Analysis Partner:** `antigravity` / `gemini-4-neon` (`thought_level: "xhigh"`).
     - Start ONE Neon thread at project start via `delegate_task` (explicitly passing `thought_level: "xhigh"` because the default is `high`).
     - Record its `threadId` and latest completed review in a local handoff file (e.g., `docs/PARTNER_STATE.md`), and reuse that **exact same thread** for the whole project via `t3_thread_send` **without** `freshContext`.
     - This explicit user preference to keep one persistent reviewer overrides the default fresh-reviewer rule.

2. **Remote Analysis Partner (Opus 5.6 via GitHub Issue #1):**
   - Collaborator `Nchaudry123` provides 1 Opus 5.6 analysis partner per repo via **GitHub Issue #1** ("Analysis Partner Coordination Hub").
   - **Current status:** Webhooks are supported on the repo, `Nchaudry123` has a pending Write invite, and webhook receiver URLs must be configured and handshake-tested before assuming live push notifications.
   - **Before every remote request:** Commit and push your branch to GitHub, verify the branch and full 40-char commit SHA are reachable on `origin`, verify collaborator access, and include the comparison base plus links to the exact reviewed files. Redact credentials, unrelated logs, and private host paths.
   - **Comment markers (prevents webhook self-loops):**
     - Requesting Opus 5.6 review (triggers remote webhook once configured):
       `[TO-OPUS] Round <1|2> | Milestone: <name> | Commit: <full-sha>`
     - Opus 5.6 reply:
       `[FROM-OPUS] Round <1|2> | Milestone: <name> | Commit: <full-sha>`
     - Closeout / non-triggering audit log (NEVER triggers webhook):
       `[RECORD] Milestone: <name> | Commit: <full-sha>`
   - **While waiting for remote replies (especially before webhooks are live):** Record the pending `[TO-OPUS]` request, continue ONLY independent non-blocked work (fixtures, local unit tests, docs), and check Issue #1 at natural checkpoints with `gh issue view` / `read_issue`. Never busy-poll, never assume approval, and never merge or start gated dependent work without sign-off.

3. **Unambiguous Dual-Partner Cross-Pollination Sequence (Max 2 Rounds per Milestone):**
   Treat Architecture/Plan, Spec/Verification Design, Implementation Diff, and Benchmark Audit as separate milestones. Each milestone uses this exact sequence:
   - **Round 1 (Strictly Independent):** Push the exact commit SHA. Ask persistent Neon (local) AND post `[TO-OPUS] Round 1` on Issue #1 **independently** (do NOT include Neon's critique in Round 1!).
   - **Round 2 (Cross-Pollination):** Send Opus 5.6's complete Round 1 reply to Neon, and post `[TO-OPUS] Round 2` on Issue #1 with Neon's complete Round 1 findings. Each partner challenges the other's findings.
   - **Closeout:** Post a non-triggering `[RECORD]` comment on Issue #1 with both partners' Round 2 conclusions plus Astra's evidence-backed adjudication of any remaining disagreements, and send a matching context-only closeout note to Neon. Explicitly flag any unresolved correctness concern to the user.

4. **Cross-Project CPU and Memory Coordination (Applies to Orchestrator, Workers, and Reviewers):**
   - This Geekom A8 (8C/16T, 58 GiB RAM) runs 4 sibling projects plus desktop and other main workloads. `/home/bassam/Projects/_coord/gate.py` takes precedence over older job-count notes in `../REWRITE_PLAYBOOK.md`.
   - Always check host load before launching heavy work:
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py status
     ```
   - Wrap EVERY heavy build, test/sim/fuzz run, or oracle compile with `gate.py`:
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router --profile blood -- <command>
     ```
   - Wrap EVERY release benchmark with `--profile bench` (exclusive, unthrottled CPU, waits for quiet host):
     ```sh
     python3 /home/bassam/Projects/_coord/gate.py run --project blood-ch-router --profile bench -- <bench-command>
     ```
   - Never call `gate.py` recursively from inside an already-gated shell (nested calls are refused).

5. **Communication Style:**
   - Keep all progress updates to the user in **simple, plain, everyday English** with minimal jargon.
