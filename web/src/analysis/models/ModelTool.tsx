import { Fragment, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "../charts";
import { Grid, useShow } from "../CostTools";
import { EditTable } from "../EditTable";
import { FieldHeading } from "../fields";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "../shared";
import { last, useLabel } from "./label";
import { StackedRows } from "./StackedRows";
import { buildRequest, isShown, startForm, startRows, type PerComponent, type Rows } from "./request";
import type { Field, Figure, Form, ModelDef } from "./types";


/** Display kind of the SI units in the tables of an answer. */
const KIND: Record<string, string> = { K: "temperature", Pa: "pressure", W: "power", m: "length", m2: "area", m3: "volume", s: "time", kg: "mass", "1": "number", "kg/s": "mass_flow",
  "mol/s": "molar_flow", "m3/s": "volumetric_flow", "m/s": "velocity", "kg/m3": "density", "W/m2/K": "htc", "J/kg": "specific_energy", "W/m2": "heat_flux", "kg/m2/s": "mass_flux", J: "energy", USD: "money", "Pa*s": "viscosity", mol: "amount", "mol/m3": "molar_density", "kg/mol": "molar_mass" };

/** Display kind and decimals of the columns whose SI unit alone does not say them. */
const COLUMN: Record<string, [kind: string, digits?: number]> = { orifice_area: ["orifice_area"], count: ["number", 0] };
const columnOf = (c: { key: string; unit: string }) => COLUMN[c.key] ?? [KIND[c.unit] ?? "number"];

/** A constant of any size: scientific notation when it is very large or very small. */
const free = (v: number, language?: string) =>
  v.toLocaleString(language, v !== 0 && (Math.abs(v) >= 1e5 || Math.abs(v) < 1e-3) ? { notation: "scientific", maximumFractionDigits: 3 } : { maximumSignificantDigits: 5 });

/** Form and answer of one calculator, drawn from its definition. */
export function ModelTool({ def }: { def: ModelDef }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run: solve, stale } = useRun();
  const { outcome, run, ready } = useCalculation(def.tool);
  const label = useLabel(def.tool);
  const [form, setForm] = useState<Form>(() => startForm(def));
  const [rows, setRows] = useState<Rows>(() => startRows(def));
  const [perComponent, setPerComponent] = useState<PerComponent>({});
  const [chosen, setChosen] = useState("");
  const results = solve.state === "done" && !stale ? solve.results : null;
  const typed = def.typed && form.typed === true;
  const from = typed ? undefined : def.from;

  const sources = !from || !results ? [] : "units" in from
    ? doc.units.filter((u) => from.units.includes(u.type) && Object.keys(results.units?.[u.id] ?? {}).length > 0)
    : doc.streams.filter((s) => {
      const vapor = results.streams?.[s.id]?.vapor_fraction?.value;
      return results.streams?.[s.id] && (from.stream === "any" || (from.stream === "gas" ? (vapor ?? 0) > 0.999 : (vapor ?? 1) < 0.001));
    });
  const source = sources.find((s) => s.id === chosen)?.id ?? sources[0]?.id ?? "";
  const kindOfSource = from && "units" in from ? "unit" : "stream";
  const blocked = doc.components.length < (def.components ?? 0) ? t("analysis.need_components", { count: def.components }) : !from ? undefined : !results ? t("analysis.hydraulics.need_run") : source ? undefined : label("no_source");
  const set = (key: string, value: Form[string]) => setForm((old) => ({ ...old, [key]: value }));

  const input = (field: Field): ReactNode => {
    if (!isShown(field, form)) return null;
    if ("heading" in field) return <FieldHeading key={field.heading}>{label(field.heading)}</FieldHeading>;
    if ("options" in field) return <Choice key={field.key} label={label(field.key)} value={String(form[field.key])} onChange={(v) => set(field.key, v)}
      options={field.options.map((value) => ({ value, label: label(`${last(field.key)}_${value}`) }))} />;
    if ("check" in field) return (
      <label key={field.key} className="flex items-center gap-2 text-sm text-muted">
        <input type="checkbox" checked={form[field.key] === true} onChange={(e) => set(field.key, e.target.checked)} />{label(field.key)}
      </label>
    );
    if ("component" in field) return <Choice key={field.key} label={label(field.key)} value={String(form[field.key] ?? doc.components[0]?.id ?? "")} onChange={(v) => set(field.key, v)}
      options={doc.components.map((c) => ({ value: c.id, label: c.name }))} />;
    if ("rows" in field && field.stacked) return <StackedRows key={field.key} field={field} rows={rows[field.key]} all={rows} components={doc.components} label={label} onChange={(next) => setRows({ ...rows, [field.key]: next })} />;
    if ("rows" in field) return (
      <Fragment key={field.key}>
        <FieldHeading>{label(field.key)}</FieldHeading>
        <EditTable first={field.named ? label("name") : "#"} rows={rows[field.key]} least={field.least} onChange={(next) => setRows({ ...rows, [field.key]: next })}
          columns={field.columns.map((c) => ({ key: c.key as "name", label: label(c.key), kind: c.kind, optional: c.optional,
            options: c.of || c.options ? [...(c.options ?? []).map((value) => ({ value, label: label(`${c.key}_${value}`) })), ...(c.of ? rows[c.of].map(({ name }) => ({ value: name, label: name })) : [])] : undefined }))}
          blank={(n) => ({ ...(field.blank ?? field.rows[field.rows.length - 1]), name: String(n) })} />
      </Fragment>
    );
    if ("components" in field) return (
      <Fragment key={field.key}>
        <FieldHeading>{label(field.key)}</FieldHeading>
        {doc.components.length === 0 && <p className="text-xs text-subtle">{t("analysis.need_components")}</p>}
        {doc.components.map((c) => (
          <QuantityField key={c.id} label={c.name} name={field.kind} value={perComponent[field.key]?.[c.id] ?? field.start}
            onCommit={(v) => setPerComponent((old) => ({ ...old, [field.key]: { ...old[field.key], [c.id]: v } }))} />
        ))}
      </Fragment>
    );
    if ("text" in field) return (
      <label key={field.key} className="flex flex-col gap-1 text-sm text-muted">{label(field.key)}
        <textarea value={String(form[field.key] ?? "")} rows={field.text} spellCheck={false} onChange={(e) => set(field.key, e.target.value)}
          className="num rounded-sm border border-border-strong bg-surface p-2 text-xs text-text" />
      </label>
    );
    return <QuantityField key={field.key} label={label(field.key)} name={field.kind} value={form[field.key] as number | undefined}
      onCommit={(v) => set(field.key, v === null ? undefined : field.whole ? Math.round(v) : v)} />;
  };

  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run(from ? { ...doc, results } : def.document || def.from ? doc : null, buildRequest(def, form, rows, perComponent, doc, from ? { [kindOfSource]: source } : {}))}
      inputs={<>
        {def.typed && <Choice label={t("quantities.input_from")} value={typed ? "typed" : "flowsheet"} onChange={(v) => set("typed", v === "typed")}
          options={["flowsheet", "typed"].map((value) => ({ value, label: t(`quantities.input_from_${value}`) }))} />}
        {from && <Choice label={label(kindOfSource)} value={source} onChange={setChosen} options={sources.map((s) => ({ value: s.id, label: s.label ? `${s.id} · ${s.label}` : s.id }))} />}
        {def.fields.map(input)}
        <p className="text-xs text-subtle">{t(`analysis.${def.tool}.help`)}</p>
      </>}>
      {(result) => <Answer def={def} result={result} />}
    </ToolLayout>
  );
}

