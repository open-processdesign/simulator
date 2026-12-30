import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useExports } from "@/components/useExports";
import { commandButton, commands } from "@/lib/commands";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { setWorkspace } from "@/state/workspace";
import { UNIT_SETS } from "@/units/units";
import { useUnits } from "@/units/UnitSetProvider";
import { cellsFor, fieldsFor, initialView, readView, tableMatrix, tableSelection, tableTsv, type ResultSelection, type TableView } from "./tableSelection";

function SelectedDownloads({ table, corner }: { table: ResultSelection; corner: string }) {
  const exports = useExports({ table, corner, matrix: () => tableMatrix(table, corner) });
  const context = { exports, spreadsheetReason: table.reason ? "table_view." + table.reason : "xlsx.full" };
  return <>{[commands.excel, commands.csv].map(command => {
    const { label, ...button } = commandButton(command, context, undefined);
    return <Button key={command.name} variant="secondary" {...button}>{command === commands.csv ? "CSV" : label}</Button>;
  })}</>;
}

function Choices({ title, choices, selected, change }: {
  title: string; choices: Map<string, string>; selected: string[]; change: (keys: string[]) => void;
}) {
  const { t } = useTranslation();
  function move(i: number, offset: number) {
    const keys = [...selected];
    keys.splice(i + offset, 0, ...keys.splice(i, 1));
    change(keys);
  }
  return <fieldset className="min-w-0 rounded-md border border-border bg-surface px-3 pb-2">
    <legend className="px-1 font-medium">{title} · {selected.length}</legend>
    <div className="flex gap-3 py-1 text-xs text-accent-strong">
      <button onClick={() => change([...choices.keys()])}>{t("table_view.all")}</button>
      <button onClick={() => change([])}>{t("table_view.none")}</button>
    </div>
    <div className="max-h-40 overflow-auto">
      {[...new Set([...selected, ...choices.keys()])].map((key, i) => {
        const label = choices.get(key) ?? key;
        const checked = i < selected.length;
        return <div key={key} className="flex min-h-8 items-center gap-1 border-t border-border">
          <label className="flex min-w-0 flex-1 items-center gap-2">
            <input type="checkbox" className="accent-accent" checked={checked}
              onChange={() => change(checked ? selected.filter(k => k !== key) : [...selected, key])} />
            <span className="break-words">{label}</span>
          </label>
          {checked && ([-1, 1] as const).map(n => <button key={n} className="size-8 rounded-sm hover:bg-surface-muted disabled:opacity-30"
            aria-label={t(n < 0 ? "table_view.up" : "table_view.down", { label })}
            disabled={i + n < 0 || i + n >= selected.length} onClick={() => move(i, n)}>{n < 0 ? "↑" : "↓"}</button>)}
        </div>;
      })}
    </div>
  </fieldset>;
}

const control = "block h-8 max-w-full rounded-sm border border-border-strong bg-surface px-2 text-text";
const saved = (key: string) => {
  try { return readView(localStorage.getItem(key)); } catch { return null; }
};

