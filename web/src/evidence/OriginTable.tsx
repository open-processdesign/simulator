import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Grid } from "@/analysis/CostTools";
import { useUnits } from "@/units/UnitSetProvider";
import { needsLook, type OriginLine } from "./types";
import { originWords } from "./originWords";

export function useOriginWords() {
  const { t, i18n } = useTranslation();
  return originWords(t, useUnits(), i18n.resolvedLanguage);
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
