import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { flowsheetReducer } from "@/state/flowsheet";
import { RunButton } from "@/results/RunButton";
import { tableCsv } from "@/results/csv";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { tablesOf } from "./DataTable";
import { readData, readFile } from "./regressionData";
const example = (file) => EXAMPLES.find((e) => e.file === file).doc;
const col = (unit, values) => ({ unit, values });
const same = (_, v) => v;
function open(doc, tool, result) {
    const calculate = vi.fn(async (..._) => result);
    renderWithApp(_jsx(AnalysisPage, {}), doc, () => ({ ...fakeEngine(), calculate }));
    fireEvent.click(screen.getByRole("button", { name: tool }));
    return calculate;
}
const press = async () => {
    const button = screen.getByRole("button", { name: "Calculate" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
};
describe("measured data (T150B)", () => {
    it("reads spreadsheet rows, skips the heading and allows a missing y", () => {
        const { points } = readData("P\tx\ty\n12,3\t0,1\t0,2\n15.1 0.3\n\n", "isothermal", 323.15, (_, v) => v * 1000);
        expect(points).toEqual([
            { temperature: 323.15, pressure: 12300, x: 0.1, y: 0.2 }, { temperature: 323.15, pressure: 15100, x: 0.3 }
        ]);
    });
    it("reads comma-separated rows with a decimal point", () => {
        expect(readData("350.1,101325,0.1,0.2", "both", 0, same).points).toEqual([{ temperature: 350.1, pressure: 101325, x: 0.1, y: 0.2 }]);
    });
    it("names the first row it cannot read", () => {
        expect(readData("350 0.1 0.2\n351 abc", "isobaric", 1e5, same)).toEqual({ points: null, row: 2 });
        expect(readData("350", "isobaric", 1e5, same)).toEqual({ points: null, row: 1 });
    });
});
describe("data files (T182)", () => {
    const read = (text) => readFile(text, (kind, v) => (kind === "pressure" ? v / 1e5 : v - 273.15), (kind, v) => (kind === "pressure" ? v * 1e5 : v + 273.15));
    it("finds columns and units in any order and converts to the display units", () => {
        expect(read("# source\nx1,y1,P (kPa),T/K,comment\n0.1,0.2,50,323.15,ok\n0.3,,60,323.15,\n"))
            .toEqual({ layout: "both", text: "50\t0.5\t0.1\t0.2\n50\t0.6\t0.3" });
    });
    it("reads semicolons with decimal commas, percentages and a component name in the heading", () => {
        expect(read("P [mmHg];x (mol%);y(ethanol)\n760,0;10;0,4")).toEqual({ layout: "isothermal", text: "1.013250144\t0.1\t0.4" });
        expect(read("Sıcaklık (°C)\tx\n78,2\t0,5")).toEqual({ layout: "isobaric", text: "78.2\t0.5" });
        expect(read("T (°C)  x  y\n78 0.1 0.2")).toEqual({ layout: "isobaric", text: "78\t0.1\t0.2" });
    });
    it("says what is wrong with a file", () => {
        expect(read("x;y\n0,1;0,2")).toEqual({ problem: "columns" });
        expect(read("T (R);x\n600;0.1")).toEqual({ problem: "unit", column: "T (R)" });
        expect(read("T (K);x (wt%)\n300;10")).toEqual({ problem: "unit", column: "x (wt%)" });
        expect(read("T (K);x\n\n300;abc")).toEqual({ problem: "row", row: 3 });
    });
    it("passes text without headings on", () => {
        expect(read("350 1 0.1 0.2")).toEqual({ layout: "both", text: "350 1 0.1 0.2" });
    });
    it("fills the form from a file and shows the consistency index", async () => {
        const calculate = open(example("flash-drum.opd.json"), "Fit VLE data", {
            ok: true, issues: [], pressure_deviation: 0.01, vapor_deviation: 0.01, consistency: { rms: 0.06, index: 3 }, parameters: [], standard_errors: [],
            columns: { temperature: col("K", [323.15]), x: col("1", [0.2]), pressure: col("Pa", [2e4]), pressure_calculated: col("Pa", [2.1e4]),
                y: col("1", [0.4]), y_calculated: col("1", [0.4]) }
        });
        const pick = (text) => fireEvent.change(screen.getByLabelText("Open a CSV file", { selector: "input" }), { target: { files: [new File([text], "d.csv")] } });
        pick("T (R);x\n600;0.1");
        expect(await screen.findByRole("alert")).toHaveTextContent("T (R)");
        pick("T (K);P (kPa);x;y\n323.15;20;0.2;0.4");
        await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
        await press();
        expect((await screen.findByText("Consistency (1 best, 10 worst)")).nextSibling).toHaveTextContent("3");
        expect(calculate).toHaveBeenCalledWith("regress", expect.anything(), expect.objectContaining({ data: [{ temperature: 323.15, pressure: 20000, x: 0.2, y: 0.4 }] }));
    });
});
describe("fitted parameters (T150B)", () => {
    it("replace the pair's entries of the same name and keep their source", () => {
        const doc = structuredClone(example("flash-drum.opd.json"));
        const entry = (i, j, value, source) => ({ i, j, name: "kij", value, source });
        doc.thermo.binary_parameters = [entry("toluene", "benzene", 0.1, "user"), entry("benzene", "x", 0.2, "user")];
        const next = flowsheetReducer(doc, { type: "set_parameters", parameters: [entry("benzene", "toluene", 0.01, "regression")] });
        expect(next.thermo.binary_parameters).toEqual([entry("benzene", "x", 0.2, "user"), entry("benzene", "toluene", 0.01, "regression")]);
    });
});
describe("analysis tools (T144B, T150B, T151B)", () => {
    it("needs a solved column for McCabe–Thiele", () => {
        open(example("benzene-toluene-rigorous-column.opd.json"), "McCabe–Thiele", { ok: true, issues: [] });
        expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
    });
    it("fits pasted data and stores the parameters", async () => {
        const calculate = open(example("flash-drum.opd.json"), "Fit VLE data", {
            ok: true, issues: [], pressure_deviation: 0.0123, vapor_deviation: null,
            parameters: [{ i: "benzene", j: "toluene", name: "kij", value: 0.0214, source: "regression" }],
            standard_errors: [{ i: "benzene", j: "toluene", name: "kij", value: 0.001 }],
            columns: { temperature: col("K", [323.15, 323.15]), x: col("1", [0.2, 0.6]), pressure: col("Pa", [2e4, 3e4]), pressure_calculated: col("Pa", [2.1e4, 2.9e4]),
                y: col("1", [null, null]), y_calculated: col("1", [0.4, 0.8]) }
        });
        expect(screen.getByText("Paste the measured data.")).toBeInTheDocument();
        fireEvent.change(screen.getByRole("textbox", { name: /Paste rows/ }), { target: { value: "20000 0.2\n30000 0.6" } });
        await press();
        expect(await screen.findByText("0.0214")).toBeInTheDocument();
        expect(screen.queryByRole("img", { name: "x–y diagram" })).toBeNull();
        expect(calculate).toHaveBeenCalledWith("regress", expect.anything(), { i: "benzene", j: "toluene",
            data: [{ temperature: 323.15, pressure: 20000, x: 0.2 }, { temperature: 323.15, pressure: 30000, x: 0.6 }] });
        fireEvent.click(screen.getByRole("button", { name: "Use in this flowsheet" }));
        expect(screen.getByText("Saved with source Regression.")).toBeInTheDocument();
    });
    it("starts the batch reactor from the flowsheet's rate laws", async () => {
        const doc = example("ethane-cracking-pfr.opd.json");
        const calculate = open(doc, "Batch reactor", { ok: true, issues: [], values: {},
            columns: Object.fromEntries(["time", "temperature", "pressure", "volume", "heat", ...doc.components.map((c) => `n_${c.id}`)].map((k) => [k, col("1", [1, 2])])) });
        await press();
        expect(await screen.findByRole("img", { name: "Amount" })).toBeInTheDocument();
        const unit = doc.units.find((u) => u.type === "pfr");
        expect(calculate).toHaveBeenCalledWith("batch", expect.anything(), expect.objectContaining({ type: "reactor", energy: "isothermal", reactions: unit.options.reactions }));
    });
    it("sends the stop condition of a batch distillation", async () => {
        const calculate = open(example("flash-drum.opd.json"), "Batch distillation", { ok: false, issues: [] });
        fireEvent.change(screen.getByRole("combobox", { name: "Stop at" }), { target: { value: "still_fraction" } });
        await press();
        await waitFor(() => expect(calculate).toHaveBeenCalledWith("batch", expect.anything(), { type: "distillation", charge: { benzene: 50, toluene: 50 }, pressure: 101325, stop: { component: "benzene", still_fraction: 0.5 } }));
    });
});
describe("tables behind the charts (T143B)", () => {
    it("numbers the curves of a map and turns effects into columns", () => {
        const curve = (x) => ({ kind: "curve", columns: { x_a: col("1", x) } });
        const [curves, effects] = tablesOf({ ok: true, issues: [], curves: [curve([0.1, 0.2]), curve([0.3])], effects: [{ effect: 1, duty: { value: 5, unit: "W" } }] });
        expect(curves.map((c) => c.column.values)).toEqual([[1, 1, 2], [0.1, 0.2, 0.3]]);
        expect(effects).toEqual([{ key: "effect", column: col("1", [1]) }, { key: "duty", column: col("W", [5]) }]);
    });
    it("writes missing values as empty cells and follows the language", () => {
        const tables = [{ headers: ["a", "b, c"], rows: [[1.5, null]] }];
        expect(tableCsv(tables, "en")).toBe('\ufeffa,"b, c"\r\n1.5,\r\n');
        expect(tableCsv(tables, "tr")).toBe("\ufeffa;b, c\r\n1,5;\r\n");
    });
    it("shows the table in the chosen units", async () => {
        open(example("flash-drum.opd.json"), "Batch distillation", { ok: true, issues: [],
            values: Object.fromEntries(["distillate", "residue", "heat"].map((k) => [k, { value: 1, unit: "1" }])),
            columns: { distilled: col("1", [0, 0.5]), temperature: col("K", [360, 365]),
                ...Object.fromEntries(["benzene", "toluene"].flatMap((c) => ["x", "distillate"].map((k) => [`${k}_${c}`, col("1", [0.5, 0.4])]))) } });
        await press();
        fireEvent.click(await screen.findByText("Table and CSV"));
        expect(await screen.findByRole("columnheader", { name: "Temperature [K]" })).toBeInTheDocument();
        expect(screen.getByRole("columnheader", { name: /Collected distillate, x Benzene/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Download CSV" })).toBeEnabled();
    });
});
describe("costs (T153B, T154B)", () => {
    const q = (value, unit = "USD") => ({ value, unit });
    const solve = async (tool, result) => {
        const doc = example("benzene-toluene-rigorous-column.opd.json");
        const calculate = vi.fn(async (..._) => result);
        const solved = { ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } };
        renderWithApp(_jsxs(_Fragment, { children: [_jsx(RunButton, {}), _jsx(AnalysisPage, {})] }), doc, () => ({ ...fakeEngine(), simulate: async () => solved, calculate }));
        const start = screen.getByRole("button", { name: "Run" });
        await waitFor(() => expect(start).toBeEnabled());
        fireEvent.click(start);
        fireEvent.click(screen.getByRole("button", { name: tool }));
        await press();
        return calculate;
    };
    it("recalculates when another utility is chosen", async () => {
        const entry = (kind) => ({ kind, price: q(7.78e-9, "USD/J") });
        const calculate = await solve("Utilities", { ok: true, issues: [], totals: { annual_cost: q(1000), annual_co2: q(2000, "kg") },
            catalogue: { lp_steam: entry("heating"), hp_steam: entry("heating"), cooling_water: entry("cooling") },
            loads: [{ id: "T-1/reboiler_duty", unit: "T-1", result: "reboiler_duty", kind: "heating", utility: "lp_steam", duty: q(1e6, "W") }] });
        const choice = await screen.findByRole("combobox", { name: "Utility T-1/reboiler_duty" });
        expect(choice).toHaveDisplayValue("Automatic: Low-pressure steam");
        expect(within(choice).queryByText("Cooling water")).toBeNull();
        fireEvent.change(choice, { target: { value: "hp_steam" } });
        await waitFor(() => expect(calculate).toHaveBeenLastCalledWith("utilities", expect.anything(), expect.objectContaining({ assignments: { "T-1/reboiler_duty": "hp_steam" } })));
    });
    it("hands the estimate to the project economics", async () => {
        await solve("Equipment cost", { ok: true, issues: [], cepci: 800, totals: { purchase_cost: q(1000), bare_module_cost: q(3000), total_module_cost: q(3540), grassroots_cost: q(5000) },
            equipment: [{ unit: "P-1", equipment: "centrifugal_pump", items: 1, size: q(2, "kW"), material: "CS", extrapolated: false, purchase_cost: q(1000), bare_module_cost: q(3000) }] });
        fireEvent.click(await screen.findByRole("button", { name: "Use in project economics" }));
        expect(screen.getByText("Saved in the economics inputs.")).toBeInTheDocument();
    });
    it("puts mixed units in a column of their own", () => {
        const row = (size) => ({ unit: "P-1", size });
        const [table] = tablesOf({ ok: true, issues: [], equipment: [row(q(2, "kW")), row(q(9, "m2"))] });
        expect(table.map((c) => [c.key, c.column.values])).toEqual([["unit", ["P-1", "P-1"]], ["size", [2, 9]], ["size_unit", ["kW", "m2"]]]);
    });
});
describe("remaining diagrams (T143B, T152B, T156B)", () => {
    it("asks for the envelope of the feed", async () => {
        const calculate = open(example("flash-drum.opd.json"), "Phase envelope", { ok: true, issues: [], bubble_from: 2, critical: null, cricondentherm: null, cricondenbar: null,
            columns: { temperature: col("K", [350, 400, 380, 340]), pressure: col("Pa", [1e5, 1e6, 1.2e6, 1e5]) } });
        await press();
        expect(await screen.findByRole("img", { name: "Phase envelope" })).toBeInTheDocument();
        expect(calculate).toHaveBeenCalledWith("diagram", expect.anything(), { type: "envelope", mole_fractions: expect.objectContaining({ benzene: expect.any(Number) }) });
    });
    it("asks for extraction stages with a pure solvent", async () => {
        const doc = structuredClone(example("flash-drum.opd.json"));
        doc.components = ["s", "c", "e"].map((id) => ({ id, name: id.toUpperCase() }));
        const three = (p) => Object.fromEntries(["s", "c", "e"].map((id) => [`${p}_${id}`, col("1", [0.2, 0.3])]));
        const q = (value) => ({ value, unit: "1" });
        const calculate = open(doc, "Liquid–liquid triangle", { ok: true, issues: [], plait_points: [null], columns: { region: col("1", [1, 1]), ...three("x1"), ...three("x2") },
            extraction: { stages: q(1.6), recovery: q(0.95), extract: q(0.6), raffinate: q(0.8), whole_stages: 2, columns: { stage: col("1", [1, 2]), ...three("raffinate"), ...three("extract") } } });
        fireEvent.change(screen.getByRole("combobox", { name: "Extraction stages" }), { target: { value: "yes" } });
        await press();
        expect(await screen.findByText("1.6")).toBeInTheDocument();
        expect(calculate).toHaveBeenCalledWith("diagram", expect.anything(), { type: "ternary_lle", components: ["s", "c", "e"], temperature: 298.15, pressure: 101325,
            extraction: { solute: "s", feed: { s: 0.15, c: 0.85 }, solvent: { e: 1 }, solvent_ratio: 0.5, raffinate_fraction: 0.01 } });
    });
});
describe("petroleum cuts (T159A)", () => {
    const cut = (id, name) => ({ id, name, petroleum: { mean_boiling_point_K: 450, molar_mass_kg_mol: 0.15, critical_temperature_K: 640, critical_pressure_Pa: 2.4e6, critical_volume_m3_mol: 6e-4, acentric_factor: 0.4 } });
    it("get free ids, and the feed takes their composition", () => {
        const doc = structuredClone(example("flash-drum.opd.json"));
        doc.components.push(cut("cut-1", "Petroleum cut 1"));
        const stream = doc.streams[0].id;
        const next = flowsheetReducer(doc, { type: "add_cuts", components: [cut("cut-1", "A"), cut("cut-2", "B")], fractions: { "cut-1": 0.4, "cut-2": 0.6 }, stream });
        const ids = next.components.slice(-2).map((c) => c.id);
        expect(new Set(next.components.map((c) => c.id)).size).toBe(next.components.length);
        expect(next.streams[0].state.mole_fractions).toEqual({ [ids[0]]: 0.4, [ids[1]]: 0.6 });
    });
    it("sends the example curve in SI and adds the cuts", async () => {
        const calculate = open(example("flash-drum.opd.json"), "Petroleum cuts", {
            ok: true, issues: [], components: [cut("cut-1", "Petroleum cut 1")], mole_fractions: { "cut-1": 1 },
            values: { covered_volume: { value: 0.9, unit: "1" }, boiling_point: { value: 480, unit: "K" }, molar_mass: { value: 0.16, unit: "kg/mol" } },
            curves: [{ kind: "curve", columns: { volume_fraction: col("1", [0, 0.9]), temperature: col("K", [406, 531]) } }],
            columns: { from_volume: col("1", [0]), to_volume: col("1", [0.9]), boiling_point: col("K", [480]), molar_mass: col("kg/mol", [0.16]), mole_fraction: col("1", [1]) }
        });
        await press();
        expect(await screen.findByRole("img", { name: "Distillation curve" })).toBeInTheDocument();
        const request = calculate.mock.calls[0][2];
        expect(request).toMatchObject({ basis: "ASTM_D86", cut_count: 4, specific_gravity: 0.8 });
        expect(request.curve[3][0]).toBeCloseTo(0.5);
        expect(request.curve[3][1]).toBeCloseTo(479.85);
        fireEvent.click(screen.getByRole("button", { name: "Add to the flowsheet" }));
        expect(screen.getByText("Added to the components.")).toBeInTheDocument();
    });
});
