import { readFileSync,writeFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
import assert from 'node:assert/strict';
import { loadRouter } from '../demo/router.mjs';

const [root, engine, output, mode] = process.argv.slice(2);
const timed=mode==="bench";
const clock=process.hrtime.bigint;
const wasm=readFileSync(process.env.ROUTER_WASM);
const input=readFileSync(root+"/roads.ch01");
let start=clock();
const module = await WebAssembly.compile(wasm);
if(timed)console.log("stage compile",Number(clock()-start));
const api=await loadRouter(module,input,undefined,timed ? {clock, onLoad(stages){
  for (const [name,value] of Object.entries(stages)) console.log("stage",name,Number(value));
}} : {});
if(timed){
  // Approximation of boundary cost only. Do not subtract it from a query.
  const probe = new WebAssembly.Instance(module,{}).exports;
  probe.__wasm_call_ctors?.();
  const begin = clock();
  let total = 0;
  for (let i=0; i<10000; i++) total+=probe.ch_layout_ok();
  assert.equal(total,10000);
  console.log("stage layout-call",Number((clock()-begin)/10000n));
}
const graph=readFileSync(root+"/graph.bin");
const count=graph.readUInt32LE(4);
const first=new Uint32Array(api.n+1);
for(let i=0;i<count;i++)first[graph.readUInt32LE(8+i*12)+1]++;
for(let i=1;i<first.length;i++)first[i]+=first[i-1];
function verify(a,s,t){
  if(a.status===2){assert.equal(a.nodeCount,0);return;}
  assert.equal(a.status,1);
  assert.equal(a.nodes[0],s);
  assert.equal(a.nodes.at(-1),t);
  assert.equal(a.edges.length+1,a.nodeCount);
  let cost=0n;
  for(let i=0;i<a.edges.length;i++){
    const id=a.edges[i],u=a.nodes[i];
    assert.ok(id>=first[u] && id<first[u+1]);
    assert.equal(graph.readUInt32LE(12+12*id),a.nodes[i+1]);
    cost+=BigInt(graph.readUInt32LE(16+12*id));
  }
  assert.equal(cost,a.distance);
}

console.log("ready",input.readUInt32LE(20));
let sink=0;
for await(const line of createInterface({input:process.stdin})){
  if(line==="quit")break;
  const [task,group,kind]=line.split(" ");
  if (task==="clock") {
    const deltas=Array.from({length:1024},()=>{const t=clock(); return Number(clock()-t)});
    console.log("clock", deltas.sort((a,b)=>a-b)[511]);
    continue;
  }
  const options={stall:!engine.endsWith("-off"),distanceOnly:kind==="distance"};
  const data=readFileSync(root+"/"+group+".bin");
  const pairs=new Uint32Array(data.buffer,data.byteOffset,task==="first"?2:data.length/4);
  const stamps=new BigUint64Array(pairs.length/2);
  if(task==="check"){
    for(let i=0;i<pairs.length;i+=2){
      const r=api.route(pairs[i],pairs[i+1],options);
      assert.ok(r.status===1 || r.status===2);
      if(!options.distanceOnly)verify(r,pairs[i],pairs[i+1]);
      stamps[i/2]=r.distance;
    }
    writeFileSync(output+".costs",new Uint8Array(stamps.buffer));
    console.log("checked",stamps.length);
  }else{
    assert.ok(timed);
    const stamp=task==="time" || task==="first";
    const begin=clock();
    for(let i=0;i<pairs.length;i+=2){
      const s=pairs[i],t=pairs[i+1];
      const a=stamp?clock():0n;
      const r=api.route(s,t,options);
      if(stamp)stamps[i/2]=clock()-a;
      sink^=r.meeting^r.nodeCount;
    }
    const elapsed=clock()-begin;
    writeFileSync(output+".times",new Uint8Array(stamps.buffer));
    console.log("done",Number(elapsed),stamps.length);
  }
}
api.close();
console.error("sink",sink);
process.stdin.unref?.();
