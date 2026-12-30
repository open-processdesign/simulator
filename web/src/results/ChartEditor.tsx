import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { XYChart, isNumber } from "@/analysis/charts";
import { Button } from "@/components/ui/button";
import { commands, executeCommand, type ResultRoutes } from "@/lib/commands";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { UNIT_SETS, type UnitSet } from "@/units/units";
import { chartLines, compatible, fieldLabel, nativeField, profileFields, tableFields } from "./chartData";
import type { ChartDefinition, ChartField, ChartRequest } from "./chartSource";
import { fieldsFor, tableSelection } from "./tableSelection";

const control = "block min-h-9 w-full rounded-sm border border-border-strong bg-surface px-2 text-text";

export function ChartEditor({ request, close }: { request?: ChartRequest; close: () => void }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { snapshot, lastSuccess } = useRun();
  const units = useUnits();
  const source = request?.source;
  const view = source?.kind === "table" ? source.view : undefined;
  const dialog = useRef<HTMLDialogElement>(null);
  const [set, setUnits] = useState(view?.set ?? units.set);
  const [xKey, setX] = useState<string>();
  const [yKeys, setY] = useState<string[]>();
  const [created, setCreated] = useState<ChartDefinition>();

  useEffect(() => { dialog.current?.showModal(); }, []);

  const currentUnits = created?.units ?? set;
  let fields: ChartField[] = [];
  let title = t("ribbon_extra.chart");
  let reason: string | null = "xy_chart.source";
  let categories: string[] | undefined;
  if (source?.kind === "table") {
    title = t("results.sections.tables.title");
    reason = "table_view.stale";
    if (lastSuccess) {
      const selected = tableSelection(doc, snapshot.objects, lastSuccess.identity, source.view,
        fieldsFor(doc, lastSuccess.results, source.view, t));
      reason = selected.sourceReason && "table_view." + selected.sourceReason;
      fields = tableFields(selected, currentUnits);
      if (!reason && fields.length !== selected.fields.length) reason = "xy_chart.units";
      categories = selected.records.map(record => record.id);
    }
  } else if (source?.kind === "profile" && request && "expected" in request) {
    title = t("profiles.title", { id: source.unitId });
    const profile = snapshot.objects?.profiles?.[source.unitId];
    reason = "table_view.stale";
    if (profile && profile === request.expected) {
      fields = profileFields(profile, doc, t, currentUnits);
      reason = null;
    }
  } else if (source?.kind === "sensitivity" && request && "columns" in request) {
    title = t(commands.sensitivity.name);
    reason = "table_view.stale";
    if (snapshot.full?.results.study?.sensitivity === request.expected) {
      fields = Object.entries(request.columns).map(([key, column]) => nativeField(key, column.label ?? key, column, currentUnits));
      reason = null;
    }
  }

  const x = fields.find(field => field.key === (created?.x ?? xKey ?? fields[0]?.key));
  const defaultY = fields.find(field => field !== x);
  const selectedY = created?.y ?? yKeys ?? (defaultY ? [defaultY.key] : []);
  const ys = selectedY.flatMap(key => fields.filter(field => field.key === key && field !== x));
  const mismatch = ys.find(field => !compatible(ys[0], field));
  const lines = x && !reason && !mismatch ? chartLines(x, ys) : [];
  const problem = reason ?? (!x || !ys.length ? "xy_chart.axes" : mismatch ? "xy_chart.dimensions"
    : !lines.some(line => line.points.length) ? "xy_chart.points" : null);
  const routes: ResultRoutes = { results: snapshot.display, current: !!snapshot.full, traces: false, instruments: false, equipment: false, assignment: !!doc.assignment };
  const destinations = [
    ...(routes.results ? [
      { name: commands.tables.name, go: () => executeCommand(commands.tables, routes, undefined) },
      ...(commands.profiles.available(routes, undefined) ? [] : [
        { name: commands.profiles.name, go: () => executeCommand(commands.profiles, routes, undefined) },
      ]),
    ] : [{ name: commands.summary.name, go: () => executeCommand(commands.summary, undefined, undefined) }]),
    { name: commands.sensitivity.name, go: () => executeCommand(commands.sensitivity, undefined, undefined) },
  ];

  return <dialog ref={dialog} onClose={close} className="xy-chart-dialog" aria-label={t("ribbon_extra.chart")}>
    <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 className="min-w-0 break-words font-semibold">{t("ribbon_extra.chart")}</h2>
      <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("studio.close")}</Button>
    </header>
    <p className="mb-3 break-words text-sm text-muted">{t("table_view.source")} {source ? title : "–"}</p>
    {!created && fields.length > 0 && <div className="grid gap-3 text-sm sm:grid-cols-2">
      <div className="grid min-w-0 content-start gap-3">
        <label>X<select className={control} value={x?.key ?? ""} onChange={e => {
          setX(e.target.value);
          setY(selectedY.filter(key => key !== e.target.value));
        }}>
          {fields.map(field => <option key={field.key} value={field.key}>{fieldLabel(field)}</option>)}
        </select></label>
        <label>{t("shell.units")}<select className={control} value={set}
          onChange={e => setUnits(e.target.value as UnitSet)}>
          {UNIT_SETS.map(value => <option key={value}>{value}</option>)}
        </select></label>
      </div>
      <fieldset className="min-w-0 rounded-md border border-border p-2">
        <legend className="px-1">Y</legend>
        <div className="max-h-32 overflow-auto">
          {fields.filter(field => field !== x).map(field =>
            <label key={field.key} className="flex min-h-8 items-center gap-2">
              <input type="checkbox" className="accent-accent" checked={selectedY.includes(field.key)}
                onChange={e => setY(e.target.checked ? [...selectedY, field.key] : selectedY.filter(key => key !== field.key))} />
              <span className="min-w-0 break-words">{fieldLabel(field)}</span>
            </label>)}
        </div>
      </fieldset>
    </div>}
    {problem && <p role="status" className="my-3 break-words text-sm text-warn-text">
      {t(problem, { first: ys[0] && fieldLabel(ys[0]), second: mismatch && fieldLabel(mismatch) })}
    </p>}
    {(reason || view && problem) && <div className="flex flex-wrap gap-2">
      {destinations.map(({ name, go }) => <Button variant="secondary" key={name}
        onClick={() => { dialog.current?.close(); go(); }}>
        {t(name)}
      </Button>)}
    </div>}
    {!reason && !mismatch && x && ys.length > 0 && <>
      <section className="mt-3 min-w-0 rounded-md border border-border p-3">
        <h3 className="mb-2 break-words text-sm font-medium">{created ? title : t("xy_chart.preview")}</h3>
        {!problem && <XYChart title={title} xLabel={fieldLabel(x)} yLabel={ys.length === 1 ? fieldLabel(ys[0]) : fieldLabel({ ...ys[0], label: "Y" })}
          lines={lines} xValues={x.values} inspect integerX={x.kind === "stage"} />}
        <ChartTable title={title} categories={categories} x={x} ys={ys} lang={i18n.resolvedLanguage} />
      </section>
      <div className="mt-3 flex justify-end">
        {created ? <Button variant="secondary" onClick={() => setCreated(undefined)}>{t("studio.edit")}</Button>
          : <Button disabled={!!problem} onClick={() => source && setCreated({ source, x: x.key, y: ys.map(field => field.key), units: set })}>{t("ribbon_extra.chart")}</Button>}
      </div>
    </>}
  </dialog>;
}

function ChartTable({ title, x, ys, categories, lang }: {
  title: string; x: ChartField; ys: ChartField[]; categories?: string[]; lang?: string;
}) {
  const { t } = useTranslation();
  return <details className="mt-3 min-w-0 text-sm">
    <summary className="cursor-pointer text-accent-strong">{t("profiles.show_table")}</summary>
    <div className="max-h-64 overflow-auto">
      <table aria-label={title} className="w-full whitespace-nowrap text-right text-xs">
        <thead className="sticky top-0 bg-surface-muted text-muted"><tr>
          {categories && <th scope="col" className="px-2 py-1 text-left">ID</th>}
          {[x, ...ys].map(field => <th key={field.key} scope="col" className="px-2 py-1">{fieldLabel(field)}</th>)}
        </tr></thead>
        <tbody>{x.values.map((_, i) => <tr key={i} className="border-t border-border">
          {categories && <th scope="row" className="px-2 py-1 text-left">{categories[i]}</th>}
          {[x, ...ys].map(field => {
            const value = field.values[i];
            return <td key={field.key} className="num px-2 py-1">{isNumber(value) ? value.toLocaleString(lang, { maximumSignificantDigits: 17 }) : "–"}</td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </details>;
}
