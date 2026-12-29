// Serve the actual bundle below a subdirectory. No server-side route service.
import assert from "node:assert/strict";
import { createReadStream, readFileSync, readdirSync, statSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { compare } from "./parity.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const root = "build/web-demo/";
const names = readdirSync(root);
const largest = Math.max(...names.map((file) => statSync(root + file).size));
assert.ok(largest < 24_000_000);
const kernel = names.find((n) => /^ch_kernel-[a-f0-9]{16}\.wasm$/.test(n));
assert.ok(kernel);
const counts = new Map();
const types = {
  html: "text/html; charset=utf-8",
  js: "text/javascript",
  css: "text/css",
  wasm: "application/wasm",
  woff2: "font/woff2",
};
const headers = Object.fromEntries(
  readFileSync(root + "_headers", "utf8")
    .trim()
    .split("\n")
    .slice(1)
    .map((row) => row.trim().split(": ")),
);
const server = createServer((request, response) => {
  const path = new URL(request.url, "http://localhost").pathname;
  const name = path === "/atlas/" ? "index.html" : path.slice(7);
  if (!path.startsWith("/atlas/") || !names.includes(name)) return response.writeHead(404).end();
  counts.set(name, (counts.get(name) || 0) + 1);
  const type = types[name.split(".").pop()] || "application/octet-stream";
  response.writeHead(200, {
    ...headers,
    "content-type": type,
    "content-length": statSync(root + name).size,
    "cache-control": "no-store",
  });
  createReadStream(root + name).pipe(response);
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const url = "http://127.0.0.1:" + server.address().port + "/atlas/";
const errors = [];
const cities = {
  TO: ["toronto", "CN Tower", "100 Queen Street West"],
  NYC: ["new-york", "Times Square", "350 Fifth Avenue"],
  SF: ["bay-area", "Ferry Building", "1 Ferry Building"],
};
const read = (key, name) => readFileSync("build/regions/" + key + "/" + name);
let browser;
async function session(mobile, live = false) {
  const context = await browser.newContext({
    serviceWorkers: "block",
    deviceScaleFactor: mobile ? 2 : 1,
    hasTouch: mobile,
    isMobile: mobile,
    colorScheme: mobile ? "dark" : "light",
    viewport: mobile ? { width: 390, height: 844 } : { width: 1366, height: 830 },
  });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("response", (r) => {
    if (!r.ok() && r.status() !== 304) errors.push(r.status() + " " + r.url());
  });
  page.on("requestfailed", (r) => {
    if (r.failure()?.errorText !== "net::ERR_ABORTED") errors.push(r.url() + " " + r.failure()?.errorText);
  });
  page.on("request", (r) => {
    if (
      ![
        url,
        "https://tiles.openfreemap.org/",
        "https://photon.komoot.io/",
        "blob:" + new URL(url).origin + "/",
      ].some((prefix) => r.url().startsWith(prefix))
    )
      errors.push("unexpected request " + r.url());
  });
  await page.addInitScript(() => {
    window.faults = [];
    addEventListener("securitypolicyviolation", (e) => window.faults.push(e.violatedDirective));
  });
  // Keep repeated matrix runs off the public geocoder. The live run makes
  // one actual address lookup per city and a reverse lookup, on desktop.
  let reverse = 0;
  await context.route("https://photon.komoot.io/**", async (route) => {
    const api = new URL(route.request().url());
    if (api.pathname === "/api/") {
      if (!api.searchParams.has("bbox")) errors.push("unbounded search");
      if (live && Object.values(cities).some(([, , q]) => q === api.searchParams.get("q")))
        return route.continue();
    } else if (live && !reverse++) return route.continue();
    const coords = ["lon", "lat"].map((k) => Number(api.searchParams.get(k)));
    const features =
      api.pathname === "/api/"
        ? []
        : [{ geometry: { type: "Point", coordinates: coords }, properties: { name: "Nearby street" } }];
    return route.fulfill({ headers: { "access-control-allow-origin": "*" }, json: { features } });
  });
  await page.goto(url);
  await page.evaluate(() => {
    map.on("error", (e) => {
      if (e.error?.name !== "AbortError") window.faults.push(e.error?.message);
    });
  });
  return { page, context };
}
async function ready(page, key) {
  await page.waitForFunction((key) => atlas?.region === key || !$("retry").hidden, key, { timeout: 60000 });
  assert.ok(await page.locator("#retry").isHidden(), await page.locator("#phase").innerText());
  assert.equal(await page.locator("[aria-pressed=true]").getAttribute("data-city"), key);
  assert.equal(await page.locator(".trip").count(), 3, key + " sample routes");
}

async function checkDaytime(page, key, examples) {
  // Compare a popular trip against its actual route cost. Also check that
  // congestion does not slow an entire region to downtown speeds.
  const { trip, range, highway } = {
    TO: { trip: 2, range: [18, 23], highway: [5658, 3640] }, // Highway 407
    NYC: { trip: 2, range: [32, 44], highway: [116214, 105724] }, // West Shore Expressway
    SF: { trip: 1, range: [25, 35], highway: [36472, 56386] }, // Bayshore Freeway
  }[key];
  const [minutes, kph] = await page.evaluate(
    ({ popular, highway }) => {
      const sample = atlas.router.route(...popular);
      const drive = journey(...highway);
      return [
        Math.round(Number(sample.distance) / 60000),
        (3600 * lengthMetres(drive.line)) / Number(drive.answer.distance),
      ];
    },
    { popular: examples.slice(2 * trip, 2 * trip + 2), highway },
  );
  assert.ok(minutes >= range[0] && minutes <= range[1], key + " daytime minutes: " + minutes);
  assert.ok((await page.locator(".trip small").nth(trip).innerText()).startsWith(minutes + " min · "));
  assert.ok(kph >= 55 && kph <= 90, key + " suburban highway km/h: " + kph);
}

async function still(page) {
  await page.waitForFunction(
    () => !map.isMoving() && map.loaded() && map.areTilesLoaded() && !!map.getLayer("route"),
    null,
    { timeout: 50000 },
  );
  await page.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
  );
  const issues = await page.evaluate(() => {
    const problems = [...window.faults];
    if (!map.queryRenderedFeatures({ layers: ["water", "streets", "avenues", "motorway"] }).length)
      problems.push("empty map");
    if (document.documentElement.scrollWidth > innerWidth) problems.push("page width");
    for (const selector of [
      "#regions",
      "#theme",
      "#directions",
      "#controls",
      "#sheet",
      "footer",
      ".trip",
      "#result",
      ".marker",
    ]) {
      for (const node of document.querySelectorAll(selector)) {
        if (!node.offsetWidth || getComputedStyle(node).visibility === "hidden") continue;
        const rect = node.getBoundingClientRect();
        if (
          rect.left < -0.5 ||
          rect.right > innerWidth + 0.5 ||
          rect.top < 0 ||
          rect.bottom > innerHeight + 0.5 ||
          // The rotated tip extends beyond the marker box by design.
          (selector !== ".marker" && node.scrollWidth > node.clientWidth + 1)
        )
          problems.push(selector + " outside screen " + [rect.x, rect.y, rect.width, rect.height]);
        if (selector === ".marker" && !node.contains(document.elementFromPoint(rect.x + 19, rect.y + 19)))
          problems.push("covered marker");
      }
    }
    return problems;
  });
  assert.deepEqual(issues, []);
}
async function routeCheck(page, key) {
  const data = await page.evaluate(async () => {
    const source = await map.getSource("trip").getData();
    return {
      ids: stops.map((stop) => stop.id),
      line: source.features[0]?.geometry.coordinates,
      nodes: Array.from(current.answer.nodes),
      cost: String(current.answer.distance),
      distance: $("distance").textContent,
      time: $("time").textContent,
      labels: inputs.map((f) => f.value),
      shown: map.queryRenderedFeatures({ layers: ["route"] }).length,
    };
  });
  assert.ok(data.shown > 0);
  assert.ok(data.labels.every((label) => label && !/^Node /.test(label)));
  assert.match(data.time, /min|hr/);
  const [s, t] = data.ids;
  const [record] = await compare(page, key, [
    [s, t],
    [t, s],
  ]);
  const expected = Buffer.from(record, "base64");
  assert.equal(expected.readBigUInt64LE(4).toString(), data.cost);
  const n = Number(expected.readBigUInt64LE(20));
  const ids = Array.from({ length: n }, (_, i) => expected.readUInt32LE(36 + i * 4));
  assert.deepEqual(data.nodes, ids);
  const points = read(key, "roads.co01");
  const geo = ids.map((id) => [points.readInt32LE(48 + 8 * id) / 1e6, points.readInt32LE(52 + 8 * id) / 1e6]);
  assert.deepEqual(data.line, geo);
  const rad = Math.PI / 180;
  let meters = 0;
  for (let i = 1; i < n; i++) {
    const [a, b] = geo[i - 1],
      [c, d] = geo[i];
    meters +=
      6371008.8 *
      Math.acos(
        Math.min(
          1,
          Math.sin(b * rad) * Math.sin(d * rad) +
            Math.cos(b * rad) * Math.cos(d * rad) * Math.cos((a - c) * rad),
        ),
      );
  }
  const miles = key !== "TO";
  assert.equal(data.distance, (meters / (miles ? 1609.344 : 1000)).toFixed(1) + (miles ? " mi" : " km"));
  return data;
}
async function drag(page, mobile, index) {
  const marker = page.locator(".marker" + (index ? ".dest" : ":not(.dest)"));
  const box = await marker.boundingBox();
  const x = box.x + 19,
    y = box.y + 18;
  // Drag towards another known on-road point inside the same camera.
  const [tx, ty] = await page.evaluate((i) => {
    const [lng, lat] = stops[i].xy;
    const p = map.project([lng, lat]);
    const cx = innerWidth < 861 ? innerWidth * 0.5 : innerWidth * 0.62,
      cy = innerHeight * 0.5;
    const targets = current.line
      .map((pt) => map.project(pt))
      .filter((t) => Math.hypot(t.x - p.x, t.y - p.y) > 40);
    const best = targets.sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy))[0];
    return [best.x, best.y - 29];
  }, index);
  await page.evaluate(() => {
    window.revisions = 0;
    const src = map.getSource("trip"),
      write = src.setData.bind(src);
    window.restoreSource = () => {
      src.setData = write;
    };
    src.setData = (...args) => {
      window.revisions++;
      return write(...args);
    };
  });
  const session = mobile ? await page.context().newCDPSession(page) : null;
  const touch = (type, x, y) =>
    session.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
  if (mobile) await touch("touchStart", x, y);
  else {
    await page.mouse.move(x, y);
    await page.mouse.down();
  }
  for (let step = 1; step <= 10; step++) {
    const px = x + ((tx - x) * step) / 10,
      py = y + ((ty - y) * step) / 10;
    if (mobile) await touch("touchMove", px, py);
    else await page.mouse.move(px, py);
    await page.evaluate(() => new Promise(requestAnimationFrame));
  }
  const revisions = await page.evaluate(() => window.revisions);
  if (mobile) {
    await touch("touchEnd");
    await session.detach();
  } else await page.mouse.up();
  await page.evaluate(() => window.restoreSource());
  assert.ok(revisions >= 2, "route should change during drag, got " + revisions);
}

