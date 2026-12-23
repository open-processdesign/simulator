import { PYODIDE_CDN, PYODIDE_VERSION, PYPI_WHEELS } from "./versions.ts";

export interface EngineSource {
  /** Base address of the Pyodide distribution. */
  pyodide: string;
  wheels: string[];
  /** Name of the browser cache; another version of Python or of a package gets another name. */
  cache: string;
}

/** Where the engine is loaded from. Build-time overrides for self-hosting or offline testing: see web/README.md. */
export function engineSource(env: { VITE_PYODIDE_URL?: string; VITE_WHEELS?: string }): EngineSource {
  const wheels = env.VITE_WHEELS ? env.VITE_WHEELS.split(",") : PYPI_WHEELS;
  const names = wheels.map((w) => w.slice(w.lastIndexOf("/") + 1).split("-").slice(0, 2).join("-"));
  return {
    pyodide: env.VITE_PYODIDE_URL || PYODIDE_CDN,
    wheels,
    cache: `opd-engine-${[PYODIDE_VERSION, ...names].join("_")}`,
  };
}
