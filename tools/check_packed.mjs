import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { loadRouter, planMemory, readResult } from "../demo/router.mjs";

const frozen = JSON.parse(readFileSync("tests/packed/bytes.json"));
const gold = Object.fromEntries(Object.entries(frozen).map(([k,v]) => [k, Buffer.from(v,"hex")]));
for (const [name, expected] of Object.entries(gold)) {
  assert.deepEqual(readFileSync(process.argv[2] + "/" + name), expected, name);
}
const module = new WebAssembly.Module(readFileSync("build/ch_kernel.wasm"));
assert.deepEqual(WebAssembly.Module.imports(module), []);
const api = new WebAssembly.Instance(module, {}).exports;
api.__wasm_call_ctors?.();
const p = api.blood_alloc(1024, 8) >>> 0;
assert.ok(p && p % 8 === 0);
const sha = data => createHash("sha256").update(data).digest();
for (const text of ["123456789", "abc", ""]) {
  new Uint8Array(api.memory.buffer,p,text.length).set(Buffer.from(text));
  assert.equal(api.ch_checksums(p,text.length,p+64,36), 1);
  assert.deepEqual(Buffer.from(api.memory.buffer,p+64,32),sha(text));
  if (text === "123456789") assert.equal(new DataView(api.memory.buffer).getUint32(p+96,true),0xcbf43926);
}

function validate(index, coords = Buffer.alloc(0), file = 512, work = 32) {
  assert.ok(index.length <= 768 && coords.length <= 256);
  new Uint8Array(api.memory.buffer,p,index.length).set(index);
  new Uint8Array(api.memory.buffer,p+768,coords.length).set(coords);
  const result = api.ch_validate_packed(p,index.length,p+768,coords.length,p+768,0,file,work);
  assert.notEqual(result,0);
  return result;
}

let flips = 0, cuts = 0;
for (const [name, original] of Object.entries(gold)) {
  const isMap = name.endsWith(".co01");
  const check = data => isMap ? validate(gold[name.replace(".co01",".ch01")],data) : validate(data);
  assert.equal(check(original),1);
  for (let i = 0; i < original.length; i++) {
    const copy = Buffer.from(original);
    copy[i] ^= 1;
    assert.notEqual(check(copy),1, name + " flip " + i);
    flips++;
    // An omitted optional coordinate attachment is distinct from a short file.
    if (isMap && !i) continue;
    assert.notEqual(check(original.subarray(0,i)),1,name + " prefix " + i);
    cuts++;
  }
  assert.notEqual(check(Buffer.concat([original, Buffer.alloc(1)])),1);
}