async function device(mobile) {
  const live = !!process.env.MAP_LIVE_SEARCH && !mobile;
  const before = new Map(counts);
  const { page, context } = await session(mobile, live);
  const click = (selector) => (mobile ? page.locator(selector).tap() : page.locator(selector).click());
  const mode = mobile ? "mobile" : "desktop";
  const shot = async (name) => {
    if (process.env.MAP_SCREENSHOTS)
      await page.screenshot({ path: "build/screenshots/" + mode + "-" + name + ".png", scale: "css" });
  };
  try {
    await ready(page, "TO");
    assert.equal(await page.getAttribute("html", "data-theme"), mobile ? "dark" : "light");
    assert.ok(
      names
        .filter((f) => f.startsWith("NYC-") || f.startsWith("SF-"))
        .every((f) => counts.get(f) === before.get(f)),
    );
    for (const [key, [slug, landmark, address]] of Object.entries(cities)) {
      if (key !== "TO") {
        await page.evaluate(() => (window.prior = atlas.router));
        await click('[data-city="' + key + '"]');
        await ready(page, key);
        assert.ok(
          await page.evaluate(() => {
            try {
              window.prior.route(0, 0);
              return false;
            } catch (e) {
              return e.message.includes("closed");
            } finally {
              delete window.prior;
            }
          }),
        );
      }
      const pairs = read(key, "final.bin");
      const queries = Array.from({ length: 128 }, (_, i) => [
        pairs.readUInt32LE(8 * i),
        pairs.readUInt32LE(8 * i + 4),
      ]);
      await compare(page, key, queries);
      const examples = await page.evaluate(() =>
        localPlaces(activeCity)
          .slice(0, 6)
          .map((p) => snap(p.xy, p.name)?.id),
      );
      await checkDaytime(page, key, examples);
      for (let i = 0; i < 6; i += 2) {
        const a = examples[i],
          b = examples[i + 1];
        const records = await compare(page, key, [
          [a, b],
          [b, a],
        ]);
        for (const record of [records[0], records[4]])
          assert.equal(Buffer.from(record, "base64").readUInt32LE(0), 1);
      }
      for (const theme of ["light", "dark"]) {
        const prefix = slug + "-" + theme + "-";
        if ((await page.getAttribute("html", "data-theme")) !== theme) await click("#theme");
        await still(page);
        assert.ok(
          await page.evaluate(
            () => map.getPaintProperty("water", "fill-color") === (dark ? "#101e36" : "#9ed7f8"),
          ),
        );
        await shot(prefix + "idle");
        await click("#start");
        await page.fill("#start", landmark.slice(0, 3));
        await page.locator(".place").first().waitFor();
        await shot(prefix + "search");
        await page.locator(".place").first().click();
        assert.equal(await page.inputValue("#start"), landmark);
        await click("#end");
        await page.locator(".place").nth(1).click();
        await page.waitForFunction(() => current?.line.length > 1);
        await click("#clear");
        await page
          .locator(".trip")
          .nth(key === "SF" ? 1 : 2)
          .click();
        await still(page);
        const forward = await routeCheck(page, key);
        await shot(prefix + "route");
        await click(".marker.dest");
        assert.deepEqual(await page.evaluate(() => stops.map((stop) => stop?.id)), forward.ids);
        await click("#swap");
        await still(page);
        const reverse = await routeCheck(page, key);
        assert.deepEqual(reverse.ids, forward.ids.slice().reverse());
        await shot(prefix + "reverse");
        const changed = theme === "light" ? 0 : 1;
        await drag(page, mobile, changed);
        await still(page);
        const after = await routeCheck(page, key);
        assert.notEqual(after.ids[changed], reverse.ids[changed]);
        await shot(prefix + "drag");
        await click("#clear");
        console.log(mode, slug, theme, "sample, search, swap, live drag and native geometry passed");
      }
      if (live) {
        await click("#start");
        const lookup = page.waitForResponse(
          (r) =>
            r.url().startsWith("https://photon.komoot.io/api/") &&
            new URL(r.url()).searchParams.get("q") === address,
        );
        await page.fill("#start", address);
        const answer = await lookup;
        const box = await page.evaluate(() => catalog[activeCity].bounds.join(","));
        assert.equal(new URL(answer.url()).searchParams.get("bbox"), box);
        assert.ok(answer.ok());
        await page.locator(".place").first().waitFor();
        await shot(slug + "-address");
        await page.keyboard.press("Escape");
      }
    }
    const cached = new Map(counts);
    for (const key of ["TO", "NYC", "SF", "TO"]) {
      await click('[data-city="' + key + '"]');
      await ready(page, key);
    }
    assert.equal(counts.get(kernel), (before.get(kernel) || 0) + 1);
    assert.deepEqual(counts, cached);
    await still(page);
    const origin = await page.evaluate(() => {
      const p = map.project(cities.TO.center);
      for (let dx = -60; dx <= 60; dx += 10) {
        const hit = [p.x + dx, p.y];
        if (!map.queryRenderedFeatures(hit, { layers: ["landmarks", "dots"] }).length) return hit;
      }
      throw new Error("No free map point");
    });
    const named = page.waitForResponse((r) => r.url().startsWith("https://photon.komoot.io/reverse/"));
    if (mobile) await page.touchscreen.tap(...origin);
    else await page.mouse.click(...origin);
    assert.ok((await named).ok());
    await page.waitForFunction(() => stops[0]?.name && !/^[\d.-]+, /.test(stops[0].name));
    await click("#info");
    const about = await page.locator("#about").innerText();
    assert.match(about, /typical daytime/i);
    assert.match(about, /exclude live traffic and turn\s+restrictions/i);
    assert.equal(await page.locator("#data a[download]").count(), 3);
    await click("#close");
    assert.deepEqual(await page.evaluate(() => window.faults), []);
  } catch (e) {
    await page.screenshot({ path: "build/atlas-failure-" + mode + ".png", scale: "css" });
    console.error(
      await page.evaluate(() => [document.body.innerText, window.faults]).catch(() => null),
      errors.slice(0, 6),
    );
    throw e;
  } finally {
    await context.close();
  }
}

