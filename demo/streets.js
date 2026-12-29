// OpenMapTiles layer names. Keep identical geometry and label rules in both
// palettes so a theme change can reuse vector tiles and the current camera.
function streets(dark) {
  const color = (day, night) => (dark ? night : day);
  const water = color("#9ed7f8", "#101e36"),
    green = color("#b5e3bd", "#234a46");
  const land = color("#f5f3ee", "#263246"),
    ink = color("#344961", "#e2ecff");
  const local = color("#ffffff", "#43536b"),
    major = color("#ffffff", "#566782");
  const casing = color("#dbd9d2", "#172438"),
    sub = color("#607286", "#bacbe2");
  const layers = [{ id: "ground", type: "background", paint: { "background-color": land } }];
  function add(id, sourceLayer, type, paint, { minzoom = 0, filter, layout, maxzoom } = {}) {
    const layer = { id, type, source: "tiles", "source-layer": sourceLayer, minzoom, paint };
    if (filter) layer.filter = filter;
    if (layout) layer.layout = layout;
    if (maxzoom) layer.maxzoom = maxzoom;
    layers.push(layer);
  }
  const classes = (...names) => ["match", ["get", "class"], names, true, false];
  const zoom = (...values) => ["interpolate", ["linear"], ["zoom"], ...values];
  function fill(id, source, paint, filter, minzoom) {
    add(id, source, "fill", { "fill-color": paint }, { filter, minzoom });
  }
  fill("residential", "landuse", color("#efeee9", "#283548"), classes("residential"));
  fill("campus", "landuse", color("#ebe7df", "#383f52"), classes("school", "college", "university"));
  fill("commercial", "landuse", color("#f4eddf", "#393d50"), classes("commercial", "retail"));
  fill("hospital", "landuse", color("#fae5e4", "#503944"), classes("hospital"));
  fill("forest", "landcover", color("#a6dab5", "#20443e"), classes("wood", "forest"));
  fill("lawn", "landcover", green, classes("grass", "farmland", "meadow", "scrub"));
  fill("parks", "park", green);
  fill(
    "recreation",
    "landuse",
    green,
    classes("park", "cemetery", "recreation_ground", "stadium", "pitch", "golf_course", "garden"),
  );
  fill("sand", "landcover", color("#ffebbe", "#504836"), classes("sand"));
  fill("water", "water", water);
  add("streams", "waterway", "line", { "line-color": water, "line-width": zoom(10, 0.8, 16, 5) });
  fill("pier", "transportation", land, classes("pier"));
  add(
    "buildings",
    "building",
    "fill",
    {
      "fill-color": color("#e3dfd7", "#36455b"),
      "fill-opacity": zoom(13, 0, 15, 0.95),
      "fill-outline-color": color("#d5d2ca", "#3e4e62"),
    },
    { minzoom: 13 },
  );
  add("airstrip", "aeroway", "line", { "line-color": casing, "line-width": zoom(10, 1, 15, 15) });
  function road(name, kinds, min, width, paint, border = 0) {
    const filter = ["all", classes(...kinds), ["==", ["geometry-type"], "LineString"]];
    const options = { minzoom: min, filter, layout: { "line-cap": "round", "line-join": "round" } };
    if (border)
      add(
        name + "-edge",
        "transportation",
        "line",
        { "line-width": zoom(...width.map((n, i) => (i % 2 ? n + border : n))), "line-color": casing },
        options,
      );
    add(
      name,
      "transportation",
      "line",
      {
        "line-color": paint,
        "line-width": zoom(...width),
        "line-opacity": ["case", ["==", ["get", "brunnel"], "tunnel"], 0.46, 1],
      },
      options,
    );
  }
  road("foot", ["path", "track"], 14, [14, 0.7, 18, 3], local);
  road("lanes", ["service"], 13, [13, 0.6, 16, 3, 19, 10], local);
  road(
    "streets",
    ["minor", "residential", "unclassified", "living_street"],
    10,
    [10, 0.35, 12, 1.4, 15, 5, 18, 17],
    local,
    0.55,
  );
  road("avenues", ["tertiary", "secondary"], 9, [9, 0.6, 12, 2.7, 15, 8, 18, 25], major, 1.1);
  road("primary", ["primary"], 8, [8, 0.7, 12, 3.5, 15, 9, 18, 27], major, 1.4);
  road(
    "motorway",
    ["motorway", "trunk"],
    6,
    [6, 0.5, 10, 2.3, 12, 4, 15, 10, 18, 28],
    color("#ffda8a", "#987d5d"),
    1.3,
  );
  const name = ["coalesce", ["get", "name:en"], ["get", "name"]];
  function label(id, source, filter, minzoom, maxzoom, size, tint, extra = {}, bold = false) {
    add(
      id,
      source,
      "symbol",
      { "text-color": tint, "text-halo-color": color("#ffffff", "#172334"), "text-halo-width": 1.35 },
      {
        minzoom,
        maxzoom,
        filter,
        layout: {
          "text-field": name,
          "text-font": [bold ? "Noto Sans Bold" : "Noto Sans Regular"],
          "text-size": size,
          "text-padding": 3,
          ...extra,
        },
      },
    );
  }
  label("town", "place", classes("city", "town"), 7, 13.5, zoom(8, 13, 12, 22), ink, {}, true);
  label(
    "district",
    "place",
    classes("suburb", "quarter", "neighbourhood", "borough"),
    10,
    16,
    zoom(10, 10, 14, 13),
    sub,
    { "text-letter-spacing": 0.095, "text-transform": "uppercase", "text-padding": 11 },
  );
  label("parks-title", "park", ["has", "name"], 11, 19, 12, color("#307353", "#85d2ad"), {
    "text-max-width": 8,
  });
  label("water-title", "water_name", ["has", "name"], 9, 19, 13, color("#217aab", "#7ec2fa"), {
    "text-letter-spacing": 0.08,
  });
  label(
    "avenue-label",
    "transportation_name",
    classes("primary", "secondary", "tertiary", "trunk", "motorway"),
    11,
    21,
    zoom(11, 10, 15, 13),
    ink,
    { "symbol-placement": "line", "symbol-spacing": 310 },
  );
  label(
    "street-label",
    "transportation_name",
    classes("minor", "residential", "service", "unclassified"),
    13.5,
    21,
    zoom(13, 10, 17, 13),
    sub,
    { "symbol-placement": "line" },
  );
  label(
    "places",
    "poi",
    [
      "all",
      ["has", "name"],
      classes(
        "museum",
        "attraction",
        "stadium",
        "hospital",
        "college",
        "university",
        "park",
        "zoo",
        "theatre",
        "railway",
      ),
    ],
    13,
    21,
    12,
    color("#7955a5", "#cab3ed"),
    { "text-max-width": 8, "text-padding": 8 },
  );
  return {
    version: 8,
    sources: { tiles: { type: "vector", url: "https://tiles.openfreemap.org/planet" } },
    glyphs: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
    layers,
  };
}
