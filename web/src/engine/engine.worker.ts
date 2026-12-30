/// <reference lib="webworker" />
/**
 * Web Worker that runs the OPD engine (Python, via Pyodide) off the main thread.
 * Pyodide and its packages come from the jsDelivr CDN; thermo/chemicals/fluids from PyPI. All downloads start at once.
 */
import { loadPyodide } from "pyodide";
import pack from "virtual:engine-pack";
import { keepEngine } from "@/sw/engineCache";
import { bootEngine, type Engine } from "./bootstrap";
import { engineSource } from "./source";
import { OPD_ENGINE_SOURCES } from "./sources";
import { download, LATE_PACKAGE, lockedWheels, START_PACKAGES, unpackPackages, unzip, type Lock } from "./wheels";
import type { WorkerRequest, WorkerResponse } from "./protocol";
import { stopped } from "./stopSignal";
import warmup from "../../../examples/flash-drum.opd.json";

declare const self: DedicatedWorkerGlobalScope;

const post = (message: WorkerResponse) => self.postMessage(message);

const source = engineSource(import.meta.env);
const absolute = (url: string) => new URL(url, self.location.href).href;
const PYODIDE_URL = absolute(source.pyodide);
const WHEELS = source.wheels.map(absolute);
/** Files that the build prepared (T1305). */
const PACK_URL = absolute("../engine/");
const CHEMICALS = /\/chemicals-[^/]*\.whl$/;

/** The prepared `chemicals` comes without its large table of names; if it cannot be loaded, the whole wheel does. */
const get = (url: string, sha256?: string) => (pack && CHEMICALS.test(url) ? download(PACK_URL + pack.chemicals).catch(() => download(url)) : download(url, sha256));

/** For a file that Python waits for: the request holds up the worker. */
function downloadNow(url: string): Uint8Array {
  const request = new XMLHttpRequest();
  request.open("GET", url, false);
  request.responseType = "arraybuffer";
  request.send();
  if (request.status !== 200) throw new Error(`${url}: ${request.status}`);
  return new Uint8Array(request.response as ArrayBuffer);
}

/** Compiled files from the pack. Without them Python compiles by itself, as in development. */
const compiledFiles = (...names: string[]) => Promise.all(names.map((name) => download(PACK_URL + name).then(unzip))).then((all) => all.flat(), () => null);

const ready: Promise<Engine> = (async () => {
  const start = performance.now();
  post({ type: "progress", step: "load Python runtime" });
  const lock = fetch(`${PYODIDE_URL}pyodide-lock.json`).then((answer) => {
    if (!answer.ok) throw new Error(`${answer.url}: ${answer.status}`);
    return answer.json();
  });
  const packages = unpackPackages(PYODIDE_URL, lock, START_PACKAGES, WHEELS, get);
  packages.catch(() => {}); // reported by bootEngine, which waits for it
  const compiled = pack ? compiledFiles(pack.python, pack.engine) : undefined;
  // The late package has the line to itself once the others are there.
  const late = packages.then(async () => ({ packages: await unpackPackages(PYODIDE_URL, lock, [LATE_PACKAGE], []), compiled: pack ? await compiledFiles(pack.late) : null }));
  late.catch(() => {});
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL, lockFileContents: lock, packageBaseUrl: PYODIDE_URL });
  const runtimeMs = Math.round(performance.now() - start);
  const lateWheel = PYODIDE_URL + lockedWheels(await lock as Lock, [LATE_PACKAGE])[0].file;
  const engine = await bootEngine(pyodide, {
    sources: OPD_ENGINE_SOURCES,
    packages,
    warmup,
    compiled,
    names: pack ? () => downloadNow(PACK_URL + pack!.names) : undefined,
    late: { files: () => late, fetch: () => downloadNow(lateWheel) },
    onProgress: (step) => post({ type: "progress", step }),
  });
  engine.timings.unshift({ step: "load Python runtime", ms: runtimeMs });
  post({ type: "ready", version: engine.version, timings: engine.timings });
  // After the page has been told: none of this may stop the first calculation.
  setTimeout(() => void (async () => {
    await engine.finish();
    if (import.meta.env.PROD && await keepEngine(source.cache, [PYODIDE_URL, PACK_URL, ...WHEELS], pack ? [PACK_URL + pack.names] : [])) post({ type: "kept" });
  })().catch(() => {}));
  return engine;
})();

ready.catch((error: unknown) => post({ type: "failed", error: String(error) }));

self.onmessage = async (event: MessageEvent<WorkerRequest>) => {
  const request = event.data;
  const { id, doc } = request;
  try {
    const engine = await ready;
    if (request.type === "validate") {
      post({ id, type: "validate", issues: engine.validate(doc) });
      return;
    }
    if (request.type === "calculate") {
      post({ id, type: "calculate", result: engine.calculate(request.name, doc, request.request, (partial) => post({ id, type: "partial", partial }),
        request.stop ? () => stopped(request.stop!) : undefined) });
      return;
    }
    if (request.type === "component_properties") {
      post({ id, type: "component_properties", rows: engine.componentProperties(doc) });
      return;
    }
    if (request.type === "binary_parameters") {
      post({ id, type: "binary_parameters", rows: engine.binaryParameters(doc) });
      return;
    }
    const start = performance.now();
    const url = request.stop;
    let lastCheck = -Infinity;
    const result = engine.simulate(doc, request.scope, url ? () => {
      const now = performance.now();
      if (now - lastCheck < 30) return false;
      lastCheck = now;
      return stopped(url);
    } : undefined);
    post({ id, type: "result", result, ms: Math.round(performance.now() - start) });
  } catch (error) {
    post({ id, type: "error", error: String(error) });
  }
};
