// file:// cannot import ES modules in a default Chromium profile. Inline the
// same router used by the ABI tests, and pin this build's trusted executable.
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";

const source = name => readFileSync(new URL(name, import.meta.url), "utf8");
const wasm = readFileSync("build/ch_kernel.wasm");
const digest = createHash("sha256").update(wasm).digest("hex");
const router = source("router.mjs").replace(/^export /gm, "");
const page = source("template.html")
  .replace("/* style */", () => source("map.css"))
  .replace("/* router */", () => router)
  .replace("/* kernel */", () => `const kernel = { size: ${wasm.length}, hash: "${digest}" };`)
  .replace("/* map */", () => source("map.js"));
writeFileSync("build/map.html", page);
console.log("build/map.html", Buffer.byteLength(page), "bytes, kernel", wasm.length, "bytes, SHA-256", digest);
