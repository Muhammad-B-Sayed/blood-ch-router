"""Build isolated native candidates without changing the validated M3 checkout."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import sys

OUT = Path("build/m4").resolve()


def four_way(path):
    s = path.read_text()
    i = s.index("    while pos * 2 + 1 < last")
    j = s.index("        let other = heap[child]", i)
    path.write_text(
        s[:i].replace("(pos - 1) / 2", "(pos - 1) / 4")
        + """    while pos * 4 + 1 < last {
        let child = pos * 4 + 1
        let end = std.num.min(last,child+4)
        for next in (child+1)..end {
            if rank_before(g,labels,heap[next],heap[child]) { child = next }
        }
"""
        + s[j:]
    )


def separate_parents(root):
    # Use the second n words of each queue allocation for the parent ID
    # table, separate from the 16-byte labels. No additional host calls.
    query = root / "ch_query"
    path = query / "packed.blood"
    s = path.read_text()
    s = (
        s[: s.index("pub fn query_packed")]
        + """@repr(C)
@derive(Copy)
pub struct Hot {
    pub distance: u64
    pub position: u32
    pub epoch: u32
}
"""
        + s[s.index("pub fn run_packed") :]
    )
    s = s.replace("graph_csr.Label", "Hot").replace(
        "fq.len() < n || bq.len() < n", "fq.len() < 2*f.len() || bq.len() < 2*b.len()"
    )
    s = s.replace("advance(n,", "next_hot(n,").replace(
        "unpack(g,src,dst,best,f,b,gen,", "unpack_hot(g,src,dst,best,f,b,fq,bq,gen,"
    )
    s += "\n" + (query / "lib.blood").read_text().split("priv fn advance(", 1)[1].replace(
        "graph_csr.Label", "Hot"
    )
    s = s.replace("\nn: u64, mut forward:", "\npriv fn next_hot(n: u64, mut forward:")
    unpack = (query / "unpack.blood").read_text()
    helpers = unpack[unpack.index("priv fn parent_edge") : unpack.index("priv fn expand")]
    helpers = helpers.replace("graph_csr.Label", "Hot").replace(
        "labels: [Hot], node", "labels: [Hot], parents: [u32], node"
    )
    helpers = helpers.replace("labels[u].parent", "parents[labels.len()+u]").replace(
        "priv fn unpack<", "priv fn unpack_hot<"
    )
    helpers = helpers.replace("b: [Hot], gen:", "b: [Hot], fq: [u32], bq: [u32], gen:")
    helpers = (
        helpers.replace("parent_edge", "hot_parent")
        .replace("index, f, v,", "index, f, fq, v,")
        .replace("index, b, v,", "index, b, bq, v,")
    )
    path.write_text(s + "\n" + helpers)
    path = query / "rank_heap.blood"
    s = path.read_text().replace("graph_csr.Label", "Hot")
    path.write_text(
        s.replace(
            "labels[u] = Hot { distance: cost, parent,",
            "heap[labels.len()+u] = parent\n    labels[u] = Hot { distance: cost,",
        )
    )
    abi = root / "wasm_kernel/lib.blood"
    abi.write_text(
        abi.read_text().replace(
            "std.mem.align_of<graph_csr.Label>() == 8 {",
            "std.mem.align_of<graph_csr.Label>() == 8 && std.mem.size_of<ch_query.Hot>() == 16 && std.mem.align_of<ch_query.Hot>() == 8 {",
        )
    )
    path = root / "wasm_kernel/packed.blood"
    path.write_text(path.read_text().replace("graph_csr.Label", "ch_query.Hot"))


def reuse_validation(root):
    # A validated immutable CH01 already proves the child links, ranks and
    # costs. Keep every per-route limit, original edge check and output sum.
    records = root / "ch_format/records.blood"
    source = records.read_text()
    for typ, value in [("Self", ""), ("Packed", " { true }"), ("IndexView", " { false }")]:
        before = f"    fn nodes(g: {typ})"
        source = source.replace(before, f"    fn validated(_g: {typ}) -> bool{value}\n" + before)
    records.write_text(source)
    file = root / "ch_query/unpack.blood"
    source = file.read_text()
    i = source.index("            let mid = ch_format.Records.level")
    j = source.index("            if depth + 2", i)
    block = "".join("    " + line for line in source[i:j].splitlines(True))
    file.write_text(
        source[:i]
        + "            if !ch_format.Records.validated(index) {\n"
        + block
        + "            }\n"
        + source[j:]
    )


def build(name):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for file in ("package.lock", "workspace.blood"):
            shutil.copy(file, folder)
        root = folder / "crates"
        shutil.copytree("crates", root, ignore=shutil.ignore_patterns("*hub*.blood"))
        if "lean" in name:
            reuse_validation(root)
        if "four" in name:
            four_way(root / "ch_query/rank_heap.blood")
        if "split" in name:
            separate_parents(root)
        out = OUT / name
        out.mkdir(exist_ok=True)
        subprocess.run(
            [
                "blood",
                "--frozen",
                "build",
                "wasm_kernel",
                "--release",
                "--opt",
                "3",
                "--emit",
                "cdylib",
                "--emit-header",
                str(out / "kernel.h"),
                "-o",
                str(out / "kernel.so"),
            ],
            cwd=folder,
            check=True,
            env=dict(os.environ, BLOOD_CPU="native"),
        )
        if name == "split":
            # The compiler-generated header supplies exact C parameter types.
            rk = OUT / "rk"
            sources = (
                "contraction_hierarchy",
                "customizable_contraction_hierarchy",
                "bit_vector",
                "bit_select",
                "id_mapper",
                "graph_util",
                "timer",
                "vector_io",
                "nested_dissection",
                "strongly_connected_component",
            )
            subprocess.run(
                [
                    "c++",
                    "-std=c++17",
                    "-O3",
                    "-march=native",
                    "-DNDEBUG",
                    "-DSPLIT",
                    "-I" + str(out),
                    "-I" + str(rk / "include"),
                    "bench/native.cpp",
                    *(str(rk / "src" / (file + ".cpp")) for file in sources),
                    "-fopenmp",
                    "-ldl",
                    "-o",
                    str(OUT / "native-split"),
                ],
                check=True,
            )


if __name__ == "__main__":
    for name in sys.argv[1:] or (
        "four",
        "split",
        "four-split",
        "lean",
        "four-lean",
        "split-lean",
        "four-split-lean",
    ):
        build(name)
