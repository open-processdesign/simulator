/// <reference lib="webworker" />
/**
 * Web Worker that runs the OPD engine (Python, via Pyodide) off the main thread.
 * Pyodide and its packages come from the jsDelivr CDN; thermo/chemicals/fluids from PyPI.
 */
import { loadPyodide } from "pyodide";
import { bootEngine, PYODIDE_CDN } from "./bootstrap";
import { OPD_ENGINE_SOURCES } from "./sources";
import warmup from "../../../examples/flash-drum.opd.json";
const post = (message) => self.postMessage(message);
// Build-time overrides for self-hosting or offline testing (see web/README.md):
// VITE_PYODIDE_URL — Pyodide distribution base URL; VITE_WHEELS — comma-separated wheel URLs.
const PYODIDE_URL = import.meta.env.VITE_PYODIDE_URL || PYODIDE_CDN;
const WHEELS = import.meta.env.VITE_WHEELS
    ? import.meta.env.VITE_WHEELS.split(",").map((w) => new URL(w, self.location.href).href)
    : undefined;
const ready = (async () => {
    const start = performance.now();
    post({ type: "progress", step: "load Python runtime" });
    const pyodide = await loadPyodide({ indexURL: new URL(PYODIDE_URL, self.location.href).href });
    const runtimeMs = Math.round(performance.now() - start);
    const engine = await bootEngine(pyodide, {
        sources: OPD_ENGINE_SOURCES,
        wheels: WHEELS,
        warmup,
        onProgress: (step) => post({ type: "progress", step }),
    });
    engine.timings.unshift({ step: "load Python runtime", ms: runtimeMs });
    post({ type: "ready", version: engine.version, timings: engine.timings });
    return engine;
})();
ready.catch((error) => post({ type: "failed", error: String(error) }));
self.onmessage = async (event) => {
    const request = event.data;
    const { id, doc } = request;
    try {
        const engine = await ready;
        if (request.type === "validate") {
            post({ id, type: "validate", issues: engine.validate(doc) });
            return;
        }
        if (request.type === "calculate") {
            post({ id, type: "calculate", result: engine.calculate(request.name, doc, request.request) });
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
    }
    catch (error) {
        post({ id, type: "error", error: String(error) });
    }
};
