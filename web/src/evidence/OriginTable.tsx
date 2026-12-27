import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Grid } from "@/analysis/CostTools";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { needsLook, type OriginLine, type Span } from "./types";

/** Words for a line, shared by the table, *Data quality* and the report. */
export function useOriginWords() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const number = (v: number, digits: number) => formatNumber(v, i18n.resolvedLanguage, digits);
  const T = (v: number) => number(units.toDisplay("temperature", v), 0);
  const span = ([low, high]: Span) => `${T(low) === T(high) ? T(low) : `${T(low)}–${T(high)}`} ${units.unit("temperature")}`;
  const small = (v: number) => (v === 0 ? "0" : v.toLocaleString(i18n.resolvedLanguage, Math.abs(v) < 1e-3 || Math.abs(v) >= 1e6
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

/** Origin, range and use of the parameters of a solution; first what is extrapolated, estimated or missing. */
export function OriginTable({ lines, all: everything = false }: { lines: OriginLine[]; /** The list holds only what matters already. */ all?: boolean }) {
  const { t } = useTranslation();
  const words = useOriginWords();
  const [all, setAll] = useState(false);
  const shown = all || everything ? lines : lines.filter(needsLook);
  return (
    <>
      {shown.length === 0 ? <p className="text-sm">{t("evidence.origins.nothing")}</p> : (
        <Grid headers={["parameter", "source", "range", "used", "beyond", "value"].map((k) => t(`evidence.origins.${k}`))}
          rows={shown.map((x) => ({ key: [x.kind, x.name, ...x.components, ...x.units].join("|"), cells: [
            <span key="p">{words.title(x)}{x.units.length > 0 && ` (${t("evidence.origins.own_method", { units: x.units.join(", ") })})`}
              {x.enters === "stream_table" && <span className="text-subtle">{`, ${t("evidence.origins.stream_table")}`}</span>}</span>,
            <span key="s" className={x.origin === "estimate" || x.origin === "missing" ? "text-accent-strong" : ""}>
              {t(`evidence.origins.kinds.${x.origin}`)}{x.source && <span className="text-subtle">{`, ${x.source}`}</span>}</span>,
            words.range(x), words.used(x),
            x.beyond ? <span key="b" className="text-accent-strong">{words.beyond(x)}{x.above_critical && `, ${t("evidence.origins.above_critical")}`}</span> : "–",
            words.value(x) || "–"] }))} />
      )}
      {!everything && lines.some((x) => !needsLook(x)) && (
        <button type="button" className="self-start text-sm text-accent-strong hover:underline" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? t("evidence.origins.less") : t("evidence.origins.all", { count: lines.length })}</button>
      )}
      <p className="text-xs text-subtle">{t("evidence.origins.help")}</p>
    </>
  );
}
