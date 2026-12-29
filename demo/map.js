const $ = id => document.getElementById(id);
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
const number = value => value.toLocaleString("en-US");
const regions = new Map([
  ["ab26ea03b4584a4c2f84d95084abe9cd00767b4a1bb3d794bae5eb28e38aa77c", "New York"],
  ["5ed1bf4ff06e7c4711ed1b4594afcf496aecd128dff48265d61905b392bf822c", "Bay Area"],
  ["dc6c3862b6cfb769383864058d44f7a89041406fe6da19d187caebe72887146b", "New York · synthetic"],
]);

// Project once in external ID order. Keep screen coordinates in CSS pixels,
// independent of backing resolution, including the snap radius.
function project(coords, n) {
  const data = new DataView(coords, 48);
  const x = new Float64Array(n), y = new Float64Array(n);
  let west = Infinity, east = -Infinity, north = -Infinity, south = Infinity;
  for (let i = 0; i < n; i++) {
    x[i] = data.getInt32(8*i, true);
    y[i] = data.getInt32(8*i+4, true);
    west = Math.min(west, x[i]); east = Math.max(east, x[i]);
    north = Math.max(north, y[i]); south = Math.min(south, y[i]);
  }
  const middle = (north + south) / 2;
  const cosine = Math.cos(middle * Math.PI / 180000000);
  for (let i = 0; i < n; i++) {
    x[i] = (x[i] - (west + east)/2) * cosine;
    y[i] = middle - y[i];
  }
  return {x, y, width: (east-west)*cosine, height: north-south,
    projectPoint: ([lon,lat]) => [(lon-(west+east)/2)*cosine,middle-lat]};
}

function measure(route, now = () => performance.now()) {
  const cold = now();
  const result = route();
  const single = now() - cold;
  if (result.status !== 1 && result.status !== 2) throw new Error("Query failed, status " + result.status);
  let count = 0, elapsed = 0;
  const begin = now();
  while (count < 65536 && elapsed < 20) {
    for (let j = 0; j < 16; j++) {
      const repeated = route();
      if (repeated.status !== result.status || repeated.distance !== result.distance ||
          repeated.edgeCount !== result.edgeCount) throw new Error("Inconsistent repeated route");
    }
    count += 16;
    elapsed = now() - begin;
  }
  const mean = elapsed < 20 ? "Timer cannot resolve the mean" :
    (1000 * elapsed / count).toFixed(2) + " µs mean";
  const warning = single <= 0 ? " Single query below timer resolution." : "";
  return {result, text: mean + " · " + number(count) + " calls, repeated query, warm cache." + warning};
}

const routeCanvas = $("route"), roadCanvas = $("roads");
const road = roadCanvas.getContext("2d"), overlay = routeCanvas.getContext("2d");
let atlas, drag, redraw;

function resize(reset = false) {
  if (!atlas || $("viewer").hidden) return;
  const a = atlas;
  const {width: w, height: h} = routeCanvas.getBoundingClientRect();
  if (!w || !h) return;
  const ratio = Math.min(devicePixelRatio, Math.sqrt(8000000/(w*h)), 8192/w, 8192/h);
  if (!reset && w===a.w && h===a.h && a.ratio===ratio) return;
  a.ratio = ratio;
  for (const canvas of [roadCanvas, routeCanvas]) {
    canvas.width = Math.floor(w*ratio);
    canvas.height = Math.floor(h*ratio);
    canvas.getContext("2d").scale(canvas.width/w, canvas.height/h);
  }
  // Even an integer microdegree can project to less than one. Ignore
  // an axis only when all vertices share that coordinate.
  const fit = a.width || a.height ? Math.min(
    a.width ? (w-44)/a.width : Infinity,
    a.height ? (h-44)/a.height : Infinity,
  ) : 1;
  const scale = Math.max(fit, .00000001) * (reset ? 1 : a.zoom);
  a.left = w/2 + (reset ? 0 : (a.left - a.w/2) * scale / a.scale);
  a.top = h/2 + (reset ? 0 : (a.top - a.h/2) * scale / a.scale);
  Object.assign(a, {w, h, scale, zoom: reset ? 1 : a.zoom});
  drawRoads();
}

