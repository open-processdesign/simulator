import { jsx as _jsx } from "react/jsx-runtime";
import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { buildReport } from "@/report/model";
import { reportHtml } from "@/report/render";
import { renderWithApp } from "@/test/render";
import { conversion, kindOf } from "@/units/units";
import { BalanceSection } from "./BalanceSection";
const q = (value, unit) => ({ value, unit });
const doc = { ...emptyFlowsheet("t"), components: [{ id: "h2", name: "hydrogen", cas: "1333-74-0" }] };
// Display-only numbers; real ones come from the engine.
const balance = {
    overall: { mass_in: q(2, "kg/s"), mass_out: q(2, "kg/s"), mass_error: q(1e-12, "1"), heat: q(1500, "W"), work: q(0, "W"), energy_error: q(-1e-9, "1") },
    components: { h2: { in: q(3, "mol/s"), out: q(1, "mol/s"), generated: q(-2, "mol/s"), error: q(0, "mol/s") } },
    units: { "R-1": { mass_in: q(2, "kg/s"), mass_out: q(1.98, "kg/s"), mass_error: q(-0.01, "1"), heat: q(0, "W"), work: q(0, "W") } },
};
const si = {
    unit: (n) => conversion(kindOf(n), "SI").unit,
    digits: (n) => conversion(kindOf(n), "SI").digits,
    toDisplay: (n, v) => conversion(kindOf(n), "SI").toDisplay(v),
};
describe("balance check (T146)", () => {
    beforeEach(async () => { await i18n.changeLanguage("en"); });
    it("shows the flowsheet, each unit and each component; round-off reads as zero", () => {
        renderWithApp(_jsx(BalanceSection, { balance: balance, doc: doc }), doc);
        const table = screen.getByRole("table", { name: "Balance check" });
        expect(within(table).getByRole("row", { name: "Whole flowsheet 2.0000 2.0000 0.0000 1,500 0 0.0000" })).toBeInTheDocument();
        expect(within(table).getByRole("row", { name: "R-1 2.0000 1.9800 -1.0000 0 0 –" })).toBeInTheDocument();
        expect(screen.getByRole("row", { name: "hydrogen 3.0000 -2.0000 1.0000" })).toBeInTheDocument();
    });
    it("is part of the report, and absent for results without it", () => {
        const results = { engine: "x", engine_version: "x", converged: true, streams: {}, units: {}, balance };
        expect(reportHtml(buildReport(doc, results, [], i18n.t, si, "en"), "<svg/>", "en")).toContain("<h2>Balance check</h2>");
        const old = buildReport(doc, { ...results, balance: undefined }, [], i18n.t, si, "en");
        expect(reportHtml(old, "<svg/>", "en")).not.toContain("Balance check");
    });
});
