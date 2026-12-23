import { Download } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, Column } from "@/engine/bootstrap";
import { downloadText, tableCsv } from "@/results/csv";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Display kind of an SI unit; other units are shown as they are. */
const KIND: Record<string, string> = { K: "temperature", Pa: "pressure", "1": "number", s: "time", m3: "volume", J: "energy", mol: "amount",
  W: "power", "kg/s": "mass_flow", "kg/m3": "density", m: "length",
  "W/(m2*K)": "htc" };
const DIFFERENCE: Record<string, string> = { driving_force: "temperature_difference", pressure_drop: "pressure_difference" };

export type Table = { key: string; column: Column }[];

/** Columns below each other: one block per curve, with its number in front. */
function stack(blocks: Record<string, Column>[], key: string): Table {
  const names = Object.keys(blocks[0]);
  const sizes = blocks.map((b) => b[names[0]].values.length);
  return [{ key, column: { unit: "1", values: sizes.flatMap((n, k) => Array<number>(n).fill(k + 1)) } },
    ...names.map((name) => ({ key: name, column: { unit: blocks[0][name].unit, values: blocks.flatMap((b) => b[name].values) } }))];
}

/** Every series of an answer as tables. */
export function tablesOf(result: AnalysisResult): Table[] {
  const tables: Table[] = [];
  const add = (columns?: Record<string, Column>) => {
    if (columns && Object.keys(columns).length) tables.push(Object.entries(columns).map(([key, column]) => ({ key, column })));
  };
  add(result.columns);
  add(result.extraction?.columns);
  if (result.curves?.length) tables.push(stack(result.curves.map((c) => c.columns), "curve"));
  if (result.boiling_tie_lines?.length) tables.push(stack(result.boiling_tie_lines, "region"));
  if (result.effects?.length) {
    const cell = (v: number | { value: number; unit: string }) => (typeof v === "number" ? { value: v, unit: "1" } : v);
    add(Object.fromEntries(Object.keys(result.effects[0]).map((key) =>
      [key, { unit: cell(result.effects![0][key]).unit, values: result.effects!.map((e) => cell(e[key]).value) }])));
  }
  return tables;
}

/** The numbers behind the charts, closed until asked for, with a CSV download. */
export function DataTables({ result }: { result: AnalysisResult }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const [open, setOpen] = useState(false);
  const lang = i18n.resolvedLanguage;
  const tables = tablesOf(result);
  if (!tables.length) return null;

  const label = (key: string) => {
    const component = doc.components.filter((c) => key.endsWith(`_${c.id}`)).sort((a, b) => b.id.length - a.id.length)[0];
    return component ? `${t(`analysis.columns.${key.slice(0, -component.id.length - 1)}`)} ${component.name}` : t(`analysis.columns.${key}`);
  };
  const shown = tables.map((table) => {
    const parts = table.map(({ key, column }) => {
      const kind = DIFFERENCE[key] ?? KIND[column.unit];
      const unit = kind ? units.unit(kind) : column.unit;
      return { header: label(key) + (unit === "–" ? "" : ` [${unit}]`), values: column.values.map((v) => (v === null || !kind ? v : units.toDisplay(kind, v))) };
    });
    // Series of different length stand side by side; the shorter ones end earlier.
    const rows = Array.from({ length: Math.max(...parts.map((p) => p.values.length)) }, (_, k) => parts.map((p) => p.values[k] ?? null));
    return { headers: parts.map((p) => p.header), rows };
  });
  return (
    <details className="rounded-md border border-border bg-surface p-4" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-semibold">{t("analysis.table")}</summary>
      {open && (
        <div className="mt-3 flex flex-col gap-4">
          <Button type="button" variant="secondary" size="sm" className="self-start" onClick={() => downloadText(tableCsv(shown, lang), "analysis.csv")}>
            <Download aria-hidden />{t("analysis.csv")}
          </Button>
          {shown.map(({ headers, rows }, k) => (
            <div key={k} className="max-h-96 overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-surface text-xs text-muted">
                  <tr>{headers.map((h) => <th key={h} className="px-2 py-1.5 text-right font-medium">{h}</th>)}</tr>
                </thead>
                <tbody>{rows.map((row, r) => (
                  <tr key={r} className="border-t border-border">
                    {row.map((v, j) => <td key={j} className="num px-2 py-1 text-right">{v?.toLocaleString(lang, { maximumSignificantDigits: 5 }) ?? "–"}</td>)}
                  </tr>
                ))}</tbody>
              </table>
            </div>
          ))}
        </div>
      )}
    </details>
  );
}