function drawRoads() {
  clearTimeout(redraw);
  if (!atlas) return;
  const {x, y, rows, left, top, scale, w, h, zoom} = atlas;
  roadCanvas.style.transform = "";
  atlas.cache = {left, top, scale};
  road.clearRect(0, 0, w, h);
  for (let level = 0; level <= (atlas.classes ? 2 : 0); level++) {
    const ink = ["#77998c", "#396f64", "#174b45"];
    road.strokeStyle = atlas.classes ? ink[level] : "#608980";
    road.lineWidth = Math.min(3.6, .6 + level*.48 + .16 * Math.log2(zoom));
    road.beginPath();
    let count = 0;
    for (let i = 0; i < rows.length; i += 3) {
      if (atlas.classes && atlas.classes[i/3] !== level) continue;
      const u = rows[i], v = rows[i+1];
      const ax = x[u]*scale+left, bx = x[v]*scale+left;
      if (Math.max(ax,bx) < -2 || Math.min(ax,bx) > w+2) continue;
      const ay = y[u]*scale+top, by = y[v]*scale+top;
      if (Math.max(ay,by) < -2 || Math.min(ay,by) > h+2) continue;
      road.moveTo(ax, ay);
      road.lineTo(bx, by);
      if (++count % 4096 === 0) { road.stroke(); road.beginPath(); }
    }
    road.stroke();
  }
  if (atlas.toronto) drawPlaceNames();
  // Isolated vertices and tiny fixtures still need a visible selection target.
  if (x.length < 1024) {
    road.fillStyle = road.strokeStyle;
    for (let i = 0; i < x.length; i++) {
      road.beginPath();
      road.arc(x[i]*scale+left, y[i]*scale+top, 3, 0, Math.PI*2);
      road.fill();
    }
  }
  drawTrip();
}

function drawPlaceNames() {
  const {scale,left,top,zoom,w,h,projectPoint} = atlas;
  const main = ["Toronto","Scarborough","Etobicoke","North York","Mississauga","Markham","Vaughan"];
  const placed = [];
  road.save();
  road.textAlign = "center";
  road.textBaseline = "middle";
  road.lineJoin = "round";
  road.lineWidth = 4;
  road.strokeStyle = "#fffef9ef";
  road.fillStyle = "#224e46";
  for (const name of new Set([...main,...Object.keys(kernel.places)])) {
    const major = main.includes(name);
    if (!kernel.places[name] || (!major && zoom < 2.4) || (major && zoom > 9)) continue;
    const [x,y] = projectPoint(kernel.places[name]);
    const u = x*scale+left, v = y*scale+top;
    road.font = major ? "650 13px system-ui" : "550 12px system-ui";
    const pad = road.measureText(name).width/2+7;
    if (u<pad || u>w-pad || v<15 || v>h-30 || (u>w-80-pad && v<175)) continue;
    if (placed.some(([a,b,r]) => Math.abs(a-u)<r+pad && Math.abs(b-v)<24)) continue;
    road.strokeText(name,u,v);
    road.fillText(name,u,v);
    placed.push([u,v,pad]);
  }
  road.restore();
}

function drawTrip() {
  const {x, y, nodes, start, end, left, top, scale, w, h, zoom} = atlas;
  $("zoom").textContent = "N ↑  ·  " + zoom.toFixed(1) + "×";
  overlay.clearRect(0, 0, w, h);
  const px = id => x[id]*scale + left, py = id => y[id]*scale + top;
  if (nodes?.length) {
    overlay.beginPath();
    overlay.moveTo(px(nodes[0]), py(nodes[0]));
    for (let i = 1; i < nodes.length; i++) overlay.lineTo(px(nodes[i]), py(nodes[i]));
    overlay.lineJoin = overlay.lineCap = "round";
    overlay.lineWidth = 8;
    overlay.strokeStyle = "#fffef9";
    overlay.stroke();
    overlay.lineWidth = 4.5;
    overlay.strokeStyle = "#ed5326";
    overlay.stroke();
  }
  function marker(id, label, fill) {
    overlay.beginPath();
    overlay.arc(px(id), py(id), 12, 0, Math.PI*2);
    overlay.lineWidth = 3;
    overlay.strokeStyle = "#fffef9";
    overlay.stroke();
    overlay.fillStyle = fill;
    overlay.fill();
    overlay.fillStyle = "#fff";
    overlay.font = "bold 12px system-ui";
    overlay.textAlign = "center";
    overlay.textBaseline = "middle";
    overlay.fillText(label, px(id), py(id));
  }
  if (start != null) marker(start, "A", "#114940");
  if (end != null && start !== end) marker(end, "B", "#bb3f17");
}

