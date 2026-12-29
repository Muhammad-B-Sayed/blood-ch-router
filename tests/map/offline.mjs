// Playwright drives an unmodified file:// document. Node never loads the router.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {closeSync, openSync, readFileSync, readSync, statSync} from "node:fs";
import {createRequire} from "node:module";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {createHash} from "node:crypto";
import {crc32} from "node:zlib";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const file = pathToFileURL(resolve("build/map.html")).href;
const modulePath = "build/ch_kernel.wasm";
const wasm = readFileSync(modulePath);
const spec = readFileSync("docs/PACKED_VERIFICATION.md", "utf8");
const gold = JSON.parse(readFileSync("tests/packed/bytes.json"));
const fixture = name => ({name, mimeType: "application/octet-stream", buffer: Buffer.from(gold[name], "hex")});
const browser = await chromium.launch({executablePath: process.env.CHROMIUM || "/usr/bin/chromium"});
const context = await browser.newContext({offline: true, serviceWorkers: "block",
  viewport: {width: 1272, height: 800}, deviceScaleFactor: 2});
const page = await context.newPage();
const errors = [], requests = [];
page.on("pageerror", error => errors.push(error.message));
page.on("request", req => requests.push(req.url()));
page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
const get = id => page.locator("#" + id);
const click = id => get(id).click();
const shot = name => process.env.MAP_SCREENSHOTS ?
  page.screenshot({path: "build/map-" + name + ".png", scale: "css"}) : undefined;

// Keep the golden arc's two vertices. Either remove its only edge or
// declare a known 100 ms unit. Recreate the bundle identity independently.
function twoNodes(disconnected) {
  const index = fixture("arc.ch01"), coords = fixture("arc.co01");
  if (disconnected) index.buffer = index.buffer.subarray(0,240);
  const data = index.buffer;
  if (disconnected) {
    data.fill(0,16,32);
    data.writeBigUInt64LE(240n,32);
    for (let at = 72; at < 104; at += 8) data.writeBigUInt64LE(240n,at);
    data.fill(0,208);
  } else data.writeUInt32LE(100,172);
  const hash = createHash("sha256").update("CH01DATA").update(data.subarray(12,20))
    .update(data.subarray(8,12)).update(data.subarray(172,176)).update(data.subarray(136,168))
    .update(data.subarray(256,268)).digest();
  hash.copy(data,104);
  hash.copy(coords.buffer,16);
  data.writeUInt32LE(0,168);
  data.writeUInt32LE(crc32(data),168);
  return [index,coords];
}

async function load(files, error) {
  if (await get("viewer").isVisible()) {
    await page.evaluate(() => { window.prior = atlas.router; });
    await click("change");
  }
  await get("files").setInputFiles(files);
  await page.waitForFunction(() => !document.getElementById("files").disabled);
  assert.equal(await get("viewer").isVisible(), !error, await get("loadStatus").innerText());
  if (error) {
    assert.match(await get("loadStatus").innerText(), error);
    assert.ok(await page.evaluate(() => !atlas && !pair && $("result").hidden && !$("cost").textContent &&
      !window.lines.length && !$("mapName").closest("label").classList.contains("ready")));
  }
  assert.ok(await page.evaluate(() => {
    if (!window.prior) return true;
    try { window.prior.route(0,0); return false; }
    catch (e) { return e.message.includes("closed"); }
    finally { delete window.prior; }
  }), "old handle still usable");
}

