import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, Quantity } from "@/opd/types";
import { exportDatasheets } from "@/report/export";
import { openReport } from "@/reportIssue/openReport";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Display name of a unit result. */
export function resultName(t: TFunction, name: string): string {
  if (name.startsWith("split_")) return t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) });
  if (name.startsWith("extent_")) return t("flowsheet.extent_n", { n: name.slice(7) });
  if (name.startsWith("equilibrium_constant_")) return `${t("flowsheet.specs.equilibrium_constant")} ${name.slice(21)}`;
  return t(`flowsheet.specs.${name}`, { defaultValue: name });
}

/** Name, value and unit of each result of one unit. */
export function UnitResultList({ values }: { values: Record<string, Quantity> }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  return (
    <dl className="grid grid-cols-[1fr_auto_auto] gap-x-2 text-sm">
      {Object.entries(values).map(([name, q]) => (
        <div key={name} className="contents">
          <dt className="text-muted">{resultName(t, name)}</dt>
          <dd className="num text-right">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))}</dd>
          <dd className="num text-xs leading-5 text-muted">{units.unit(name)}</dd>
        </div>
      ))}
    </dl>
  );
}

/** All units with results as cards; the title selects the unit on the canvas. */
export function UnitResultCards({ results, doc }: { results: RunResults; doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const { setSelection } = useSelection();
  const { run } = useRun();
  const units = useUnits();
  const issues = run.state === "done" ? run.issues : [];
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-3">
      {Object.entries(results.units).map(([id, values]) => (
        <div key={id} className="rounded-md border border-border bg-surface p-3">
          <h3 className="mb-1 text-sm font-semibold">
            <button type="button" className="num hover:text-accent-strong" onClick={() => showOnCanvas(setSelection, { kind: "unit", id })}>{id}</button>{" "}
            <span className="font-normal text-muted">{t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" })}</span>
            {doc.units.some((u) => u.id === id) && (
              <button type="button" className="float-right text-xs font-normal text-muted hover:text-accent-strong" aria-label={t("datasheet.one_label", { id })}
                onClick={() => void exportDatasheets(doc, results, issues, t, units, i18n.resolvedLanguage, id)}>{t("datasheet.one")}</button>
            )}
          </h3>
          <UnitResultList values={values} />
          <button type="button" className="mt-2 text-xs text-muted hover:text-accent-strong" aria-label={t("report_issue.one_label", { id })} onClick={() => openReport(id)}>{t("report_issue.menu")}</button>
        </div>
      ))}
    </div>
  );
}
