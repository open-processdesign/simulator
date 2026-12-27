import type { TFunction } from "i18next";
import { formatNumber } from "@/lib/format";
import type { Units } from "@/report/model";
import type { OriginLine, Span } from "./types";

/** Words for a line, shared by the table, *Data quality* and the report. */
export function originWords(t: TFunction, units: Units, lang: string | undefined) {
  const number = (v: number, digits: number) => formatNumber(v, lang, digits);
  const T = (v: number) => number(units.toDisplay("temperature", v), 0);
  const span = ([low, high]: Span) => `${T(low) === T(high) ? T(low) : `${T(low)}–${T(high)}`} ${units.unit("temperature")}`;
  const small = (v: number) => (v === 0 ? "0" : v.toLocaleString(lang, Math.abs(v) < 1e-3 || Math.abs(v) >= 1e6
    ? { notation: "scientific", maximumSignificantDigits: 3 } : { maximumSignificantDigits: 4, useGrouping: Math.abs(v) >= 1e4 }));
  const name = (x: OriginLine) => (x.kind === "property" ? t(`analysis.properties.names.${x.name}`) : t(`evidence.origins.names.${x.name}`));
  const title = (x: OriginLine) => [x.names.join("–"), name(x)].filter(Boolean).join(": ");
  const distance = (v: number) => `${number(units.toDisplay("temperature_difference", v), 0)} ${units.unit("temperature_difference")}`;
  const beyond = (x: OriginLine) => (x.beyond === null ? "" : (["below", "above"] as const).filter((side) => x.beyond![side] > 0)
    .map((side) => t(`evidence.origins.${side}`, { value: distance(x.beyond![side]) })).join(", "));
  const range = (x: OriginLine) => (x.range ? span(x.range) : t("evidence.origins.unknown_range"));
  const used = (x: OriginLine) => (x.used ? span(x.used) : "–");
  const symbol = (unit: string) => (unit === "1" ? "" : ` ${unit.replace(/\*/g, "·").replace("m3", "m³")}`);
  // A pair shows its parameters in the order of the engine; a property its values at both ends of the use.
  const value = (x: OriginLine) => x.values.filter(([, v]) => v !== null).map(([, v]) => small(v!)).filter((v, k, all) => x.kind === "pair" || all.indexOf(v) === k)
    .join(x.kind === "pair" ? "; " : " … ") + (x.kind === "pair" || !x.values.some(([, v]) => v !== null) ? "" : symbol(x.unit));
  const outside = (x: OriginLine) => t("evidence.origins.outside", { name: title(x), used: used(x), range: range(x) });
  return { title, beyond, range, used, value, outside };
}
