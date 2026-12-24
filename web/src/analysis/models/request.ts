import type { Flowsheet } from "@/opd/types";
import type { TableRow } from "../EditTable";
import type { Field, Form, ModelDef } from "./types";

export type Rows = Record<string, TableRow[]>;
export type PerComponent = Record<string, Record<string, number | null>>;

export const isShown = (field: Field, form: Form) => !field.when || field.when(form);

export function startForm(def: ModelDef): Form {
  return Object.fromEntries(def.fields.flatMap((f) => ("heading" in f || "rows" in f || "components" in f || "component" in f ? [] : [[f.key, f.start ?? ("check" in f ? false : undefined)]])));
}

/** Puts `a.b` into `{ a: { b } }`. */
function place(request: Record<string, unknown>, key: string, value: unknown) {
  const parts = key.split(".");
  let at = request;
  for (const part of parts.slice(0, -1)) at = (at[part] ??= {}) as Record<string, unknown>;
  at[parts[parts.length - 1]] = value;
}

export function buildRequest(def: ModelDef, form: Form, rows: Rows, perComponent: PerComponent, doc: Flowsheet, source: Record<string, string>): Record<string, unknown> {
  const request: Record<string, unknown> = { ...source };
  for (const field of def.fields) {
    if ("heading" in field || !isShown(field, form)) continue;
    if ("rows" in field && field.stacked) place(request, field.key, rows[field.key].map((row) => {
      const values = row as unknown as Form;
      return Object.fromEntries([...(field.named ? [["name", row.name]] : []), ...field.columns.flatMap((c) => {
        const v = c.component ? values[c.key] ?? doc.components[0]?.id : values[c.key];
        return (c.when && !c.when(values)) || v === null || v === undefined ? [] : [[c.key, v]];
      })]);
    }));
    else if ("rows" in field) place(request, field.key, rows[field.key].map(({ name, ...row }) => (field.named ? { name, ...row } : row)));
    else if ("components" in field) place(request, field.key, Object.fromEntries(doc.components.flatMap((c) => {
      const v = perComponent[field.key]?.[c.id] ?? field.start;
      return v === undefined || v === null ? [] : [[c.id, v]];
    })));
    else if ("component" in field) place(request, field.key, form[field.key] ?? doc.components[0]?.id);
    else if (form[field.key] !== undefined && form[field.key] !== null) place(request, field.key, form[field.key]);
  }
  return def.request ? def.request(request, form) : request;
}

export const startRows = (def: ModelDef): Rows =>
  Object.fromEntries(def.fields.flatMap((f) => ("rows" in f ? [[f.key, f.rows.map((r, k) => ({ name: String(k + 1), ...r })) as TableRow[]]] : [])));
