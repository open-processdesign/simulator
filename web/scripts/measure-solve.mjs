/**
 * How long flowsheets take to solve in Pyodide, the Python of the browser (T1312).
 *
 *   node web/scripts/measure-solve.mjs [names…] [--runs 3] [--save f.json] [--compare f.json] [--engine other/engine]
 *
 * Runs in Node, whose V8 is the one of Chrome, with the package versions of the app. The packages are fetched
 * once from the addresses that the app uses and kept in `--packages` (default: node_modules/.cache/pyodide).
 * `--engine` measures the engine of another checkout, for the times before a change.
 * `--pyodide` takes an unpacked distribution (github.com/pyodide/pyodide/releases) instead of the network.
 * What is measured and compared is described in `engine/scripts/measure_solve.py`. Behind a proxy: NODE_USE_ENV_PROXY=1.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { loadPyodide } from "pyodide";
import { PYODIDE_CDN, PYPI_WHEELS } from "../src/engine/versions.ts";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    runs: { type: "string", default: "3" },
    save: { type: "string" },
    compare: { type: "string" },
    engine: { type: "string", default: join(ROOT, "engine") },
    pyodide: { type: "string" },
    packages: { type: "string", default: join(ROOT, "web/node_modules/.cache/pyodide") },
  },
});

mkdirSync(values.packages, { recursive: true });
for (const url of PYPI_WHEELS) {
  const path = join(values.packages, basename(url));
  if (!existsSync(path)) writeFileSync(path, Buffer.from(await (await fetch(url)).arrayBuffer()));
}

const dist = values.pyodide && resolve(values.pyodide);
const pyodide = await loadPyodide(dist ? { indexURL: dist, packageCacheDir: dist } : { packageCacheDir: values.packages, packageBaseUrl: PYODIDE_CDN });
await pyodide.loadPackage(["micropip", "numpy", "scipy", "pandas", "pydantic"], { messageCallback: () => {} });
pyodide.mountNodeFS("/root_dir", ROOT);
pyodide.mountNodeFS("/engine_dir", resolve(values.engine));
pyodide.mountNodeFS("/packages_dir", values.packages);
pyodide.globals.set("wheels", pyodide.toPy(PYPI_WHEELS.map((url) => `emfs:/packages_dir/${basename(url)}`)));
await pyodide.runPythonAsync(`
import sys
sys.dont_write_bytecode = True
import micropip
await micropip.install(wheels.to_py() if hasattr(wheels, "to_py") else wheels, deps=False)
sys.path[:0] = ["/engine_dir", "/root_dir/engine/scripts"]
`);
pyodide.globals.set("names", pyodide.toPy(positionals));
pyodide.globals.set("runs", Number(values.runs));
pyodide.globals.set("before", values.compare ? readFileSync(values.compare, "utf-8") : "");
const saved = await pyodide.runPythonAsync(`
import json, platform
import measure_solve
documents = measure_solve.load_examples(list(names))
warmup = json.loads((measure_solve.EXAMPLES / f"{measure_solve.WARMUP}.opd.json").read_text())
data = {"machine": f"Pyodide {platform.python_version()} in Node", "flowsheets": measure_solve.measure(documents, warmup, runs)}
moved = measure_solve.report(data, json.loads(before) if before else None)
json.dumps(data)
`);
if (values.save) writeFileSync(values.save, saved);
process.exit(pyodide.globals.get("moved"));
