// Keep file:// pages self-contained. Only the web build may request same-origin files.
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join } from "node:path";

const source = (name) => readFileSync(new URL(name, import.meta.url), "utf8");
const hosted = process.argv[2] === "--web";
const stage = process.argv[3];
const output = hosted ? join(stage, "site/index.html") : "build/map.html";
const wasm = readFileSync("build/ch_kernel.wasm");
const digest = createHash("sha256").update(wasm).digest("hex");
const checked = JSON.parse(source("../data/toronto/verification.json"));
const { example, places } = JSON.parse(source("../data/toronto/source.json"));
const offlineCities = hosted
  ? {}
  : Object.fromEntries(
      [
        ["new-york", "New York"],
        ["bay-area", "Bay Area"],
      ].map(([folder, name]) => [
        JSON.parse(source("../data/" + folder + "/verification.json")).identity,
        name,
      ]),
    );
const kernel = { size: wasm.length, hash: digest, toronto: checked.identity, offlineCities, example, places };
const router = source("router.mjs").replace(/^export /gm, "");
const inline = (data) => JSON.stringify(data).replaceAll("<", "\\u003c");
let page;
if (hosted) {
  const catalog = JSON.parse(readFileSync(join(stage, "catalog.json"), "utf8"));
  const emit = (ext, data) => {
    const hash = createHash("sha256").update(data).digest("hex").slice(0, 16);
    const name = "atlas-" + hash + "." + ext;
    writeFileSync(join(stage, "site", name), data);
    return name;
  };
  const app = [
    '"use strict";',
    router,
    "const kernel = " + inline({ size: wasm.length, hash: digest }) + ";",
    "const catalog = " + inline(catalog) + ";",
    ...["cities.js", "streets.js", "engine.js", "search.js", "web.js"].map(source),
  ].join("\n");
  page = source("web.html")
    .replace("atlas.css", emit("css", source("web.css")))
    .replace("atlas.js", emit("js", app));
} else {
  page = source("template.html")
    .replace("/* style */", () => source("map.css"))
    .replace("/* router */", () => router)
    .replace("/* kernel */", () => "const kernel = " + inline(kernel) + ";")
    .replace("/* map */", () => source("map.js"));
}
writeFileSync(output, page);
console.log(output, Buffer.byteLength(page), "bytes, kernel", wasm.length, "bytes, SHA-256", digest);
