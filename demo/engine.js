const $ = (id) => document.getElementById(id);
// Only the active region owns a live Wasm instance. Cache compressed, verified
// parts by content so returning to a region needs no second download.
const regionCache = new Map();
const hex = (bytes) => Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
let engine;
async function bounded(stream, bytes, signal, progress = () => {}) {
  const result = new Uint8Array(bytes);
  const reader = stream.getReader();
  let pos = 0;
  try {
    while (true) {
      signal.throwIfAborted();
      const { value, done } = await reader.read();
      signal.throwIfAborted();
      if (done) break;
      if (pos + value.length > bytes) throw new Error("File exceeds its expected size.");
      result.set(value, pos);
      pos += value.length;
      progress(value.length);
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  if (pos !== bytes) throw new Error("Incomplete file.");
  return result;
}

async function download(part, signal, progress) {
  const response = await fetch(part.url, { signal, redirect: "error", mode: "same-origin" });
  if (!response.ok || !response.body) throw new Error("Download failed. Check your connection.");
  const bytes = await bounded(response.body, part.size, signal, progress);
  if (hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))) !== part.hash)
    throw new Error("File verification failed. Reload to check for a new version.");
  return bytes;
}

async function unpack(parts, signal) {
  const raw = new Uint8Array(parts.reduce((total, part) => total + part.length, 0));
  let offset = 0;
  for (const part of parts) {
    signal.throwIfAborted();
    const bytes = regionCache.get(part.hash);
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    raw.set(await bounded(stream, part.length, signal), offset);
    offset += part.length;
  }
  return raw;
}

// Store a linked list per 0.002-degree cell. The search window covers every
// cell within the snap radius, even on the far side of a cell boundary.
function streetIndex(coords) {
  const points = new DataView(coords.buffer, coords.byteOffset + 48, coords.byteLength - 48);
  const next = new Int32Array(points.byteLength / 8);
  const heads = new Map();
  const cell = (n) => Math.floor(n * 500);
  const key = (x, y) => x * 100000 + y;
  const lon = (i) => points.getInt32(i * 8, true) / 1e6;
  const lat = (i) => points.getInt32(i * 8 + 4, true) / 1e6;
  const point = (i) => [lon(i), lat(i)];
  for (let i = 0; i < next.length; i++) {
    const k = key(cell(lon(i)), cell(lat(i)));
    next[i] = heads.get(k) ?? -1;
    heads.set(k, i);
  }
  function nearest([x, y], excluded) {
    const scale = Math.cos((y * Math.PI) / 180),
      radius = 1200 / 111195;
    let best = radius ** 2,
      id = null;
    const left = cell(x - radius / scale),
      right = cell(x + radius / scale);
    for (let col = left; col <= right; col++) {
      for (let row = cell(y - radius); row <= cell(y + radius); row++) {
        for (let i = heads.get(key(col, row)) ?? -1; i >= 0; i = next[i]) {
          const d = ((x - lon(i)) * scale) ** 2 + (y - lat(i)) ** 2;
          if ((d < best || (d === best && i < id)) && !excluded?.has(i)) {
            id = i;
            best = d;
          }
        }
      }
    }
    return id;
  }
  return { point, nearest };
}

