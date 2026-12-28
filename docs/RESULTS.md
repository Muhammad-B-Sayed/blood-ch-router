# Milestone 1 and 2 verification

The integrated run used Blood 0.0.25, store vintage `#e480e909`, LLD 23.1.5 and the pinned test dependencies. Run `./tools/verify --evaluate` and `./tools/check_faults` separately from a normal shell. Both commands use the shared host coordinator. See [the verification design](VERIFICATION.md) for the expected outcomes.

## Native results

All 67 release tests passed. The full campaigns used seed 20261227 and passed with zero disagreements. The CLI contracted two interior nodes and expanded the result to `0 -> 2 -> 1 -> 3` at cost 8.

| Public checks | Result |
|---|---|
| M1 exhaustive and weighted | 66,129 unit-cost pairs on 4,166 graphs and 736 pairs on 46 weighted graphs |
| M1 generated and larger | 117,853 base pairs on 2,000 generated graphs and 6,144 sampled pairs on six larger graphs |
| M2 hierarchy builds | 237,523, including every contraction order on unit graphs through four nodes |
| M2 ordered-pair checks | 5,513,250, counting each graph, order, input variant and budget separately |
| M2 extra queries with randomized side choice | 8,886,960 non-self calls. Cost, meeting node and original route matched the deterministic search. |
| M2 builder counters | 809,335 searches, 550,165 shortcuts, 47,571 hop hits, 339,248 settlement cutoffs and maximum shortcut depth 10 |

The 31 public coverage reports exclude priority estimates, focused tests and private splits. The default storage limit did not fire in those reports. The separate 4,096-leaf test forced a limit of 256 and checked that losing the search did not lose the shortcut. The 200-node linked hub produced 390 shortcuts at depth up to seven.

The [first M2 run](https://github.com/Muhammad-B-Sayed/blood-ch-router/commit/e070fa99240806a928f1b477bf901487fc464e8c) counted 60,461 hop hits. That included 12,890 cases where a queued arrival already used fewer hops at equal or lower cost. The corrected counter records one hit per popped label when depth blocks at least one useful extension. A hit does not prove the search lost a bypass. Every other field in all 31 reports stayed the same.

A separate five-node test gave the builder 256 settlements and two equal-cost routes. With two hops it added a cost-3 shortcut. With eight hops it found the three-edge bypass and skipped the shortcut. All 25 distances matched the references in each run.

The additional `directed-v2` inputs were the same for M1 and M2. The counts below describe each base input once, before any repeated order, relabeling or search configuration.

| Split | Graphs | Base pairs | Salted input SHA-256 |
|---|---:|---:|---|
| Development | 1,200 | 70,750 | `8b1b93b5e8c9816ee627f36accdb3df16104a764ea7c92819053bbc4780458d3` |
| Integration | 400 | 23,733 | `5ef289740d68824d1a82e5eb000673d1c7207789e77f047554c0eabc4690b03b` |
| Held out for evaluation | 400 | 23,538 | `da28da54e1db68baca3edb9b2a756da544e131fc797a2a80f7ac693d01ac52b2` |

The evaluator keeps the seed ranges and salts outside worker checkouts. A fresh machine generates different private inputs. The public digests are fixed. Each generated case checks its distances against the raw graph and original-edge routes against the independent canonical table.

## Failure controls and WebAssembly

- The 15 original tests passed. All 27 deliberately faulty builds then failed an assertion in the intended test. Six faults targeted wrap alone. They left a pending heap entry in either direction, skipped one of the three stamp clears or cleared only the current graph's slots. The runner prints each control result and each failure location.
- Private native query wrappers stayed within zero heap allocations on the measured paths, including recovery and epoch wrap. An isolated forced allocation raised `heap_budget_exceeded` under both dev and release. Reuse tests compared 544 two-query sequences with fresh storage and repeated them across wrap. A separate wrap test reused five slots on a four-node graph, then returned to five nodes.
- On the damaged index, a six-visit limit returned `VisitLimit`. Allowing a seventh visit detected the repeated node and returned `Repeat`. Neither call published a partial route.
- The freestanding module had zero imports. All 1,025 calls matched native results byte for byte. Two hand-built indexes supplied 16 distinct queries, counting the index, endpoints and buffer limits. The other 1,009 calls repeated those queries to check reuse and stable memory. The host rejected 16 invalid memory layouts before entry. The nested route cost 8589934591 and expanded to `[0,1,2,3]`. The memory page count stayed constant.

The native tests used indexes produced by the builder. The WebAssembly checks have yet to use a builder-generated index. Packed CH01 loading, stalling, regional benchmarks and the interactive map are later milestones.
