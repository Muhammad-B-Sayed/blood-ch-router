// Consume independently pinned costs and compare native and Wasm outputs.
// No route expectations reach either search implementation.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { loadRouter } from "../demo/router.mjs";

const label = process.argv[2];
const osmDir = {TO:"toronto",NYC:"new-york",SF:"bay-area"}[label];
const expectedOSM = osmDir ? JSON.parse(readFileSync("data/"+osmDir+"/verification.json","utf8")) : null;
const title = label === "directed" ? "Synthetic NY" : label;
const read = name => readFileSync("build/regions/" + label + "/" + name);
const sha = data => createHash("sha256").update(data).digest("hex");
const spec = readFileSync("docs/PACKED_VERIFICATION.md","utf8").split("\n");
const predictions = spec.filter(line => line.startsWith("| " + title + " |"));
const index = read("roads.ch01"), coordinates = read("roads.co01");
const fileRow = predictions.find(line => line.includes(sha(index)));
if (expectedOSM) {
  assert.equal(index.readUInt32LE(172), 1);
  assert.equal(sha(index), expectedOSM.index);
  assert.equal(sha(read("bare.ch01")), expectedOSM.bare);
  assert.equal(sha(coordinates), expectedOSM.coordinates);
  assert.equal(sha(read("final.bin")), expectedOSM.pairs);
  assert.equal(sha(read("final.answers")), expectedOSM.answers);
} else {
  assert.ok(fileRow && fileRow.includes(sha(read("bare.ch01"))), "check the first differing index section");
}
const router = await loadRouter(readFileSync("build/ch_kernel.wasm"),index,coordinates);
const changed = Buffer.from(index);
changed[changed.length-1] ^= 1;
const module = readFileSync("build/ch_kernel.wasm");
await assert.rejects(loadRouter(module,changed,coordinates),/failed \(27\)/);
const wrong = Buffer.from(coordinates);
wrong[16] ^= 1;
await assert.rejects(loadRouter(module,index,wrong),/failed \(28\)/);

for (const group of label === "directed" || expectedOSM ? ["final"] : ["final","rank"]) {
  const pairs = read(group+".bin");
  const output = read(group+".answers");
  let pos = 0, missing = 0, largest = 0n, longest = 0;
  const costs = createHash("sha256");
  for (let k=0;k<pairs.length;k+=8) {
    const u=pairs.readUInt32LE(k), v=pairs.readUInt32LE(k+4);
    const distance=output.readBigUInt64LE(pos), meeting=output.readUInt32LE(pos+8);
    costs.update(output.subarray(pos,pos+8));
    const count=output.readUInt32LE(pos+12);
    pos+=16;
    const nodes=output.subarray(pos,pos+4*count);
    pos+=nodes.length;
    const edges=output.subarray(pos,pos+4*Math.max(0,count-1));
    pos+=edges.length;
    if (!count) missing++;
    else {
      if (distance>largest) largest=distance;
      longest=Math.max(longest,count-1);
    }
    for (const stall of [false,true]) for (const distanceOnly of [false,true]) {
      const a=router.route(u,v,{stall,distanceOnly});
      assert.equal(a.status,count?1:2);
      assert.equal(a.distance,distance);
      assert.equal(a.meeting,meeting);
      if (distanceOnly) assert.equal(a.nodeCount+a.edgeCount,0);
      else {
        assert.ok(nodes.equals(Buffer.from(a.nodes.buffer)), "different nodes at pair "+k/8);
        assert.ok(edges.equals(Buffer.from(a.edges.buffer)), "different edges at pair "+k/8);
      }
    }
  }
  assert.equal(pos+112,output.length);
  const digest=costs.digest("hex");
  const expected=spec.find(line => line.startsWith("| "+title+" "+group+" |"));
  if (expectedOSM) {
    assert.equal(digest,expectedOSM.costs);
    assert.equal(missing,expectedOSM.unreachable);
  } else assert.ok(expected?.includes(digest), "mismatch against frozen Dijkstra costs");
  const values=Array.from({length:14},(_,i)=>Number(output.readBigUInt64LE(pos+8*i)));
  if (group==="final" && !expectedOSM) {
    const expectedWork=predictions.find(line=>line.includes(" / ")).split("|").slice(2,-1)
      .flatMap(cell=>cell.replaceAll(",","").split("/").map(Number));
    assert.deepEqual([longest,values[0],values[7],values[1],values[8],values[10],values[11]],expectedWork);
  }
  console.log(label,group,{pairs:pairs.length/8,missing,largest,longest,digest,values});
}
router.close();
