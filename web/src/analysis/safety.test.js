import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json").doc;
const q = (value, unit) => ({ value, unit });
function open(tool, result) {
    const calculate = vi.fn(async (..._) => result);
    const solved = { ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams: {}, units: {} } } } };
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(RunButton, {}), _jsx(AnalysisPage, {})] }), structuredClone(flash), () => ({ ...fakeEngine(), simulate: async () => solved, calculate }));
    fireEvent.click(screen.getByRole("button", { name: tool }));
    return calculate;
}
const solve = async () => {
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    const button = screen.getByRole("button", { name: "Calculate" });
    await waitFor(() => expect(button).toBeEnabled());
    return () => fireEvent.click(button);
};
describe("relief valve and storage tank (T159E)", () => {
    it("sizes a valve for a fire and shows the orifice", async () => {
        const calculate = open("Relief valve", {
            ok: true, issues: [], valve: { letter: "K", count: 2, critical: true },
            values: { area: q(0.002, "m2"), orifice_area: q(0.00237, "m2"), mass_flow: q(3, "kg/s"), capacity: q(3.5, "kg/s"),
                relieving_pressure: q(1.2e6, "Pa"), temperature: q(400, "K"), heat_input: q(1e6, "W") },
        });
        expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
        const press = await solve();
        fireEvent.change(screen.getByLabelText("Case"), { target: { value: "fire" } });
        expect(screen.queryByLabelText("Relief flow")).toBeNull();
        press();
        expect(await screen.findByText(/2 × Orifice K/)).toBeInTheDocument();
        expect(calculate.mock.calls[0][2]).toEqual({ type: "relief", stream: flash.streams[0].id, case: "fire", rupture_disk: false,
            set_pressure: 1e6, back_pressure: 101325, overpressure: 0.21, wetted_area: 50, drainage: true });
        expect(calculate.mock.calls[0][1].results).toBeTruthy();
    });
    it("asks for days and shows the roof of a tank", async () => {
        const calculate = open("Storage tank", { ok: true, issues: [], roof: "floating", values: { volume: q(100, "m3") } });
        (await solve())();
        expect(await screen.findByText("Floating roof")).toBeInTheDocument();
        expect(calculate.mock.calls[0][2]).toMatchObject({ type: "tank", count: 1, time: 7 * 86400, fill_fraction: 0.9 });
    });
});
