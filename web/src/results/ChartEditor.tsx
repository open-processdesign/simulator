import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { XYChart, isNumber } from "@/analysis/charts";
import { Button } from "@/components/ui/button";
import { commandButton, commands, executeCommand, type ResultRoutes } from "@/lib/commands";
import { drawingOf } from "@/drawing/model";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { nextId } from "@/state/flowsheet";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { UNIT_SETS, type UnitSet } from "@/units/units";
import { CHART_LIMIT, emptyBook, PIN_CELLS, PIN_LIMIT, pinChart, putChart, readChartBook, SERIES_LIMIT } from "./chartBook";
import { badLogCount, chartLines, compatible, fieldLabel, validLimits } from "./chartData";
import { exportChart, type ChartFile, type ChartLabels } from "./chartFiles";
import { gallery, resolveChart, sourceKey, sourceLabel } from "./chartGallery";
import { canCopyImage, type AxisFormat, type ChartBook, type ChartDefinition, type ChartField, type ChartFormat, type ChartRequest, type ChartSource } from "./chartSource";

const control = "block min-h-9 w-full rounded-sm border border-border-strong bg-surface px-2 text-text";
const files = ["svg", "png", "image", "csv", "xlsx"] as const;
const recordsPerPage = 100;

export function ChartEditor({ request, close }: { request?: ChartRequest; close: () => void }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const current = useRun();
  const { snapshot } = current;
  const units = useUnits();
  const initial = request && "source" in request ? request.source : undefined;
  const action = request && "action" in request ? request.action : undefined;
  const [source, setSource] = useState(initial);
  const [prefill, setPrefill] = useState(request);
  const [set, setUnits] = useState(initial?.kind === "table" ? initial.view.set : units.set);
  const [xKey, setX] = useState<string>();
  const [leftKeys, setLeft] = useState<string[]>();
  const [rightKeys, setRight] = useState<string[]>([]);
  const [format, setFormat] = useState<ChartFormat>({});
  const [name, setName] = useState("");
  const [selected, select] = useState("");
  const [useFrozen, setFrozen] = useState(false);
  const [created, setCreated] = useState(false);
  const [error, setError] = useState<string>();
  const [exporting, setExporting] = useState(false);
  const [dataVersion, refreshData] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const svg = useRef<SVGSVGElement>(null);

  useEffect(() => {
    dialog.current?.showModal();
    const refresh = () => refreshData(version => version + 1);
    window.addEventListener("opd:chart-data", refresh);
    return () => window.removeEventListener("opd:chart-data", refresh);
  }, []);
  useEffect(() => {
    if (action) dialog.current?.querySelector<HTMLElement>(`[data-chart-action="${action}"]:not([disabled])`)?.focus();
  }, [action]);

  const entries = useMemo(() => gallery(doc, current, t), [doc, current, t, dataVersion]);
  const book = useMemo(() => readChartBook(doc), [doc]);
  const kept = book ?? emptyBook;
  const saved = kept.definitions.find(chart => chart.id === selected);
  const frozen = useFrozen && saved ? kept.pinned[saved.id] : undefined;
  const resolved = useMemo(() => resolveChart(source, prefill, doc, current, t, set), [source, prefill, doc, current, t, set, dataVersion]);
  const values = frozen ?? resolved.values;
  const fields = values?.fields ?? [];
  const title = source ? sourceLabel(source, t) : t("ribbon_extra.chart");
  const x = fields.find(field => field.key === (xKey ?? fields[0]?.key));
  const defaults = fields.find(field => field !== x);
  const preferred = source?.kind === "phase" ? ["bubble", "dew"] : source?.kind === "pump" ? ["pump_head", "system_head"] : [];
  const defaultKeys = preferred.filter(key => fields.some(field => field.key === key && field !== x));
  const left = leftKeys ?? (defaultKeys.length ? defaultKeys : defaults ? [defaults.key] : []);
  const available = (keys: string[]) => keys.flatMap(key => fields.filter(field => field.key === key && field !== x));
  const ys = available(left), right = available(rightKeys), allY = [...ys, ...right];
  const mismatch = ys.find(field => !compatible(ys[0], field)) ?? right.find(field => !compatible(right[0], field));
  const duplicatedQuantity = ys.length && right.length && ys[0].kind === right[0].kind
    && (ys[0].kind !== "unknown" || ys[0].unit === right[0].unit);
  const missingKeys = fields.length && [xKey, ...left, ...rightKeys].filter((k): k is string => !!k && !fields.some(f => f.key === k));
  const missing = resolved.missing || (missingKeys && missingKeys.join(", "));
  const definition: ChartDefinition | undefined = source && x ? { source, units: set, x: x.key, y: left, y2: rightKeys, format } : undefined;
  const lines = useMemo(() => x && definition && values ? chartLines(x, allY, definition) : [],
    [x, values, format, leftKeys, rightKeys]);
  const logError = x && [
    ["X", badLogCount(format.x, [x])],
    ["Y", badLogCount(format.y, ys)], ["Y₂", badLogCount(format.right, right)],
  ].find(([, count]) => Number(count) > 0);
  const entryReason = source && entries.find(entry => sourceKey(entry.source) === sourceKey(source))?.reason;
  const problem = (!frozen && missing ? "xy_keep.missing" : undefined)
    ?? (!values ? entryReason ?? resolved.reason : undefined)
    ?? (!x || !ys.length ? "xy_chart.axes" : undefined)
    ?? (mismatch ? "xy_chart.dimensions" : undefined)
    ?? (duplicatedQuantity ? "xy_keep.other_quantity" : undefined)
    ?? (allY.length > SERIES_LIMIT ? "xy_keep.series_limit" : undefined)
    ?? (logError ? "xy_keep.bad_log" : undefined)
    ?? (![format.x, format.y, format.right].every(validLimits) ? "xy_keep.bad_limits" : undefined)
    ?? (!lines.some(line => !line.right && line.points.length) || right.length && !lines.some(line => line.right && line.points.length) ? "xy_chart.points" : undefined);
  const label = (custom: string | undefined, field: ChartField, many: boolean, fallback: string) =>
    fieldLabel({ ...field, label: custom?.trim() || (many ? fallback : field.label) });
  const labels: ChartLabels | undefined = x && ys.length ? {
    title: format.title?.trim() || saved?.name || title,
    x: label(format.x?.title, x, false, "X"),
    y: label(format.y?.title, ys[0], ys.length > 1, "Y"),
    right: right.length ? label(format.right?.title, right[0], right.length > 1, "Y₂") : undefined,
  } : undefined;

  const writable = readOnly || doc.assignment ? "command_status.read_only" : !book ? "xy_keep.invalid_book" : undefined;
  const busy = exporting || !values || !!problem;
  const signature = JSON.stringify([values?.run, definition, i18n.language, !!problem, !!frozen]);
  const exportGuard = useRef(signature);
  exportGuard.current = signature;
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => { live.current = false; };
  }, []);
  const write = (next: ChartBook) => dispatch({ type: "set_drawing", drawing: {
    ...drawingOf(doc), charts: next.definitions.length ? next : undefined,
  } });
  const freshId = () => nextId("chart", kept.definitions.map(chart => chart.id));
  const reset = (next?: ChartSource) => {
    setSource(next);
    setPrefill(undefined);
    setX(undefined);
    setLeft(undefined);
    setRight([]);
    setFormat({ title: selected ? format.title : undefined });
    setFrozen(false);
    setCreated(false);
    setError(undefined);
  };
  const reopen = (id: string) => {
    select(id);
    const chart = kept.definitions.find(item => item.id === id);
    reset(chart?.source);
    setName(chart?.name ?? "");
    setUnits(chart?.units ?? units.set);
    setX(chart?.x);
    setLeft(chart?.y);
    setRight(chart?.y2 ?? []);
    setFormat(chart?.format ?? {});
    setFrozen(!!kept.pinned[id]);
    setCreated(!!chart);
  };
  const save = (mode: "save" | "pin" | "report") => {
    if (!definition || !values || !labels || !book) return;
    const id = selected || freshId();
    let next = putChart(book, definition, id, name.trim() || saved?.name || labels.title.slice(0, 120));
    if (!next) { setError("xy_keep.limit"); return; }
    if (mode === "report") {
      next.definitions = next.definitions.map(chart => chart.id === id ? { ...chart, report: !saved?.report } : chart);
    }
    if (mode === "pin" && !frozen) {
      next = pinChart(next, id, values);
      if (!next) { setError("xy_keep.pin_limit"); return; }
    } else if (!frozen || mode === "pin") {
      const { [id]: _remove, ...remaining } = next.pinned;
      next.pinned = remaining;
    }
    write(next);
    select(id);
    setName(next.definitions.find(chart => chart.id === id)!.name);
    setFrozen(!!next.pinned[id]);
    setPrefill(undefined);
    setError(undefined);
    setCreated(true);
  };
  const duplicate = () => {
    if (!saved || !book) return;
    const id = freshId();
    const used = new Set(book.definitions.map(chart => chart.name));
    let copyName = saved.name;
    for (let n = 2; used.has(copyName); n++) {
      const suffix = ` (${n})`;
      copyName = saved.name.slice(0, 120 - suffix.length) + suffix;
    }
    let next = putChart(book, saved, id, copyName);
    if (!next) { setError("xy_keep.limit"); return; }
    const pin = book.pinned[saved.id];
    if (pin) next = pinChart(next, id, pin);
    if (!next) { setError("xy_keep.pin_limit"); return; }
    write(next);
    select(id);
    setName(copyName);
    setSource(saved.source);
    setUnits(saved.units);
    setX(saved.x);
    setLeft(saved.y);
    setRight(saved.y2 ?? []);
    setFormat(saved.format ?? {});
    setFrozen(!!pin);
    setPrefill(undefined);
    setCreated(true);
    setError(undefined);
  };
  const remove = () => {
    if (!saved || !book) return;
    const { [saved.id]: _remove, ...pinned } = book.pinned;
    write({ ...book, pinned, definitions: book.definitions.filter(chart => chart !== saved) });
    reopen("");
  };
  const rename = () => {
    if (!saved || !book || !name.trim()) return;
    write({ ...book, definitions: book.definitions.map(chart => chart === saved ? { ...chart, name: name.trim() } : chart) });
    setError(undefined);
  };
  const runExport = async (file: ChartFile) => {
    if (!definition || !values || !x || !labels || busy) return;
    setError(undefined);
    setExporting(true);
    const eligible = () => live.current && exportGuard.current === signature;
    try {
      if (eligible()) await exportChart(file, values, definition, labels, x, allY, lines, svg.current,
        i18n.resolvedLanguage, !!frozen, t, eligible);
      if (!eligible() && live.current) setError("xy_keep.changed");
    } catch {
      if (live.current) setError(file === "image" ? "xy_keep.clipboard" : "xy_keep.file_error");
    } finally {
      if (live.current) setExporting(false);
    }
  };

  const actionButton = (key: Exclude<keyof typeof commands.charts, "open">, run: () => void, reason?: string, text?: string) => {
    const { label, ...button } = commandButton(commands.charts[key], { run, reason }, undefined);
    return <Button key={key} variant="secondary" size="sm" data-chart-action={key} {...button}>{text ?? label}</Button>;
  };
  const destinations = source?.kind === "table" ? [commands.tables]
    : source?.kind === "profile" ? [commands.profiles] : [];
  const workshop = !source || source.kind === "sensitivity" ? commands.sensitivity
    : source.kind === "phase" ? commands.phase : source.kind === "envelope" ? commands.phaseEnvelope
    : source.kind === "pump" ? commands.pumpCurve : undefined;
  const routes: ResultRoutes = { results: snapshot.display, current: !!snapshot.full, traces: false, instruments: false, equipment: false, assignment: !!doc.assignment };
  const go = (run: () => void) => { dialog.current?.close(); run(); };
  const choice = (field: ChartField, keys: string[], setKeys: (next: string[]) => void, other: string[], secondary = false) =>
    <label key={field.key} className="flex min-h-8 items-center gap-2">
      <input type="checkbox" className="accent-accent" checked={keys.includes(field.key)} disabled={other.includes(field.key)}
        aria-label={secondary ? "Y₂ " + fieldLabel(field) : undefined}
        onChange={event => setKeys(event.target.checked ? [...keys, field.key] : keys.filter(key => key !== field.key))} />
      <span className="min-w-0 break-words">{fieldLabel(field)}</span>
    </label>;
  const galleryKey = source ? sourceKey(source) : "";
  const canCopy = canCopyImage() && error !== "xy_keep.clipboard";
  const keepReason = writable ?? (busy ? "xy_chart.axes" : undefined);

  return <dialog ref={dialog} onClose={close} className="xy-chart-dialog" aria-label={t("ribbon_extra.chart")}>
    <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 className="min-w-0 break-words font-semibold">{t("ribbon_extra.chart")}</h2>
      <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("studio.close")}</Button>
    </header>
    <div className="grid gap-3 text-sm sm:grid-cols-2">
      <label className="min-w-0">{t("table_view.source")}
        <select className={control} value={galleryKey} onChange={e => reset(entries.find(entry => sourceKey(entry.source) === e.target.value)?.source)}>
          <option value="">—</option>
          {source && !entries.some(entry => sourceKey(entry.source) === galleryKey) && <option value={galleryKey}>{title}</option>}
          {entries.map(entry => <option key={sourceKey(entry.source)} value={sourceKey(entry.source)}>
            {entry.label}{entry.reason ? " · " + t(entry.reason) : ""}
          </option>)}
        </select>
      </label>
      <label className="min-w-0">{t("xy_keep.saved")}
        <select className={control} value={saved?.id ?? ""} data-chart-action="open" onChange={e => reopen(e.target.value)}>
          <option value="">{t("ribbon_extra.chart")}</option>
          {kept.definitions.map((chart, i) => <option key={chart.id} value={chart.id}>
            {chart.name}{kept.definitions.some((other, j) => j < i && other.name === chart.name) ? ` (${i + 1})` : ""}
          </option>)}
        </select>
      </label>
    </div>
    {values && <p className="my-2 break-words text-sm text-muted">
      {t(frozen ? "xy_keep.pinned" : "xy_keep.live")} · {t("table_view.run", { id: values.run.id })} · {values.run.date}
      {values.context && <> · {values.context}</>}
    </p>}
    {frozen && missing && <p className="my-2 break-words text-sm text-warn-text">{t("xy_keep.missing", { name: missing })}</p>}
    {!created && fields.length > 0 && <div className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
      <div className="grid min-w-0 content-start gap-3">
        <label>X<select className={control} value={x?.key ?? ""} onChange={e => {
          setX(e.target.value);
          setLeft(left.filter(key => key !== e.target.value));
          setRight(rightKeys.filter(key => key !== e.target.value));
        }}>
          {!x && <option value="">—</option>}
          {fields.map(field => <option key={field.key} value={field.key}>{fieldLabel(field)}</option>)}
        </select></label>
        <label>{t("shell.units")}<select className={control} value={set} disabled={!!frozen}
          onChange={e => {
            setUnits(e.target.value as UnitSet);
            const withoutLimits = (axis?: AxisFormat) => axis && { title: axis.title, log: axis.log };
            setFormat({ ...format, x: withoutLimits(format.x), y: withoutLimits(format.y), right: withoutLimits(format.right) });
          }}>
          {UNIT_SETS.map(value => <option key={value}>{value}</option>)}
        </select></label>
      </div>
      <fieldset className="min-w-0 rounded-md border border-border p-2">
        <legend className="px-1">Y</legend>
        <div className="max-h-32 overflow-auto">{fields.filter(field => field !== x).map(field => choice(field, left, setLeft, rightKeys))}</div>
      </fieldset>
      <fieldset className="min-w-0 rounded-md border border-border p-2">
        <legend className="px-1">Y₂</legend>
        <div className="max-h-32 overflow-auto">{fields.filter(field => field !== x).map(field => choice(field, rightKeys, setRight, left, true))}</div>
      </fieldset>
    </div>}
    {source && !created && values && <FormatControls format={format} change={setFormat} secondary={!!right.length} />}
    {problem && <p role="status" className="my-3 break-words text-sm text-warn-text">
      {t(problem, { first: ys[0] && fieldLabel(ys[0]), second: mismatch && fieldLabel(mismatch),
        name: missing || title, axis: logError?.[0], n: logError?.[1], series: SERIES_LIMIT })}
    </p>}
    {(problem || !source) && <div className="flex flex-wrap gap-2">
      {destinations.map(command => <Button variant="secondary" key={command.name} disabled={!snapshot.display}
        onClick={() => go(() => executeCommand(command, routes, undefined))}>{t(command.name)}</Button>)}
      {workshop && <Button variant="secondary" onClick={() => go(() => executeCommand(workshop, undefined, undefined))}>{t(workshop.name)}</Button>}
    </div>}
    {labels && x && values && <section className="mt-3 min-w-0 rounded-md border border-border p-3">
      <h3 className="mb-2 break-words text-sm font-medium">{created ? labels.title : t("xy_chart.preview")}</h3>
      {!problem && <XYChart title={labels.title} xLabel={labels.x} yLabel={labels.y} yRightLabel={labels.right}
        lines={lines} xValues={x.values} inspect integerX={x.kind === "stage"} svgRef={svg}
        xOptions={format.x} yOptions={format.y} rightOptions={format.right} grid={format.grid} legend={format.legend} thin />}
      <ChartTable key={galleryKey} title={labels.title} categories={values.categories} x={x} ys={allY} lang={i18n.resolvedLanguage} />
    </section>}
    {source && <div className="mt-3 flex flex-wrap justify-end gap-2">
      {created ? <Button variant="secondary" onClick={() => setCreated(false)}>{t("studio.edit")}</Button>
        : <Button disabled={!!problem} onClick={() => setCreated(true)}>{t("ribbon_extra.chart")}</Button>}
    </div>}
    {(source || saved) && <div className="mt-3 grid gap-3 border-t border-border pt-3">
      <label className="text-sm">{t("xy_keep.name")}
        <input className={control} value={name} placeholder={labels?.title} maxLength={120} disabled={!!writable}
          onChange={e => setName(e.target.value)} />
      </label>
      <div className="flex flex-wrap gap-2">
        {actionButton("save", () => save("save"), keepReason)}
        {actionButton("rename", rename, writable ?? (!saved || !name.trim() ? "xy_keep.saved" : undefined))}
        {actionButton("duplicate", duplicate, writable ?? (!saved ? "xy_keep.saved" : undefined))}
        {actionButton("delete", remove, writable ?? (!saved ? "xy_keep.saved" : undefined))}
        {actionButton("pin", () => save("pin"), keepReason, frozen ? t("xy_keep.live") : undefined)}
        {actionButton("report", () => save("report"), keepReason, saved?.report ? t("xy_keep.remove_report") : undefined)}
      </div>
      {saved?.report && <p className="text-sm text-muted">{t("xy_keep.report_pending")}</p>}
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("xy_keep.files")}>
        {files.map(file => actionButton(file, () => void runExport(file),
          file === "image" && !canCopy ? "xy_keep.clipboard" : busy ? "xy_chart.axes" : undefined))}
      </div>
    </div>}
    {(error || !book) && <p role="alert" className="mt-2 text-sm text-warn-text">
      {t(error ?? "xy_keep.invalid_book", { charts: CHART_LIMIT, pins: PIN_LIMIT, cells: PIN_CELLS })}
    </p>}
  </dialog>;
}

