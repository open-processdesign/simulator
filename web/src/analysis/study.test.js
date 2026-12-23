import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { flowsheetReducer } from "@/state/flowsheet";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { inputOptions, namesIn, outputOptions, spaced, withParts } from "./study";
const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json").doc;
const temperature = { kind: "stream", id: "S1", field: "temperature" };
const q = (value, unit = "1") => ({ value, unit });
/** Solves nothing: gives fixed results and a study answer when the document has a study. */
function open(tool, study, initial = doc) {
    const simulate = vi.fn(async (sent) => ({ ms: 1, result: { converged: true, issues: [], document: { ...sent, results: {
                    converged: true, streams: { S1: { temperature: q(360, "K") } }, units: { "F-1": { duty: q(1000, "W") } },
                    ...(sent.study ? { study: { adjustments: [], ...study } } : {})
                } } } }));
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(RunButton, {}), _jsx(AnalysisPage, {})] }), initial, () => ({ ...fakeEngine(), simulate }));
    fireEvent.click(screen.getByRole("button", { name: tool }));
    return simulate;
}
const solve = async () => {
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
};
const choose = (name, value) => fireEvent.change(screen.getByRole("combobox", { name }), { target: { value } });
const calculate = () => fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
const lastStudy = (simulate) => simulate.mock.lastCall[0].study;
describe("study forms (T141, T155B)", () => {
    it("offers feed states and unit specifications as inputs, results only after a run", () => {
        const feed = doc.streams.find((s) => doc.units.find((u) => u.id === s.from.unit)?.type === "feed");
        const inputs = inputOptions(doc).map((o) => o.variable);
        expect(inputs).toContainEqual({ kind: "stream", id: feed.id, field: "temperature" });
        expect(inputs.every((v) => v.kind === "unit" || v.id === feed.id)).toBe(true);
        expect(outputOptions(doc, null)).toEqual([]);
    });
    it("finds the names in a formula but not its functions or exponents", () => {
        expect(namesIn("exp(a) / (b2 + 1e5) * a")).toEqual(["a", "b2"]);
    });
    it("spaces values and drops empty parts", () => {
        expect(spaced(300, 310, 3)).toEqual([300, 305, 310]);
        expect(withParts({ adjust: [] }, { sensitivity: undefined })).toBeUndefined();
        const study = { sensitivity: { variable: temperature, values: [1], observe: [temperature] } };
        expect(flowsheetReducer({ ...doc, study }, { type: "set_study", study: undefined })).not.toHaveProperty("study");
    });
    it("runs a sensitivity and draws its results", async () => {
        const id = inputOptions(doc)[0].variable.id;
        const simulate = open("Sensitivity", { sensitivity: { input: { ...temperature, id }, outputs: [{ kind: "unit", id: "F-1", field: "duty" }],
                rows: [{ input: q(300, "K"), outputs: [q(5, "W")] }, { input: q(310, "K"), error: "no" }, { input: q(320, "K"), outputs: [q(7, "W")] }] } });
        await solve();
        const unit = doc.units.find((u) => u.type.includes("flash")).id;
        choose("Input", `stream|${id}|temperature`);
        await waitFor(() => expect(screen.queryByText(/Run the flowsheet once/)).toBeNull());
        choose("Result", unit === "F-1" ? "unit|F-1|duty" : "plant|utilities|annual_cost");
        calculate();
        expect(await screen.findByText("Points that could not be solved: 1.")).toBeInTheDocument();
        expect(lastStudy(simulate).sensitivity.values).toHaveLength(11);
        fireEvent.click(screen.getByText("Table and CSV"));
        expect(await screen.findByRole("columnheader", { name: /Temperature \[K\]/ })).toBeInTheDocument();
    });
    it("asks for every name of a formula and removes the study again", async () => {
        const simulate = open("Formulas", { formulas: [{ id: "F1", value: q(2.5, "USD") }] });
        await solve();
        fireEvent.change(screen.getByRole("textbox", { name: "Expression" }), { target: { value: "2 * a" } });
        expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
        await waitFor(() => expect(screen.queryByText(/Run the flowsheet once/)).toBeNull());
        choose("a =", "plant|utilities|annual_cost");
        calculate();
        expect(await screen.findByText("2.5")).toBeInTheDocument();
        expect(lastStudy(simulate).formulas).toEqual([{ id: "F1", expression: "2 * a", unit: "1", variables: { a: { kind: "plant", id: "utilities", field: "annual_cost" } } }]);
        fireEvent.click(screen.getByRole("button", { name: "Remove from the flowsheet" }));
        await waitFor(() => expect(screen.queryByText("2.5")).toBeNull());
    });
});
