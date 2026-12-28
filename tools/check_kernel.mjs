import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const module = new WebAssembly.Module(readFileSync("build/ch_kernel.wasm"));
assert.deepEqual(WebAssembly.Module.imports(module), []);
const api = new WebAssembly.Instance(module, {}).exports;
api.__wasm_call_ctors?.();
assert.equal(api.ch_kernel_magic() >>> 0, 0x43483031);
console.log("Freestanding kernel loaded, zero imports, CH01 magic OK.");
