// Browser regression for the optimized Wasm kernel. Node alone did not
// reproduce WebKit rejecting all three production indexes with status 28.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readdirSync } from "node:fs";

const { webkit } = createRequire(import.meta.url)("playwright-core");
const root = "build/web-demo/";
const assets = new Set(readdirSync(root));
const browser = await webkit.launch({ executablePath: process.env.WEBKIT });
try {
  const page = await browser.newPage({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("https://atlas.test/**", (route) => {
    const name = new URL(route.request().url()).pathname.slice(1) || "index.html";
    return assets.has(name) ? route.fulfill({ path: root + name }) : route.abort();
  });
  await page.goto("https://atlas.test/", { waitUntil: "domcontentloaded" });
  for (const city of ["TO", "NYC", "SF"]) {
    if (city !== "TO") await page.locator('[data-city="' + city + '"]').tap();
    await page.locator("#retry:visible, #trips:visible .trip:first-child").waitFor({ timeout: 60000 });
    assert.equal(
      await page.locator("#retry").isVisible(),
      false,
      city + ": " + (await page.locator("#phase").innerText()),
    );
    assert.equal(await page.locator(".trip").count(), 3);
    await page.locator(".trip").first().tap();
    await page.locator("#speed").waitFor();
    assert.match(await page.locator("#timing").innerText(), /Blood WASM/);
    assert.equal(await page.locator(".marker").count(), 2);
    console.log("WebKit loaded and routed", city);
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
