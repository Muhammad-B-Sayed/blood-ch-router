// Serve only generated assets on loopback. A subdirectory and no-store
// responses catch root-relative URLs and distinguish page caching from HTTP.
import assert from "node:assert/strict";
import {createReadStream, readFileSync, readdirSync, statSync} from "node:fs";
import {createServer} from "node:http";
import {createRequire} from "node:module";
import {compare} from "./parity.mjs";

const {chromium} = createRequire(import.meta.url)("playwright");
const root = "build/web-demo/";
const names = readdirSync(root);
const kernelName = names.find(n=>/^ch_kernel-[a-f0-9]{16}\.wasm$/.test(n));
assert.ok(kernelName);
const sizes = names.map(name => statSync(root+name).size);
assert.ok(Math.max(...sizes) <= 24*1024*1024);
const counts = new Map();
const server = createServer((request,response) => {
  const pathname = new URL(request.url,"http://localhost").pathname;
  const name = pathname === "/atlas/" ? "index.html" : pathname.slice(7);
  if (!pathname.startsWith("/atlas/") || !names.includes(name)) {
    response.writeHead(404).end();
    return;
  }
  counts.set(name,(counts.get(name) || 0)+1);
  const type = name.endsWith(".html") ? "text/html; charset=utf-8" :
    name.endsWith(".wasm") ? "application/wasm" : "application/octet-stream";
  response.writeHead(200,{"content-type":type,"content-length":statSync(root+name).size,
    "cache-control":"no-store","x-content-type-options":"nosniff"});
  createReadStream(root+name).pipe(response);
});
await new Promise(resolve => server.listen(0,"127.0.0.1",resolve));
const url = "http://127.0.0.1:"+server.address().port+"/atlas/";
const source = JSON.parse(readFileSync("data/toronto/source.json"));
const toronto = JSON.parse(readFileSync("data/toronto/verification.json"));
const options = {executablePath:process.env.CHROMIUM || "/usr/bin/chromium"};
const errors=[];
let browser;

async function session(mobile) {
  const context = await browser.newContext({serviceWorkers:"block", deviceScaleFactor:mobile ? 2 : 1,
    hasTouch:mobile, isMobile:mobile, viewport:mobile ? {width:390,height:844} : {width:1366,height:830}});
  const page = await context.newPage();
  await context.route("**/*", route => {
    if (route.request().url().startsWith(url)) return route.continue();
    errors.push("off-site request: "+route.request().url());
    return route.abort();
  });
  page.on("pageerror",e=>errors.push(e.message));
  page.on("console",m=>{ if (m.type()==="error") errors.push(m.text()); });
  page.on("response",r=>{ if (!r.ok()) errors.push(r.status()+" "+r.url()); });
  page.on("requestfailed",r=>{
    if (!r.failure()?.errorText.includes("ERR_ABORTED")) errors.push(r.failure()?.errorText);
  });
  await page.addInitScript(() => {
    window.vertices = [];
    window.aborts = 0;
    const originalFetch = window.fetch;
    window.fetch = (path,options) => {
      options.signal.addEventListener("abort",()=>window.aborts++,{once:true});
      return originalFetch(path,options);
    };
    const proto=CanvasRenderingContext2D.prototype;
    for (const op of ["moveTo","lineTo","clearRect"]) {
      const original=proto[op];
      proto[op]=function(...values) {
        if (this.canvas.id==="route") {
          if (op==="clearRect") window.vertices=[];
          else window.vertices.push(values);
        }
        return original.apply(this,values);
      };
    }
  });
  return {page,context};
}

async function ready(page,key) {
  await page.waitForFunction(key => (!$("viewer").hidden && $("loading").hidden &&
    atlas?.region===key) || !$("retry").hidden,key,{timeout:60000});
  assert.ok(await page.locator("#retry").isHidden(), await page.locator("#phase").innerText());
  assert.equal(await page.locator("[aria-pressed=true]").getAttribute("data-region"),key);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
}

async function pick(page,key) {
  await page.evaluate(()=>window.prior=atlas.router);
  await page.locator('[data-region="'+key+'"]').click();
  await ready(page,key);
  assert.ok(await page.evaluate(()=>{
    try {window.prior.route(0,0);return false;} catch(e) {return e.message.includes("closed");}
    finally {delete window.prior;}
  }));
}

