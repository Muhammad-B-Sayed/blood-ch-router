import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { allocate, checked } from "./wasm/host.mjs";

const module = new WebAssembly.Module(readFileSync("build/ch_kernel.wasm"));
assert.deepEqual(WebAssembly.Module.imports(module), []);
const wasm = new WebAssembly.Instance(module, {}).exports;
wasm.__wasm_call_ctors?.();
assert.equal(wasm.ch_kernel_magic() >>> 0, 0x43483031);
assert.equal(wasm.ch_layout_ok(), 1);

let loads = 0, calls = 0, rejected = 0;
const api = {
  ...wasm,
  ch_validate(...args) { loads++; return wasm.ch_validate(...args); },
  ch_route(...args) { calls++; return wasm.ch_route(...args); },
};
const OK = 1, UNREACHABLE = 2, INVALID = 3, CAPACITY = 4, BAD_INDEX = 5, REPEAT = 6;
const max = 0xffff_ffff;
const inf = 0xffff_ffff_ffff_ffffn;
const traces = [];
const hex = (ptr, len) => Buffer.from(api.memory.buffer, ptr, len).toString("hex");

// Forced order [1,2,0,3]. Arc 4 must unpack into arc 3 followed by edge 2.
const line = {
  originalCount: 3, ranks: [2, 0, 1, 3],
  arcs: [[max, 0, 1], [max, 1, 2], [1, 2, 3],
         [8589934590n, 0, 2, 1, 0, 1], [8589934591n, 0, 3, 2, 3, 2]],
  forwardOffsets: [0, 1, 2, 3, 3], forwardIds: [4, 1, 2],
  backwardOffsets: [0, 0, 1, 2, 2], backwardIds: [0, 3],
};

// Structurally valid, deliberately missing a bypass. See VERIFICATION.md.
const damaged = {
  originalCount: 6, ranks: [0, 1, 2, 3, 4],
  arcs: [[1, 0, 1], [1, 0, 2], [1, 0, 4], [1, 1, 0], [1, 2, 0], [1, 3, 0],
         [2, 1, 2, 0, 3, 1], [2, 1, 4, 0, 3, 2], [2, 2, 1, 0, 4, 0],
         [2, 3, 1, 0, 5, 0], [4, 2, 4, 1, 8, 7], [4, 3, 2, 1, 9, 6],
         [8, 3, 4, 2, 11, 10]],
  forwardOffsets: [0, 3, 5, 6, 7, 7], forwardIds: [0, 1, 2, 6, 7, 10, 12],
  backwardOffsets: [0, 3, 5, 6, 6, 6], backwardIds: [3, 4, 5, 8, 9, 11],
};

function badRanges(arena) {
  const { ranges: r } = arena;
  const before = [loads, calls];
  for (const [name, patch] of [
    ["arcs", { ptr: 0 }], ["nodes", { ptr: 0 }],
    ["arcs", { ptr: r.arcs.ptr + 4, count: 1 }], ["header", { ptr: r.header.ptr + 4, count: 1 }],
    ["forward", { ptr: r.forward.ptr + 4, count: 1 }], ["bHeap", { ptr: r.bHeap.ptr + 2, count: 1 }],
    ["nodes", { ptr: r.ranks.ptr + 4 }], ["edges", { ptr: r.nodes.ptr }],
    ["header", { ptr: r.forward.ptr + 8 }], ["stack", { ptr: api.memory.buffer.byteLength }],
    ["nodes", { ptr: arena.base - 4 }], ["nodes", { ptr: 0xffff_fffc }],
    ["arcs", { count: 2 ** 27 }], ["forward", { count: 2 ** 32 }],
    ["epoch", { ptr: -1 }], ["nodes", { count: 1.5 }],
  ]) {
    const ranges = { ...r, [name]: { ...r[name], ...patch } };
    assert.throws(() => checked(api, arena, ranges).validate(), RangeError);
    assert.throws(() => checked(api, arena, ranges).route(0, 3), RangeError);
    rejected++;
  }
  assert.deepEqual([loads, calls], before);
}