function move(dx, dy, factor = 1, cx = atlas.w/2, cy = atlas.h/2) {
  const a = atlas;
  const next = Math.max(1, Math.min(512, a.zoom*factor));
  const ratio = next / a.zoom;
  a.zoom = next;
  a.scale *= ratio;
  a.left = cx + (a.left-cx)*ratio + dx;
  a.top = cy + (a.top-cy)*ratio + dy;
  // Transform cached pixels during the gesture. Redraw clipped segments
  // at full resolution once the mouse or wheel comes to rest.
  const k = a.scale / a.cache.scale;
  roadCanvas.style.transform = "matrix(" + [k,0,0,k,a.left-k*a.cache.left,a.top-k*a.cache.top] + ")";
  clearTimeout(redraw);
  redraw = setTimeout(drawRoads, 110);
  drawTrip();
}

function hint(text, alert = false) {
  $("hint").textContent = text;
  $("hint").classList.toggle("alert", alert);
}

function duration(ms) {
  const s = (ms + 500n) / 1000n;
  if (s === 0n) return ms ? "<1 s" : "0 s";
  return (s >= 60n ? number(s / 60n) + " min " : "") + number(s % 60n) + " s";
}

function trip(start, end) {
  const a = atlas;
  Object.assign(a, {start, end, nodes: undefined});
  $("start").textContent = start == null ? "Select a start" : "Node " + start;
  $("end").textContent = end == null ? "Select a destination" : "Node " + end;
  $("clear").disabled = start == null;
  $("reverse").disabled = end == null;
  $("result").hidden = end == null;
  $("example").hidden = !a.toronto || start != null;
  if (end == null) {
    hint(start == null ? "Click near a road to start. Drag to pan, scroll to zoom." : "Choose a second point on the map.");
  } else {
    try {
      const {result, text} = measure(() => a.router.route(start, end));
      const found = result.status === 1;
      a.nodes = result.nodes;
      $("total").hidden = !found;
      $("cost").textContent = !found ? "" : a.osm ? duration(result.distance) : number(result.distance);
      $("unit").textContent = a.osm ? "estimated drive" : a.dimacs ? "DIMACS cost units" : "cost units";
      $("segments").textContent = found ? number(result.edgeCount) +
        (result.edgeCount === 1 ? " segment" : " segments") +
        (a.unit ? " · " + number(result.distance * BigInt(a.unit)) + " ms travel time" : "") : "";
      $("timing").textContent = text;
      const example = a.toronto && [start,end].every(id => kernel.example.nodes.includes(id)) && start !== end;
      const info = example ? (start === kernel.example.nodes[0] ?
        kernel.example.street + " runs one way here. Reverse the trip to see the detour." :
        "The one-way street forces a different route back.") : "";
      hint(found ? info : "Unreachable. No route connects these points in this direction.", !found);
    } catch (error) {
      fail(error);
      return;
    }
  }
  drawTrip();
}

// Fit both directions so swapping the endpoints keeps the whole detour visible.
$("example").onclick = () => {
  const a = atlas;
  if (!a?.toronto) return;
  try {
    const [u,v] = kernel.example.nodes;
    const paths = [a.router.route(u,v), a.router.route(v,u)];
    let x0=Infinity, x1=-Infinity, y0=Infinity, y1=-Infinity;
    for (const path of paths) {
      if (path.status !== 1) throw new Error("One-way example unavailable");
      for (const id of path.nodes) {
        x0=Math.min(x0,a.x[id]); x1=Math.max(x1,a.x[id]);
        y0=Math.min(y0,a.y[id]); y1=Math.max(y1,a.y[id]);
      }
    }
    const base = a.scale/a.zoom;
    const fit = Math.min((a.w-150)/Math.max(x1-x0,1),(a.h-100)/Math.max(y1-y0,1));
    a.zoom = Math.min(512,Math.max(1,fit/base));
    a.scale = base*a.zoom;
    a.left = (a.w-(x0+x1)*a.scale)/2;
    a.top = (a.h-(y0+y1)*a.scale)/2;
    drawRoads();
    trip(u,v);
  } catch (error) { fail(error); }
};

function select(mx, my) {
  const {x, y, scale, left, top, start, end} = atlas;
  let best = 12 ** 2, id;
  for (let i = 0; i < x.length; i++) {
    const dx = x[i]*scale + left - mx, dy = y[i]*scale + top - my;
    const d = dx*dx + dy*dy;
    if (d < best) { best = d; id = i; }
  }
  if (id == null) return hint("No point nearby. Click closer to a road or zoom in.", true);
  if (start == null || end != null) trip(id);
  else trip(start, id);
}

