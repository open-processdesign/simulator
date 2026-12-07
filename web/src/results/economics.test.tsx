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

const input = {
  currency: "USD", reference_purchase_cost: 100_000, reference_cepci: 500, estimate_cepci: 600,
  installation_factor: 2, other_capex: 10_000, annual_opex: 20_000, annual_revenue: 120_000,
  operating_years: 2, discount_rate: 0.1,
};

it("escalates equipment costs, accounts for installation, and discounts the annual net flow", () => {
  const result = calculateEconomics(input)!;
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

function DocProbe() {
  const { doc } = useFlowsheet();
  return <pre data-testid="economics-doc">{JSON.stringify(doc)}</pre>;
}

it("saves assumptions and calculates economics without starting or invalidating a simulation", async () => {
  await i18n.changeLanguage("en");
  const user = userEvent.setup();
  const doc = { ...emptyFlowsheet("Study"), economics: { ...input, discount_rate: undefined } };
  renderWithApp(<><EconomicsSection /><DocProbe /></>, doc);
  await user.click(screen.getByText("Preliminary project economics"));
  expect(screen.queryByText("Net present value")).toBeNull();
  await user.type(screen.getByRole("textbox", { name: "Annual discount rate (fraction)" }), "0.1{Enter}");
  expect(screen.getByText("Net present value")).toBeVisible();
  const after = JSON.parse(screen.getByTestId("economics-doc").textContent!);
  expect(after.economics).toEqual(input);
  expect(runInput(after)).toBe(runInput(doc));
});