// Independent packing of the public result. Include status, all four u64
// header words, then the exact node and edge byte strings in native order.
async function compare(region, queries) {
  const native = execFileSync("python3", ["tests/map/native.py", region], {maxBuffer: 8*1024*1024});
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

function projection(coords, width, height) {
  let minLon = Infinity, maxLon = -Infinity, minLat = Infinity, maxLat = -Infinity;
  for (let i = 48; i < coords.length; i += 8) {
    const lon = coords.readInt32LE(i), lat = coords.readInt32LE(i+4);
    minLon = Math.min(lon, minLon); maxLon = Math.max(lon, maxLon);
    minLat = Math.min(lat, minLat); maxLat = Math.max(lat, maxLat);
  }
  const cos = Math.cos((minLat+maxLat)*Math.PI/360000000);
  const scale = Math.min((width-44)/((maxLon-minLon)*cos), (height-44)/(maxLat-minLat));
  const point = id => [
    22 + (coords.readInt32LE(48+id*8)-minLon)*cos*scale + (width-44-(maxLon-minLon)*cos*scale)/2,
    22 + (maxLat-coords.readInt32LE(52+id*8))*scale + (height-44-(maxLat-minLat)*scale)/2,
  ];
  // Pick endpoints whose nearest vertex survives rounding to a CSS pixel.
  const nearest = id => {
    const [x,y] = point(id).map(Math.round);
    if (x > width-80 && y < 170) return false;
    let best = 144, result;
    for (let i = 0; i < (coords.length-48)/8; i++) {
      const [a,b] = point(i);
      const d = (x-a)**2 + (y-b)**2;
      if (d < best) { best = d; result = i; }
    }
    return result === id;
  };
  return {point, nearest};
}

async function regionTest(region) {
  const root = "build/regions/" + region + "/";
  const pairs = readFileSync(root+"final.bin");
  assert.equal(pairs.length, 80000);
  assert.ok(spec.includes(createHash("sha256").update(pairs).digest("hex")));
  const queries = Array.from({length:128}, (_,i) => [pairs.readUInt32LE(8*i), pairs.readUInt32LE(8*i+4)]);
  const coords = readFileSync(root+"roads.co01");
  console.log(region, "CH01", statSync(root+"roads.ch01").size, "CO01", coords.length);
  await load([root+"roads.ch01", root+"roads.co01"]);
  const answers = await compare(region, queries);
  const {width,height,x,y} = await get("route").boundingBox();
  const {point,nearest} = projection(coords, width, height);
  assert.equal(await get("route").evaluate(c => c.width), Math.floor(width*2));
  const native = Buffer.alloc(2*1024*1024);
  const fd = openSync(root+"final.answers","r");
  const read = readSync(fd,native);
  closeSync(fd);
  let at = 0, chosen, reachable;
  for (let i = 0; i < 128; i++) {
    const distance = native.readBigUInt64LE(at), meeting = native.readUInt32LE(at+8);
    const n = native.readUInt32LE(at+12), end = at+16+4*(n+Math.max(0,n-1));
    assert.ok(end <= read);
    const a = Buffer.from(answers[i*4],"base64");
    assert.equal(a.readUInt32LE(),n ? 1 : 2);
    assert.equal(a.readBigUInt64LE(4),distance);
    assert.equal(a.readBigUInt64LE(12),BigInt(meeting));
    assert.equal(a.readBigUInt64LE(20),BigInt(n));
    assert.ok(a.subarray(36).equals(native.subarray(at+16,end)));
    if (region === "directed" && !reachable && n > 80 && queries[i].every(nearest)) {
      reachable = {pair:queries[i],distance};
    }
    if (!chosen && (region === "directed" ? !n : n > 80) && queries[i].every(nearest)) {
      chosen = {pair:queries[i], distance, n, nodes:Array.from({length:n}, (_,j) => native.readUInt32LE(at+16+4*j))};
    }
    at = end;
  }
  assert.ok(chosen, "no clickable native pair");
  const {pair,distance,n,nodes} = chosen;
  const selectNode = async id => {
    const [px,py] = point(id).map(Math.round);
    await page.mouse.click(x+px,y+py);
  };
  await page.mouse.click(x+2,y+2);
  assert.match(await get("hint").innerText(), /No point nearby/);
  await selectNode(pair[0]);
  await selectNode(pair[1]);
  assert.equal(await get("start").innerText(), "Node " + pair[0]);
  assert.equal(await get("end").innerText(), "Node " + pair[1]);
  assert.match(await get("timing").innerText(), /µs mean · [\d,]+ calls, repeated query, warm cache/);
  const drawn = await page.evaluate(() => window.lines);
  assert.equal(drawn.length,n);
  if (n) {
    assert.equal(await get("cost").innerText(), distance.toLocaleString("en-US"));
    assert.equal(await get("unit").innerText(),"DIMACS cost units");
    assert.equal(await get("segments").innerText(), (n-1).toLocaleString("en-US")+" segments");
    for (let i = 0; i < n; i++) {
      const [a,b] = point(nodes[i]);
      assert.ok(Math.hypot(drawn[i][0]-a, drawn[i][1]-b) < 1e-6, "wrong route vertex "+i);
    }
    assert.ok(await page.evaluate(() => window.routeStrokes >= 2));
  } else assert.match(await get("hint").innerText(), /Unreachable/);
  await shot(region);
  console.log(region, "click", pair, "cost", n ? distance.toString() : "unreachable", "drawn", drawn.length);
  await click("reverse");
  assert.equal(await get("start").innerText(), "Node " + pair[1]);
  assert.equal(await get("end").innerText(), "Node " + pair[0]);
  if (n) assert.equal(await get("cost").innerText(), distance.toLocaleString("en-US"));
  await click("plus");
  assert.match(await get("zoom").innerText(), /2\.0×/);
  await page.mouse.move(x+width/2, y+height/2);
  await page.mouse.down();
  await page.mouse.move(x+width/2+40, y+height/2+20, {steps:4});
  await page.mouse.up();
  await page.waitForFunction(() => atlas.cache.left === atlas.left);
  assert.equal(await page.evaluate(() => atlas.left), width/2+40);
  assert.equal(await get("start").innerText(), "Node " + pair[1]);
  await click("reset");
  assert.match(await get("zoom").innerText(), /1\.0×/);
  assert.ok(await get("result").isHidden());
  await selectNode(pair[0]);
  await selectNode(pair[0]);
  assert.equal(await get("cost").innerText(),"0");
  assert.equal(await get("segments").innerText(),"0 segments");
  await click("clear");
  assert.ok(await get("clear").isDisabled());
  if (region === "directed") {
    const [u,v] = reachable.pair;
    await selectNode(u);
    await selectNode(v);
    assert.equal(await get("cost").innerText(), reachable.distance.toLocaleString("en-US"));
    const other = await page.evaluate(([a,b]) => atlas.router.route(b,a).distance.toString(), [u,v]);
    assert.notEqual(other,reachable.distance.toString());
    await click("reverse");
    if (other === "18446744073709551615") assert.match(await get("hint").innerText(),/Unreachable/);
    else assert.equal(await get("cost").innerText(), BigInt(other).toLocaleString("en-US"));
  }
}

try {
  console.log("Chromium", browser.version(), "Playwright", require("playwright/package.json").version, "Node", process.version);
  await page.goto(file);
  await page.evaluate(() => {
    window.lines = [];
    window.routeStrokes = 0;
    for (const method of ["moveTo","lineTo","clearRect","stroke"]) {
      const proto = document.getElementById("route").getContext("2d");
      const original = proto[method];
      proto[method] = function(...args) {
        if (this.canvas.id === "route") {
          if (method === "clearRect") { window.lines = []; window.routeStrokes = 0; }
          else if (method === "stroke") window.routeStrokes++;
          else window.lines.push(args);
        }
        return original.apply(this,args);
      };
    }
  });
  assert.equal(await page.evaluate(() => navigator.onLine), false);
  await shot("picker");
  assert.ok(await get("viewer").isHidden());
  const changed = Buffer.from(wasm);
  changed[changed.length-1] ^= 1;
  await get("engine").setInputFiles({name:"wrong.wasm",mimeType:"application/wasm",buffer:changed});
  await get("loadStatus").filter({hasText:"differs"}).waitFor();
  await get("engine").setInputFiles(modulePath);
  await page.locator("label.ready #wasmName").waitFor();
  await load([fixture("chain.ch01")], /one CH01/);
  for (const label of ["NY","BAY","directed"]) await regionTest(label);
  const chain = () => [fixture("chain.ch01"), fixture("chain.co01")];
  const bad = chain();
  bad[0].buffer[200] ^= 1;
  await load(chain());
  async function activeTrip() {
    const {width,height,x,y} = await get("route").boundingBox();
    const {point} = projection(fixture("chain.co01").buffer,width,height);
    for (const id of [0,3]) {
      const [px,py] = point(id);
      await page.mouse.click(x+px,y+py);
    }
    assert.equal(await get("cost").innerText(),"8,589,934,591");
    assert.equal(await page.evaluate(() => window.lines.length),4);
  }
  await activeTrip();
  await load(bad, /checksum/);
  await get("engine").setInputFiles(modulePath);
  await page.waitForFunction(() => !$("engine").disabled && !!engine);
  assert.equal(await get("loadStatus").innerText(),"The map opens once both steps are complete.");
  await load(chain());
  const wrong = chain();
  wrong[1].buffer[48] ^= 1;
  await activeTrip();
  await load(wrong, /do not match/);
  await load(chain());
  const replay = await compare("chain", [[0,3],[3,0],[1,1],[4,1],[1,4],[4,4],[0,3]]);
  assert.deepEqual(replay.map(s => Buffer.from(s, "base64").readUInt32LE()),
    [1,2,1,3,3,3,1].flatMap(code => Array(4).fill(code)));
  const clock = await page.evaluate(() => {
    const header = new DataView(new ArrayBuffer(32));
    header.setBigUint64(0,9007199254740993n,true);
    const sample = {status:1,distance:0n,edgeCount:0};
    return [readResult(header,0).distance.toString(),measure(() => sample, () => 0).text];
  });
  assert.equal(clock[0],"9007199254740993");
  assert.match(clock[1], /Timer cannot resolve the mean · 65,536 calls.*below timer resolution/);
  await page.setViewportSize({width:390,height:844});
  await page.waitForFunction(() => atlas.w === 390);
  const {x,y,width,height} = await get("route").boundingBox();
  const {point} = projection(fixture("chain.co01").buffer,width,height);
  for (const id of [0,3]) {
    const [px,py] = point(id);
    await page.mouse.click(x+px,y+py);
  }
  assert.equal(await get("cost").innerText(),"8,589,934,591");
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await shot("mobile");
  await click("reverse");
  assert.match(await get("hint").innerText(), /Unreachable/);
  await click("change");
  await click("cancel");
  assert.ok(await get("viewer").isVisible());
  for (const disconnected of [true, false]) {
    const files = twoNodes(disconnected);
    await load(files);
    const {point} = projection(files[1].buffer,width,height);
    for (const id of [0,1]) {
      const [px,py] = point(id);
      await page.mouse.click(x+px,y+py);
    }
    if (disconnected) {
      assert.match(await get("hint").innerText(), /Unreachable/);
      assert.deepEqual(await page.evaluate(() => window.lines), []);
    } else {
      assert.equal(await get("cost").innerText(),"7");
      assert.equal(await get("segments").innerText(),"1 segment · 700 ms travel time");
    }
  }
  await page.reload();
  assert.ok(await get("viewer").isHidden());
  assert.deepEqual(requests,[file,file]);
  assert.deepEqual(errors,[]);
  console.log("Offline reload, invalid loads, directed, invalid IDs, self, ABI BigInt, unresolved timer, mobile and DPR 2 passed.");
  console.log("External requests 0, skipped checks 0");
} finally {
  await browser.close();
}
const group = readFileSync("/proc/self/cgroup","utf8").trim().split("::")[1];
console.log("Peak bytes for entire test scope", readFileSync("/sys/fs/cgroup"+group+"/memory.peak","utf8").trim());
