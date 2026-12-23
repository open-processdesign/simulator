import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
const doc = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json").doc;
const q = (value, unit = "1") => ({ value, unit });
it("sends feed footprints and outlet fates and shows the sources (T159I2)", async () => {
    const result = { ok: true, issues: [], totals: { co2e: q(2e6, "kg"), product_mass: q(1e6, "kg"), intensity: q(2) },
        sources: [{ source: "feed", id: "FEED-1", co2e: q(1.5e6, "kg") }, { source: "utility", id: "electricity", co2e: q(5e5, "kg") }],
        products: [{ id: "PROD-2", mass: q(1e6, "kg"), share: q(1), co2e: q(2e6, "kg"), intensity: q(2) }] };
    const calculate = vi.fn(async (..._) => result);
    const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: {} } } } });
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(RunButton, {}), _jsx(AnalysisPage, {})] }), structuredClone(doc), () => ({ ...fakeEngine(), simulate, calculate }));
    fireEvent.click(screen.getByRole("button", { name: "Carbon footprint" }));
    const run = screen.getByRole("button", { name: "Run" });
    await waitFor(() => expect(run).toBeEnabled());
    fireEvent.click(run);
    await waitFor(() => expect(screen.queryByText("Run the flowsheet first.")).toBeNull());
    const feed = screen.getByRole("textbox", { name: /^FEED-1/ });
    fireEvent.change(feed, { target: { value: "1.5" } });
    fireEvent.blur(feed);
    const button = screen.getByRole("button", { name: "Calculate" });
    for (const outlet of [/^PROD-1/, /^PROD-2/])
        fireEvent.change(screen.getByRole("combobox", { name: outlet }), { target: { value: "burned" } });
    expect(screen.getByText("At least one outlet must be a product.")).toBeInTheDocument();
    expect(button).toBeDisabled();
    fireEvent.change(screen.getByRole("combobox", { name: /^PROD-2/ }), { target: { value: "product" } });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByRole("region", { name: "Where it comes from" })).toHaveTextContent("Electricity");
    expect(calculate.mock.calls[0][2]).toEqual({ feeds: { "FEED-1": 1.5 }, outlets: { "PROD-1": "burned", "PROD-2": "product" }, allocation: "mass", operating_time: 8000 * 3600 });
});
