/** Packages built into the Pyodide distribution (compiled to WebAssembly). */
export const PYODIDE_PACKAGES = ["micropip", "numpy", "scipy", "pandas", "pydantic"];
/** Pure-Python wheels installed from PyPI with micropip (pinned; MIT licensed). */
export const PYPI_WHEELS = ["fluids==1.3.1", "chemicals==1.5.2", "thermo==0.6.1", "ht==1.2.0"];
/** Version of the Pyodide distribution; must match the `pyodide` npm package. */
export const PYODIDE_VERSION = "314.0.8";
export const PYODIDE_CDN = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const PACKAGE_ROOT = "/home/pyodide/opd_engine";
export async function bootEngine(pyodide, options) {
    const timings = [];
    const step = async (name, run) => {
        options.onProgress?.(name);
        const start = performance.now();
        const value = await run();
        timings.push({ step: name, ms: Math.round(performance.now() - start) });
        return value;
    };
    await step("load numpy/scipy/pandas/pydantic", () => pyodide.loadPackage(PYODIDE_PACKAGES));
    await step("install thermo/chemicals/fluids", async () => {
        const micropip = pyodide.pyimport("micropip");
        await micropip.install(options.wheels ?? PYPI_WHEELS, { deps: false });
        micropip.destroy();
    });
    await step("write opd_engine sources", () => {
        for (const [path, text] of Object.entries(options.sources)) {
            const full = `${PACKAGE_ROOT}/${path}`;
            pyodide.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
            pyodide.FS.writeFile(full, text);
        }
    });
    const api = await step("import engine", () => {
        pyodide.runPython(`import sys\nif "/home/pyodide" not in sys.path: sys.path.insert(0, "/home/pyodide")`);
        const runtime = pyodide.pyimport("opd_engine.runtime");
        pyodide.runPython("import opd_engine.adapters.reference");
        return {
            simulate: runtime.simulate_json,
            binaryParameters: runtime.binary_parameters_json,
            componentProperties: runtime.component_properties_json,
            validate: runtime.validate_json,
            diagram: runtime.diagram_json,
            hydraulics: runtime.hydraulics_json,
            utilities: runtime.utilities_json,
            costing: runtime.costing_json,
            solids: runtime.solids_json,
            separation: runtime.separation_json,
            heat_equipment: runtime.heat_equipment_json,
            footprint: runtime.footprint_json,
            uncertainty: runtime.uncertainty_json,
            properties: runtime.properties_json,
            safety: runtime.safety_json,
            batch: runtime.batch_json,
            regress: runtime.regress_json,
            evaporator: runtime.evaporator_json,
            control: runtime.control_json,
            electrolytes: runtime.electrolytes_json,
            assay: runtime.assay_json,
        };
    });
    if (options.warmup !== undefined) {
        await step("warm-up solve", () => api.simulate(JSON.stringify(options.warmup)));
    }
    const version = pyodide.runPython("import opd_engine.adapter as a; a.get('reference').version()");
    return {
        timings,
        version,
        simulate(doc) {
            return JSON.parse(api.simulate(JSON.stringify(doc)));
        },
        validate(doc) {
            return JSON.parse(api.validate(JSON.stringify(doc)));
        },
        calculate(name, doc, request) {
            const body = JSON.stringify(request);
            return JSON.parse(name === "evaporator" || name === "assay" || name === "control" || name === "electrolytes" ? api[name](body) : api[name](JSON.stringify(doc), body));
        },
        componentProperties(doc) {
            return JSON.parse(api.componentProperties(JSON.stringify(doc)));
        },
        binaryParameters(doc) {
            return JSON.parse(api.binaryParameters(JSON.stringify(doc)));
        },
    };
}
