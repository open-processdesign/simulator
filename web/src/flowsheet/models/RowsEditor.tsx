import type { ClipboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { Button } from "@/components/ui/button";
import { parseNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Setting } from "./types";

type TableSetting = Extract<Setting, { table: string }>;
type Row = Record<string, number>;

/** Rows of numbers of a unit, such as the curve of a pump. Rows copied from a spreadsheet can be pasted into any cell. */
export function RowsEditor({ title, setting, rows, onChange }: { title: string; setting: TableSetting; rows: Row[]; onChange: (rows: Row[]) => void }) {
  const { t } = useTranslation();
  const units = useUnits();
  const { columns } = setting;
  const heading = (c: TableSetting["columns"][number]) => {
    const unit = units.unit(c.kind);
    return `${t(`unit_models.columns.${c.key}`)}${unit && unit !== "–" ? ` [${unit}]` : ""}`;
  };
  const edit = (k: number, key: string, value: number | null) => onChange(rows.map((r, j) => {
    if (j !== k) return r;
    const { [key]: _, ...rest } = r;
    return value === null ? rest : { ...rest, [key]: value };
  }));
  const paste = (e: ClipboardEvent) => {
    const lines = e.clipboardData.getData("text").trim().split(/\r?\n/).map((l) => l.trim().split(/[\t;]+|\s+/).map(parseNumber));
    if (lines.length < 2 && lines[0].length < 2) return;
    e.preventDefault();
    const good = lines.filter((l) => l.length <= columns.length && l.every((v) => v !== null));
    if (good.length) onChange(good.map((l) => Object.fromEntries(l.map((v, j) => [columns[j].key, units.fromDisplay(columns[j].kind, v as number)]))));
  };
  return (
    <div className="flex flex-col gap-1.5" onPaste={paste}>
      <span className="text-sm font-medium">{title}</span>
      {rows.length > 0 && (
        <table className="w-full table-fixed text-xs">
          <thead><tr>{columns.map((c) => <th key={c.key} className="break-words pr-1 text-left align-bottom font-normal text-muted">{heading(c)}</th>)}<th className="w-4" /></tr></thead>
          <tbody>
            {rows.map((r, k) => (
              <tr key={k}>
                {columns.map((c) => (
                  <td key={c.key} className="pb-1 pr-1">
                    <NumberCell label={`${heading(c)} ${k + 1}`} value={r[c.key] === undefined ? null : units.toDisplay(c.kind, r[c.key])} className="px-1"
                      onCommit={(v) => edit(k, c.key, v === null ? null : units.fromDisplay(c.kind, v))} />
                  </td>
                ))}
                <td><button type="button" className="text-muted" aria-label={`${t("analysis.reactor.remove")} ${k + 1}`} onClick={() => onChange(rows.filter((_, j) => j !== k))}>×</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={() => onChange([...rows, { ...(rows.at(-1) ?? {}) }])}>{t("analysis.reactor.add")}</Button>
        {rows.length === 0 && <Button type="button" variant="secondary" size="sm"
          onClick={() => onChange(setting.example.map((l) => Object.fromEntries(l.flatMap((v, j) => (v === null ? [] : [[columns[j].key, v]])))))}>{t("unit_models.example")}</Button>}
      </div>
      <p className="text-xs text-subtle">{t("unit_models.paste_help")}</p>
    </div>
  );
}