function FormatControls({ format, change, secondary }: { format: ChartFormat; change: (format: ChartFormat) => void; secondary: boolean }) {
  const { t } = useTranslation();
  return <details className="mt-3 text-sm">
    <summary className="cursor-pointer text-accent-strong">{t("xy_keep.format")}</summary>
    <label className="my-2 block">{t("xy_keep.title")}
      <input className={control} maxLength={120} value={format.title ?? ""} onChange={e => change({ ...format, title: e.target.value })} />
    </label>
    <div className="grid gap-2 sm:grid-cols-3">
      {([["x", "X"], ["y", "Y"], ...(secondary ? [["right", "Y₂"]] : [])] as ["x" | "y" | "right", string][]).map(([key, caption]) => {
        const axis = format[key];
        const update = (patch: AxisFormat) => change({ ...format, [key]: { ...axis, ...patch } });
        return <fieldset key={key} className="grid min-w-0 gap-2 rounded-md border border-border p-2">
          <legend>{caption}</legend>
          <label>{t("xy_keep.axis_title")}
            <input className={control} maxLength={120} value={axis?.title ?? ""} onChange={e => update({ title: e.target.value })} />
          </label>
          {(["min", "max"] as const).map(bound => <label key={bound}>
            {t(bound === "min" ? "xy_keep.min" : "xy_keep.max")}
            <input type="number" step="any" className={control} value={axis?.[bound] ?? ""} placeholder={t("xy_keep.auto")}
              onChange={e => update({ [bound]: e.target.value === "" ? undefined : e.target.valueAsNumber })} />
          </label>)}
          <label><input type="checkbox" checked={!!axis?.log} onChange={e => update({ log: e.target.checked })} /> {t("xy_keep.log")}</label>
        </fieldset>;
      })}
    </div>
    <div className="my-2 flex flex-wrap gap-4">
      <label><input type="checkbox" checked={!!format.points} onChange={e => change({ ...format, points: e.target.checked })} /> {t("xy_keep.points")}</label>
      <label><input type="checkbox" checked={format.legend !== false} onChange={e => change({ ...format, legend: e.target.checked })} /> {t("xy_keep.legend")}</label>
      <label><input type="checkbox" checked={format.grid !== false} onChange={e => change({ ...format, grid: e.target.checked })} /> {t("xy_keep.grid")}</label>
    </div>
  </details>;
}

