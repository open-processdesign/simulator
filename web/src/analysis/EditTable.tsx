import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { Button } from "@/components/ui/button";
import { useUnits } from "@/units/UnitSetProvider";

export type TableRow = { name: string };
/** A number column has a unit `kind` or a fixed `scale` (SI value = shown value × scale); a column with `options` is a choice. */
export interface TableColumn<T> { key: keyof T & string; label: string; kind?: string; scale?: number; /** An empty cell stays empty instead of 0. */ optional?: boolean; options?: { value: string; label: string }[] }

const cell = "h-7 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

/** Rows with a name and a few numbers or choices, for the input column of a tool. */
export function EditTable<T extends TableRow>({ first, rows, columns, onChange, blank, least = 1, add }: {
  first: string; rows: T[]; columns: TableColumn<T>[]; onChange: (rows: T[]) => void; blank: (n: number) => T; least?: number; /** Text of the button. */ add?: string;
}) {
  const { t } = useTranslation();
  const units = useUnits();
  const edit = (k: number, part: object) => onChange(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  // The first free number, so that a new row never repeats a name.
  const fresh = () => {
    let n = rows.length + 1;
    while (rows.some((r) => r.name === blank(n).name)) n += 1;
    return blank(n);
  };
  const heading = (c: TableColumn<T>) => (c.kind && units.unit(c.kind) ? `${c.label} [${units.unit(c.kind)}]` : c.label);
  const input = (r: T, k: number, c: TableColumn<T>) => {
    const value = r[c.key] as string | number | null, label = `${r.name} ${c.label}`;
    if (c.options) return (
      <select key={c.key} aria-label={label} className={cell} value={value as string} onChange={(e) => edit(k, { [c.key]: e.target.value })}>
        {!c.options.some((o) => o.value === value) && <option value={value as string}>–</option>}
        {c.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    );
    const shown = typeof value !== "number" ? null : c.kind ? units.toDisplay(c.kind, value) : value / (c.scale ?? 1);
    return <NumberCell key={c.key} label={label} value={shown}
      onCommit={(v) => edit(k, { [c.key]: v === null ? (c.optional ? null : 0) : c.kind ? units.fromDisplay(c.kind, v) : v * (c.scale ?? 1) })} />;
  };
  return (
    <>
      {rows.length > 0 && (
        <div className="grid items-end gap-1 text-xs text-muted" style={{ gridTemplateColumns: `3.25rem repeat(${columns.length}, minmax(0, 1fr)) 1rem` }}>
          <span>{first}</span>{columns.map((c) => <span key={c.key} className="break-words">{heading(c)}</span>)}<span />
          {rows.map((r, k) => (
            <div key={k} className="contents">
              <input aria-label={`${first} ${k + 1}`} className={cell} value={r.name} onChange={(e) => edit(k, { name: e.target.value })} />
              {columns.map((c) => input(r, k, c))}
              <button type="button" aria-label={`${t("analysis.reactor.remove")} ${r.name}`} className="h-7 text-muted disabled:opacity-40" disabled={rows.length <= least}
                onClick={() => onChange(rows.filter((_, j) => j !== k))}>×</button>
            </div>
          ))}
        </div>
      )}
      <Button type="button" variant="secondary" size="sm" className="self-start" onClick={() => onChange([...rows, fresh()])}>{add ?? t("analysis.reactor.add")}</Button>
    </>
  );
}

export const uniqueNames = (rows: TableRow[]) => rows.every((r) => r.name) && new Set(rows.map((r) => r.name)).size === rows.length;
export const mapOf = <T extends TableRow>(rows: T[], key: keyof T) => Object.fromEntries(rows.map((r) => [r.name, r[key] as number]));
