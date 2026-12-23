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

it("sends taxes, a loan and a target return and shows the after-tax results and the minimum price (T243, T244, T248)", async () => {
  const doc = { ...structuredClone(EXAMPLES[0].doc), economics: { currency: "EUR", annual_revenue: 4e7, annual_opex: 1e7, operating_years: 10, discount_rate: 0.1 } };
  const view = (npv: number, irr: number | null) => ({ npv: { value: npv, unit: "EUR" }, irr: { value: irr, unit: "1", status: irr === null ? "ambiguous" : "ok" }, total_tax: { value: 5e7, unit: "EUR" } });
  const taxYear = (n: number) => ({ year: n, phase: (n ? "operation" : "construction") as "operation" | "construction", net_cash_flow: 0, depreciation: n ? 1e7 : 0, gain_on_sale: 0,
    project_taxable_income: 2e7, project_tax: 5e6, project_cash_flow: 2.5e7, drawdown: n ? 0 : 5e7, interest: n ? 3e6 : 0, principal: n ? 1e7 : 0, loan_balance: 4e7,
    equity_taxable_income: 1.7e7, equity_tax: 4.25e6, equity_cash_flow: 1e7 });
  const result: AnalysisResult = { ok: true, issues: [], currency: "EUR", measures: { irr: { value: 0.2, unit: "1", status: "ok" }, roi: { value: 0.1, unit: "1", status: "ok" },
    payback: { value: 3, unit: "a", status: "ok" }, discounted_payback: { value: 4, unit: "a", status: "ok" } }, years: [year(0, -1e8, -1e8), year(1, 3e7, -7e7)],
    after_tax: { years: [taxYear(0), taxYear(1)], project: view(5.36e7, 0.214), equity: view(6.05e7, null) },
    depreciation: { method: "straight_line", total: 1e8, years: [{ year: 1, charge: 1e7, book_value: 9e7 }] },
    minimum_price: { price: { value: 28.37, unit: "EUR/t", status: "ok" }, annual_revenue: { value: 2.837e7, unit: "EUR" }, npv: { value: 0, unit: "EUR" } } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Cash flow by year" }));
  const commit = (name: string | RegExp, value: string) => {
    const box = screen.getByRole("textbox", { name });
    fireEvent.change(box, { target: { value } });
    fireEvent.blur(box);
  };
  commit("Fixed capital", "100");
  fireEvent.change(screen.getByRole("combobox", { name: "Taxes, depreciation and loan" }), { target: { value: "yes" } });
  fireEvent.change(screen.getByRole("combobox", { name: "Depreciation" }), { target: { value: "macrs" } });
  expect(screen.getByRole("combobox", { name: /Depreciation life/ })).toHaveValue("10");
  expect(screen.queryByRole("textbox", { name: /Residual value/ })).not.toBeInTheDocument();
  commit("Share of the fixed capital on loan", "0.5");
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(screen.getByText("Enter the interest rate and the repayment years of the loan.")).toBeInTheDocument();
  expect(button).toBeDisabled();
  commit("Loan interest rate", "0.06");
  commit("Repayment years", "5");
  fireEvent.change(screen.getByRole("combobox", { name: "Minimum selling price" }), { target: { value: "yes" } });
  commit("Product sold per year at full production", "1000000");
  fireEvent.change(screen.getByRole("combobox", { name: "Unit of the product" }), { target: { value: "t" } });
  commit("Target rate of return", "0.08");
  fireEvent.change(screen.getByRole("combobox", { name: "Return on" }), { target: { value: "equity" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await screen.findByRole("region", { name: "After-tax cash flows by year [Million EUR]" });
  const request = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(request.taxes).toEqual({ tax_rate: 0.25, losses: "carry_forward", depreciation: { life: 10, method: "macrs" },
    financing: { debt_share: 0.5, interest_rate: 0.06, term: 5, repayment: "annuity" } });
  expect(request.selling_price).toEqual({ quantity: 1e6, quantity_unit: "t", target_rate: 0.08, view: "equity" });
  expect(screen.getByText("Price [EUR/t]").nextElementSibling).toHaveTextContent("28.37");
  expect(screen.getByText("Net present value after tax [Million EUR]").nextElementSibling).toHaveTextContent("53.60");
  expect(screen.getByText("Rate of return after tax [%]").nextElementSibling).toHaveTextContent("21.4");
  expect(screen.getByText("Net present value of the equity [Million EUR]")).toBeInTheDocument();
  expect(screen.getByText(/no single value/)).toBeInTheDocument();
});
