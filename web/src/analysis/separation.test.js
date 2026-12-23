import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json").doc;
const [first, second] = flash.components;
const q = (value, unit) => ({ value, unit });
async function solved(tool, result) {
    const calculate = vi.fn(async (..._) => result);
    const streams = { [flash.streams[0].id]: { mole_fractions: { [first.id]: 0.4, [second.id]: 0.6 } } };
    const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams, units: {} } } } });
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(RunButton, {}), _jsx(AnalysisPage, {})] }), structuredClone(flash), () => ({ ...fakeEngine(), simulate, calculate }));
    fireEvent.click(screen.getByRole("button", { name: tool }));
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    await waitFor(() => expect(screen.queryByText("Run the flowsheet first.")).toBeNull());
    return calculate;
}
describe("membrane and adsorption column (T159C)", () => {
    it("needs every permeance and shows both products", async () => {
        const calculate = await solved("Membrane", { ok: true, issues: [], species: [first.id, second.id], values: { area: q(12, "m2") },
            fractions: { feed: [0.4, 0.6], permeate: [0.7123, 0.2877], retentate: [0.2, 0.8], recovery: [0.6, 0.15] } });
        const button = screen.getByRole("button", { name: "Calculate" });
        expect(button).toBeDisabled();
        for (const [c, v] of [[first, "100"], [second, "10"]]) {
            const input = screen.getByRole("textbox", { name: new RegExp(`^${c.name}`) });
            fireEvent.change(input, { target: { value: v } });
            fireEvent.blur(input);
        }
        await waitFor(() => expect(button).toBeEnabled());
        fireEvent.click(button);
        expect(await screen.findByText("0.7123")).toBeInTheDocument();
        const sent = calculate.mock.calls[0][2];
        expect(sent).toMatchObject({ type: "membrane", flow: "counter", stage_cut: 0.3 });
        expect(sent).not.toHaveProperty("area");
        expect(sent.permeances[first.id] / sent.permeances[second.id]).toBeCloseTo(10);
    });
    it("shows the breakthrough time in hours", async () => {
        const calculate = await solved("Adsorption column", { ok: true, issues: [], values: { breakthrough_time: q(9000, "s") },
            columns: { time: { unit: "s", values: [0, 9000, 18000] }, outlet: { unit: "1", values: [0, 0.05, 1] } } });
        fireEvent.change(screen.getByLabelText("Adsorbed component"), { target: { value: second.id } });
        fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
        expect(await screen.findByText("2.50")).toBeInTheDocument();
        expect(calculate.mock.calls[0][2]).toMatchObject({ type: "adsorber", component: second.id, capacity: 3 });
    });
});
