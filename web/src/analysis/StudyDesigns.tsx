import { Fragment } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Flowsheet, Quantity, StudyVariable } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import { downloadDocument } from "@/state/persistence";

export type Design = {
  document: Flowsheet;
  objective: Quantity;
  output: StudyVariable;
  settings: { input: StudyVariable; value: Quantity }[];
  constraints: { observe: StudyVariable; actual: Quantity; lower: number | null; upper: number | null }[];
};

export function StudyDesigns({ rows }: { rows: Design[] }) {
  const { t, i18n } = useTranslation();
  const desk = useDocuments();
  if (!rows.length) return null;
  const first = rows[0];
  const label = (v: StudyVariable) => v.kind === "formula" ? v.id :
    `${v.id} · ${t(`flowsheet.specs.${v.field}`, { defaultValue: v.field })}`;
  const fmt = (x: number) => x.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 10 });
  const valueRow = (title: string, get: (d: Design) => Quantity) => (
    <tr className="border-t border-border">
      <th scope="row" className="sticky left-0 w-28 max-w-28 break-words bg-surface py-2 text-left font-normal">
        {title} ({get(first).unit})
      </th>
      {rows.map(d => <td key={d.document.name} className="num px-2 text-right" title={String(get(d).value)}>
        {fmt(get(d).value)}
      </td>)}
    </tr>
  );
  return <section className="min-w-0 space-y-2">
    <p>{t("studyDesigns.help")}</p>
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={t("studyDesigns.title")}>
      <table className="w-full text-xs">
        <thead><tr><th className="sticky left-0 bg-surface text-left">{t("studyDesigns.title")}</th>
          {rows.map((d, i) => <th scope="col" key={d.document.name}>{i + 1}</th>)}</tr></thead>
        <tbody>
          {valueRow(t("analysis.study.objective") + " · " + label(first.output), d => d.objective)}
          {first.settings.map(({ input }, i) => <Fragment key={i}>{valueRow(label(input), d => d.settings[i].value)}</Fragment>)}
          {first.constraints.map(({ observe, lower, upper }, i) => <Fragment key={i}>
            {valueRow([lower !== null ? fmt(lower) + " ≤ " : "", label(observe), upper !== null ? " ≤ " + fmt(upper) : ""].join(""),
              d => d.constraints[i].actual)}
          </Fragment>)}
          <tr><th className="sticky left-0 bg-surface text-left">{t("studyDesigns.project")}</th>
            {rows.map((d, i) => <td key={d.document.name} className="px-1">
              <div className="flex flex-col gap-1">
                <Button type="button" size="sm" variant="secondary" aria-label={t("studyDesigns.open") + " " + (i + 1)}
                  disabled={!desk} onClick={() => desk?.open([structuredClone(d.document)])}>{t("studyDesigns.open")}</Button>
                <Button type="button" size="sm" variant="secondary" aria-label={t("studyDesigns.save") + " " + (i + 1)}
                  onClick={() => downloadDocument(d.document)}>{t("studyDesigns.save")}</Button>
              </div>
            </td>)}
          </tr>
        </tbody>
      </table>
    </div>
  </section>;
}