function repair(buf, identity = false) {
  if (identity) {
    const start = Number(buf.readBigUInt64LE(88));
    const body = buf.subarray(start, start + 12*buf.readUInt32LE(16));
    sha(Buffer.concat([Buffer.from("CH01DATA"), buf.subarray(12,20), buf.subarray(8,12),
      buf.subarray(172,176), buf.subarray(136,168), body])).copy(buf,104);
  }
  buf.writeUInt32LE(0,168);
  let crc = -1;
  for (const byte of buf) {
    crc ^= byte;
    for (let k=0;k<8;k++) crc = (crc>>>1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
  buf.writeUInt32LE((~crc)>>>0,168);
  return buf;
}

const chain = gold["chain.ch01"], co = gold["chain.co01"];
const bad = [
  ["version",4,2,21],["flags",8,2,22],["overflow",24,0xffffffff,23],["overlap",48,192,24],
  ["header padding",176,1,25],["row padding",244,1,25],["arc padding",388,1,25],
  ["record padding",420,1,25],["identity",104,0,28],["permutation",192,0,30],
  ["inverse",208,2,30],["loop",356,0,31,true],["zero original disagrees with row",360,0,33,true],
  ["midpoint",408,3,32],["self child",412,3,32],["wrong join",416,2,32],
  ["shortcut record disagrees with row",392,1,33],["offset",224,1,34],["end",240,4,34],["direction",272,0,35],
  ["rank out of range",272,4,35],["unknown ID",276,5,36],["wrong endpoints",276,0,36],
  ["duplicate weight",280,0,33],["reverse owner",324,2,36],
];
for (const [label,offset,value,status,digest] of bad) {
  const buf = Buffer.from(chain);
  buf.writeUInt32LE(value,offset);
  assert.equal(validate(repair(buf,digest)),status,label);
}
for (const line of readFileSync("tests/packed/rejections.txt","utf8").trim().split("\n")) {
  const [name, status, digest, hex] = line.split(" ");
  const input = Buffer.from(hex,"hex");
  assert.equal(sha(input).toString("hex"),digest,name);
  assert.equal(validate(input),Number(status),name);
  if (name === "incomplete") {
    const incomplete = await loadRouter(module,input);
    for (const stall of [true,false]) assert.equal(incomplete.route(0,2,{stall}).status,2);
    incomplete.close();
  }
}
for (const [offset, value, code] of [[412, 0xffffffff, 32],[392,0xffffffffffffffffn,33]]) {
  const buf = Buffer.from(chain);
  if (typeof value === "bigint") buf.writeBigUInt64LE(value,offset);
  else buf.writeUInt32LE(value,offset);
  assert.equal(validate(repair(buf)),code);
}
const noFlag = Buffer.from(chain);
noFlag.writeUInt32LE(0,8);
assert.equal(validate(repair(noFlag,true)),22);
for (const [n,f,b] of [[0,3,2],[4,0x80000000,0x80000000]]) {
  const badCounts = Buffer.from(chain);
  badCounts.writeUInt32LE(n,12);
  badCounts.writeUInt32LE(f,24);
  badCounts.writeUInt32LE(b,28);
  assert.equal(validate(repair(badCounts)),23);
}
const notInverse = Buffer.from(chain);
notInverse.writeUInt32LE(2,208);
notInverse.writeUInt32LE(1,212);
assert.equal(validate(repair(notInverse)),30);
const scrambled = Buffer.from(gold["nested.ch01"]);
scrambled.set(Buffer.concat([scrambled.subarray(288,304),scrambled.subarray(272,288)]),272);
assert.equal(validate(repair(scrambled)),35);
const superseded = Buffer.from(gold["nested.ch01"]);
superseded.writeUInt32LE(4,324);
superseded.writeBigUInt64LE(6n,328);
assert.equal(validate(repair(superseded)),37);
for (const offset of [0,4,6,8,12,16]) {
  const buf = Buffer.from(co);
  buf[offset] ^= 1;
  assert.equal(validate(chain,buf),offset === 16 ? 28 : 29);
}
for (const [offset,bound] of [[48,180000000],[52,90000000]]) {
  for (const sign of [-1,1]) for (const extra of [0,1]) {
    const coordinates = Buffer.from(co), graph = Buffer.from(chain);
    coordinates.writeInt32LE(sign*(bound+extra),offset);
    sha(coordinates.subarray(48)).copy(graph,136);
    repair(graph,true).copy(coordinates,16,104,136);
    assert.equal(validate(graph,coordinates),extra ? 29 : 1);
  }
}
const old = Buffer.from(gold["replacement.ch01"]);
old.writeUInt32LE(1,276);
old.writeBigUInt64LE(5n,280);
assert.equal(validate(repair(old)),37,"obsolete representative");
const both = Buffer.concat([old.subarray(0,288), gold["replacement.ch01"].subarray(272)]);
both.writeUInt32LE(3,24);
both.writeBigUInt64LE(BigInt(both.length),32);
for (const pos of [80,88,96]) both.writeBigUInt64LE(both.readBigUInt64LE(pos)+16n,pos);
both.writeUInt32LE(3,232);
both.writeUInt32LE(3,236);
assert.equal(validate(repair(both)),35,"duplicate representative");
assert.equal(validate(chain,co,chain.length,20),1);
assert.equal(validate(chain,co,chain.length-1,20),26);
assert.equal(validate(chain,co,chain.length,19),26);
assert.equal(validate(gold["chain-bare.ch01"],co),29);
assert.equal(validate(chain,gold["replacement.co01"]),29);
const mismatch = Buffer.from(co);
mismatch[72] ^= 1;
assert.equal(validate(chain,mismatch),28);
const badCoord = Buffer.from(co), paired = Buffer.from(chain);
badCoord.writeInt32LE(180000001,48);
sha(badCoord.subarray(48)).copy(paired,136);
repair(paired,true).copy(badCoord,16,104,136);
assert.equal(validate(paired,badCoord),29);
const time = Buffer.from(chain);
time.writeUInt32LE(100,172);
assert.equal(validate(repair(time,true)),1);
// Force the Wasm generation counter to wrap on a previously used arena.
// Poison generation one in both directions and the emitted-node table.
// This is a test-only raw host. The browser API never exposes these views.
const {size, ranges} = planMemory(chain,chain.length,0,api.memory.buffer.byteLength);
const base = api.blood_alloc(size,8) >>> 0;
assert.ok(base && base % 8 === 0);
const pointer = name => base + ranges[name].start;
new Uint8Array(api.memory.buffer,base,size).fill(0);
new Uint8Array(api.memory.buffer,base,chain.length).set(chain);
assert.equal(api.ch_validate_packed(base,chain.length,p,0,p,0,chain.length,20),1);
const fixedMemory = api.memory.buffer;
const state = new DataView(fixedMemory);
const workArgs = Object.entries(ranges).slice(3).flatMap(([name,r]) => [pointer(name),r.count]);
for (const flags of [0,1,2,3]) {
  state.setUint32(pointer("epoch"),0xffffffff,true);
  for (let i=0;i<4;i++) {
    for (const name of ["forward","backward"]) {
      state.setBigUint64(pointer(name)+24*i,0n,true);
      state.setUint32(pointer(name)+24*i+16,1,true);
    }
    state.setUint32(pointer("emitted")+4*i,1,true);
  }
  assert.equal(api.ch_route_packed(base,chain.length,0,3,flags,...workArgs),1);
  assert.equal(state.getUint32(pointer("epoch"),true),1);
  const answer = readResult(state,pointer("header"));
  assert.equal(answer.distance,8589934591n);
  assert.equal(answer.nodeCount,flags & 2 ? 0 : 4);
  assert.equal(answer.edgeCount,flags & 2 ? 0 : 3);
  assert.equal(api.memory.buffer,fixedMemory);
  assert.deepEqual(Buffer.from(fixedMemory,base,chain.length),chain);
}
api.blood_free(base,size);
api.blood_free(p,1024);

const wide = new DataView(new ArrayBuffer(32));
wide.setBigUint64(0,9007199254740993n,true);
assert.equal(readResult(wide,0).distance,9007199254740993n);
const {peak} = planMemory(chain,chain.length,co.length,65536);
assert.throws(()=>planMemory(chain,chain.length,co.length,65536,peak-1),RangeError);
assert.equal(planMemory(chain,chain.length,co.length,65536,peak).peak,peak);
await assert.rejects(loadRouter(module,chain,mismatch),/validation failed/);
await assert.rejects(loadRouter(module,chain,co,{identity:new Uint8Array(32)}),/validation failed/);
const router = await loadRouter(module,chain,co);
const totals = [0n,4294967295n,8589934590n,8589934591n];
let calls = 0;
for (let i=0;i<20;i++) for (let s=0;s<4;s++) for (let t=0;t<4;t++) {
  for (const stall of [true,false]) for (const distanceOnly of [true,false]) {
    const r = router.route(s,t,{ stall,distanceOnly });
    calls++;
    assert.equal(r.status,s<=t?1:2);
    assert.equal(r.distance,s<=t?totals[t]-totals[s]:0xffffffffffffffffn);
    assert.deepEqual([...r.nodes],distanceOnly || s>t ? [] : Array.from({length:t-s+1},(_,k)=>s+k));
    assert.deepEqual([...r.edges],distanceOnly || s>t ? [] : Array.from({length:t-s},(_,k)=>s+k));
  }
}
assert.equal(router.route(4,0).status,3);
assert.equal(router.route(0,3).distance,8589934591n);
router.close();
router.close();
assert.throws(()=>router.route(0,1),/closed/);
console.log("Packed Wasm:",Object.keys(gold).length,"files,",flips,"byte flips,",cuts,"truncations,",calls,"stable-page queries");
