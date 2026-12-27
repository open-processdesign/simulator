// @vitest-environment node
/**
 * T03 measurement: boot the engine in Pyodide under Node and solve the flash-drum example.
 *
 * Skipped unless PYODIDE_DIST points at an unpacked Pyodide distribution
 * (github.com/pyodide/pyodide/releases, version PYODIDE_VERSION) and WHEEL_DIR holds the
 * engine dependency wheels (`pip download --no-deps <PYPI_WHEELS> -d $WHEEL_DIR`).
 * Run: PYODIDE_DIST=… WHEEL_DIR=… npm run spike:engine
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { loadPyodide } from "pyodide";
import { bootEngine } from "./bootstrap";
import { PACK_FOLDER, type EnginePack } from "./pack";
import { PYODIDE_VERSION } from "./versions";
import { LATE_PACKAGE, lockedWheels, START_PACKAGES, unpackPackages, unzip, type Lock } from "./wheels";

const DIST = process.env.PYODIDE_DIST;
const WHEEL_DIR = process.env.WHEEL_DIR;
const ROOT = fileURLToPath(new URL("../../../", import.meta.url));

function pythonSources(dir: string): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (d: string) => {
    for (const name of readdirSync(d)) {
      const path = join(d, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (/\.(py|json)$/.test(name)) out[relative(dir, path)] = readFileSync(path, "utf-8");
    }
  };
  walk(dir);
  return out;
}

/** Bytes a browser downloads for the given Pyodide packages, including dependencies. */
function packageBytes(dist: string, names: string[]): number {
  const lock = JSON.parse(readFileSync(join(dist, "pyodide-lock.json"), "utf-8"));
  const seen = new Set<string>();
  const visit = (name: string) => {
    const key = name.toLowerCase().replace(/_/g, "-");
    if (seen.has(key)) return;
    seen.add(key);
    (lock.packages[key]?.depends ?? []).forEach(visit);
  };
  names.forEach(visit);
  return [...seen].reduce((sum, key) => sum + statSync(join(dist, lock.packages[key].file_name)).size, 0);
}

const read = async (path: string) => new Uint8Array(readFileSync(path));
const wheelFiles = () => readdirSync(WHEEL_DIR!).filter((f) => f.endsWith(".whl"));
const lock = () => JSON.parse(readFileSync(join(DIST!, "pyodide-lock.json"), "utf-8")) as Lock;
const packages = (get = read) => unpackPackages(`${DIST}/`, Promise.resolve(lock()), START_PACKAGES, wheelFiles().map((f) => join(WHEEL_DIR!, f)), get);
const late = {
  files: async () => ({ packages: await unpackPackages(`${DIST}/`, Promise.resolve(lock()), [LATE_PACKAGE], [], read), compiled: null }),
  fetch: () => new Uint8Array(readFileSync(join(DIST!, lockedWheels(lock(), [LATE_PACKAGE])[0].file))),
};

const MB = (bytes: number) => Math.round((bytes / 1e6) * 10) / 10;

