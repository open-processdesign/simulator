/** `basis` "partial_pressure" and `per` "catalyst_mass"; anything else is a concentration and a volume. */
interface Basis { basis?: string; per?: string }

const SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹";

/** Powers of base units as text, for example mol/(kg·s·Pa²). */
function text(powers: [unit: string, power: number][], lang?: string): string {
  const side = (sign: number) => powers.map(([unit, p]) => [unit, Math.round(p * sign * 1e4) / 1e4] as const).filter(([, p]) => p > 0)
    .map(([unit, p]) => (p === 1 ? unit : Number.isInteger(p) && p < 10 ? unit + SUPERSCRIPT[p] : `${unit}^${p.toLocaleString(lang, { maximumFractionDigits: 4 })}`));
  const [over, under] = [side(1), side(-1)];
  if (!under.length) return over.join("·") || "–";
  return `${over.join("·") || "1"}/${under.length > 1 ? `(${under.join("·")})` : under[0]}`;
}

const total = (orders: Record<string, number> = {}) => Object.values(orders).reduce((sum, n) => sum + n, 0);

/** SI unit of a rate constant: it depends on the orders and on what the rate is written in. */
export function rateUnit({ basis, per }: Basis, orders: Record<string, number> | undefined, lang?: string): string {
  const n = total(orders), pressure = basis === "partial_pressure", mass = per === "catalyst_mass";
  return text([["mol", pressure ? 1 : 1 - n], ["m", (mass ? 0 : -3) + (pressure ? 0 : 3 * n)], ["kg", mass ? -1 : 0], ["s", -1], ["Pa", pressure ? -n : 0]], lang);
}

/** SI unit of the constant of an adsorption term, so that K·Π cᵢⁿⁱ has none. */
export function adsorptionUnit({ basis }: Basis, orders: Record<string, number> | undefined, lang?: string): string {
  const n = total(orders);
  return text(basis === "partial_pressure" ? [["Pa", -n]] : [["m", 3 * n], ["mol", -n]], lang);
}
