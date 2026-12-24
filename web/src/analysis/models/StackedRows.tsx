import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { Component } from "@/opd/types";
import type { TableRow } from "../EditTable";
import { FieldHeading } from "../fields";
import { Choice } from "../shared";
import type { Form, RowsField } from "./types";

/** Rows with many settings, one block each; a setting shows only where it applies. */
export function StackedRows({ field, rows, all, components, label, onChange }: {
  field: RowsField; rows: TableRow[]; /** Those of every field, for columns that name a row of another one. */ all: Record<string, TableRow[]>; components: Component[]; label: (key: string) => string; onChange: (rows: TableRow[]) => void;
}) {
  const { t } = useTranslation();
  const edit = (k: number, part: object) => onChange(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  const add = () => {
    let n = rows.length + 1;
    while (rows.some((r) => r.name === String(n))) n += 1;
    onChange([...rows, { ...(field.blank ?? field.rows[field.rows.length - 1]), name: String(n) } as TableRow]);
  };
  return (
    <>
      <FieldHeading>{label(field.key)}</FieldHeading>
      {rows.map((row, k) => {
        const values = row as unknown as Form;
        return (
          <fieldset key={k} className="relative flex flex-col gap-2 rounded-sm border border-border p-2.5">
            <legend className="sr-only">{row.name}</legend>
            <div className="flex items-center justify-between gap-2">
              <input aria-label={`${label("name")} ${k + 1}`} value={row.name} onChange={(e) => edit(k, { name: e.target.value })}
                className="h-7 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm font-medium text-text" />
              <Button type="button" variant="ghost" size="sm" aria-label={`${t("analysis.reactor.remove")} ${row.name}`} disabled={rows.length <= (field.least ?? 1)}
                onClick={() => onChange(rows.filter((_, j) => j !== k))}><Trash2 aria-hidden /></Button>
            </div>
            {field.columns.filter((c) => !c.when || c.when(values)).map((c) => c.options || c.component || c.of
              ? <Choice key={c.key} label={label(c.key)} value={String(values[c.key] ?? components[0]?.id ?? "")} onChange={(v) => edit(k, { [c.key]: v })}
                  options={c.component ? components.map((x) => ({ value: x.id, label: x.name }))
                    : [...(c.options ?? []).map((v) => ({ value: v, label: label(`${c.key}_${v}`) })), ...(c.of ? all[c.of].map(({ name }) => ({ value: name, label: name })) : [])]} />
              : <QuantityField key={c.key} label={label(c.key)} name={c.kind!} value={values[c.key] as number | undefined ?? undefined}
                  onCommit={(v) => (v !== null || c.optional) && edit(k, { [c.key]: v })} />)}
          </fieldset>
        );
      })}
      <Button type="button" variant="secondary" size="sm" className="self-start" onClick={add}>{t("analysis.reactor.add")}</Button>
    </>
  );
}
