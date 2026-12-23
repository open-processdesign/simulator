import { jsx as _jsx } from "react/jsx-runtime";
import { render } from "@testing-library/react";
import { EngineProvider } from "@/engine/EngineProvider";
import { FlowsheetProvider } from "@/state/FlowsheetProvider";
import { RunProvider } from "@/state/RunProvider";
import { SelectionProvider } from "@/state/SelectionProvider";
/** k_ij database used by the fake engine: benzene–toluene has no entry (as in ChemSep). */
const FAKE_DB = { "74-82-8|124-38-9": 0.0978 };
/** A stand-in for the Web Worker engine with the same contract (no Pyodide in jsdom). */
export function fakeEngine(validate = () => []) {
    return {
        validate: async (doc) => validate(doc),
        ready: Promise.resolve({ version: "fake", timings: [] }),
        onProgress: () => { },
        terminate: () => { },
        simulate: () => Promise.reject(new Error("not used")),
        calculate: () => Promise.reject(new Error("not used")),
        componentProperties: async () => [],
        binaryParameters: async (doc) => {
            const { components, thermo } = doc;
            if (thermo.package === "NRTL") {
                // Methanol–water ChemSep-like values; any other pair is missing.
                const rows = [];
                for (let a = 0; a < components.length; a++)
                    for (let b = a + 1; b < components.length; b++) {
                        const [ci, cj] = [components[a], components[b]];
                        const known = ci.id === "methanol" && cj.id === "water";
                        const user = (name, i, j) => (thermo.binary_parameters ?? [])
                            .find((p) => p.name === name && p.i === i && p.j === j);
                        const cell = (name, i, j, db, miss) => {
                            const u = user(name, i, j);
                            return u ? { i, j, name, value: u.value, source: "user" }
                                : known ? { i, j, name, value: db, source: "database" } : { i, j, name, value: miss, source: "missing" };
                        };
                        rows.push(cell("nrtl_b", ci.id, cj.id, -95.13, 0), cell("nrtl_b", cj.id, ci.id, 398.95, 0), cell("nrtl_alpha", ci.id, cj.id, 0.2999, 0.3));
                    }
                return rows;
            }
            if (thermo.package === "UNIQUAC") {
                // Methanol–water ChemSep UNIQUAC values; any other pair is missing.
                const rows = [];
                for (let a = 0; a < components.length; a++)
                    for (let b = a + 1; b < components.length; b++) {
                        const [ci, cj] = [components[a], components[b]];
                        const known = ci.id === "methanol" && cj.id === "water";
                        const cell = (i, j, db) => {
                            const u = (thermo.binary_parameters ?? []).find((p) => p.name === "uniquac_b" && p.i === i && p.j === j);
                            return u ? { i, j, name: "uniquac_b", value: u.value, source: "user" }
                                : known ? { i, j, name: "uniquac_b", value: db, source: "database" } : { i, j, name: "uniquac_b", value: 0, source: "missing" };
                        };
                        rows.push(cell(ci.id, cj.id, 169.65), cell(cj.id, ci.id, -276.42));
                    }
                return rows;
            }
            if (thermo.package !== "PR" && thermo.package !== "SRK")
                return [];
            const rows = [];
            for (let a = 0; a < components.length; a++)
                for (let b = a + 1; b < components.length; b++) {
                    const [ci, cj] = [components[a], components[b]];
                    const user = (thermo.binary_parameters ?? []).find((p) => (p.i === ci.id && p.j === cj.id) || (p.i === cj.id && p.j === ci.id));
                    const db = FAKE_DB[`${ci.cas}|${cj.cas}`] ?? FAKE_DB[`${cj.cas}|${ci.cas}`];
                    rows.push(user ? { i: ci.id, j: cj.id, name: "kij", value: user.value, source: user.source }
                        : db !== undefined ? { i: ci.id, j: cj.id, name: "kij", value: db, source: "database" }
                            : { i: ci.id, j: cj.id, name: "kij", value: 0, source: "missing" });
                }
            return rows;
        },
    };
}
export function renderWithApp(ui, initial, engine = fakeEngine, options = {}) {
    return render(_jsx(EngineProvider, { create: engine, children: _jsx(FlowsheetProvider, { initial: initial, persist: options.persist, readOnly: options.readOnly, children: _jsx(RunProvider, { children: _jsx(SelectionProvider, { children: ui }) }) }) }));
}
