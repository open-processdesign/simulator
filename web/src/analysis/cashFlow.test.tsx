import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult, CashFlowYear } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const zero = { production: 0, revenue: 0, variable_opex: 0, fixed_opex: 0, fixed_capital: 0, land: 0, working_capital: 0, discount_factor: 1 };
const year = (n: number, net: number, total: number): CashFlowYear => ({ ...zero, year: n, phase: n ? "operation" : "construction", net_cash_flow: net,
  discounted_cash_flow: net, cumulative_cash_flow: total, cumulative_discounted_cash_flow: total });

it("sends the project and shows its cash flow by year (T241)", async () => {
  const doc = { ...structuredClone(EXAMPLES[0].doc), economics: { currency: "EUR", reference_purchase_cost: 1e6, reference_cepci: 800, estimate_cepci: 800,
    installation_factor: 3, annual_opex: 2e5, annual_revenue: 1e6, operating_years: 10, discount_rate: 0.08 } };
  const result: AnalysisResult = { ok: true, issues: [], currency: "EUR", measures: { irr: { value: 0.215, unit: "1", status: "ok" }, roi: { value: 0.1, unit: "1", status: "ok" },
    payback: { value: 1.5, unit: "a", status: "ok" }, discounted_payback: { value: null, unit: "a", status: "not_reached" } }, years: [year(0, -3e6, -3e6), year(1, 2e6, -1e6), year(2, 2e6, 1e6)] };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Cash flow by year" }));
  fireEvent.change(screen.getByRole("combobox", { name: "Construction years" }), { target: { value: "2" } });
  fireEvent.change(screen.getByRole("combobox", { name: /Start-up years/ }), { target: { value: "1" } });
  const share = screen.getByRole("textbox", { name: "Share of capital, year 0" });
  const button = screen.getByRole("button", { name: "Calculate" });
  fireEvent.change(share, { target: { value: "1.2" } });
  fireEvent.blur(share);
  expect(screen.getByText(/add up to more than 1/)).toBeInTheDocument();
  expect(button).toBeDisabled();
  fireEvent.change(share, { target: { value: "0.4" } });
  fireEvent.blur(share);
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const table = await screen.findByRole("region", { name: "Cash flows by year [Million EUR]" });
  expect(within(table).getAllByRole("row")).toHaveLength(4);
  expect(screen.getByRole("img", { name: "Cumulative cash flow" })).toBeInTheDocument();
  expect(screen.getByText("Most money tied up [Million EUR]").nextElementSibling).toHaveTextContent("3.00");
  expect(screen.getByText("Internal rate of return [%]").nextElementSibling).toHaveTextContent("21.5");
  expect(screen.getByText(/Discounted payback .*not reached/)).toBeInTheDocument();
  expect(calculate.mock.calls[0][0]).toBe("cash_flow");
  expect(calculate.mock.calls[0][2]).toEqual({ currency: "EUR", construction: [0.4, 0.6], production: [0.5], fixed_capital: 3e6, annual_revenue: 1e6, fixed_opex: 2e5, operating_years: 10, discount_rate: 0.08 });
});
