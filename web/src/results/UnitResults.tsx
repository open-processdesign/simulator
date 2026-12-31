import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, Quantity } from "@/opd/types";
import { useExports } from "@/components/useExports";
import { setWorkspace } from "@/state/workspace";
import { openReport } from "@/reportIssue/openReport";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { portSpecName } from "@/flowsheet/portSpec";
import type { Asked } from "./findStep";
import { StepButton } from "./StepButton";

/** Display name of a unit result. */
export function resultName(t: TFunction, name: string): string {
  const port = portSpecName(t, name);
  if (port) return port;
  if (name.startsWith("extent_")) return t("flowsheet.extent_n", { n: name.slice(7) });
  if (name.startsWith("equilibrium_constant_")) return `${t("flowsheet.specs.equilibrium_constant")} ${name.slice(21)}`;
  return t(`flowsheet.specs.${name}`, { defaultValue: name });
}

/** Where the steps of the results of one unit stand (T1410). */
export function unitSteps(doc: Flowsheet, results: RunResults | null | undefined, id: string) {
  const specs = doc.units.find((u) => u.id === id)?.specs ?? {};
  return (name: string, value: number): Omit<Asked, "id" | "label"> => ({
    name, value, entered: (specs[name] as Quantity | undefined)?.value === value, sources: [{ label: id, trace: results?.traces?.[id] }] });
}

/** Name, value and unit of each result, with a button to its calculation. */
export function UnitResultList({ values, steps }: { values: Record<string, Quantity>; steps: (name: string, value: number) => Omit<Asked, "id" | "label"> }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  return (
    <dl className="grid grid-cols-[1fr_auto_auto_auto] items-center gap-x-2 text-sm">
      {Object.entries(values).map(([name, q]) => (
        <div key={name} className="contents">
          <dt className="text-muted">{resultName(t, name)}</dt>
          <dd className="num text-right">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))}</dd>
          <dd className="num text-xs leading-5 text-muted">{units.unit(name)}</dd>
          <dd className="flex"><StepButton label={resultName(t, name)} results={() => [{ id: name, label: resultName(t, name), ...steps(name, q.value) }]} /></dd>
        </div>
      ))}
    </dl>
  );
}

/** All units with results as cards; the title selects the unit on the canvas. */
export function UnitResultCards({ results, doc }: { results: RunResults; doc: Flowsheet }) {
  const { t } = useTranslation();
  const { setSelection, selection } = useSelection();
  const { snapshot, freshness, runStatus } = useRun();
  const output = useExports();
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-3">
      {Object.entries(results.units).map(([id, values]) => (
        <div key={id} className="rounded-md border border-border bg-surface p-3">
          <h3 className="mb-1 text-sm font-semibold">
            <button type="button" className="num hover:text-accent-strong" aria-current={selection?.kind === "unit" && selection.id === id || undefined}
              onClick={() => { setWorkspace({ sideTab: "results" }); showOnCanvas(setSelection, { kind: "unit", id }); }}>{id}</button>{" "}
            <span className="font-normal text-muted">{t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" })}</span>
            {runStatus === "partial" && freshness.units.has(id) && (
              <span className="ml-1 text-xs text-warn-text">{t("run_identity.stale")}</span>
            )}
            {output && snapshot.full?.results === results && doc.units.some((u) => u.id === id) && (
              <button type="button" className="float-right text-xs font-normal text-muted hover:text-accent-strong" aria-label={t("datasheet.one_label", { id })}
                onClick={() => void output.datasheets(id)}>{t("datasheet.one")}</button>
            )}
          </h3>
          <UnitResultList values={values} steps={unitSteps(doc, results, id)} />
          <button type="button" className="mt-2 text-xs text-muted hover:text-accent-strong" aria-label={t("report_issue.one_label", { id })} onClick={() => openReport(id)}>{t("report_issue.menu")}</button>
        </div>
      ))}
    </div>
  );
}
