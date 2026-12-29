// Keep file:// pages self-contained. Only the web build may request same-origin files.
import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join } from "node:path";

const source = name => readFileSync(new URL(name, import.meta.url), "utf8");
const hosted = process.argv[2] === "--web";
const stage = process.argv[3];
const output = hosted ? join(stage,"site/index.html") : "build/map.html";
const wasm = readFileSync("build/ch_kernel.wasm");
const digest = createHash("sha256").update(wasm).digest("hex");
const checked = JSON.parse(source("../data/toronto/verification.json"));
const {example, places} = JSON.parse(source("../data/toronto/source.json"));
const kernel = {size: wasm.length, hash: digest, toronto: checked.identity, example, places};
const router = source("router.mjs").replace(/^export /gm, "");
const inline = data => JSON.stringify(data).replaceAll("<","\\u003c");
let page = source("template.html")
  .replace("/* style */", () => source("map.css") + (hosted ? source("web.css") : ""))
  .replace("/* router */", () => router)
  .replace("/* kernel */", () => "const kernel = "+inline(kernel)+";")
  .replace("/* map */", () => source("map.js"));
if (hosted) {
  const catalog = JSON.parse(readFileSync(join(stage,"catalog.json"),"utf8"));
  page = page.replace("connect-src 'none'", "connect-src 'self'; img-src data:")
    .replace("<head>", '<head>\n<meta name="route-atlas-build" content="1"><link rel="icon" href="data:,">')
    .replace('<span id="offline">Offline</span>', () => source("regions.html"))
    .replace('id="change" hidden>Open files', 'id="change" hidden>Open local files')
    .replace('id="welcome"', 'id="welcome" hidden')
    .replace("<!-- loading -->", () => source("loading.html"))
    .replace('<span id="size"></span>', '<span id="size"></span> · <a class="notice" href="NOTICE.txt" target="_blank" rel="noopener noreferrer">Data sources</a>')
    .replace("<!-- download -->", '<a href="toronto-data.zip" download>Road data</a>')
    .replace("</script>", () => "const catalog = "+inline(catalog)+";\n"+source("web.js")+"\n</script>");
}
writeFileSync(output, page);
console.log(output, Buffer.byteLength(page), "bytes, kernel", wasm.length, "bytes, SHA-256", digest);
