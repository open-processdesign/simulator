/**
 * CoolProp's WebAssembly build against its native build, fluid by fluid (T1325). A call that ends Python is noted and the rest goes on in a new one.
 *   python calls.py > calls.json
 *   node browser_calls.mjs <pyodide/pyodide.mjs> <unpacked Pyodide> <coolprop wheel> calls.json [part/parts]
 */
import { readFileSync } from "node:fs";
import { basename, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [loader, dist, wheel, list, part = "1/1"] = process.argv.slice(2);
const { loadPyodide } = await import(pathToFileURL(resolve(loader)).href);
const [k, n] = part.split("/").map(Number);
const all = JSON.parse(readFileSync(list, "utf-8"));
const fluids = [...new Set(all.map((c) => c[0]))].filter((_, i) => i % n === k - 1);
const todo = all.filter((c) => fluids.includes(c[0]));
const crashed = [], different = [];
let compared = 0;

async function start() {
  const indexURL = resolve(dist) + "/";
  const python = await loadPyodide({ indexURL, packageCacheDir: indexURL, stderr() {} });
  await python.loadPackage(["micropip", "numpy"], { messageCallback() {} });
  python.FS.writeFile(`/tmp/${basename(wheel)}`, readFileSync(wheel));
  await python.pyimport("micropip").install(`emfs:/tmp/${basename(wheel)}`, { deps: false });
  python.runPython(`import json
import CoolProp.CoolProp as CP
def ask(text):
    try: return CP.PropsSI(*json.loads(text))
    except ValueError: return None`);
  return python;
}

console.error = () => {}; // Pyodide prints the state of a Python that has ended
let python = await start();
for (const [fluid, name, call, native] of todo) {
  let found;
  try {
    found = python.globals.get("ask")(JSON.stringify(call)) ?? null;
  } catch (error) {
    crashed.push([fluid, name, String(error.message).split("\n").at(-1).slice(0, 60)]);
    python = await start();
    continue;
  }
  compared += 1;
  if ((found === null) !== (native === null) || (native !== null && Math.abs(found / native - 1) > 1e-6)) different.push([fluid, name, native, found]);
}
console.log(JSON.stringify({ part, calls: todo.length, compared, crashed, different }, null, 1));
