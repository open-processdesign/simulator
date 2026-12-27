import { useTranslation } from "react-i18next";
import type { StudyVariable } from "@/opd/types";

type Outside = { name: string; names: string[]; used: number[]; range: (number | null)[] };
export type CheckedPoint = {
  variables: { input: StudyVariable; at_bound: "lower" | "upper" | null }[];
  margins?: { observe: StudyVariable; unit: string; lower: number | null; upper: number | null }[];
  range_check?: { unknown: number; outside: Outside[] } | null;
};


export function StudyCheck({ point }: { point: CheckedPoint }) {
  const { t } = useTranslation();
  const label = (v: StudyVariable) => `${v.id} · ${t(`flowsheet.specs.${v.field}`, { defaultValue: v.field })}`;
  if (!point.margins) return null;
  const report = point.range_check;
  return <section className="space-y-1 text-xs text-muted">
    <p>{t("studyCheck.repeated")}</p>
    {point.variables.map(({ input, at_bound }, i) => at_bound &&
      <p key={i}>{label(input)} · {t(`analysis.study.at_${at_bound}`)}</p>)}
    {point.margins.length > 0 && <p>{t("studyCheck.margin")}</p>}
    {point.margins.map(({ observe, unit, lower, upper }, i) =>
      <p key={i}>{label(observe)} · {lower !== null && <>{t("analysis.study.lower")} {lower.toPrecision(6)} {unit} </>}
        {upper !== null && <>{t("analysis.study.upper")} {upper.toPrecision(6)} {unit}</>}</p>)}
    {!report ? <p>{t("studyCheck.unavailable")}</p> : <>
      <p>{t("studyCheck.outside")} {report.outside.length} · {t("studyCheck.unknown")} {report.unknown}</p>
      {report.outside.map((line, i) => <p key={i}>{line.names.join(", ")} · {t(`analysis.properties.names.${line.name}`, { defaultValue: line.name })} · {[...new Set(line.used)].join("–")} K
        {" "}({t("studyCheck.range")} {line.range.map(x => x ?? "?").join("–")} K)</p>)}
    </>}
  </section>;
}

export type Conflict = { observe: StudyVariable; side: "lower" | "upper"; limit: number; actual: number };

export function StudyConflicts({ conflicts }: { conflicts: Conflict[] }) {
  const { t } = useTranslation();
  return <section className="space-y-1 text-xs">
    <p>{t("studyCheck.conflicts")}</p>
    {conflicts.map(({ observe, side, limit, actual }, i) => <p key={i}>
      {observe.id} · {t(`flowsheet.specs.${observe.field}`, { defaultValue: observe.field })} · {actual}
      {" "}({t(`analysis.study.${side}`)} {limit})
    </p>)}
  </section>;
}