routeCanvas.onpointerdown = e => {
  if (!atlas || !e.isPrimary || e.button !== 0) return;
  routeCanvas.setPointerCapture(e.pointerId);
  drag = {id: e.pointerId, x: e.clientX, y: e.clientY};
};
routeCanvas.onpointermove = e => {
  if (drag?.id !== e.pointerId) return;
  const dx = e.clientX-drag.x, dy = e.clientY-drag.y;
  if (!drag.moved && dx*dx+dy*dy <= 16) return;
  routeCanvas.classList.add("dragging");
  move(dx,dy);
  drag = {id: e.pointerId, x: e.clientX, y: e.clientY, moved: true};
};
routeCanvas.onpointerup = e => {
  if (drag?.id !== e.pointerId) return;
  const click = !drag.moved;
  drag = null;
  routeCanvas.classList.remove("dragging");
  if (click) select(e.offsetX, e.offsetY);
};
routeCanvas.onlostpointercapture = e => {
  if (drag?.id === e.pointerId) {
    drag = null;
    routeCanvas.classList.remove("dragging");
  }
};
routeCanvas.addEventListener("wheel", e => {
  e.preventDefault();
  const delta = e.deltaY * (e.deltaMode ? 16 : 1);
  move(0, 0, Math.exp(Math.max(-1, Math.min(1, -delta*.002))), e.offsetX, e.offsetY);
}, {passive: false});
routeCanvas.onkeydown = e => {
  const args = {ArrowLeft: [55,0], ArrowRight: [-55,0], ArrowUp: [0,55], ArrowDown: [0,-55],
    "+": [0,0,2], "=": [0,0,2], "-": [0,0,.5]}[e.key];
  if (args) { e.preventDefault(); move(...args); }
};
$("plus").onclick = () => move(0, 0, 2);
$("minus").onclick = () => move(0, 0, .5);
$("reset").onclick = () => { trip(); resize(true); };
$("clear").onclick = () => trip();
$("reverse").onclick = () => trip(atlas.end, atlas.start);
new ResizeObserver(() => resize()).observe($("viewport"));

function dispose() {
  clearTimeout(redraw);
  drag = null;
  routeCanvas.classList.remove("dragging");
  const old = atlas;
  atlas = undefined;
  if (old) {
    old.router.close();
    overlay.clearRect(0, 0, routeCanvas.width, routeCanvas.height);
    roadCanvas.width = routeCanvas.width = 1;
  }
  $("result").hidden = $("credit").hidden = $("example").hidden = true;
  for (const id of ["cost", "timing", "segments", "start", "end"]) $(id).textContent = "";
}
function picker(open) {
  if (!open && $("loading")) $("loading").hidden = true;
  for (const button of document.querySelectorAll("[data-region]")) {
    button.setAttribute("aria-pressed", String(!open && button.dataset.region === atlas?.region));
  }
  $("viewer").hidden = $("change").hidden = $("zoom").hidden = open;
  $("welcome").hidden = !open;
  $("cancel").hidden = !atlas;
}
function fail(error) {
  dispose();
  pair = null;
  setChoice("mapName", "Select .ch01 and .co01 together", false);
  picker(true);
  const messages = {
    26: "The routing workspace is too large.",
    27: "The CH01 checksum failed. Choose an undamaged index.",
    28: "The dataset or coordinates do not match. Choose files from the same build.",
    29: "The CO01 coordinates are invalid.",
  };
  const code = error.message.match(/validation failed \((\d+)\)/)?.[1];
  $("loadStatus").textContent = messages[code] || "Could not open this map. " + error.message;
  $("loadStatus").className = "error";
}
let engine, pair;
const regionCache = new Map();
function cacheSize() {
  let total = 0;
  for (const data of regionCache.values()) total += data.byteLength;
  return total;
}
function setChoice(id, text, ready) {
  $(id).textContent = text;
  $(id).closest("label").classList.toggle("ready", ready);
}
async function verifyModule(data) {
  if (data.byteLength !== kernel.size ||
      hex(new Uint8Array(await crypto.subtle.digest("SHA-256", data))) !== kernel.hash)
    throw new Error("The Wasm module differs from this build. Choose the matching file.");
  return data;
}

