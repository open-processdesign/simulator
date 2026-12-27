import type { EconomicsInputs } from "@/opd/types";
import type { Trace } from "@/state/RunProvider";

/** Constant annual, end-of-year, pre-tax cash flow with CAPEX at time zero. */
export const calculateEconomics = (input: EconomicsInputs) => economicsWithSteps(input)?.results ?? null;

/** The same calculation with its steps (T1407): the steps hold the variables of the calculation itself. */
export function economicsWithSteps(input: EconomicsInputs) {
  const {
    currency = "", reference_purchase_cost = NaN, reference_cepci = NaN, estimate_cepci = NaN,
    installation_factor = NaN, other_capex = 0, annual_opex = NaN, annual_revenue = NaN,
    operating_years = NaN, discount_rate = NaN,
  } = input;
  if (!/^[A-Z]{3}$/.test(currency)
      || ![reference_purchase_cost, reference_cepci, estimate_cepci, installation_factor, other_capex,
        annual_opex, annual_revenue, operating_years, discount_rate].every(Number.isFinite)
      || reference_purchase_cost < 0 || reference_cepci <= 0 || estimate_cepci <= 0 || installation_factor < 1
      || other_capex < 0 || annual_opex < 0 || annual_revenue < 0 || discount_rate < 0
      || !Number.isSafeInteger(operating_years) || operating_years < 1) return null;

  const purchase_cost = reference_purchase_cost * (estimate_cepci / reference_cepci);
  const installed_cost = purchase_cost * installation_factor;
  const total_capex = installed_cost + other_capex;
  const annual_net_cash_flow = annual_revenue - annual_opex;
  const presentValueFactor = discount_rate === 0 ? operating_years
    : -Math.expm1(-operating_years * Math.log1p(discount_rate)) / discount_rate;
  const npv = annual_net_cash_flow * presentValueFactor - total_capex;
  const results = { purchase_cost, installed_cost, total_capex, annual_opex, annual_net_cash_flow, npv };
  if (!Object.values(results).every(Number.isFinite)) return null;

  const money = (values: Record<string, number>) => Object.fromEntries(Object.entries(values).map(([k, value]) => [k, { value, unit: currency }]));
  const plain = (values: Record<string, number>) => Object.fromEntries(Object.entries(values).map(([k, value]) => [k, { value, unit: "1" }]));
  const trace: Trace = { references: ["turton_economics"], steps: [
    { key: "economics.purchase_update", values: { ...money({ reference_purchase_cost }), ...plain({ reference_cepci, estimate_cepci }), ...money({ purchase_cost }) } },
    { key: "economics.installed", values: { ...money({ purchase_cost }), ...plain({ installation_factor }), ...money({ installed_cost }) } },
    { key: "economics.total_capex", values: money({ installed_cost, other_capex, total_capex }) },
    { key: "economics.annual_net", values: money({ annual_revenue, annual_opex, annual_net_cash_flow }) },
    { key: "economics.annuity", values: plain({ discount_rate, operating_years, annuity_factor: presentValueFactor }) },
    { key: "economics.npv_level", values: { ...money({ annual_net_cash_flow }), ...plain({ annuity_factor: presentValueFactor }), ...money({ total_capex, npv }) } },
  ] };
  return { results, trace };
}