function exercise(fixture, validation, test) {
  const arena = allocate(api, fixture);
  const { base, size, ranges } = arena;
  const trace = { ...arena, bytes: hex(base, size), validation, queries: [] };
  traces.push(trace);
  if (fixture === line) badRanges(arena);
  assert.equal(checked(api, arena, ranges).validate(), validation);
  const memory = api.memory.buffer;
  const pages = memory.byteLength / 65536;
  const data = new DataView(memory);
  const start = calls;
  const frozen = hex(base, ranges.forward.ptr - base);

  function query(src, dst, status, distance = inf, meeting = max, nodes = [], edges = [], limits = {}) {
    const slices = { ...ranges };
    for (const [key, count] of Object.entries(limits)) slices[key] = { ...ranges[key], count };
    const tail = () => Object.keys(limits).map(key => {
      const stride = key === "forward" ? 24 : key === "header" ? 8 : 4;
      const { ptr, count } = slices[key];
      return hex(ptr + count * stride, (ranges[key].count - count) * stride);
    });
    const guard = tail();
    const result = checked(api, arena, slices).route(src, dst);
    assert.deepEqual(tail(), guard);
    assert.equal(result, status, `${src}->${dst} ${JSON.stringify(limits)}`);
    assert.equal(api.memory.buffer, memory);
    const header = slices.header;
    const words = Array.from({ length: header.count }, (_, i) => data.getBigUint64(header.ptr + i * 8, true));
    assert.deepEqual(words, header.count < 4 ? words.map(() => 0n)
      : [distance, BigInt(meeting), BigInt(nodes.length), BigInt(edges.length)]);
    for (const [name, ids] of [["nodes", nodes], ["edges", edges]]) {
      assert.ok(ids.length <= slices[name].count);
      assert.deepEqual(ids.map((_, i) => data.getUint32(slices[name].ptr + i * 4, true)), ids);
    }
    const bytes = [result, hex(header.ptr, header.count * 8),
      hex(slices.nodes.ptr, nodes.length * 4), hex(slices.edges.ptr, edges.length * 4)];
    trace.queries.push([src, dst, limits, bytes]);
  }

  if (validation === OK) test(query);
  assert.equal(pages, api.memory.buffer.byteLength / 65536);
  assert.equal(frozen, hex(base, ranges.forward.ptr - base));
  assert.equal(calls - start, trace.queries.length);
  api.blood_free(base, size);
}

exercise({ ...line, ranks: [0, 0, 1, 3] }, BAD_INDEX);
exercise(line, OK, query => {
  const full = () => query(0, 3, OK, 8589934591n, 3, [0, 1, 2, 3], [0, 1, 2]);
  full();
  query(1, 1, OK, 0n, 1, [1]);
  query(3, 0, UNREACHABLE);
  for (const [src, dst] of [[0, 4], [4, 0], [max, max]]) {
    query(src, dst, INVALID);
    full();
  }
  for (const limits of [{ nodes: 3 }, { edges: 2 }, { forward: 3 }, { epoch: 0 },
                        { stack: 2 }, { chain: 0 }, { header: 3 }]) {
    query(0, 3, CAPACITY, inf, max, [], [], limits);
    full();
  }
  for (let i = 0; i < 500; i++) {
    query(0, 2, OK, 8589934590n, 0, [0, 1, 2], [0, 1]);
    full();
  }
});
exercise(damaged, OK, query => {
  query(3, 4, REPEAT);
  query(3, 1, OK, 2n, 3, [3, 0, 1], [5, 0]);
});
assert.equal(loads, traces.length);
const distinct = traces.reduce((sum, { queries }) =>
  sum + new Set(queries.map(([src, dst, limits]) => JSON.stringify([src, dst, limits]))).size, 0);
assert.equal(distinct, 16);
assert.equal(calls, 1025);

// Run inside tools/verify's existing coordinator slot. Reuse the identical
// initial arena bytes, slice lengths and operation order on the native ABI.
const library = "build/ch_kernel.so";
execFileSync("blood", ["--frozen", "build", "wasm_kernel", "--emit", "cdylib", "-o", library], { stdio: "inherit" });
execFileSync("python3", ["tools/wasm/native.py", library], { input: JSON.stringify(traces), stdio: ["pipe", "inherit", "inherit"] });
console.log(`CH01 magic, zero imports, Arc 32/8, Label 24/8, ${rejected} invalid layouts blocked, ${calls} native/Wasm calls matched (${distinct} distinct, ${calls - distinct} repeats), stable pages.`);