async function choose(e) {
  const files = Array.from(e.target.files);
  e.target.value = "";
  if (!files.length) return;
  dispose();
  picker(true);
  $("loadStatus").className = "";
  $("loadStatus").textContent = "The map opens once both steps are complete.";
  try {
    if (e.target.id === "engine") {
      engine = null;
      setChoice("wasmName", "ch_kernel.wasm", false);
      if (files[0].size !== kernel.size) throw new Error("Select the Wasm module used to build this page.");
      const data = await files[0].arrayBuffer();
      engine = await verifyModule(data);
      setChoice("wasmName", files[0].name, true);
    } else {
      pair = null;
      setChoice("mapName", "Select .ch01 and .co01 together", false);
      const index = files.find(f => /\.ch01$/i.test(f.name));
      const coords = files.find(f => /\.co01$/i.test(f.name));
      if (files.length !== 2 || !index || !coords || coords.size < 48)
        throw new Error("Choose one CH01 and one CO01 together.");
      pair = {index, coords};
      setChoice("mapName", index.name + " · " + coords.name, true);
    }
    if (!engine || !pair) return;
    $("loadStatus").textContent = "Checking the index and coordinates…";
    await openMap(pair);
  } catch (error) {
    fail(error);
  }
}
async function openMap({index, coords, classes, region, expected, signal}) {
  const hosted = index instanceof ArrayBuffer;
  const fileSize = hosted ? index.byteLength : index.size;
  const coordSize = hosted ? coords.byteLength : coords.size;
  const header = hosted ? index.slice(0,192) : await index.slice(0,192).arrayBuffer();
  const meta = new DataView(header);
  // Keep the two display canvases separate from the router's memory limit.
  // Reserve projected coordinates, the original edge copy and initial Wasm
  // memory before reading either large input. The host checks again at load.
  const {n, peak} = planMemory(header, fileSize, coordSize, 16*1024*1024);
  const m = meta.getUint32(16, true);
  const available = 384*1024*1024 - 16*n - 12*m - (classes?.byteLength || 0);
  // Retain verified parts until they would crowd out the next router.
  if (peak + cacheSize() > available) regionCache.clear();
  const budget = available - cacheSize();
  if (budget <= 0) throw new RangeError("router memory budget exceeded");
  if (!n) throw new Error("This map has no vertices.");
  planMemory(header, fileSize, coordSize, 16*1024*1024, budget);
  const bytes = hosted ? index : await index.arrayBuffer();
  const points = hosted ? coords : await coords.arrayBuffer();
  const reread = new Uint8Array(bytes);
  if (bytes.byteLength !== fileSize || points.byteLength !== coordSize ||
      !new Uint8Array(header).every((v, i) => v === reread[i]))
    throw new Error("A selected file changed during loading.");
  signal?.throwIfAborted();
  const id = hex(new Uint8Array(header,104,32));
  const toronto = id === kernel.toronto;
  if (expected && id !== expected) throw new Error("The selected region and index differ.");
  if (classes && (!toronto || classes.byteLength !== m)) throw new Error("Invalid road classes");
  const router = await loadRouter(engine, bytes, points, {budget});
  if (signal?.aborted) { router.close(); signal.throwIfAborted(); }
  const osm = toronto || !!kernel.offlineCities[id];
  atlas = {router, toronto, osm, region, classes};
  const table = new DataView(bytes, Number(meta.getBigUint64(88, true)), m*12);
  const rows = new Uint32Array(m*3);
  for (let i = 0; i < rows.length; i++) rows[i] = table.getUint32(i*4, true);
  Object.assign(atlas, project(points, n), {rows, unit: meta.getUint32(172, true)});
  const name = regions.get(id);
  atlas.dimacs = !!name;
  $("region").textContent = toronto ? "Toronto" : kernel.offlineCities[id] || name || "Local map";
  $("kind").textContent = toronto ? "GREATER TORONTO AREA" : osm ? "OPENSTREETMAP" : name ? "DIMACS ROAD NETWORK" : "CH01 ROAD NETWORK";
  $("credit").hidden = !osm;
  $("limits").textContent = osm ?
    "Typical daytime estimate with road type, urban congestion and intersection delays. No live traffic or turn restrictions." :
    "Historical data may omit roads and bridges. No live traffic or turn restrictions.";
  $("stats").textContent = number(n) + " nodes · " + number(m) + " directed edges";
  $("size").textContent = "WASM · " + number(engine.byteLength) + " bytes";
  picker(false);
  resize(true);
  trip();
}

for (const input of [$("engine"), $("files")]) {
  input.onchange = async e => {
    $("engine").disabled = $("files").disabled = true;
    const buttons = document.querySelectorAll("[data-region]");
    for (const b of buttons) b.disabled = true;
    try { await choose(e); }
    finally {
      $("engine").disabled = $("files").disabled = false;
      for (const b of buttons) b.disabled = false;
    }
  };
}
$("change").onclick = () => {
  pair = null;
  setChoice("mapName", "Select .ch01 and .co01 together", false);
  $("loadStatus").className = "";
  $("loadStatus").textContent = "Choose another pair to replace the current map.";
  picker(true);
};
$("cancel").onclick = () => { picker(false); resize(); };
addEventListener("pagehide", e => { if (!e.persisted) dispose(); });
