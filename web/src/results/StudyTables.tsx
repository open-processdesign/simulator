import { useTranslation } from "react-i18next";
import type { Quantity, StudyVariable } from "@/opd/types";
import { formatNumber } from "@/lib/format";
import type { StudyResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

export function StudyTables({ study }: { study: StudyResults }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const label = (v: StudyVariable) => `${v.id} · ${t(`flowsheet.specs.${v.field}`, { defaultValue: t(`properties.${v.field}`, { defaultValue: v.field }) })}`;
  const quantity = (v: StudyVariable, q: Quantity) => {
    const unit = units.unit(v.field);
    return unit && unit !== "–"
      ? `${formatNumber(units.toDisplay(v.field, q.value), i18n.resolvedLanguage, units.digits(v.field))} ${unit}`
      : `${formatNumber(q.value, i18n.resolvedLanguage, 4)} ${q.unit}`;
  };
  const { adjustments, sensitivity } = study;
  if (!adjustments.length && !sensitivity) return null;
  return (
    <section className="flex flex-col gap-3" aria-label={t("study.title")}>
      <h2 className="text-base font-semibold">{t("study.title")}</h2>
      {adjustments.length > 0 && (
        <dl className="grid gap-2 rounded-md border border-border bg-surface p-3 text-sm">
          {adjustments.map(({ input, output, value, observed }) => (
            <div key={`${input.id}.${input.field}`}>
              <dt>{label(input)} <span className="num">{quantity(input, value)}</span></dt>
              <dd className="text-muted">{label(output)} <span className="num">{quantity(output, observed)}</span></dd>
            </div>
          ))}
        </dl>
      )}
      {sensitivity && (
        <div className="overflow-x-auto rounded-md border border-border bg-surface">
          <table className="w-full text-left text-sm">
            <caption className="px-3 py-2 text-left font-medium">{t("study.sensitivity")}</caption>
            <thead className="border-b border-border text-muted">
              <tr>
                <th className="px-3 py-2">{label(sensitivity.input)}</th>
                {sensitivity.outputs.map((v, i) => <th key={i} className="px-3 py-2">{label(v)}</th>)}
              </tr>
            </thead>
            <tbody>
              {sensitivity.rows.map((row, i) => (
                <tr key={i} className="border-b border-border last:border-b-0">
                  <td className="num px-3 py-2">{quantity(sensitivity.input, row.input)}</td>
                  {"error" in row
                    ? <td colSpan={sensitivity.outputs.length} title={row.error} className="px-3 py-2 text-error">{t("study.failed_point")}</td>
                    : row.outputs.map((q, j) => <td key={j} className="num px-3 py-2">{quantity(sensitivity.outputs[j], q)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
