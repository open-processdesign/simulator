export type Dimension = "temperature" | "pressure" | "molar_flow" | "mass_flow" | "fraction";
interface FeedUnit { dimension: Dimension; factor: number; offset?: number; names: string[] }

const LB = 0.45359237, PSI = 6894.757293168361, ATM = 101325;

/** Units a feed table may use. SI value = value × factor + offset. The first name is the one shown. */
export const FEED_UNITS: Record<string, FeedUnit> = {
  K: { dimension: "temperature", factor: 1, names: ["K", "kelvin"] },
  degC: { dimension: "temperature", factor: 1, offset: 273.15, names: ["°C", "C", "degC", "celsius"] },
  degF: { dimension: "temperature", factor: 5 / 9, offset: 459.67 * 5 / 9, names: ["°F", "F", "degF", "fahrenheit"] },
  degR: { dimension: "temperature", factor: 5 / 9, names: ["°R", "R", "degR", "rankine"] },
  Pa: { dimension: "pressure", factor: 1, names: ["Pa", "N/m2"] },
  kPa: { dimension: "pressure", factor: 1e3, names: ["kPa", "kPaa"] },
  MPa: { dimension: "pressure", factor: 1e6, names: ["MPa"] },
  bar: { dimension: "pressure", factor: 1e5, names: ["bar", "bara", "bar(a)"] },
  mbar: { dimension: "pressure", factor: 100, names: ["mbar"] },
  atm: { dimension: "pressure", factor: ATM, names: ["atm"] },
  psia: { dimension: "pressure", factor: PSI, names: ["psia", "psi", "psi(a)"] },
  mmHg: { dimension: "pressure", factor: ATM / 760, names: ["mmHg", "torr"] },
  "kgf/cm2": { dimension: "pressure", factor: 98066.5, names: ["kgf/cm²", "kg/cm2", "kgf/cm2"] },
  barg: { dimension: "pressure", factor: 1e5, offset: ATM, names: ["barg", "bar(g)"] },
  kPag: { dimension: "pressure", factor: 1e3, offset: ATM, names: ["kPag", "kPa(g)"] },
  psig: { dimension: "pressure", factor: PSI, offset: ATM, names: ["psig", "psi(g)"] },
  "mol/s": { dimension: "molar_flow", factor: 1, names: ["mol/s", "mol/sec", "gmol/s"] },
  "mol/min": { dimension: "molar_flow", factor: 1 / 60, names: ["mol/min", "mol/dk"] },
  "mol/h": { dimension: "molar_flow", factor: 1 / 3600, names: ["mol/h", "mol/hr", "mol/sa", "gmol/h"] },
  "kmol/s": { dimension: "molar_flow", factor: 1e3, names: ["kmol/s", "kmol/sec"] },
  "kmol/h": { dimension: "molar_flow", factor: 1 / 3.6, names: ["kmol/h", "kmol/hr", "kmol/sa", "kgmol/h", "kgmole/h"] },
  "lbmol/h": { dimension: "molar_flow", factor: LB * 1e3 / 3600, names: ["lbmol/h", "lbmol/hr", "lbmole/h"] },
  "g/s": { dimension: "mass_flow", factor: 1e-3, names: ["g/s"] },
  "kg/s": { dimension: "mass_flow", factor: 1, names: ["kg/s", "kg/sec"] },
  "kg/min": { dimension: "mass_flow", factor: 1 / 60, names: ["kg/min", "kg/dk"] },
  "kg/h": { dimension: "mass_flow", factor: 1 / 3600, names: ["kg/h", "kg/hr", "kg/sa"] },
  "t/h": { dimension: "mass_flow", factor: 1 / 3.6, names: ["t/h", "ton/h", "tonne/h", "t/sa", "ton/sa"] },
  "t/d": { dimension: "mass_flow", factor: 1 / 86.4, names: ["t/d", "ton/day", "t/day", "t/gün"] },
  "lb/h": { dimension: "mass_flow", factor: LB / 3600, names: ["lb/h", "lb/hr"] },
  "1": { dimension: "fraction", factor: 1, names: ["–", "1", "-"] },
  "%": { dimension: "fraction", factor: 0.01, names: ["%", "mol%", "mole%", "wt%", "mass%", "ağ.%", "küt.%", "percent"] },
};

const plain = (s: string) => s.toLowerCase().replace(/\s|\^/g, "").replace(/²/g, "2").replace(/º|deg\.?/g, "°").replace(/[−–—]/g, "-");
const BY_NAME = new Map(Object.entries(FEED_UNITS).flatMap(([id, u]) => u.names.map((n) => [plain(n), id] as const)));

/** The unit a text names ("[°C]", "kmol/hr"), or null. */
export function unitOf(text: string): string | null {
  const t = plain(text.replace(/^[[(](.*)[\])]$/, "$1"));
  return BY_NAME.get(t) ?? null;
}

export const unitsOf = (...dimensions: Dimension[]) => Object.keys(FEED_UNITS).filter((id) => dimensions.includes(FEED_UNITS[id].dimension));
export const toSI = (unit: string, v: number) => v * FEED_UNITS[unit].factor + (FEED_UNITS[unit].offset ?? 0);