/** A field says what an empty input means, "Orifice area (empty: that of the letter)"; a result has no use for that. */
const withoutHint = (text: string) => text.replace(/\s*\((?:empty|boş):[^)]*\)/, "");

const kindOf = (column: { key: string; unit: string }) => (column.key === "orifice_area" ? "orifice_area" : KIND[column.unit] ?? "number");

function Answer({ def, result }: { def: ModelDef; result: AnalysisResult }) {
  const { t, i18n } = useTranslation();
  const label = useLabel(def.tool);
  const show = useShow();
  const units = useUnits();
  const axis = (key: string, kind: string) => (units.unit(kind) === "–" ? label(key) : `${label(key)} [${units.unit(kind)}]`);
  const side = ([key, kind, digits]: Figure) => ({ key, cells: [label(key), units.unit(kind) === "–" ? "" : units.unit(kind),
    show(kind, result.sides!.hot[key]?.value, digits), show(kind, result.sides!.cold[key]?.value, digits)] });
  return (
    <>
      <KeyFigures items={def.figures.filter(([key]) => result.values?.[key]).map(([key, kind, digits]) => ({ label: withoutHint(label(key)), kind, value: result.values![key].value, digits }))} />
      {def.sides && result.sides && (
        <Card title={t("quantities.sides")}><Grid headers={["", " ", t("quantities.hot"), t("quantities.cold")]} rows={def.sides.map(side)} /></Card>
      )}
      {def.charts?.map((c) => {
        const x = result.columns?.[c.x];
        const names = c.y.flatMap((key) => (key.endsWith("*") ? Object.keys(result.columns ?? {}).filter((name) => name.startsWith(key.slice(0, -1))) : [key]));
        const lines = names.flatMap((key, k) => {
          const y = result.columns?.[key];
          return x && y ? [{ id: key, name: y.label ?? label(key), color: `var(--opd-series-${(k % 8) + 1})`,
            points: x.values.flatMap((v, i) => (v == null || y.values[i] == null ? [] : [[units.toDisplay(c.xKind, v), units.toDisplay(c.yKind, y.values[i])] as [number, number]])) }] : [];
        });
        return lines.length > 0 && <Card key={c.key} title={label(c.key)}><XYChart title={label(c.key)} xLabel={axis(c.x, c.xKind)} yLabel={axis(c.key, c.yKind)} lines={lines} /></Card>;
      })}
      {Object.entries(result.tables ?? {}).map(([name, table]) => (
        <Card key={name} title={label(name)}>
<<<<<<< HEAD
          <Grid headers={table.columns.map((c) => c.label ?? axis(c.key, kindOf(c)))}
            rows={table.rows.map((row, k) => ({ key: String(k), cells: row.map((v, j) => (typeof v === "string" ? table.columns[j].unit === "name" ? v : t([`analysis.${def.tool}.${v}`, `quantities.${v}`], { defaultValue: v }) : v === null ? "–" : table.columns[j].unit === "free" ? free(v, i18n.resolvedLanguage) : show(kindOf(table.columns[j]), v))) }))} />
=======
          <Grid headers={table.columns.map((c) => c.label ?? axis(c.key, columnOf(c)[0]))}
            rows={table.rows.map((row, k) => ({ key: String(k), cells: row.map((v, j) => (typeof v === "string" ? table.columns[j].unit === "name" ? v : t([`analysis.${def.tool}.${v}`, `quantities.${v}`], { defaultValue: v }) : v === null ? "–" : table.columns[j].unit === "free" ? free(v, i18n.resolvedLanguage) : show(columnOf(table.columns[j])[0], v, columnOf(table.columns[j])[1]))) }))} />
>>>>>>> origin/main
        </Card>
      ))}
      <p className="text-xs text-subtle">{t(`analysis.${def.tool}.note`)}</p>
    </>
  );
}
