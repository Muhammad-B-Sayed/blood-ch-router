const compact = matchMedia("(max-width: 860px)");
const prefersDark = matchMedia("(prefers-color-scheme: dark)");
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
let atlas, activeCity, loading, current, messageTimer, frame;
let stops = [null, null];
let moved = false;
let dark = prefersDark.matches;
let manual = false;
const markers = [null, null];

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}
function bubble(name) {
  const box = document.createElement("span");
  box.className = "bubble " + name;
  box.append(icon(name));
  return box;
}
function notify(message) {
  clearTimeout(messageTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  messageTimer = setTimeout(() => ($("toast").hidden = true), 3800);
}
function palette() {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
}
palette();
const map = new maplibregl.Map({
  container: "map",
  style: streets(dark),
  center: cities.TO.center,
  zoom: cities.TO.zoom,
  minZoom: 8,
  maxZoom: 18.8,
  attributionControl: false,
  dragRotate: false,
  pitchWithRotate: false,
  maxPitch: 0,
  renderWorldCopies: false,
  fadeDuration: 120,
});
map.touchZoomRotate.disableRotation();
map.on("movestart", (event) => {
  if (event.originalEvent) moved = true;
});
map.on("error", (e) => {
  // Ignore an obsolete tile request cancelled during navigation.
  if (e.error?.name !== "AbortError") notify("Map details unavailable. Check your connection.");
});
function toggleTheme() {
  dark = !dark;
  palette();
  if (!map.getLayer("route")) {
    map.setStyle(streets(dark), { diff: false });
    return;
  }
  // Repaint in place. Switching theme must not fetch the same tiles again
  // or leave a window where a moving pin has no line to update.
  for (const layer of streets(dark).layers) {
    for (const [property, value] of Object.entries(layer.paint))
      if (property.endsWith("-color")) map.setPaintProperty(layer.id, property, value);
  }
  map.setPaintProperty("landmarks", "text-color", dark ? "#d8b9ff" : "#67439e");
  map.setPaintProperty("landmarks", "text-halo-color", dark ? "#142032" : "white");
  map.setPaintProperty("dots", "circle-color", dark ? "#ca9cff" : "#885acd");
  map.setPaintProperty("dots", "circle-stroke-color", dark ? "#142032" : "white");
  for (const [id, , color] of lineStyles()) map.setPaintProperty(id, "line-color", color);
}
prefersDark.onchange = () => {
  if (!manual && dark !== prefersDark.matches) toggleTheme();
};
$("theme").onclick = () => {
  manual = true;
  toggleTheme();
};

function lineStyles() {
  return [
    ["outline", 10, dark ? "#122239" : "#ffffff"],
    ["casing", 7.5, dark ? "#2464d8" : "#144acb"],
    ["route", 5, dark ? "#78baff" : "#347aff"],
  ];
}
function routeData() {
  return {
    type: "FeatureCollection",
    features:
      current?.line.length > 1
        ? [
            {
              type: "Feature",
              geometry: { type: "LineString", coordinates: current.line },
              properties: {},
            },
          ]
        : [],
  };
}
function landmarks() {
  const places = cities[activeCity || "TO"].places;
  return {
    type: "FeatureCollection",
    features: places
      .filter(([name]) => !stops.some((stop) => stop?.name === name))
      .map(([name, , x, y]) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [x, y] },
        properties: { name },
      })),
  };
}
map.on("style.load", () => {
  map.addSource("landmarks", { type: "geojson", data: landmarks() });
  map.addLayer({
    id: "landmarks",
    type: "symbol",
    source: "landmarks",
    minzoom: 10.4,
    maxzoom: 16,
    layout: {
      "text-field": ["get", "name"],
      "text-font": ["Noto Sans Bold"],
      "text-size": 12,
      "text-variable-anchor": ["top", "bottom", "left", "right"],
      "text-radial-offset": 0.8,
      "text-max-width": 9,
      "text-padding": 7,
    },
    paint: {
      "text-color": dark ? "#d8b9ff" : "#67439e",
      "text-halo-color": dark ? "#142032" : "white",
      "text-halo-width": 1.7,
    },
  });
  map.addLayer({
    id: "dots",
    type: "circle",
    source: "landmarks",
    minzoom: 10.4,
    maxzoom: 16,
    paint: {
      "circle-color": dark ? "#ca9cff" : "#885acd",
      "circle-stroke-color": dark ? "#142032" : "white",
      "circle-stroke-width": 2,
      "circle-radius": 4,
    },
  });

  map.addSource("trip", { type: "geojson", data: routeData(), tolerance: 0, maxzoom: 18 });
  for (const [id, width, color] of lineStyles()) {
    map.addLayer(
      {
        id,
        source: "trip",
        type: "line",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": color, "line-width": width },
      },
      "town",
    );
  }
});
function updateSheet() {
  document.documentElement.style.setProperty("--sheet", $("sheet").offsetHeight + "px");
}
new ResizeObserver(updateSheet).observe($("sheet"));
function padding() {
  const mobile = compact.matches;
  const card = $("directions").getBoundingClientRect();
  const sheet = $("sheet").getBoundingClientRect();
  const top = mobile ? card.bottom + 65 : 133;
  const bottom = mobile && !$("sheet").hidden ? innerHeight - sheet.top + 34 : 65;
  const ratio = Math.max(0, Math.min(1, (innerHeight - 70) / (top + bottom)));
  return {
    left: mobile ? 36 : card.right + 50,
    right: mobile ? 77 : 95,
    top: top * ratio,
    bottom: bottom * ratio,
  };
}
function recenter(animate = true) {
  const duration = animate && !reduce.matches ? 550 : 0;
  const pad = padding();
  const points = current?.line || stops.filter(Boolean).map((s) => s.xy);
  if (points.length > 1) {
    const bounds = new maplibregl.LngLatBounds();
    for (const point of points) bounds.extend(point);
    map.fitBounds(bounds, { padding: pad, duration, maxZoom: 16, linear: true, retainPadding: false });
  } else {
    const city = cities[activeCity];
    map.easeTo({
      center: points[0] || city.center,
      zoom: points.length ? 14 : city.zoom - (compact.matches ? 0.7 : 0),
      offset: [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2],
      duration,
    });
  }
}
$("center").onclick = () => recenter();
$("plus").onclick = () => map.zoomIn();
$("minus").onclick = () => map.zoomOut();
compact.onchange = () => {
  map.resize();
  recenter(false);
};

