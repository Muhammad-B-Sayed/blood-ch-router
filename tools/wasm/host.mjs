// In-memory M2 ABI. Order matches ch_validate and ch_route. Sizes include
// C tail padding, checked on each target by ch_layout_ok before loading.
const index = { ranks: 4, arcs: 32, forwardOffsets: 4, forwardIds: 4, backwardOffsets: 4, backwardIds: 4 };
const work = {
  forward: 24, backward: 24, fHeap: 4, bHeap: 4, chain: 4, stack: 4,
  emitted: 4, epoch: 4, nodes: 4, edges: 4, header: 8,
};
const fields = { ...index, ...work };
const max = 0xffff_ffff;

function u32(value) {
  if (!Number.isInteger(value) || value < 0 || value > max) throw new RangeError("expected u32");
  return value;
}

// Validate once before routing and keep the index bytes immutable. Fix all
// scratch pointers and lengths at allocation, even for a smaller index.
// Zero stamps and epoch together before use. Never reset the epoch alone.
// Run one query per scratch at a time. Discard the instance after a trap.
// The capacity tests deliberately pass short slices to check rejection.
// The only callers of the slice exports. Blood creates borrows on entry.
// Check byte products and sums as Numbers before any wasm32 narrowing.
// The maximum intermediate is under 2^38, exactly representable in JS.
export function checked(api, arena, ranges) {
  const live = [];
  const args = {};
  for (const [name, stride] of Object.entries(fields)) {
    const ptr = u32(ranges[name].ptr);
    const count = u32(ranges[name].count);
    const end = u32(ptr + u32(count * stride));
    if (ptr % Math.min(stride, 8) || (!ptr && count)) throw new RangeError(name);
    if (end > api.memory.buffer.byteLength ||
        (ptr && (ptr < arena.base || end > arena.base + arena.size))) throw new RangeError(name);
    if (count) {
      if (live.some(([lo, hi]) => ptr < hi && lo < end)) throw new RangeError(name);
      live.push([ptr, end]);
    }
    args[name] = [ptr, count];
  }
  const graph = [u32(arena.originalCount), ...Object.keys(index).flatMap(k => args[k])];
  const scratch = Object.keys(work).flatMap(k => args[k]);
  return {
    validate: () => api.ch_validate(...graph),
    route: (src, dst) => api.ch_route(...graph, u32(src), u32(dst), ...scratch),
  };
}

// Reserve the entire arena using Blood's allocator. Validation may allocate
// temporary marks and detach JS views, so no views survive this function.
export function allocate(api, fixture) {
  const ranges = {};
  const n = fixture.ranks.length;
  let size = 0;
  for (const [name, stride] of Object.entries(fields)) {
    size = Math.ceil(size / 8) * 8;
    const count = name in index ? fixture[name].length : name === "epoch" ? 1 : name === "header" ? 4 : n;
    ranges[name] = { ptr: size, count };
    size = u32(size + u32(count * stride));
  }
  const base = api.blood_alloc(size, 8) >>> 0;
  if (!base) throw new Error("arena allocation failed");
  const arena = { base, size, originalCount: fixture.originalCount, ranges };
  for (const range of Object.values(ranges)) range.ptr += base;
  checked(api, arena, ranges);
  new Uint8Array(api.memory.buffer, base, size).fill(0);
  const data = new DataView(api.memory.buffer);
  for (const [name, stride] of Object.entries(index)) {
    fixture[name].forEach((value, i) => {
      const ptr = ranges[name].ptr + stride * i;
      if (name === "arcs") {
        const [weight, from, to, mid = max, left = max, right = max] = value;
        data.setBigUint64(ptr, BigInt(weight), true);
        [from, to, mid, left, right].forEach((v, j) => data.setUint32(ptr + 8 + j * 4, u32(v), true));
      } else {
        data.setUint32(ptr, u32(value), true);
      }
    });
  }
  return arena;
}
