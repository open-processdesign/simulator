import { jsx as _jsx } from "react/jsx-runtime";
import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { buildReport } from "@/report/model";
import { renderWithApp } from "@/test/render";
import { conversion, kindOf } from "@/units/units";
import { resultsCsv } from "./csv";
import { StreamTable } from "./StreamTable";
const q = (value, unit) => ({ value, unit });
const doc = {
    ...emptyFlowsheet("t"),
    components: [{ id: "water", name: "water", cas: "7732-18-5" }],
    units: [{ id: "A", type: "feed" }, { id: "B", type: "product" }],
    streams: [{ id: "S1", from: { unit: "A", port: "out" }, to: { unit: "B", port: "in" } }],
};
// Display-only numbers; real ones come from the engine.
const results = {
    engine: "reference", engine_version: "x", converged: true, units: {},
    streams: { S1: { temperature: q(300, "K"), pressure: q(1e5, "Pa"), molar_flow: q(1, "mol/s"), vapor_fraction: q(0, "1"),
            mole_fractions: { water: 1 }, mass_flow: q(0.5, "kg/s"), density: q(1000, "kg/m3"), viscosity: q(0.001, "Pa*s"),
            mass_fractions: { water: 1 } } },
};
const metric = {
    unit: (n) => conversion(kindOf(n), "METRIC").unit,
    digits: (n) => conversion(kindOf(n), "METRIC").digits,
    toDisplay: (n, v) => conversion(kindOf(n), "METRIC").toDisplay(v),
};
describe("stream properties (T140)", () => {
    beforeEach(async () => { await i18n.changeLanguage("en"); });
    it("shows available properties in the full table only", () => {
        const { unmount } = renderWithApp(_jsx(StreamTable, { doc: doc, results: results }), doc);
        expect(screen.getByRole("row", { name: /Density kg\/m³ 1,000\.000/ })).toBeInTheDocument();
        expect(screen.getByRole("row", { name: /w water – 1\.0000/ })).toBeInTheDocument();
        expect(screen.queryByText("Molar entropy")).not.toBeInTheDocument();
        unmount();
        renderWithApp(_jsx(StreamTable, { doc: doc, results: results, compact: true }), doc);
        expect(screen.queryByText("Density")).not.toBeInTheDocument();
    });
    it("converts them in the CSV and the report", () => {
        const csv = resultsCsv(doc, results, { ...metric, separator: ",", decimal: ".", label: (k) => k });
        expect(csv).toContain("properties.mass_flow,kg/h,1800");
        expect(csv).toContain("properties.viscosity,mPa·s,1");
        expect(csv).toContain("w water,–,1");
        const report = buildReport(doc, results, [], i18n.t, metric, "en");
        expect(report.streams.rows).toContainEqual(["Mass flow", "kg/h", "1,800.00"]);
    });
    it("uses English units consistently: density × volume flow = mass flow", () => {
        const show = (n, v) => conversion(kindOf(n), "ENGLISH").toDisplay(v);
        expect(show("density", 1000)).toBeCloseTo(62.428, 3);
        expect(show("density", 1000) * show("volumetric_flow", 0.002)).toBeCloseTo(show("mass_flow", 2), 3);
    });
});