async function checkDrawing(page,region,source,target,record) {
  const expected=Buffer.from(record,"base64");
  const count=Number(expected.readBigUInt64LE(20));
  const nativeNodes=Array.from({length:count},(_,i)=>expected.readUInt32LE(36+i*4));
  const result=await page.evaluate(() => {
    const {nodes,x,y,scale,left,top,start,end}=atlas;
    return {start,end,ids:Array.from(nodes),cost:$("cost").textContent,info:$("segments").textContent,
      exact:window.vertices.length===nodes.length && window.vertices.every(([a,b],i)=>
        Math.abs(a-(x[nodes[i]]*scale+left))<1e-6 && Math.abs(b-(y[nodes[i]]*scale+top))<1e-6)};
  });
  assert.ok(result.exact && count>1);
  assert.deepEqual([result.start,result.end],[source,target]);
  assert.deepEqual(result.ids,nativeNodes);
  const cost=expected.readBigUInt64LE(4).toLocaleString("en-US");
  if (region==="TO") assert.ok(result.info.endsWith(cost+" ms travel time"));
  else assert.equal(result.cost,cost);
  return result;
}

async function device(mobile) {
  const {page,context}=await session(mobile);
  const click=selector => mobile ? page.locator(selector).tap() : page.locator(selector).click();
  const shot=name=>process.env.MAP_SCREENSHOTS ?
    page.screenshot({path:"build/web-"+name+(mobile?"-mobile":"")+".png",scale:"css"}) : undefined;
  const initial=new Map(counts);
  await page.goto(url);
  await ready(page,"TO");
  assert.equal(await page.locator("#region").innerText(),"Toronto");
  assert.ok(await page.locator("#credit").isVisible());
  assert.match(await page.locator("#credit").innerText(),/OpenStreetMap contributors/);
  assert.ok(names.filter(f=>f.startsWith("NY-") || f.startsWith("BAY-")).every(f=>counts.get(f)===initial.get(f)));
  await shot("Toronto");
  const pairs=readFileSync("build/regions/TO/final.bin");
  const queries=Array.from({length:128},(_,i)=>[pairs.readUInt32LE(8*i),pairs.readUInt32LE(8*i+4)]);
  const records=await compare(page,"TO",queries);
  assert.deepEqual(queries[0],source.example.nodes);
  await click("#example");
  const [a,b]=queries[0];
  const forward=await checkDrawing(page,"TO",a,b,records[0]);
  await shot("forward");
  await click("#reverse");
  const backward=await checkDrawing(page,"TO",b,a,records[4]);
  assert.notEqual(forward.info,backward.info);
  assert.notDeepEqual(forward.ids,backward.ids.reverse());
  assert.ok(toronto.example[0].ms<toronto.example[1].ms);
  await shot("reverse");
  await click("#clear");
  // Select the same downtown pair with actual pointer events at the fitted zoom.
  const xy=await page.evaluate(ids=>{
    const {x,y,scale,left,top}=atlas;
    const rect=$("route").getBoundingClientRect();
    return ids.map(i=>[rect.x+x[i]*scale+left,rect.y+y[i]*scale+top]);
  },[a,b]);
  for (const [x,y] of xy) {
    if (mobile) await page.touchscreen.tap(x,y); else await page.mouse.click(x,y);
  }
  await checkDrawing(page,"TO",a,b,records[0]);
  for (const key of ["NY","BAY"]) {
    await pick(page,key);
    assert.ok(await page.locator("#credit").isHidden());
    assert.match(await page.locator("#kind").innerText(),/DIMACS/);
    const rect=await page.locator("#route").boundingBox();
    // Snap near occupied points at opposite sides of the network, clear of controls.
    const points=await page.evaluate(()=>{
      const {x,y,scale,left,top,w,h}=atlas;
      const pts=[];
      for (const part of [.35,.65]) {
        let best=Infinity;
        let point;
        for (let i=0;i<x.length;i++) {
          const a=x[i]*scale+left,b=y[i]*scale+top;
          const d=(a-w*part)**2+(b-h*.5)**2;
          if (d<best) {best=d;point=[a,b];}
        }
        pts.push(point);
      }
      return pts;
    });
    for(const [x,y] of points) {
      if(mobile) await page.touchscreen.tap(rect.x+x,rect.y+y);
      else await page.mouse.click(rect.x+x,rect.y+y);
    }
    const [s,t]=await page.evaluate(()=>[atlas.start,atlas.end]);
    assert.ok(s!=null && t!=null && s!==t);
    const replay=await compare(page,key,[[s,t],[t,s]]);
    await checkDrawing(page,key,s,t,replay[0]);
    await click("#reverse");
    await checkDrawing(page,key,t,s,replay[4]);
  }
  const before=new Map(counts);
  for (const key of ["TO","NY","BAY","TO"]) await pick(page,key);
  assert.deepEqual(counts,before);
  assert.equal(counts.get(kernelName),(initial.get(kernelName) || 0)+1);
  assert.ok(await page.evaluate(()=>window.aborts===0));
  await click("#change");
  await click("#cancel");
  await ready(page,"TO");
  await click("#change");
  await page.locator("#files").setInputFiles(["build/regions/NY/roads.ch01","build/regions/NY/roads.co01"]);
  await page.waitForFunction(()=>!$("viewer").hidden && $("region").textContent==="New York");
  await pick(page,"TO");
  await context.close();
  console.log(mobile?"Mobile":"Desktop","auto-load, clicks, reversal, switches and cached returns passed");
}