export function SelectedTable() {
  const { t, i18n } = useTranslation();
  const { setSelection } = useSelection();
  const { doc } = useFlowsheet();
  const { snapshot, lastSuccess } = useRun();
  const units = useUnits();
  const key = "opd.table.v1." + JSON.stringify([doc.name, doc.components.map(c => c.id)]);
  const [view, setView] = useState<TableView>(() => saved(key) ?? initialView("streams", snapshot.display!, units.set));
  const [notice, setNotice] = useState("");
  const change = (patch: Partial<TableView>) => { setView({ ...view, ...patch }); setNotice(""); };
  if (!lastSuccess) return null;
  const { results, identity } = lastSuccess;
  const fields = fieldsFor(doc, results, view, t);
  const table = tableSelection(doc, snapshot.objects, identity, view, fields);
  const corner = t(view.source === "units" ? "flowsheet.unit" : "flowsheet.stream");
  const lang = i18n.resolvedLanguage ?? "en";
  const cells = cellsFor(table, lang, corner);
  const copy = async () => {
    const text = tableTsv(table, lang, corner);
    if (!text) return;
    try { await navigator.clipboard.writeText(text); setNotice("copied"); }
    catch { setNotice("denied"); }
  };
  const save = () => {
    try { localStorage.setItem(key, JSON.stringify(view)); setNotice("saved"); }
    catch { setNotice("noStorage"); }
  };
  const choices = new Map(doc[view.source].filter(o => Object.hasOwn(results[view.source], o.id))
    .map(o => [o.id, o.label ? o.id + " · " + o.label : o.id]));
  const options = (name: "source" | "basis" | "phase" | "set", values: readonly string[]) =>
    <label>{t("table_view." + name)}
      <select className={control} value={view[name]} onChange={e => {
        const value = e.target.value;
        if (name === "source") change(initialView(value as TableView["source"], results, view.set));
        else change({ [name]: value });
      }}>{values.map(v => <option key={v} value={v}>{name === "set" ? v : t("table_view." + v)}</option>)}</select>
    </label>;
  const link = (id: string) => {
    setWorkspace({ sideTab: "results" });
    showOnCanvas(setSelection, { kind: view.source === "units" ? "unit" : "stream", id });
  };
  return <div className="flex min-w-0 flex-col gap-3 text-sm">
    <div className="flex flex-wrap items-end gap-3">
      {options("source", ["streams", "units"])}
      {view.source === "streams" && <>{options("basis", ["molar", "mass"])}{options("phase", ["overall", "liquid", "vapour"])}</>}
      {options("set", UNIT_SETS)}
      <label>{t("table_view.digits")}<select className={control} value={view.digits}
        onChange={e => change({ digits: Number(e.target.value) })}>
        {Array.from({ length: 11 }, (_, i) => <option key={i}>{i}</option>)}</select></label>
      <Button variant="secondary" onClick={save}>{t("table_view.save")}</Button>
    </div>
    <div className="grid gap-3 sm:grid-cols-2">
      <Choices title={t("table_view.objects")} choices={choices} selected={view.ids} change={ids => change({ ids })} />
      <Choices title={t("table_view.fields")} choices={new Map(fields.map(f => [f.key, f.label]))}
        selected={view.fields} change={keys => change({ fields: keys, sort: keys.includes(view.sort) ? view.sort : "" })} />
    </div>
    <div className="flex flex-wrap items-end gap-3">
      <label>{t("table_view.filter")}<input type="search" className={control} value={view.filter} onChange={e => change({ filter: e.target.value })} /></label>
      <label>{t("table_view.sort")}<select className={control} value={view.sort} onChange={e => change({ sort: e.target.value })}>
        <option value="">{t("table_view.manual")}</option><option value="@id">ID</option>
        {table.fields.map(f => <option key={f.key} value={f.key}>{f.label}</option>)}
      </select></label>
      {(["descending", "transpose"] as const).map(k => <label key={k} className="flex h-8 items-center gap-1">
        <input type="checkbox" checked={view[k]} disabled={k === "descending" && !view.sort}
          onChange={e => change({ [k]: e.target.checked })} />{t("table_view." + k)}
      </label>)}
      <Button onClick={copy} disabled={!!table.reason}>{t("table_view.copy")}</Button>
      <ChartFromTable view={view} />
      <SelectedDownloads table={table} corner={corner} />
    </div>
    <div className="flex flex-wrap gap-2 text-muted" role="status">
      {!table.reason && <span>{t("table_view.run", { id: table.runId })}</span>}
      {notice && <span>{t("table_view." + notice)}</span>}
      {table.reason && <span className="text-warn-text">{t("table_view." + table.reason)}</span>}
      {!table.reason && !snapshot.full && <span className="text-warn-text">{t("xlsx.full")}</span>}
    </div>
    <div className="overflow-auto rounded-md border border-border bg-surface">
      <table aria-label={t("results.sections.tables.title")} className="w-full whitespace-nowrap text-right">
        {cells.map((row, i) => {
          const Group = i ? "tbody" : "thead";
          return <Group key={i}><tr className={i ? "border-t border-border" : "bg-surface-muted"}>
            {row.map((text, j) => {
              if (i && j) return <td key={j} className="num px-3 py-2">{text}</td>;
              const record = view.transpose ? table.records[j - 1] : table.records[i - 1];
              return <th key={j} scope={i ? "row" : "col"} className="px-3 py-2 font-medium first:text-left">
                {record ? <button className="num text-accent-strong underline" disabled={!choices.has(record.id)}
                  onClick={() => link(record.id)}>{text}</button> : text}
                {record?.reason && <span className="ml-2 text-xs text-warn-text">{t("table_view." + record.reason)}</span>}
              </th>;
            })}
          </tr></Group>;
        })}
      </table>
    </div>
  </div>;
}

function ChartFromTable({ view }: { view: TableView }) {
  const { label, ...button } = commandButton(commands.chart, undefined, { source: { kind: "table", view } });
  return <Button variant="secondary" {...button}>{label}</Button>;
}