async function openCity(key, signal, onProgress) {
  const { files, size, id } = catalog[key];
  const all = Object.values(files).flat();
  if (!window.isSecureContext || !crypto.subtle) throw new Error("Open this map over HTTPS or localhost.");
  if (!window.DecompressionStream) throw new Error("This browser cannot decompress maps.");
  if (!engine) {
    const bytes = await download(
      { ...kernel, url: "ch_kernel-" + kernel.hash.slice(0, 16) + ".wasm" },
      signal,
    );
    const compiled = await WebAssembly.compile(bytes);
    signal.throwIfAborted();
    engine = compiled;
  }
  const unique = new Map(all.map((p) => [p.hash, p]));
  const missing = [...unique.values()].filter((p) => !regionCache.has(p.hash));
  let loaded = size - missing.reduce((sum, p) => sum + p.size, 0);
  function progress(delta) {
    loaded += delta;
    onProgress(0.05 + (0.77 * loaded) / size);
  }
  progress(0);
  async function fetchNext() {
    while (missing.length) {
      const part = missing.shift();
      const bytes = await download(part, signal, progress);
      signal.throwIfAborted();
      regionCache.set(part.hash, bytes);
    }
  }
  await Promise.all(Array.from({ length: Math.min(3, missing.length) }, fetchNext));
  signal.throwIfAborted();
  const index = await unpack(files.index, signal);
  const coords = await unpack(files.coords, signal);
  signal.throwIfAborted();
  onProgress(0.94);
  await new Promise(requestAnimationFrame);
  signal.throwIfAborted();
  if (hex(index.subarray(104, 136)) !== id || new DataView(index.buffer).getUint32(172, true) !== 1)
    throw new Error("Different map or travel time format.");
  // Include the spatial index and verified bytes in the routing allowance.
  const limit = 384 * 1024 * 1024;
  const plan = planMemory(index, index.byteLength, coords.byteLength, 16 * 1024 * 1024, limit);
  let budget = limit - 32 * plan.n;
  for (const data of regionCache.values()) budget -= data.byteLength;
  for (const [hash, data] of regionCache) {
    if (budget >= plan.peak) break;
    if (unique.has(hash)) continue;
    budget += data.byteLength;
    regionCache.delete(hash);
  }
  if (budget < plan.peak) throw new RangeError("Not enough memory for this city.");
  const router = await loadRouter(engine, index, coords, { budget });
  try {
    signal.throwIfAborted();
    const index = streetIndex(coords);
    // A landmark can sit beside an exit-only loop or a dead end. Resolve its
    // road access once, before the user chooses it as either end of a trip.
    const entrances = new Map();
    const { anchor } = catalog[key];
    for (const [name, , x, y] of cities[key].places) {
      const tried = new Set();
      while (tried.size < 24) {
        const id = index.nearest([x, y], tried);
        if (id === null) break;
        if (
          router.route(anchor, id, { distanceOnly: true }).status === 1 &&
          router.route(id, anchor, { distanceOnly: true }).status === 1
        ) {
          entrances.set(name, id);
          break;
        }
        tried.add(id);
      }
    }
    return { router, region: key, entrances, ...index };
  } catch (err) {
    router.close();
    throw err;
  }
}

// Great-circle distance along the returned geometry, independent of road cost.
function lengthMetres(points) {
  const rad = Math.PI / 180;
  let total = 0;
  for (let i = 1; i < points.length; i++) {
    const [x, y] = points[i - 1],
      [u, v] = points[i];
    const h =
      Math.sin(((v - y) * rad) / 2) ** 2 +
      Math.cos(y * rad) * Math.cos(v * rad) * Math.sin(((u - x) * rad) / 2) ** 2;
    total += 12742017.6 * Math.asin(Math.sqrt(Math.min(1, h)));
  }
  return total;
}

function journey(a, b) {
  const start = performance.now();
  const answer = atlas.router.route(a, b);
  const micros = (performance.now() - start) * 1000;
  if (answer.status === 2) return null;
  if (answer.status !== 1) throw new Error("Could not calculate this trip.");
  const line = Array.from(answer.nodes, atlas.point);
  const metric = atlas.region === "TO";
  const units = lengthMetres(line) / (metric ? 1000 : 1609.344);
  const distance = (units > 0 && units < 0.1 ? "<0.1" : units.toFixed(1)) + (metric ? " km" : " mi");
  const minutes = Math.round(Number(answer.distance) / 60000);
  const time =
    minutes >= 60
      ? Math.floor(minutes / 60) + " hr" + (minutes % 60 ? " " + (minutes % 60) + " min" : "")
      : minutes + " min";
  return { line, answer, distance, micros, time: minutes === 0 && a !== b ? "<1 min" : time };
}