function snap(xy, name) {
  if (!inCity(xy, activeCity)) return null;
  const id = atlas.nearest(xy);
  if (id === null) return null;
  const pt = atlas.point(id);
  return { id, xy: pt, name: name || pt[1].toFixed(4) + ", " + pt[0].toFixed(4) };
}
function place(i, xy, name, fit = false) {
  const next = snap(xy, name);
  if (!next) {
    notify("Choose a point closer to a road in " + cities[activeCity].name + ".");
    return;
  }
  stops[i] = next;
  renderTrip(fit);
  if (!name) reverseName(next);
}
map.on("click", (event) => {
  if (!atlas || event.originalEvent.target.closest(".marker")) return;
  closeSearch();
  inputs.forEach((input) => input.blur());
  if (stops.every(Boolean)) {
    if (!snap(event.lngLat.toArray())) return notify("Choose a point closer to a road.");
    stops = [null, null];
  }
  const hit =
    map.getLayer("landmarks") && map.queryRenderedFeatures(event.point, { layers: ["landmarks", "dots"] })[0];
  const landmark = hit && localPlaces(activeCity).find((p) => p.name === hit.properties.name);
  place(stops[0] ? 1 : 0, landmark?.xy || event.lngLat.toArray(), landmark?.name);
});

function newMarker(i) {
  const el = document.createElement("div");
  el.className = "marker" + (i ? " dest" : "");
  el.textContent = i ? "B" : "A";
  el.setAttribute("aria-label", i ? "Drag destination" : "Drag start");
  const marker = new maplibregl.Marker({
    element: el,
    draggable: true,
    anchor: "bottom",
    subpixelPositioning: true,
  });
  let before;
  marker.on("dragstart", () => {
    before = stops[i];
    map.stop();
    closeSearch();
  });
  marker.on("drag", () => {
    // Coalesce pointer events. Only routing and drawing run during a drag.
    if (frame || markers[i] !== marker) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (!atlas || !stops[i] || markers[i] !== marker) return;
      const next = snap(marker.getLngLat().toArray());
      if (!next || next.id === stops[i].id) return;
      stops[i] = next;
      renderTrip(false, i);
    });
  });
  marker.on("dragend", () => {
    cancelAnimationFrame(frame);
    frame = 0;
    if (!atlas || !stops[i] || markers[i] !== marker) return;
    const point = marker.getLngLat().toArray();
    const next = snap(point);
    if (!next) notify("Choose a point closer to a road.");
    const changed = next && next.id !== before.id;
    stops[i] = changed ? next : before;
    renderTrip(false);
    if (changed) reverseName(next);
  });
  return marker;
}
function renderTrip(fit, drag = -1) {
  if (drag === -1) {
    cancelAnimationFrame(frame);
    frame = 0;
  }
  for (const [stop, controller] of reverseRequests) if (!stops.includes(stop)) controller.abort();
  for (let i = 0; i < 2; i++) {
    const stop = stops[i];
    inputs[i].value = stop?.name || "";
    erasers[i].hidden = !stop;
    if (!stop) {
      markers[i]?.remove();
      markers[i] = null;
    } else if (i !== drag) {
      if (!markers[i]) markers[i] = newMarker(i).setLngLat(stop.xy).addTo(map);
      else markers[i].setLngLat(stop.xy);
    }
  }
  const ready = stops.every(Boolean);
  $("swap").disabled = !stops.some(Boolean);
  $("sheet").hidden = !atlas || (!ready && stops.some(Boolean));
  $("samples").hidden = ready;
  $("result").hidden = !ready;
  current = null;
  if (ready) {
    try {
      current = journey(stops[0].id, stops[1].id);
    } catch (error) {
      notify(error.message);
    }
    $("time").textContent = current?.time || "No route found";
    $("distance").textContent = current?.distance || "";
    $("speed").hidden = !current;
    if (current) {
      const n = Math.round(current.micros);
      $("timing").textContent =
        (n ? "Routed in " + n.toLocaleString("en-US") + " µs" : "Below timer resolution") + " · Blood WASM";
    }
  }
  map.getSource("trip")?.setData(routeData());
  if (drag === -1) {
    // A destination pin replaces its landmark so the label cannot run
    // beneath the marker. Leave this layer alone during pointer movement.
    map.getSource("landmarks")?.setData(landmarks());
    updateSheet();
  }
  if (fit) recenter();
}
$("swap").onclick = () => {
  closeSearch();
  stops.reverse();
  renderTrip(true);
};
$("clear").onclick = () => {
  stops = [null, null];
  renderTrip(true);
};
$("toggleTrips").onclick = () => {
  $("trips").hidden = !$("trips").hidden;
  $("toggleTrips").setAttribute("aria-expanded", String(!$("trips").hidden));
  updateSheet();
};
function popular(key) {
  const places = localPlaces(key);
  $("trips").replaceChildren();
  for (const [j, art] of ["plane", "city", "park"].entries()) {
    const a = places[j * 2],
      b = places[j * 2 + 1];
    const pair = [snap(a.xy, a.name), snap(b.xy, b.name)];
    if (pair.some((p) => !p)) continue;
    const preview = journey(pair[0].id, pair[1].id);
    if (!preview) continue;
    const button = document.createElement("button");
    button.className = "trip";
    const title = document.createElement("span"),
      path = document.createElement("span"),
      detail = document.createElement("small");
    path.className = "path";
    path.append(a.name, icon("arrow"), b.name);
    detail.textContent = preview.time + " · " + preview.distance;
    title.append(path, detail);
    button.append(bubble(art), title);
    button.onclick = () => {
      closeSearch();
      stops = pair.map((p) => ({ ...p }));
      renderTrip(true);
    };
    $("trips").append(button);
  }
}