async function recovery() {
  // Corrupt one valid HTTP response and interrupt a switch after instantiation.
  const { page, context } = await session(false);
  await ready(page, "TO");
  let corrupt = true;
  await page.route("**/NYC-roads-0-*.bin", async (route) => {
    if (!corrupt) return route.continue();
    const body = readFileSync(root + new URL(route.request().url()).pathname.split("/").at(-1));
    body[17] ^= 1;
    await route.fulfill({ status: 200, body });
  });
  const pick = (key) => page.locator('[data-city="' + key + '"]').click();
  await pick("NYC");
  await page.locator("#retry").waitFor();
  assert.match(await page.locator("#phase").innerText(), /verification failed/);
  assert.ok(await page.evaluate(() => !atlas && $("sheet").hidden));
  corrupt = false;
  await page.locator("#retry").click();
  await ready(page, "NYC");
  assert.ok(
    await page.evaluate(async () => {
      const part = catalog.NYC.files.index[0];
      try {
        await unpack([{ ...part, length: part.length - 1 }], new AbortController().signal);
        return false;
      } catch (e) {
        return e.message.includes("size");
      }
    }),
  );
  await page.evaluate(() => {
    const original = loadRouter;
    loadRouter = async (...params) => {
      loadRouter = original;
      window.retired = await original(...params);
      await new Promise((resolve) => (window.resumeOpen = resolve));
      return window.retired;
    };
  });
  await pick("TO");
  await page.waitForFunction(() => !!window.resumeOpen);
  await pick("TO");
  await pick("NYC");
  await page.evaluate(() => window.resumeOpen());
  await ready(page, "NYC");
  assert.ok(
    await page.evaluate(() => {
      try {
        window.retired.route(0, 0);
        return false;
      } catch (e) {
        return e.message.includes("closed");
      }
    }),
  );
  const pairs = read("NYC", "final.bin");
  const cases = Array.from({ length: 1000 }, (_, i) => [
    pairs.readUInt32LE(8 * i),
    pairs.readUInt32LE(8 * i + 4),
  ]);
  assert.ok(
    await page.evaluate((queries) => {
      const missing = queries.find(([a, b]) => atlas.router.route(a, b).status === 2);
      if (!missing) return false;
      stops = missing.map((id) => ({ id, xy: atlas.point(id), name: "Test point" }));
      renderTrip(false);
      return $("time").textContent === "No route found" && $("speed").hidden && !routeData().features.length;
    }, cases),
  );
  await page.locator("#clear").click();
  await page.fill("#start", "Nonexistent destination");
  await page.locator("#searchStatus").filter({ hasText: "No matches" }).waitFor();
  // Simulate an unavailable upstream inside fetch without generating an
  // actual HTTP failure or relying on a public service to misbehave.
  await page.evaluate(() => {
    const fetchURL = window.fetch;
    window.fetch = (url, opts) =>
      String(url).startsWith("https://photon.komoot.io/")
        ? Promise.resolve(new Response("", { status: 503 }))
        : fetchURL(url, opts);
  });
  await page.fill("#start", "Unavailable street");
  await page.keyboard.press("Enter");
  await page.locator("#searchStatus").filter({ hasText: "Search unavailable" }).waitFor();
  await page.fill("#start", "times");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  assert.equal(await page.inputValue("#start"), "Times Square");
  await context.close();
  console.log("Bad download, retry, size bound, cancellation and fallback passed");
}

try {
  mkdirSync("build/screenshots", { recursive: true });
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
    args: ["--enable-unsafe-swiftshader"],
  });
  console.log("Chromium", browser.version(), "max asset bytes", largest);
  for (const asset of ["NOTICE.txt", ...Object.values(cities).map(([slug]) => slug + "-data.zip")]) {
    const response = await fetch(url + asset);
    assert.equal(response.status, 200);
    assert.deepEqual(Buffer.from(await response.arrayBuffer()), readFileSync(root + asset));
  }
  const failures = [];
  for (const check of [() => device(false), () => device(true), recovery]) {
    try {
      await check();
    } catch (error) {
      console.error(error);
      failures.push(error);
    }
  }
  if (failures.length) throw new AggregateError(failures, "Browser checks failed");
  assert.deepEqual(errors, []);
  console.log("No console, CSP or unexpected network errors");
} finally {
  await browser?.close();
  server.closeAllConnections();
  server.close();
}
