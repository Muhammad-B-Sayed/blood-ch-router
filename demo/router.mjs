// The browser owns the module. No borrowed pointer or memory view escapes.
const MAX = 0xffff_ffff;
const fields = [
  ["forward", 24], ["backward", 24], ["fHeap", 4], ["bHeap", 4],
  ["chain", 4], ["stack", 4], ["emitted", 4], ["epoch", 4],
  ["nodes", 4], ["edges", 4], ["header", 8],
];

function u32(value) {
  if (!Number.isInteger(value) || value < 0 || value > MAX) throw new RangeError("expected u32");
  return value;
}

function bytes(value) {
  if (value instanceof ArrayBuffer) return new Uint8Array(value);
  if (value instanceof Uint8Array && value.buffer instanceof ArrayBuffer) return value;
  throw new TypeError("expected a byte array");
}

const align = n => Math.ceil(n / 8) * 8;

// Counts are u32. Even their products and the combined peak are below 2^53.
// Derive offsets from counts. Never use a file offset before matching it.
export function planMemory(header, length, coordinatesLength, resident, budget = 512 * 1024 * 1024) {
  const input = bytes(header);
  u32(length); u32(coordinatesLength); u32(resident); u32(budget);
  if (input.length < 192 || length < 192) throw new RangeError("short CH01");
  const d = new DataView(input.buffer, input.byteOffset, 192);
  const word = i => d.getUint32(i, true);
  if (word(0) !== 0x31304843 || word(4) !== 0x00c00001) throw new RangeError("unknown CH01 version");
  const flags = word(8), n = word(12), m = word(16), a = word(20), f = word(24), b = word(28);
  if (flags > 1 || n === MAX || a === MAX || m > a || f + b > a || (!n && a))
    throw new RangeError("invalid CH01 counts");
  if (coordinatesLength && (!flags || coordinatesLength !== 48 + 8*n))
    throw new RangeError("invalid CO01 length or flag");
  const sizes = [4*n, 4*n, 4*(n+1), 4*(n+1), 16*f, 16*b, 12*m, 32*(a-m)];
  let cursor = 192;
  for (let i = 0; i < sizes.length; i++) {
    cursor = align(cursor);
    if (d.getBigUint64(40+8*i, true) !== BigInt(cursor)) throw new RangeError("invalid CH01 offset");
    cursor = u32(cursor + sizes[i]);
  }
  if (cursor !== length || d.getBigUint64(32, true) !== BigInt(length)) throw new RangeError("invalid CH01 length");
  const ranges = {};
  function reserve(name, count, stride) {
    const start = align(cursor);
    cursor = u32(start + u32(count * stride));
    ranges[name] = { start, count, stride };
  }
  cursor = 0;
  reserve("index", length, 1);
  reserve("coords", coordinatesLength, 1);
  reserve("identity", 32, 1);
  for (const [name, stride] of fields) {
    reserve(name, name === "epoch" ? 1 : name === "header" ? 4 : n, stride);
  }
  // Allow for allocator metadata and rounding by the Wasm page allocator.
  const size = align(cursor), workspace = u32(4*a);
  const peak = resident + length + coordinatesLength + size + workspace + 8*n + 4*65536;
  if (peak > budget) throw new RangeError("router memory budget exceeded");
  return { n, size, workspace, peak, ranges };
}

export function readResult(d, start) {
  return {
    distance: d.getBigUint64(start, true),
    meeting: u32(Number(d.getBigUint64(start + 8, true))),
    nodeCount: u32(Number(d.getBigUint64(start + 16, true))),
    edgeCount: u32(Number(d.getBigUint64(start + 24, true))),
  };
}

export async function loadRouter(module, indexBytes, coordinates = new Uint8Array(), options = {}) {
  const index = bytes(indexBytes), coords = bytes(coordinates);
  const expected = bytes(options.identity ?? new Uint8Array());
  if (expected.length !== 0 && expected.length !== 32) throw new RangeError("invalid expected identity");
  const compiled = module instanceof WebAssembly.Module ? module : await WebAssembly.compile(bytes(module));
  if (WebAssembly.Module.imports(compiled).length) throw new Error("unexpected Wasm imports");
  const init = options.clock?.();
  const api = new WebAssembly.Instance(compiled, {}).exports;
  api.__wasm_call_ctors?.();
  if (api.ch_layout_ok() !== 1) throw new Error("incompatible layout");
  const instantiated = options.clock?.();
  const { n, size, workspace, ranges } = planMemory(index, index.length, coords.length,
    api.memory.buffer.byteLength, options.budget);
  const base = api.blood_alloc(size, 8) >>> 0;
  if (!base || base % 8 || u32(base + size) > api.memory.buffer.byteLength) throw new RangeError("invalid Wasm allocation");
  const memory = new Uint8Array(api.memory.buffer, base, size);
  memory.fill(0);
  memory.set(index, ranges.index.start);
  memory.set(coords, ranges.coords.start);
  memory.set(expected, ranges.identity.start);
  const ptr = name => base + ranges[name].start;
  const input = ptr("index");
  const copied = options.clock?.();
  const status = api.ch_validate_packed(input, index.length, ptr("coords"), coords.length,
    ptr("identity"), expected.length, index.length, workspace);
  if (status !== 1) {
    if (status) api.blood_free(base, size);
    throw new Error("packed validation failed (" + status + ")");
  }
  if (options.clock) {
    const validated = options.clock();
    options.onLoad?.({ instantiate: instantiated - init, allocateCopy: copied - instantiated,
      validate: validated - copied });
  }
  // Validation may grow linear memory. Discard all earlier views.
  const frozen = api.memory.buffer;
  const data = new DataView(frozen);
  const work = fields.flatMap(([name]) => [ptr(name), ranges[name].count]);
  let active = true;
  const pages = frozen.byteLength / 65536;
  const empty = new Uint32Array(0);
  function route(src, dst, { stall = true, distanceOnly = false } = {}) {
    if (!active) throw new Error("router is closed");
    u32(src); u32(dst);
    const flags = (stall ? 1 : 0) + (distanceOnly ? 2 : 0);
    let code;
    try {
      code = api.ch_route_packed(input, index.length, src, dst, flags, ...work);
    } catch (cause) {
      active = false;
      throw cause;
    }
    if (code === 0 || api.memory.buffer !== frozen) {
      active = false;
      throw new Error("Wasm trap or unexpected memory growth");
    }
    const result = readResult(data, ptr("header"));
    if (result.nodeCount > n || result.edgeCount > n ||
        ((code !== 1 || distanceOnly) && (result.nodeCount || result.edgeCount))) {
      active = false;
      throw new Error("invalid output lengths");
    }
    const copy = (name, length) => length ? new Uint32Array(frozen, ptr(name), length).slice() : empty;
    return { status: code, ...result,
      nodes: copy("nodes", result.nodeCount), edges: copy("edges", result.edgeCount) };
  }
  return Object.freeze({
    n, pages, route,
    close() {
      if (!active) return;
      active = false;
      api.blood_free(base, size);
    },
  });
}