async function switchRegion(key) {
  if (key === activeCity && (loading || atlas)) return;
  loading?.abort();
  for (const request of reverseRequests.values()) request.abort();
  const controller = new AbortController();
  loading = controller;
  const { signal } = controller;
  activeCity = key;
  closeSearch();
  cancelAnimationFrame(frame);
  frame = 0;
  atlas?.router.close();
  atlas = null;
  stops = [null, null];
  renderTrip(false);
  $("loading").hidden = $("progress").hidden = false;
  $("retry").hidden = $("toast").hidden = true;
  $("progress").value = 0;
  $("phase").textContent = "Opening " + cities[key].name + "…";
  for (const field of inputs) field.disabled = true;
  for (const b of document.querySelectorAll("[data-city]"))
    b.setAttribute("aria-pressed", String(b.dataset.city === key));
  map.stop();
  moved = false;
  recenter(false);
  try {
    const opened = await openCity(key, signal, (value) => ($("progress").value = value));
    if (signal.aborted) {
      opened.router.close();
      return;
    }
    atlas = opened;
    popular(key);
    $("loading").hidden = true;
    for (const field of inputs) field.disabled = false;
    renderTrip(false);
    if (!moved) recenter(false);
  } catch (e) {
    if (signal.aborted) return;
    controller.abort();
    atlas?.router.close();
    atlas = null;
    $("phase").textContent = e.message;
    $("progress").hidden = true;
    $("retry").hidden = false;
    $("retry").onclick = () => switchRegion(key);
  } finally {
    if (loading === controller) loading = null;
  }
}

for (const b of document.querySelectorAll("[data-city]")) b.onclick = () => switchRegion(b.dataset.city);
$("info").onclick = () => $("about").showModal();
$("close").onclick = () => $("about").close();
$("tech").textContent =
  "The " +
  kernel.size.toLocaleString("en-US") +
  " byte WebAssembly engine times one route call, including the returned path. The clock can round short calls to zero. The map shows distance along that path.";
for (const [key, entry] of Object.entries(catalog)) {
  const a = document.createElement("a");
  a.href = entry.archive;
  a.download = entry.archive;
  a.textContent = cities[key].name;
  $("data").append(a);
}
switchRegion("TO");
