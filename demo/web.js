// Only included in the hosted build. Keep compressed bytes for repeat visits.
// Every switch gets its own cancellation signal and one fresh query arena.
const titles = {TO: "Toronto", NY: "New York", BAY: "Bay Area"};
let activeLoad, activeRegion;

async function bounded(stream, bytes, signal, progress = () => {}) {
  const result = new Uint8Array(bytes);
  const reader = stream.getReader();
  let pos = 0;
  try {
    while (true) {
      signal.throwIfAborted();
      const {value, done} = await reader.read();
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
  const response = await fetch(part.url, {signal, redirect: "error", mode: "same-origin"});
  if (!response.ok || !response.body) throw new Error("Download failed. Check your connection.");
  const bytes = await bounded(response.body, part.size, signal, progress);
  if (hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))) !== part.hash)
    throw new Error("File verification failed. Reload to check for a new version.");
  return bytes;
}

async function unpack(parts, signal) {
  const raw = new Uint8Array(parts.reduce((total, part) => total+part.length, 0));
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

async function switchRegion(key) {
  if ($("files").disabled || $("engine").disabled) return;
  if (activeLoad && activeRegion === key) return;
  if (atlas?.region === key) {
    if ($("viewer").hidden) { picker(false); resize(); }
    return;
  }
  activeLoad?.abort();
  const controller = new AbortController();
  activeLoad = controller;
  activeRegion = key;
  const {signal} = controller;
  dispose();
  pair = null;
  setChoice("mapName", "Select .ch01 and .co01 together", false);
  picker(true);
  $("welcome").hidden = $("retry").hidden = $("local").hidden = true;
  $("loading").hidden = $("progress").hidden = false;
  $("loadTitle").textContent = "Opening "+titles[key];
  $("progress").value = 0;
  $("phase").textContent = "Getting the routing engine…";
  document.querySelector('[data-region="'+key+'"]').setAttribute("aria-pressed", "true");
  const {files, size, id} = catalog[key];
  const all = Object.values(files).flat();
  try {
    if (!window.isSecureContext || !crypto.subtle) throw new Error("Open this page over HTTPS or on localhost.");
    if (!window.DecompressionStream) throw new Error("This browser cannot decompress maps. Try local files.");
    if (!engine) {
      const bytes = await download({...kernel, url:"ch_kernel-"+kernel.hash.slice(0,16)+".wasm"},signal);
      signal.throwIfAborted();
      engine = bytes.buffer;
      setChoice("wasmName","ch_kernel.wasm",true);
    }
    const unique = new Map(all.map(part => [part.hash,part]));
    const missing = [...unique.values()].filter(part => !regionCache.has(part.hash));
    let loaded = size-missing.reduce((n,p) => n+p.size,0);
    function report(delta) {
      loaded += delta;
      $("progress").value = .04 + .76*loaded/size;
      $("phase").textContent = (loaded/1e6).toFixed(1)+" of "+(size/1e6).toFixed(1)+" MB";
    }
    report(0);
    // Limit parallel requests. The cache never contains unchecked or partial data.
    async function fetchNext() {
      while (missing.length) {
        const part = missing.shift();
        const bytes = await download(part,signal,report);
        signal.throwIfAborted();
        regionCache.set(part.hash,bytes);
      }
    }
    await Promise.all(Array.from({length: Math.min(3,missing.length)}, fetchNext));
    signal.throwIfAborted();
    $("phase").textContent = "Unpacking streets…";
    const index = await unpack(files.index,signal);
    const coords = await unpack(files.coords,signal);
    const classes = files.classes && await unpack(files.classes,signal);
    signal.throwIfAborted();
    $("phase").textContent = "Checking routes and drawing the map…";
    $("progress").value = .93;
    await new Promise(requestAnimationFrame);
    signal.throwIfAborted();
    await openMap({index:index.buffer, coords:coords.buffer, classes, region:key, expected:id, signal});
    signal.throwIfAborted();
    activeLoad = null;
  } catch (error) {
    if (signal.aborted) return;
    controller.abort();
    activeLoad = null;
    for (const part of all) regionCache.delete(part.hash);
    dispose();
    picker(true);
    $("loading").hidden = false;
    $("welcome").hidden = $("progress").hidden = true;
    $("retry").hidden = $("local").hidden = false;
    $("loadTitle").textContent = "Couldn't open "+titles[key];
    $("phase").textContent = error.message;
    $("retry").onclick = () => switchRegion(key);
  }
}

$("local").onclick = () => {
  $("loading").hidden = true;
  picker(true);
  $("loadStatus").className = "";
  $("loadStatus").textContent = engine ? "Select a matching pair of map files." : "Choose the engine and both map files.";
};
for (const button of document.querySelectorAll("[data-region]")) {
  button.onclick = () => switchRegion(button.dataset.region);
}
switchRegion("TO");