function ChartTable({ title, x, ys, categories, lang }: {
  title: string; x: ChartField; ys: ChartField[]; categories?: string[]; lang?: string;
}) {
  const { t } = useTranslation();
  const [page, setPage] = useState(0);
  const [opened, setOpened] = useState(false);
  const count = Math.max(x.values.length, ...ys.map(y => y.values.length));
  const last = Math.max(0, Math.ceil(count / recordsPerPage) - 1);
  const current = Math.min(page, last);
  const start = current * recordsPerPage, end = Math.min(start + recordsPerPage, count);
  return <details className="mt-3 min-w-0 text-sm" onToggle={e => setOpened(e.currentTarget.open)}>
    <summary className="cursor-pointer text-accent-strong">{t("profiles.show_table")}</summary>
    {last > 0 && <div className="my-1 flex items-center gap-3">
      <Button size="sm" variant="secondary" disabled={!current} onClick={() => setPage(current - 1)}>{t("xy_keep.previous")}</Button>
      <span>{start + 1}–{end} / {count}</span>
      <Button size="sm" variant="secondary" disabled={current >= last} onClick={() => setPage(current + 1)}>{t("xy_keep.next")}</Button>
    </div>}
    {opened && <div className="max-h-64 overflow-auto">
      <table aria-label={title} className="w-full whitespace-nowrap text-right text-xs">
        <thead className="sticky top-0 bg-surface-muted text-muted"><tr>
          {categories && <th scope="col" className="px-2 py-1 text-left">ID</th>}
          {[x, ...ys].map(field => <th key={field.key} scope="col" className="px-2 py-1">{fieldLabel(field)}</th>)}
        </tr></thead>
        <tbody>{Array.from({ length: end - start }, (_, offset) => {
          const i = offset + start;
          return <tr key={i} className="border-t border-border">
            {categories && <th scope="row" className="px-2 py-1 text-left">{categories[i]}</th>}
            {[x, ...ys].map(field => {
              const value = field.values[i];
              return <td key={field.key} className="num px-2 py-1">{isNumber(value) ? value.toLocaleString(lang, { maximumSignificantDigits: 17 }) : "–"}</td>;
            })}
          </tr>;
        })}</tbody>
      </table>
    </div>}
  </details>;
}