async function recovery() {
  const {page,context}=await session(false);
  let corrupt=true;
  await page.route("**/TO-roads-0-*.bin",async route=>{
    if (!corrupt) return route.continue();
    const body=readFileSync(root+new URL(route.request().url()).pathname.split("/").at(-1));
    body[17]^=1;
    await route.fulfill({status:200,body});
  });
  await page.goto(url);
  await page.locator("#retry").waitFor();
  assert.match(await page.locator("#phase").innerText(),/verification failed/);
  assert.ok(await page.evaluate(()=>!atlas && $("viewer").hidden));
  await page.locator("#local").click();
  await page.locator("#files").setInputFiles(["build/regions/TO/roads.ch01","build/regions/TO/roads.co01"]);
  await page.waitForFunction(()=>!$("viewer").hidden && $("region").textContent==="Toronto");
  await page.locator('[data-region="TO"]').click();
  await page.locator("#retry").waitFor();
  corrupt=false;
  await page.locator("#retry").click();
  await ready(page,"TO");
  assert.ok(await page.evaluate(async()=>{
    const part=catalog.TO.files.index[0];
    try {await unpack([{...part,length:part.length-1}],new AbortController().signal);return false;}
    catch (e) {return e.message.includes("size");}
  }));
  let release;
  const blocked=new Promise(resolve=>release=resolve);
  await page.route("**/NY-roads-0-*.bin",async route=>{
    await blocked;
    await route.continue().catch(()=>{});
  });
  const started=page.waitForRequest("**/NY-roads-0-*.bin");
  await page.evaluate(()=>window.aborts=0);
  await page.locator('[data-region="NY"]').click();
  await started;
  await page.locator('[data-region="NY"]').click();
  assert.equal(await page.evaluate(()=>window.aborts),0);
  await page.locator('[data-region="BAY"]').click();
  release();
  await ready(page,"BAY");
  assert.ok(await page.evaluate(()=>window.aborts>0));
  // Hold a completed instantiation until another region supersedes it.
  await page.evaluate(()=>{
    const original=loadRouter;
    loadRouter=async (...params)=>{
      loadRouter=original;
      window.retired=await original(...params);
      await new Promise(resolve=>window.resumeOpen=resolve);
      return window.retired;
    };
  });
  await page.locator('[data-region="TO"]').click();
  await page.waitForFunction(()=>!!window.resumeOpen);
  await page.locator('[data-region="BAY"]').click();
  await page.evaluate(()=>window.resumeOpen());
  await ready(page,"BAY");
  assert.ok(await page.evaluate(()=>{
    try {window.retired.route(0,0);return false;}
    catch (error) {return error.message.includes("closed");}
  }));
  await context.close();
  console.log("Bad download, retry, size bound and mid-load cancellation passed");
}

try {
  browser=await chromium.launch(options);
  console.log("Chromium",browser.version(),"max asset bytes",Math.max(...sizes));
  for (const asset of ["NOTICE.txt","toronto-data.zip"]) {
    const response=await fetch(url+asset);
    assert.equal(response.status,200);
    assert.deepEqual(Buffer.from(await response.arrayBuffer()),readFileSync(root+asset));
  }
  await device(false);
  await device(true);
  await recovery();
  assert.deepEqual(errors,[]);
  console.log("No console errors, HTTP errors or external requests");
} finally {
  await browser?.close();
  server.closeAllConnections();
  server.close();
}
