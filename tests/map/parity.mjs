import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";

// Independent packing of the public result. Include status, all four u64
// header words, then the exact node and edge byte strings in native order.
export async function compare(page, region, queries) {
  if (queries.length === 2) assert.deepEqual(queries[1],queries[0].slice().reverse());
  const native = execFileSync("python3", ["tests/map/native.py", region, ...(queries.length === 2 ? queries[0].map(String) : [])], {maxBuffer: 8*1024*1024});
  const returned = await page.evaluate(pairs => {
    const chunks = [];
    for (const [src,dst] of pairs) for (let flags = 0; flags < 4; flags++) {
      const r = atlas.router.route(src, dst, {stall: !!(flags&1), distanceOnly: !!(flags&2)});
      const bytes = new Uint8Array(36 + r.nodes.byteLength + r.edges.byteLength);
      const view = new DataView(bytes.buffer);
      view.setUint32(0, r.status, true);
      [r.distance, r.meeting, r.nodeCount, r.edgeCount].forEach((v,i) => view.setBigUint64(4+i*8, BigInt(v), true));
      bytes.set(new Uint8Array(r.nodes.buffer), 36);
      bytes.set(new Uint8Array(r.edges.buffer), 36+r.nodes.byteLength);
      let binary = "";
      for (let offset = 0; offset < bytes.length; offset += 4096) {
        binary += String.fromCharCode(...bytes.subarray(offset, offset + 4096));
      }
      chunks.push(btoa(binary));
    }
    return chunks;
  }, queries);
  const actual = Buffer.concat(returned.map(s => Buffer.from(s,"base64")));
  assert.ok(native.equals(actual), region + " browser/native status or route mismatch");
  console.log(region, queries.length*4, "native/browser calls,", actual.length, "result bytes");
  return returned;
}
