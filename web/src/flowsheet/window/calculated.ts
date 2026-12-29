import type { Flowsheet, Quantity, Unit } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

/** What the last run found for an input that was left open: from the results of the unit, else from its solved streams. */
export function calculatedValue(unit: Unit, name: string, doc: Flowsheet, results: RunResults | null): number | undefined {
  if (!results) return undefined;
  const own = results.units[unit.id]?.[name] as Quantity | undefined;
  if (own) return own.value;
  const state = (end: "from" | "to", port?: string) => doc.streams.filter((s) => s[end].unit === unit.id && (!port || s[end].port === port)).map((s) => results.streams[s.id]);
  const side = /^(hot|cold)_(outlet_temperature|pressure_drop)$/.exec(name);
  if (side?.[2] === "outlet_temperature") return state("from", `${side[1]}_out`)[0]?.temperature?.value;
  const inlet = side ? state("to", `${side[1]}_in`) : state("to");
  const outlet = side ? state("from", `${side[1]}_out`) : state("from");
  if (name === "temperature" || name === "pressure" || (name === "vapor_fraction" && outlet.length === 1)) {
    const values = outlet.map((s) => s?.[name]?.value);
    // The products of a column leave at different conditions; there is no single one to show.
    return values.every((v) => v !== undefined && Math.abs(v - values[0]!) <= 1e-6 * Math.abs(values[0]!)) ? values[0] : undefined;
  }
  if (side || name === "pressure_drop" || name === "pressure_increase") {
    if (inlet.length !== 1 || !inlet[0]?.pressure || !outlet[0]?.pressure) return undefined;
    const drop = inlet[0].pressure.value - outlet[0].pressure.value;
    return name === "pressure_increase" ? -drop : drop;
  }
  return undefined;
}
