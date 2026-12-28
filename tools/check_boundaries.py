"""Check production dependencies of the freestanding target, ignoring test_deps."""
from pathlib import Path
import re

crates = Path(__file__).resolve().parents[1] / "crates"
deps = {}
for path in crates.glob("*/package.blood"):
    text = re.sub(r"//.*", "", path.read_text())
    capabilities = re.findall(r"\bcaps\s*:\s*\[([^]]*)\]", text)
    root_caps = re.search(r"^\s*caps\s*:\s*\[\s*\]", text, re.M)
    if path.parent.name != "cli" and (not root_caps or any(c.strip() for c in capabilities)):
        raise SystemExit(f"nonempty or missing capabilities in {path.parent.name}")
    production = re.search(r"\bdeps\s*:\s*\[((?:[^\[\]]|\[[^\[\]]*\])*)\]", text)
    if re.search(r"\bdeps\s*:", text) and not production:
        raise SystemExit(f"cannot read deps in {path.name}")
    block = production[1] if production else ""
    names = re.findall(r'\bname\s*:\s*"([^"]+)"', block)
    if len(names) != len(re.findall(r"\bDep\s*\{", block)):
        raise SystemExit(f"unsupported dependency in {path.parent.name}")
    deps[path.parent.name] = set(names)

expected = {
    "ch_format": set(),
    "graph_csr": set(),
    "ch_query": {"ch_format", "graph_csr"},
    "ch_prep": {"ch_format", "graph_csr"},
    "wasm_kernel": {"ch_format", "ch_query", "graph_csr"},
    "cli": {"ch_format", "graph_csr", "ch_query", "ch_prep"},
}
if deps != expected:
    raise SystemExit(f"production dependencies differ from ARCHITECTURE.md: {deps}")
allowed = {"ch_format", "graph_csr", "ch_query", "wasm_kernel"}
seen, todo = set(), ["wasm_kernel"]
while todo:
    name = todo.pop()
    if name not in allowed or name not in deps:
        raise SystemExit(f"unexpected production dependency: {name}")
    if name not in seen:
        seen.add(name)
        todo.extend(deps[name])
if seen != allowed:
    raise SystemExit(f"missing kernel dependencies: {allowed-seen}")
print("kernel production dependencies:", ", ".join(sorted(seen - {"wasm_kernel"})))
