import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Grid, useShow } from "./CostTools";
import { EditTable, mapOf, uniqueNames, type TableRow } from "./EditTable";
import { FieldHeading, useNumbers } from "./fields";
import { readKinetics } from "./kineticData";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const color = (k: number) => `var(--opd-series-${(k % 8) + 1})`;
// A → B with k0 = 1.2e6 1/s and Ea = 55 kJ/mol, with errors of a few percent.
const SAMPLE = `T t A
320 0 1000
320 600 463.9
320 1200 221.8
320 1800 101.9
335 0 1000
335 200 541.0
335 400 280.7
335 800 81.9
350 0 1000
350 100 480.8
350 200 224.3
350 300 111.2`;

type Species = TableRow & { nu: number; order: number };
type Point = { time?: number; residence_time?: number; measured: Record<string, number>; calculated: Record<string, number> };
type Fit = { parameters: Record<string, number>; parameter_order: string[]; standard_errors: Record<string, number>; intervals_95: Record<string, [number, number]>; correlation: number[][];
  reference_temperature: number; k_ref: number; rmse: number; experiments: { temperature: number; points: Point[] }[] };

/** Rate constant, activation energy and orders from measured concentrations (T293). */
export function KineticFit() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("kinetic_regression");
  const [text, setText] = useState(SAMPLE);
  const [species, setSpecies] = useState<Species[]>([{ name: "A", nu: -1, order: 1 }, { name: "B", nu: 1, order: 0 }]);
  const [mode, setMode] = useState<"batch" | "pfr">("batch");
  const [fit, setFit] = useState<Record<string, boolean>>({ k0: true, Ea: true, orders: false });
  const [shown, setShown] = useState("");
  const [starts, setStarts] = useState<Record<string, number>[]>([]);
  const { values: f, field } = useNumbers("kinetic_fit", { k0: 1e5, Ea: 50000 });
  const name = (key: string, options: Record<string, unknown> = {}) => t(`analysis.kinetic_fit.${key}`, options);
  const data = readKinetics(text);
  const clock = mode === "batch" ? "time" : "residence_time";
  const ordered = species.filter((s) => s.order !== 0);
  const names = [...(fit.k0 ? ["k0"] : []), ...(fit.Ea ? ["Ea"] : []), ...(fit.orders ? ordered.map((s) => `orders.${s.name}`) : [])];
  const blocked = data.row !== null ? name("bad_row", { row: data.row }) : !data.experiments.length ? name("need_data") : !uniqueNames(species) || !species.some((s) => s.nu < 0) ? name("incomplete")
    : data.species.some((s) => !species.some((x) => x.name === s)) ? name("unknown", { names: data.species.filter((s) => !species.some((x) => x.name === s)).join(", ") })
    : !names.length ? name("nothing") : fit.Ea && new Set(data.experiments.map((e) => e.temperature)).size < 2 ? name("one_temperature") : undefined;
  const label = (key: string) => (key.startsWith("orders.") ? `${name("order_of")} ${key.slice(7)}` : name(key));
  const number = (v: number) => v.toLocaleString(i18n.resolvedLanguage, Math.abs(v) >= 1e6 || Math.abs(v) < 1e-3 ? { notation: "scientific", maximumFractionDigits: 3 } : { maximumSignificantDigits: 5 });
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => {
        setStarts(data.experiments.map((e) => e.initial));
        void run(null, { mode, fit: names, reaction: { stoichiometry: mapOf(species.filter((s) => s.nu !== 0), "nu"), orders: mapOf(ordered, "order"), k0: f.k0, Ea: f.Ea },
        experiments: data.experiments.map((e) => ({ temperature: e.temperature, initial: { ...Object.fromEntries(species.map((s) => [s.name, 0])), ...e.initial },
          points: e.points.map((p) => ({ [clock]: p.time, concentrations: p.concentrations })) })) });
      }}
      inputs={<>
        <label className="flex flex-col gap-1 text-sm text-muted">
          {name("data")}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={11} spellCheck={false} className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <p className="text-xs text-subtle">{name("data_help")}</p>
        <Choice label={name("mode")} value={mode} onChange={(v) => setMode(v as "batch")} options={["batch", "pfr"].map((value) => ({ value, label: name(`modes.${value}`) }))} />
        <FieldHeading>{name("reaction")}</FieldHeading>
        <EditTable first={name("species")} rows={species} onChange={setSpecies} least={2} blank={(n) => ({ name: `X${n}`, nu: 0, order: 0 })} columns={[{ key: "nu", label: "ν" }, { key: "order", label: name("order") }]} />
        <FieldHeading>{name("find")}</FieldHeading>
        {["k0", "Ea", "orders"].map((key) => (
          <label key={key} className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={fit[key]} onChange={(e) => setFit({ ...fit, [key]: e.target.checked })} />{name(`fit_${key}`)}</label>
        ))}
        <FieldHeading>{name("start")}</FieldHeading>
        {field("k0", "number")}{field("Ea", "molar_energy", (v) => v >= 0)}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const r = result as unknown as Fit;
        const measured = [...new Set(r.experiments.flatMap((e) => e.points.flatMap((p) => Object.keys(p.measured))))];
        const id = measured.includes(shown) ? shown : measured[0];
        const at = (p: Point) => p.time ?? p.residence_time ?? 0;
        const lines: Line[] = r.experiments.flatMap((e, k) => {
          const points = e.points.filter((p) => id in p.measured);
          const temperature = `${show("temperature", e.temperature)} ${units.unit("temperature")}`;
          return [{ id: `c${k}`, name: temperature, color: color(k), points: [...(id in (starts[k] ?? {}) ? [[0, starts[k][id]] as [number, number]] : []), ...points.map((p) => [at(p), p.calculated[id]] as [number, number])] },
            { id: `m${k}`, name: `${temperature} ${name("measured")}`, color: color(k), dots: true, quiet: true, points: points.map((p) => [at(p), p.measured[id]] as [number, number]) }];
        });
        return (
          <>
            <KeyFigures items={[{ label: name("rmse"), kind: "number", value: r.rmse, digits: 3 }, { label: name("points"), kind: "number", value: r.experiments.reduce((n, e) => n + e.points.length, 0), digits: 0 }]} />
            <Card title={name("parameters")}>
              <Grid headers={[name("parameter"), name("value"), name("error"), name("interval")]}
                rows={r.parameter_order.map((key) => ({ key, cells: [label(key), number(r.parameters[key]), `± ${number(r.standard_errors[key])}`, r.intervals_95[key].map(number).join(" … ")] }))} />
              <p className="text-xs text-subtle">{name("parameter_help", { T: `${show("temperature", r.reference_temperature)} ${units.unit("temperature")}`, k: number(r.k_ref) })}</p>
            </Card>
            <Card title={name("chart")}>
              {measured.length > 1 && <Choice label={name("species")} value={id} onChange={setShown} options={measured.map((value) => ({ value, label: value }))} />}
              <XYChart title={name("chart")} xLabel={`${name(clock)} [s]`} yLabel={`c ${id} [mol/m³]`} lines={lines} />
              <p className="text-xs text-subtle">{name("chart_help")}</p>
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
