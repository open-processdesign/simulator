/// <reference lib="webworker" />
/**
 * Web Worker that runs the OPD engine (Python, via Pyodide) off the main thread.
 * Pyodide and its packages come from the jsDelivr CDN; thermo/chemicals/fluids from PyPI. All downloads start at once.
 */
import { loadPyodide } from "pyodide";
import { bytecodeStore } from "@/sw/bytecodeStore";
import { keepEngine } from "@/sw/engineCache";
import { bootEngine, unpackPackages, type Engine } from "./bootstrap";
import { engineSource } from "./source";
import { OPD_ENGINE_SOURCES } from "./sources";
import type { WorkerRequest, WorkerResponse } from "./protocol";
import warmup from "../../../examples/flash-drum.opd.json";

declare const self: DedicatedWorkerGlobalScope;

const post = (message: WorkerResponse) => self.postMessage(message);

const source = engineSource(import.meta.env);
const absolute = (url: string) => new URL(url, self.location.href).href;
const PYODIDE_URL = absolute(source.pyodide);
const WHEELS = source.wheels.map(absolute);

const ready: Promise<Engine> = (async () => {
  const start = performance.now();
  post({ type: "progress", step: "load Python runtime" });
  const lock = fetch(`${PYODIDE_URL}pyodide-lock.json`).then((answer) => {
    if (!answer.ok) throw new Error(`${answer.url}: ${answer.status}`);
    return answer.json();
  });
  const packages = unpackPackages(PYODIDE_URL, lock, WHEELS);
  packages.catch(() => {}); // reported by bootEngine, which waits for it
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL, lockFileContents: lock, packageBaseUrl: PYODIDE_URL });
  const runtimeMs = Math.round(performance.now() - start);
  const engine = await bootEngine(pyodide, {
    sources: OPD_ENGINE_SOURCES,
    packages,
    warmup,
    bytecode: import.meta.env.PROD ? await bytecodeStore(source.cache, OPD_ENGINE_SOURCES).catch(() => undefined) : undefined,
    onProgress: (step) => post({ type: "progress", step }),
  });
  engine.timings.unshift({ step: "load Python runtime", ms: runtimeMs });
  post({ type: "ready", version: engine.version, timings: engine.timings });
  if (import.meta.env.PROD) {
    // After the page has been told: none of this may delay the first calculation, or stop it.
    setTimeout(() => void (async () => {
      if (await keepEngine(source.cache, [PYODIDE_URL, ...WHEELS])) post({ type: "kept" });
      await engine.keepBytecode();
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
