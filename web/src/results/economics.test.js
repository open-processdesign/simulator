import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { expect, it } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { runInput } from "@/state/RunProvider";
import { renderWithApp } from "@/test/render";
import { calculateEconomics } from "./economics";
import { EconomicsSection } from "./EconomicsSection";
import { equipmentPurchaseCost, TURTON_BASE_CEPCI } from "./equipmentCost";
const input = {
    currency: "USD", reference_purchase_cost: 100_000, reference_cepci: 500, estimate_cepci: 600,
    installation_factor: 2, other_capex: 10_000, annual_opex: 20_000, annual_revenue: 120_000,
    operating_years: 2, discount_rate: 0.1,
};
it("escalates equipment costs, accounts for installation, and discounts the annual net flow", () => {
    const result = calculateEconomics(input);
    expect(result).toMatchObject({
        purchase_cost: 120_000, installed_cost: 240_000, total_capex: 250_000,
        annual_opex: 20_000, annual_net_cash_flow: 100_000,
    });
    expect(result.npv).toBeCloseTo(-250_000 + 100_000 / 1.1 + 100_000 / 1.21, 6);
    expect(calculateEconomics({ ...input, discount_rate: 0 })?.npv).toBe(-50_000);
});
it("requires valid assumptions and allows zero optional CAPEX", () => {
    expect(calculateEconomics({ ...input, other_capex: undefined })?.total_capex).toBe(240_000);
    expect(calculateEconomics({ ...input, operating_years: 2.5 })).toBeNull();
    expect(calculateEconomics({ ...input, reference_cepci: 0 })).toBeNull();
    expect(calculateEconomics({ ...input, annual_opex: undefined })).toBeNull();
});
it("matches the base purchase equations at known powers and areas", () => {
    const pump = equipmentPurchaseCost("pump", {
        power: { value: 80_000, unit: "W" }, rated_shaft_power: { value: 100_000, unit: "W" },
    });
    const exchanger = equipmentPurchaseCost("heat_exchanger", { area: { value: 100, unit: "m2" } });
    expect(pump).toEqual({ status: "ready", cost: expect.closeTo(12930.04, 2) });
    expect(exchanger).toEqual({ status: "ready", cost: expect.closeTo(23566.77, 2) });
    expect(equipmentPurchaseCost("pump", { power: { value: 1_000, unit: "W" } }).status).toBe("ready");
    expect(equipmentPurchaseCost("pump", { power: { value: 300_000, unit: "W" } }).status).toBe("ready");
    expect(equipmentPurchaseCost("pump", { power: { value: 300_001, unit: "W" } }).status).toBe("range");
    expect(equipmentPurchaseCost("heat_exchanger", { area: { value: 9, unit: "m2" } }).status).toBe("range");
    expect(equipmentPurchaseCost("heat_exchanger", { ua: { value: 100, unit: "W/K" } }).status).toBe("missing");
});
function DocProbe() {
    const { doc } = useFlowsheet();
    return _jsx("pre", { "data-testid": "economics-doc", children: JSON.stringify(doc) });
}
it("saves assumptions and calculates economics without starting or invalidating a simulation", async () => {
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    const doc = { ...emptyFlowsheet("Study"), economics: { ...input, discount_rate: undefined } };
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(EconomicsSection, {}), _jsx(DocProbe, {})] }), doc);
    await user.click(screen.getByText("Preliminary project economics"));
    expect(screen.queryByText("Net present value")).toBeNull();
    await user.type(screen.getByRole("textbox", { name: "Annual discount rate (fraction)" }), "0.1{Enter}");
    expect(screen.getByText("Net present value")).toBeVisible();
    const after = JSON.parse(screen.getByTestId("economics-doc").textContent);
    expect(after.economics).toEqual(input);
    expect(runInput(after)).toBe(runInput(doc));
});
it("costs the selected equipment in USD and stops when a selected size is outside the range", async () => {
    await i18n.changeLanguage("en");
    const user = userEvent.setup();
    const doc = {
        ...emptyFlowsheet("Equipment estimate"),
        units: [{ id: "P-1", type: "pump" }, { id: "E-1", type: "heat_exchanger" }],
        economics: { ...input, equipment_cost_source: "turton", currency: "TRY", estimate_cepci: 2 * TURTON_BASE_CEPCI },
    };
    const unitResults = {
        "P-1": { power: { value: 100_000, unit: "W" } },
        "E-1": { area: { value: 1_001, unit: "m2" } },
    };
    renderWithApp(_jsxs(_Fragment, { children: [_jsx(EconomicsSection, { unitResults: unitResults }), _jsx(DocProbe, {})] }), doc);
    await user.click(screen.getByText("Preliminary project economics"));
    expect(screen.queryByText("Net present value")).toBeNull();
    await user.click(screen.getByRole("checkbox", { name: /P-1/ }));
    expect(screen.getByText(/USD\s+25,860\.09/)).toBeVisible();
    expect(screen.getByText("Net present value")).toBeVisible();
    const saved = JSON.parse(screen.getByTestId("economics-doc").textContent);
    expect(saved.economics.costed_unit_ids).toEqual(["P-1"]);
    expect(saved.economics.currency).toBe("TRY");
    await user.click(screen.getByRole("checkbox", { name: /E-1/ }));
    expect(screen.getByText("Outside the correlation range")).toBeVisible();
    expect(screen.queryByText("Net present value")).toBeNull();
});
