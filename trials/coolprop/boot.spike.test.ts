/**
 * Trial T1325, not for main: start of the engine without and with CoolProp under Node. Writes one JSON line to BOOT_OUT; TRACE=1 names the steps.
 * PYODIDE_DIST and WHEEL_DIR as in `engine.spike.test.ts`; COOLPROP_WHEEL: file of the wheel, or nothing for the site as it is;
 * SECOND=1: the start with the compiled engine kept from a first one. `trials/coolprop/boot.sh` runs all variants.
 */
import { appendFileSync, readdirSync, readFileSync, statSync } from "node:fs";
import { basename, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";
import { loadPyodide } from "pyodide";
import { bootEngine } from "../../web/src/engine/bootstrap";

const { PYODIDE_DIST: DIST, WHEEL_DIR, COOLPROP_WHEEL, SECOND } = process.env;
const ROOT = fileURLToPath(new URL("../../", import.meta.url));

function sources(dir: string): Record<string, string> {
  const files = readdirSync(dir, { recursive: true }).map((f) => join(dir, String(f))).filter((f) => f.endsWith(".py") && statSync(f).isFile());
  return Object.fromEntries(files.map((f) => [relative(dir, f), readFileSync(f, "utf-8")]));
}

it.skipIf(!DIST || !WHEEL_DIR)("starts", { timeout: 300_000 }, async () => {
  const example = JSON.parse(readFileSync(join(ROOT, "examples", "flash-drum.opd.json"), "utf-8"));
  let kept: Uint8Array | null = null;
  const boot = async () => {
    const start = performance.now();
    const pyodide = await loadPyodide({ indexURL: DIST, packageCacheDir: DIST });
    const runtime = Math.round(performance.now() - start);
    const files = [...readdirSync(WHEEL_DIR!).filter((f) => f.endsWith(".whl")).map((f) => join(WHEEL_DIR!, f)), ...(COOLPROP_WHEEL ? [COOLPROP_WHEEL] : [])];
    pyodide.FS.mkdirTree("/tmp/wheels");
    for (const f of files) pyodide.FS.writeFile(`/tmp/wheels/${basename(f)}`, readFileSync(f));
    const engine = await bootEngine(pyodide, {
      sources: sources(join(ROOT, "engine", "opd_engine")), wheels: files.map((f) => `emfs:/tmp/wheels/${basename(f)}`), warmup: example, onProgress: (step) => { if (process.env.TRACE) console.log(step); },
      bytecode: { load: async () => kept, save: async (data) => { kept = new Uint8Array(data); } },
    });
    const total = Math.round(performance.now() - start);
    expect(engine.simulate(example).converged).toBe(true);
    return { engine, total, timings: [{ step: "load Python runtime", ms: runtime }, ...engine.timings] };
  };
  let run = await boot();
  if (SECOND) {
    await run.engine.keepBytecode();
    run = await boot();
  }
  appendFileSync(process.env.BOOT_OUT ?? "/dev/stdout", JSON.stringify({ coolprop: !!COOLPROP_WHEEL, second: !!SECOND, total: run.total, ...Object.fromEntries(run.timings.map((t) => [t.step, t.ms])) }) + "\n");
});
