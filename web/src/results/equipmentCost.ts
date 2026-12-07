import type { Quantity, Unit } from "@/opd/types";

/** Turton et al., Analysis, Synthesis, and Design of Chemical Processes, Appendix A. */
export const TURTON_BASE_CEPCI = 397;
const CENTRIFUGAL_PUMP = { min: 1, max: 300, coefficients: [3.3892, 0.0536, 0.1538] };
const FIXED_TUBE_SHEET = { min: 10, max: 1000, coefficients: [4.3247, -0.303, 0.1634] };

export function equipmentPurchaseCost(unitType: Unit["type"], results?: Record<string, Quantity>) {
  if (unitType !== "pump" && unitType !== "heat_exchanger") return { status: "unsupported" } as const;
  const fit = unitType === "pump" ? CENTRIFUGAL_PUMP : FIXED_TUBE_SHEET;
  const quantity = unitType === "pump" ? results?.rated_shaft_power ?? results?.power : results?.area;
  const capacity = unitType === "pump" && quantity?.unit === "W" ? quantity.value / 1000
    : unitType === "heat_exchanger" && (quantity?.unit === "m2" || quantity?.unit === "m²") ? quantity.value
    : undefined;
  if (capacity === undefined || !Number.isFinite(capacity)) return { status: "missing" } as const;
  if (capacity < fit.min || capacity > fit.max) return { status: "range" } as const;
  const logSize = Math.log10(capacity);
  const [k1, k2, k3] = fit.coefficients;
  return { status: "ready", cost: 10 ** (k1 + k2 * logSize + k3 * logSize ** 2) } as const;
}
