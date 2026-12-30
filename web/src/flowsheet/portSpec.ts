import type { TFunction } from "i18next";
import type { Unit } from "@/opd/types";

/** The three ways to say how a splitter divides its flow; one splitter uses one of them (D1067). */
export const SPLIT_BASES = ["split_", "molar_flow_", "mass_flow_"] as const;
export type SplitBasis = (typeof SPLIT_BASES)[number];
const NAMES: Record<SplitBasis, string> = { split_: "split_to", molar_flow_: "molar_to", mass_flow_: "mass_to" };
export const SPLIT_UNITS: Record<SplitBasis, string> = { split_: "1", molar_flow_: "mol/s", mass_flow_: "kg/s" };

/** The basis that a name like `mass_flow_out2` stands for. */
export const splitBasis = (name: string) => SPLIT_BASES.find((b) => name.startsWith(`${b}out`));

/** What the values of a splitter are given in; fractions as long as it has none. */
export const splitBasisOf = (unit: Unit): SplitBasis => Object.keys(unit.specs ?? {}).map(splitBasis).find((b) => b) ?? "split_";

/** Name of an input or result that belongs to one outlet of a splitter; undefined for any other name. */
export function portSpecName(t: TFunction, name: string): string | undefined {
  const basis = splitBasis(name);
  return basis && t(`flowsheet.${NAMES[basis]}`, { port: t(`flowsheet.ports.${name.slice(basis.length)}`) });
}

/** Inputs without a comparison with a published example (T1554); the window says so. */
export const UNPROVEN: ReadonlySet<string> = new Set(["subcooling", "superheat", "temperature_change", "pressure_ratio", "shaft_power"]);
/** Inputs of a column around its stages (D1007), none of them compared with a published example. */
export const COLUMN_SURROUNDINGS = ["condenser_subcooling", "condenser_pressure_drop", "reflux_pump_pressure", "bottoms_pump_pressure",
  "heat_loss_area", "heat_loss_coefficient", "ambient_temperature"] as const;
