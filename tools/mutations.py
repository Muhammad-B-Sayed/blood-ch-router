"""Run *inside* the coordinator. Mutations live only in isolated temporary copies."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# id -> (source, exact original, planted fault, test name)
CASES = {
    "hub-equal-stall": (
        "ch_query/hub_build.blood", "incoming,p+8)) < d", "incoming,p+8)) <= d",
        "hub preserves heap and peak ties"),
    "hub-peak-tie": (
        "ch_query/hub.blood", "node < best.meeting", "node > best.meeting",
        "hub preserves heap and peak ties"),
    "hub-wrong-direction": (
        "ch_query/hub_build.blood", "g.row(rank,!reverse)", "g.row(rank,reverse)",
        "hub preserves heap and peak ties"),
    "hub-skip-wrap": (
        "ch_query/hub.blood", "s.emitted[i] = 0", "s.emitted[i] = 3",
        "hub wrap clears all stamps and failed expansion hides output"),
    "reference-early-exit": (
        "graph_csr/reference.blood", "if u == dst { return cost }",
        "if u != dst { return cost }","targeted Dijkstra reuses its queue"),
    "heap-tie": (
        "graph_csr/heap.blood",
        "a == b && u < v",
        "a == b && u > v",
        "decrease key, stable parent",
    ),
    "replace-tied-parent": (
        "graph_csr/heap.blood", "cost >= labels[u].distance",
        "cost > labels[u].distance", "each heap move",
    ),
    "no-decrease-sift": (
        "graph_csr/heap.blood", "while pos > 0 {",
        "while pos > 0 && size != len {", "each heap move",
    ),
    "ignore-right-child": (
        "graph_csr/heap.blood", "child + 1 < last &&",
        "child + 1 > last &&", "each heap move",
    ),
    "heaviest-parallel": (
        "graph_csr/lib.blood", "a.weight.cmp(b.weight)",
        "b.weight.cmp(a.weight)", "CSR edge IDs agree",
    ),
    "sum-minima": (
        "ch_query/search.blood", "if !can_f && !can_b { break }",
        """if !can_f && !can_b { break }
        if best.distance != graph_csr.INF_DIST && graph_csr.add_distance(df,db) >= best.distance { break }""",
        "late peak survives",
    ),
    "stop-at-equality": (
        "ch_query/search.blood", "db <= best.distance", "db < best.distance",
        "tied peaks include",
    ),
    "forward-stop-at-equality": (
        "ch_query/search.blood", "df <= best.distance", "df < best.distance",
        "tied peaks include",
    ),
    "first-meeting-tie": (
        "ch_query/search.blood", "graph_csr.key_before(cost, node, best.distance, best.meeting)",
        "cost < best.distance", "tied peaks include",
    ),
    "largest-meeting": (
        "ch_query/search.blood", "graph_csr.key_before(cost, node, best.distance, best.meeting)",
        "graph_csr.key_before(cost, best.meeting, best.distance, node)", "tied peaks include",
    ),
    "stale-distances": (
        "ch_query/search.blood", "if opposite[u].epoch == gen {",
        "if opposite[u].epoch != 0 {", "scratch recovery across",
    ),
    "stale-settled": (
        "ch_query/search.blood", "let cost = graph_csr.add_distance(dist, e.weight)",
        """if labels[v].epoch != 0 && labels[v].position == graph_csr.NO_ID { continue }
        let cost = graph_csr.add_distance(dist, e.weight)""",
        "scratch recovery across",
    ),
    "stale-heap": (
        "ch_query/search.blood", "mut fq, 0, gen, src,",
        "mut fq, if gen > 1 { 1u64 } else { 0u64 }, gen, src,",
        "scratch recovery across",
    ),
    "packed-rank-heap": (
        "ch_query/rank_heap.blood", "g.external(a) < g.external(b)", "a < b || (a == b && g.external(a) < g.external(b))",
        "packed heap uses external ties",
    ),
    "packed-rank-meeting": (
        "ch_query/packed.blood", "node < best.meeting", "rank < g.rank(best.meeting)",
        "packed meeting uses external ties",
    ),
    "packed-drop-stalled": (
        "ch_query/packed.blood", "return len\n            }\n        }\n    }\n    let row",
        "labels[i].epoch = 0\n                return len\n            }\n        }\n    }\n    let row",
        "packed stalled labels remain usable",
    ),
    "packed-skip-identity": (
        "ch_format/packed.blood","!data[104..136].eq(bundle_digest(data,info)) ||", "false ||",
        "packed integrity failures",
    ),
    "packed-no-stall": (
        "ch_query/packed.blood", "if mode.stall {", "if mode.stall && dist == std.u64.MAX {",
        "packed positive directed stalls",
    ),
    "packed-skip-checksum": (
        "ch_format/packed.blood", "checksum(data) != std.bytes.load_u32_le(data,168)",
        "data.len() == 0", "packed integrity failures",
    ),
    "packed-ignore-coordinate-identity": (
        "ch_format/packed.blood", "!data[16..48].eq(g.identity()) || ", "",
        "packed integrity failures",
    ),
    "packed-omit-coverage": (
        "ch_format/packed.blood", "validate_coverage(g)?", "if g.arc_count() == 0 { validate_coverage(g)? }",
        "packed integrity failures",
    ),
    "packed-skip-weight": (
        "ch_format/packed_validate.blood", "std.bytes.load_u64_le(row,16*i+8) != e.weight",
        "row.len() == 0", "packed integrity failures",
    ),
    "packed-stale-stall": (
        "ch_query/packed.blood", "labels[v].epoch != gen || labels[v].position", "labels[v].position",
        "packed stall ignores a prior source",
    ),
    "hop-is-witness": (
        "ch_prep/witness.blood", "stats.hop_hits += 1\n                    break",
        "stats.hop_hits += 1\n                    return true", "hop cutoff adds",
    ),
    "settlement-is-witness": (
        "ch_prep/witness.blood", "stats.settlement_hits += 1\n            return false",
        "stats.settlement_hits += 1\n            return true", "settlement cutoff adds",
    ),
    "storage-is-witness": (
        "ch_prep/witness.blood", "stats.storage_hits += 1\n                return false",
        "stats.storage_hits += 1\n                return true", "storage cutoff adds",
    ),
    "permit-pivot": (
        "ch_prep/witness.blood", "arc.to == candidate.mid || ", "",
        "pivot cannot witness",
    ),
    "permit-retired": (
        "ch_prep/witness.blood", " || g.ranks[arc.to.to_u64()] != ch_format.NO_ID", "",
        "retired diamond",
    ),
    "ignore-hops": (
        "ch_prep/witness.blood", "s.seen[u].min_hops <= label.hops",
        "s.seen[u].min_hops != std.u32.MAX", "a costlier arrival",
    ),
    "strict-bypass": (
        "ch_prep/witness.blood", "if label.node == candidate.to {",
        "if label.node == candidate.to && label.cost < candidate.weight {",
        "equal witness at the last",
    ),
    "pending-witness": (
        "ch_prep/lib.blood", "if witness(g, arc, options, mut s, mut stats) { continue }",
        """let bypass = false
            for p in batch {
                if p.from == a.from && graph_csr.add_distance(p.weight, direct(g,p.to,b.to)) <= weight {
                    bypass = true
                }
            }
            if bypass || witness(g, arc, options, mut s, mut stats) { continue }""",
        "pending shortcuts cannot",
    ),
}

for direction, applies in (("forward", "!reverse"), ("backward", "reverse")):
    compare = "graph_csr.add_distance(labels[v].distance,weight)"
    CASES[f"packed-equal-{direction}"] = (
        "ch_query/packed.blood", f"{compare} < dist",
        f"{compare} < dist || ({applies} && {compare} == dist)", "packed stalls use strict improvement",
    )
    CASES[f"packed-row-{direction}"] = (
        "ch_query/packed.blood", "g.row(rank,!reverse)",
        f"g.row(rank,if {applies} {{ reverse }} else {{ !reverse }})", "packed stalls use opposite rows",
    )

# Each named rule has a sealed input that otherwise passes all checks.
for name, good, bad in [
    ("sum", "a.weight >= e.weight || e.weight-a.weight != b.weight", "e.weight == 0"),
    ("replacement", "g.arc(old).weight <= e.weight", "g.arc(old).weight < e.weight"),
    ("zero", "e.weight == 0 || ", ""),
    ("order", "old.from > e.from || ", ""),
    ("duplicate", "old.to >= e.to", "old.to > e.to"),
    ("midpoint", "mid >= g.rank(e.from) || mid >= g.rank(e.to)", "mid == NO_ID"),
    ("absent", "\n    fail .Missing\n", "\n    0\n"),
    ("flag", " || (flags == 0 && !zero(data[136..168]))", ""),
    # Corrupt the outcome of the two pre-slice guards. Never require a
    # trap or out-of-bounds read to count as an intended assertion failure.
    ("bounds", "end < start || end > count { fail .Row }", "end < start || end > count { fail .Entry }"),
    ("rank", "rank.to_u64() >= n || g.external(rank).to_u64() != u",
     "rank.to_u64() >= n { fail .Target }\n        if g.external(rank).to_u64() != u"),
    ("owner", "g.rank(if reverse { e.to } else { e.from }).to_u64() != r ||", "false ||"),
    ("target", "g.rank(if reverse { e.from } else { e.to }) != target", "false"),
]:
    source = "packed" if name == "flag" else "packed_validate"
    CASES["sealed-"+name] = (f"ch_format/{source}.blood", good, bad, "packed isolated rule rejections")

WRAP_TEST = "scratch recovery at epoch wrap"
for direction, queue, node in (("forward", "fq", "src"), ("backward", "bq", "dst")):
    # Fresh heaps are zero-filled. The line leaves a nonzero ID at the root.
    start = f"let n{queue[0]} = graph_csr.offer(mut {queue[0]}, mut {queue}, 0, gen, {node},"
    carry = f"let carry = if gen == 1 && {queue}[0] != 0 {{ 1u64 }} else {{ 0u64 }}"
    CASES[f"wrap-{direction}-heap"] = (
        "ch_query/search.blood", start, carry + "\n    " + start.replace(", 0,", ", carry,"), WRAP_TEST,
    )

clears = {
    "forward": "for i in 0..forward.len() { forward[i].epoch = 0 }",
    "backward": "for i in 0..backward.len() { backward[i].epoch = 0 }",
    "emitted": "for i in 0..emitted.len() { emitted[i] = 0 }",
}
for name, clear in clears.items():
    CASES[f"wrap-skip-{name}"] = ("ch_query/lib.blood", clear, "", WRAP_TEST)
CASES["wrap-short-clear"] = (
    "ch_query/lib.blood", "\n        ".join(clears.values()),
    "\n        ".join(loop.replace(f"{name}.len()", "n") for name, loop in clears.items()), WRAP_TEST,
)


def run_check(work, name):
    result = subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "-k", name],
        env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1",
             "ROUTER_REJECTIONS": str(ROOT / "tests/packed/rejections.txt")},
        cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        timeout=180,
    )
    return result.returncode, result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*")
    selected = parser.parse_args().cases or list(CASES)
    with tempfile.TemporaryDirectory(prefix="router-mut-") as temp:
        work = Path(temp)
        for path in ("workspace.blood", "package.lock"):
            shutil.copyfile(ROOT / path, work / path)
        shutil.copytree(ROOT / "crates", work / "crates")
        passed = set()
        for case in selected:
            file, good, bad, test = CASES[case]
            path = work / "crates" / file
            source = path.read_text()
            if source.count(good) != 1:
                raise SystemExit(f"{case}: expected a unique mutation site")
            if test not in passed:
                status, out = run_check(work, test)
                if status or "passed=1 " not in out:
                    raise SystemExit(f"{case}: bad control\n{out[:1500]}")
                passed.add(test)
                print(f"control passed: {test}", flush=True)
            try:
                path.write_text(source.replace(good, bad))
                status, out = run_check(work, test)
            finally:
                path.write_text(source)
            # Blood names the assertion's enclosing function. These cases
            # share the route helper, but must run only their named test.
            expected = "cli:cli.route_case " if case in {
                "packed-rank-heap", "packed-rank-meeting", "packed-equal-forward", "packed-equal-backward",
                "packed-row-forward", "packed-row-backward"
            } else test
            if case in {"hub-equal-stall", "hub-peak-tie"}:
                expected = "cli:cli.hub_case "
            failure = next((line for line in out.splitlines()
                            if "blood failure: assert failed in " in line and expected in line), None)
            if status != 1 or "failed=1" not in out or failure is None:
                raise SystemExit(f"{case}: missing expected assertion\n{out[:1500]}")
            print(f"{case} detected by {test}: {failure[:200]}", flush=True)


if __name__ == "__main__":
    main()
