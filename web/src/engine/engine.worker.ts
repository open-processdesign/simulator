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
import { download, unpackPackages, unzip } from "./wheels";
import type { WorkerRequest, WorkerResponse } from "./protocol";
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

/** Python waits for this file, so the request holds up the worker. */
function names(): Uint8Array {
  const request = new XMLHttpRequest();
  request.open("GET", PACK_URL + pack!.names, false);
  request.responseType = "arraybuffer";
  request.send();
  if (request.status !== 200) throw new Error(`${PACK_URL + pack!.names}: ${request.status}`);
  return new Uint8Array(request.response as ArrayBuffer);
}

const ready: Promise<Engine> = (async () => {
  const start = performance.now();
  post({ type: "progress", step: "load Python runtime" });
  const lock = fetch(`${PYODIDE_URL}pyodide-lock.json`).then((answer) => {
    if (!answer.ok) throw new Error(`${answer.url}: ${answer.status}`);
    return answer.json();
  });
  const packages = unpackPackages(PYODIDE_URL, lock, WHEELS, get);
  packages.catch(() => {}); // reported by bootEngine, which waits for it
  // Without the compiled files Python compiles by itself, as in development.
  const compiled = pack ? Promise.all([pack.python, pack.engine].map((name) => download(PACK_URL + name).then(unzip))).then((all) => all.flat(), () => null) : undefined;
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL, lockFileContents: lock, packageBaseUrl: PYODIDE_URL });
  const runtimeMs = Math.round(performance.now() - start);
  const engine = await bootEngine(pyodide, {
    sources: OPD_ENGINE_SOURCES,
    packages,
    warmup,
    compiled,
    names: pack ? names : undefined,
    onProgress: (step) => post({ type: "progress", step }),
  });
  engine.timings.unshift({ step: "load Python runtime", ms: runtimeMs });
  post({ type: "ready", version: engine.version, timings: engine.timings });
  if (import.meta.env.PROD) {
    // After the page has been told: none of this may delay the first calculation, or stop it.
    setTimeout(() => void (async () => {
      // One by one, so that a calculation asked for meanwhile waits for one module at most.
      while (engine.loadNext()) await new Promise((next) => setTimeout(next));
      if (await keepEngine(source.cache, [PYODIDE_URL, PACK_URL, ...WHEELS], pack ? [PACK_URL + pack.names] : [])) post({ type: "kept" });
    })().catch(() => {}));
  }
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
      post({ id, type: "calculate", result: engine.calculate(request.name, doc, request.request, (partial) => post({ id, type: "partial", partial })) });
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
    const result = engine.simulate(doc);
    post({ id, type: "result", result, ms: Math.round(performance.now() - start) });
  } catch (error) {
    post({ id, type: "error", error: String(error) });
  }
};
