// Photon results are untrusted text. A search never sends a route or its other stop.
const inputs = [$("start"), $("end")];
const erasers = [...document.querySelectorAll(".erase")];
const cache = new Map();
let edit = -1,
  highlighted = -1,
  results = [],
  searchTimer,
  searchRequest;
const reverseRequests = new Map();
let pendingSearch;

function localPlaces(key) {
  return cities[key].places.map(([name, detail, x, y]) => ({
    name,
    detail,
    xy: atlas?.entrances.has(name) ? atlas.point(atlas.entrances.get(name)) : [x, y],
  }));
}
function inCity([x, y], key) {
  const [west, south, east, north] = catalog[key].bounds;
  return Number.isFinite(x) && Number.isFinite(y) && x >= west && x <= east && y >= south && y <= north;
}
function describe(feature) {
  const p = feature.properties;
  const street = [p.housenumber, p.street].filter(Boolean).join(" ");
  const name = p.name || street || p.district || p.city;
  const extra = [...new Set([street, p.district, p.city, p.state])].filter((v) => v && v !== name);
  return { name, detail: extra.slice(0, 2).join(", "), xy: feature.geometry.coordinates };
}
async function photon(path, query, signal, key) {
  const url = "https://photon.komoot.io/" + path + "/?" + new URLSearchParams({ ...query, lang: "en" });
  if (cache.has(url)) return cache.get(url);
  const response = await fetch(url, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    credentials: "omit",
  });
  if (!response.ok) throw new Error("Place search unavailable");
  const data = await response.json();
  const places = data.features
    .filter((f) => f?.geometry?.type === "Point" && inCity(f.geometry.coordinates, key))
    .map(describe)
    .filter((p) => typeof p.name === "string" && p.name);
  if (cache.size >= 80) cache.delete(cache.keys().next().value);
  cache.set(url, places);
  return places;
}
function reverseName(stop) {
  const controller = new AbortController();
  reverseRequests.set(stop, controller);
  const [lon, lat] = stop.xy;
  photon("reverse", { lon, lat, radius: 0.18, limit: 1 }, controller.signal, activeCity)
    .then(([place]) => {
      const i = stops.indexOf(stop);
      if (place && i >= 0) {
        stop.name = place.name;
        if (edit !== i) inputs[i].value = stop.name;
      }
    })
    .catch(() => {})
    .finally(() => reverseRequests.delete(stop));
}
function cancelSearch() {
  clearTimeout(searchTimer);
  pendingSearch = null;
  searchRequest?.abort();
  searchRequest = null;
}
function closeSearch() {
  cancelSearch();
  if (edit >= 0) {
    inputs[edit].value = stops[edit]?.name || "";
    inputs[edit].setAttribute("aria-expanded", "false");
    inputs[edit].removeAttribute("aria-activedescendant");
    erasers[edit].hidden = !stops[edit];
  }
  $("suggest").hidden = true;
  edit = highlighted = -1;
}
function drawResults(list, message) {
  results = list.slice(0, 5);
  highlighted = -1;
  inputs[edit].removeAttribute("aria-activedescendant");
  $("matches").replaceChildren();
  for (const [index, p] of results.entries()) {
    const button = document.createElement("button");
    button.className = "place";
    button.id = "place-" + index;
    button.setAttribute("role", "option");
    button.setAttribute("aria-selected", "false");
    button.tabIndex = -1;
    const label = document.createElement("span");
    label.textContent = p.name;
    const detail = document.createElement("small");
    detail.textContent = p.detail;
    label.append(detail);
    button.append(bubble("pin"), label);
    button.onmousedown = (e) => e.preventDefault();
    button.onclick = () => selectPlace(p);
    $("matches").append(button);
  }
  $("searchStatus").textContent = message;
}
function selectPlace(p) {
  if (edit < 0) return;
  const i = edit;
  closeSearch();
  inputs[i].blur();
  place(i, p.xy, p.name, true);
}
function search(i) {
  if (!atlas) return;
  if (edit !== i) closeSearch();
  cancelSearch();
  edit = i;
  const input = inputs[i];
  const q = input.value.trim();
  erasers[i].hidden = !q;
  input.setAttribute("aria-expanded", "true");
  $("suggest").hidden = false;
  const local = localPlaces(activeCity).filter((p) =>
    (p.name + " " + p.detail).toLowerCase().includes(q.toLowerCase()),
  );
  drawResults(local, local.length ? "" : q.length < 3 ? "Type a street or place name." : "Searching…");
  if (q.length < 3 || local.length >= 5) return;
  const controller = new AbortController();
  searchRequest = controller;
  const key = activeCity;
  pendingSearch = async () => {
    pendingSearch = null;
    try {
      const remote = await photon(
        "api",
        { q, bbox: catalog[key].bounds.join(","), limit: 6 },
        controller.signal,
        key,
      );
      if (controller.signal.aborted) return;
      const seen = new Set();
      const places = [...local, ...remote].filter((p) => {
        const label = p.name.toLowerCase() + " " + p.detail.toLowerCase();
        if (seen.has(label)) return false;
        seen.add(label);
        return true;
      });
      drawResults(
        places,
        places.length ? "" : "No matches nearby. Try another address or choose on the map.",
      );
    } catch {
      if (!controller.signal.aborted)
        drawResults(local, local.length ? "" : "Search unavailable. Choose on the map or try a landmark.");
    }
  };
  searchTimer = setTimeout(pendingSearch, 500);
}
inputs.forEach((input, i) => {
  input.onfocus = () => {
    input.select();
    search(i);
  };
  input.oninput = () => search(i);
  input.onclick = () => {
    if (edit !== i) search(i);
  };
  input.onkeydown = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      closeSearch();
      input.blur();
    }
    if (e.key === "Tab") closeSearch();
    if (e.key === "Enter" && edit === i) {
      e.preventDefault();
      if (results.length) selectPlace(results[Math.max(0, highlighted)]);
      else if (pendingSearch) {
        clearTimeout(searchTimer);
        pendingSearch();
      }
    }
    if (!["ArrowUp", "ArrowDown"].includes(e.key) || !results.length || edit !== i) return;
    e.preventDefault();
    const step = e.key === "ArrowUp" ? -1 : 1;
    highlighted =
      highlighted < 0 && step < 0
        ? results.length - 1
        : (highlighted + step + results.length) % results.length;
    for (const [j, el] of [...$("matches").children].entries())
      el.setAttribute("aria-selected", String(j === highlighted));
    const el = $("place-" + highlighted);
    input.setAttribute("aria-activedescendant", el.id);
    el.scrollIntoView({ block: "nearest" });
  };
  erasers[i].onclick = () => {
    closeSearch();
    input.blur();
    stops[i] = null;
    renderTrip(false);
  };
});
document.addEventListener("pointerdown", (e) => {
  if (!e.target.closest("#suggest,.field") && edit !== -1) {
    inputs[edit].blur();
    closeSearch();
  }
});
