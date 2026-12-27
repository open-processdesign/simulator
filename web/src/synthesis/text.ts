import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Kind } from "@/units/units";
import type { Figure, Reason } from "./comparison";

/** Unit kind by SI unit, for quantities that the unit sets do not know by name. */
const KIND: Record<string, Kind> = { K: "temperature", Pa: "pressure", W: "power", "mol/s": "molar_flow", "kg/s": "mass_flow", m: "length", "m²": "area", m2: "area", "m³/s": "volumetric_flow", "m3/s": "volumetric_flow" };

/** Whole numbers from 1000 up, four significant digits below. */
const digitsOf = (v: number) => (v === 0 || Number.isInteger(v) ? 0 : Math.max(0, Math.min(8, 3 - Math.floor(Math.log10(Math.abs(v))))));

/** Texts and numbers of a comparison in the language and units of the user. The words for reasons and quantities belong to the report (T1375). */
export function useComparisonText(names: Record<string, string>, structures: Record<string, string>) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  const number = (f: Figure) => {
    const kind = KIND[f.unit], v = kind ? units.toDisplay(kind, f.value) : f.value;
    return formatNumber(v, lang, digitsOf(v));
  };
  const unit = (f: Figure) => (KIND[f.unit] ? units.unit(KIND[f.unit]) : f.unit === "1" ? "" : f.unit);
  const figure = (f: Figure) => `${number(f)} ${unit(f)}`.trimEnd();
  const own = (v: string) => names[v] ?? structures[v] ?? v;
  return {
    figure, number, unit,
    quantity: (key: string) => t(`sequences.quantities.${key}`, { defaultValue: key.replace(/_/g, " ") }),
    reason: (r: Reason) => t(`sequences.reasons.${r.code}`, {
      ...Object.fromEntries(Object.entries(r.params).map(([k, v]) => [k, Array.isArray(v) ? v.map(own).join(", ") : own(v)])),
      ...Object.fromEntries(r.figures.map((f) => [f.quantity, figure(f)])),
    }),
  };
}
