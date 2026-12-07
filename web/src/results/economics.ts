import type { EconomicsInputs } from "@/opd/types";

/** Constant annual, end-of-year, pre-tax cash flow with CAPEX at time zero. */
export function calculateEconomics(input: EconomicsInputs) {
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
  return Object.values(results).every(Number.isFinite) ? results : null;
}
