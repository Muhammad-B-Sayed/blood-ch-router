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
}


def run_check(work, name):
    result = subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "-k", name],
        env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"},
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
            try:
                path.write_text(source.replace(good, bad))
                status, out = run_check(work, test)
            finally:
                path.write_text(source)
            if status != 1 or "failed=1" not in out or "assert" not in out.lower():
                raise SystemExit(f"{case}: missing expected assertion\n{out[:1500]}")
            failure = next(line for line in out.splitlines() if "assert" in line.lower())
            print(f"{case} detected by {test}: {failure[:200]}", flush=True)


if __name__ == "__main__":
    main()