describe.skipIf(!DIST || !WHEEL_DIR)("engine in Pyodide (T03 spike)", () => {
  it("boots and solves the flash-drum example", { timeout: 600_000 }, async () => {
    const example = JSON.parse(readFileSync(join(ROOT, "examples", "flash-drum.opd.json"), "utf-8"));
    const start = performance.now();
    const pyodide = await loadPyodide({ indexURL: DIST, packageCacheDir: DIST });
    const runtimeMs = Math.round(performance.now() - start);

    const engine = await bootEngine(pyodide, {
      sources: pythonSources(join(ROOT, "engine", "opd_engine")),
      packages: packages(),
      late,
      warmup: process.env.NO_WARMUP ? undefined : example,
    });

    const t0 = performance.now();
    const first = engine.simulate(example);
    const firstMs = Math.round(performance.now() - t0);
    const t1 = performance.now();
    engine.simulate(example);
    const secondMs = Math.round(performance.now() - t1);

    expect(first.converged).toBe(true);
    // Every example (pumps, columns, reactors, recycle loops) also solves in Pyodide.
    for (const f of readdirSync(join(ROOT, "examples")).filter((n) => n.endsWith(".opd.json"))) {
      const t = performance.now();
      const r = engine.simulate(JSON.parse(readFileSync(join(ROOT, "examples", f), "utf-8")));
      console.log(`example ${f}: ${Math.round(performance.now() - t)} ms`);
      expect(r.converged, f).toBe(true);
    }
    const vapor = (first.document.results as any).streams.S2;
    expect(vapor.mole_fractions.benzene).toBeGreaterThan(0.5);

    const core = ["pyodide.asm.wasm", "python_stdlib.zip", "pyodide.asm.mjs", "pyodide-lock.json"]
      .reduce((s, f) => s + statSync(join(DIST!, f)).size, 0);
    const wheels = wheelFiles().reduce((s, f) => s + statSync(join(WHEEL_DIR!, f)).size, 0);
    const report = {
      pyodide: PYODIDE_VERSION,
      engine: engine.version,
      timings_ms: [{ step: "load Python runtime", ms: runtimeMs }, ...engine.timings,
        { step: "first solve", ms: firstMs }, { step: "second solve", ms: secondMs }],
      download_MB: {
        core: MB(core),
        packages: MB(packageBytes(DIST!, [...START_PACKAGES, LATE_PACKAGE])),
        pypi_wheels: MB(wheels),
      },
      vapor_benzene: vapor.mole_fractions.benzene,
    };
    console.log(JSON.stringify(report, null, 2));
  });

  it("starts from the files of the engine pack with the same results (T1305)", { timeout: 600_000 }, async () => {
    const example = JSON.parse(readFileSync(join(ROOT, "examples", "flash-drum.opd.json"), "utf-8"));
    const { files } = JSON.parse(readFileSync(join(PACK_FOLDER, "manifest.json"), "utf-8")) as { files: EnginePack };
    const packed = (name: keyof EnginePack) => new Uint8Array(readFileSync(join(PACK_FOLDER, files[name])));
    const boot = async (pack: boolean) => {
      const pyodide = await loadPyodide({ indexURL: DIST, packageCacheDir: DIST });
      let asked = 0, hurried = 0;
      const engine = await bootEngine(pyodide, {
        sources: pythonSources(join(ROOT, "engine", "opd_engine")),
        packages: pack ? packages(async (path) => (path.includes("/chemicals-") ? packed("chemicals") : read(path))) : packages(),
        late: {
          files: async () => ({ ...(await late.files()), compiled: pack ? await unzip(packed("late")) : null }),
          fetch: () => { hurried++; return late.fetch(); },
        },
        ...(pack && { compiled: Promise.all([unzip(packed("python")), unzip(packed("engine"))]).then((all) => all.flat()), names: () => { asked++; return packed("names"); } }),
      });
      const result = engine.simulate(example);
      expect(asked).toBe(0);
      const compiled = pyodide.runPython("import thermo; thermo.__cached__.startswith('/pyc') and __import__('os').path.exists(thermo.__cached__)");
      // With the pack SciPy is there in time; without it, a calculation asks for it first.
      if (!pack) pyodide.runPython("from scipy.optimize import brentq");
      await engine.finish();
      expect(pyodide.runPython("from scipy.optimize import brentq; brentq(lambda x: x * x - 2, 0, 2)")).toBeCloseTo(Math.SQRT2, 10);
      expect(hurried).toBe(pack ? 0 : 1);
      expect(pyodide.runPython('import os; os.path.exists("/pyc")')).toBe(false);
      // A name that only the large table has.
      const rare = pyodide.runPython("from chemicals import CAS_from_any; CAS_from_any('2-furanacetic acid')");
      expect(asked).toBe(pack ? 1 : 0);
      expect(() => pyodide.runPython("CAS_from_any('no such chemical')")).toThrow("not recognized");
      return { result, compiled, rare, ms: engine.timings.find((s) => s.step === "import engine")!.ms };
    };
    const without = await boot(false), prepared = await boot(true);
    const values = (r: typeof without) => ({ ...(r.result.document.results as object), timestamp: null });
    expect(values(prepared)).toEqual(values(without));
    expect([without.rare, prepared.rare]).toEqual(["2745-26-8", "2745-26-8"]);
    expect([without.compiled, prepared.compiled]).toEqual([false, true]);
    expect(prepared.ms).toBeLessThan(without.ms);
  });
});
