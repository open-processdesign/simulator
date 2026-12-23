import { jsx as _jsx } from "react/jsx-runtime";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { emptyFlowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
const q = (value, unit) => ({ value, unit });
async function open(tool, result) {
    const calculate = vi.fn(async (..._) => result);
    renderWithApp(_jsx(AnalysisPage, {}), emptyFlowsheet("t"), () => ({ ...fakeEngine(), calculate }));
    fireEvent.click(screen.getByRole("button", { name: tool }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Calculate" })).toBeEnabled());
    return calculate;
}
describe("solids tools (T159B)", () => {
    it("runs a crystalliser without a flowsheet and shows sizes in micrometres", async () => {
        const calculate = await open("Crystalliser", { ok: true, issues: [], values: { median_size: q(2.64e-4, "m") },
            columns: { size: { unit: "m", values: [0, 2e-4, 6e-4] }, passing: { unit: "1", values: [0, 0.4, 0.95] } } });
        fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
        expect((await screen.findByText("Median size")).nextSibling).toHaveTextContent("264µm");
        expect(calculate.mock.calls[0][2]).toMatchObject({ type: "crystallizer", residence_time: 3600, evaporated: 0 });
    });
    it("sends either the area or the time of a filter", async () => {
        const calculate = await open("Filter", { ok: true, issues: [], values: { time: q(1800, "s") },
            columns: { time: { unit: "s", values: [0, 1800] }, filtrate: { unit: "m3", values: [0, 5] } } });
        fireEvent.change(screen.getByLabelText("Given"), { target: { value: "time" } });
        expect(screen.queryByLabelText("Filter area")).toBeNull();
        fireEvent.click(screen.getByRole("button", { name: "Calculate" }));
        expect(await screen.findByText("30.0")).toBeInTheDocument();
        expect(calculate.mock.calls[0][2]).toMatchObject({ type: "filter", time: 1800 });
        expect(calculate.mock.calls[0][2]).not.toHaveProperty("area");
    });
    it("asks for a solved stream before a cyclone", async () => {
        renderWithApp(_jsx(AnalysisPage, {}), emptyFlowsheet("t"), () => fakeEngine());
        fireEvent.click(screen.getByRole("button", { name: "Cyclone" }));
        expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
    });
});
