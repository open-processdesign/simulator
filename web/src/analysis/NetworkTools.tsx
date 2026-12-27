import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber, parseNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { useSolvedStream } from "./SafetyTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

type Quantity = { value: number; unit: string };
type Row = Record<string, string | number | Quantity>;

/** Rows of a table typed as text; "-" or an empty cell leaves a number out. `kinds` gives each column's unit kind, "" for a name. */
export function parseRows(text: string, columns: string[], kinds: string[], toSI: (kind: string, v: number) => number, required: number) {
  const rows: Record<string, string | number>[] = [];
  const lines = text.split(/\r?\n/);
  for (let k = 0; k < lines.length; k++) {
    const cells = lines[k].trim().split(/[\t;]+|\s+/).filter(Boolean);
    if (!cells.length) continue;
    if (cells.length < required || cells.length > columns.length) return { rows, row: k + 1 };
    const row: Record<string, string | number> = {};
    for (let j = 0; j < cells.length; j++) {
      if (!kinds[j]) { row[columns[j]] = cells[j]; continue; }
      if (cells[j] === "-") continue;
      const v = parseNumber(cells[j]);
      if (v === null) return { rows, row: k + 1 };
      row[columns[j]] = toSI(kinds[j], v);
    }
    rows.push(row);
  }
  return { rows, row: null };
}

function Table({ rows, columns }: { rows: Row[]; columns: { key: string; label: string; kind?: string; digits?: number }[] }) {
  const { i18n } = useTranslation();
  const units = useUnits();
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{columns.map((c) => <th key={c.key} className="px-2 py-1.5 text-right font-medium first:text-left">
            {c.label}{c.kind && units.unit(c.kind) !== "–" ? ` [${units.unit(c.kind)}]` : ""}</th>)}</tr>
        </thead>
        <tbody>{rows.map((row, k) => (
          <tr key={k} className="border-b border-border last:border-b-0">
            {columns.map((c) => {
              const cell = row[c.key];
              const value = typeof cell === "object" ? cell.value : cell;
              return <td key={c.key} className="num px-2 py-1.5 text-right first:text-left">
                {typeof value === "number" ? formatNumber(c.kind ? units.toDisplay(c.kind, value) : value, i18n.resolvedLanguage, c.digits ?? (c.kind ? units.digits(c.kind) : 2)) : value}</td>;
            })}
          </tr>))}</tbody>
      </table>
    </div>
  );
}

/** Flows and pressures of a network of liquid pipes (T205). */
export function PipeNetwork() {
  const { t } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("networks");
  const { stream, solved, blocked: notSolved, picker } = useSolvedStream();
  const u = (kind: string) => units.unit(kind);
  const show = (kind: string, si: number) => String(Number(units.toDisplay(kind, si).toPrecision(6)));
  const [nodes, setNodes] = useState(() => [
    ["A", 0, show("pressure", 4e5), "-"], ["B", 5, "-", show("volumetric_flow", 0.004)], ["C", 2, "-", show("volumetric_flow", 0.006)],
    ["D", 8, "-", show("volumetric_flow", 0.003)], ["E", 10, show("pressure", 1.5e5), "-"]].map((r) => r.join("\t")).join("\n"));
  const [pipes, setPipes] = useState(() => [["1", "A", "B", 120, 0.1], ["2", "A", "C", 90, 0.08], ["3", "B", "C", 60, 0.05],
    ["4", "B", "D", 150, 0.065], ["5", "C", "D", 110, 0.05], ["6", "D", "E", 200, 0.08]]
    .map(([id, a, b, L, D]) => [id, a, b, show("length", Number(L)), show("diameter", Number(D)), show("roughness", 4.6e-5)].join("\t")).join("\n"));
  const toSI = (kind: string, v: number) => units.fromDisplay(kind, v);
  const n = parseRows(nodes, ["id", "elevation", "pressure", "demand"], ["", "length", "pressure", "volumetric_flow"], toSI, 1);
  const p = parseRows(pipes, ["id", "from", "to", "length", "diameter", "roughness"], ["", "", "", "length", "diameter", "roughness"], toSI, 5);
  const blocked = notSolved ?? (n.row !== null ? t("analysis.network.bad_node", { row: n.row }) : p.row !== null ? t("analysis.network.bad_pipe", { row: p.row })
    : !n.rows.length || !p.rows.length ? t("analysis.network.need_rows") : undefined);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(solved, { type: "network", stream, nodes: n.rows, pipes: p.rows })}
      inputs={<>
        {picker}
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.network.nodes", { length: u("length"), pressure: u("pressure"), flow: u("volumetric_flow") })}
          <textarea value={nodes} onChange={(e) => setNodes(e.target.value)} rows={6} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={nodes} />
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.network.pipes", { length: u("length"), diameter: u("diameter"), roughness: u("roughness") })}
          <textarea value={pipes} onChange={(e) => setPipes(e.target.value)} rows={7} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={pipes} />
        <p className="text-xs text-subtle">{t("analysis.network.help")}</p>
      </>}>
      {(r) => (
        <>
          <Card title={t("analysis.network.pipe_results")}>
            <Table rows={r.pipes as Row[]} columns={[{ key: "id", label: t("analysis.network.pipe") }, { key: "from", label: t("analysis.network.from") },
              { key: "to", label: t("analysis.network.to") }, { key: "flow", label: t("analysis.network.flow"), kind: "volumetric_flow" },
              { key: "velocity", label: t("analysis.network.velocity"), kind: "velocity", digits: 2 },
              { key: "pressure_drop", label: t("analysis.network.pressure_drop"), kind: "pressure_difference" },
              { key: "reynolds", label: t("analysis.network.reynolds"), digits: 0 },
              { key: "roughness", label: t("analysis.network.roughness"), kind: "roughness" }]} />
          </Card>
          <Card title={t("analysis.network.node_results")}>
            <Table rows={r.nodes as Row[]} columns={[{ key: "id", label: t("analysis.network.node") },
              { key: "pressure", label: t("analysis.network.pressure"), kind: "pressure" },
              { key: "head", label: t("analysis.network.head"), kind: "length", digits: 2 },
              { key: "inflow", label: t("analysis.network.inflow"), kind: "volumetric_flow" }]} />
          </Card>
          <p className="text-xs text-subtle">{t("analysis.network.note", { count: r.iterations })}</p>
        </>
      )}
    </ToolLayout>
  );
}

/** The pipe size with the lowest yearly cost of pumping energy and capital (T207). */
export function EconomicDiameter() {
  const { t, i18n } = useTranslation();
  const { outcome, run, ready } = useCalculation("networks");
  const { stream, solved, blocked, picker } = useSolvedStream();
  const [schedule, setSchedule] = useState("40");
  const [f, setF] = useState<Record<string, number | undefined>>({ length: 100, hours: 8000, pump_efficiency: 0.7, reference_diameter: 0.1, rate: 0.1, years: 10, roughness: 4.6e-5 });
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.economic_pipe.${key}`)} name={kind} value={f[key]} onCommit={(v) => setF({ ...f, [key]: v ?? undefined })} />
  );
  const missing = ["power_price", "cost_reference", "cost_exponent"].some((k) => f[k] === undefined);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? (missing ? t("analysis.economic_pipe.need_costs") : undefined)}
      onRun={() => void run(solved, { type: "economic_diameter", stream, schedule, ...f })}
      inputs={<>
        {picker}
        {field("length", "length")}
        <Choice label={t("analysis.pipeline.schedule")} value={schedule} onChange={setSchedule}
          options={["10S", "40S", "40", "80"].map((v) => ({ value: v, label: v }))} />
        {field("roughness", "roughness")}
        {field("hours", "number")}
        {field("power_price", "number")}
        {field("pump_efficiency", "fraction")}
        {field("cost_reference", "number")}
        {field("reference_diameter", "diameter")}
        {field("cost_exponent", "number")}
        {field("rate", "fraction")}
        {field("years", "number")}
        <p className="text-xs text-subtle">{t("analysis.economic_pipe.help")}</p>
      </>}>
      {(r) => {
        const rows = (r.diameters ?? []) as unknown as (Row & { nps: number })[];
        const money = (key: string) => rows.map((x) => [x.nps, (x[key] as Quantity).value] as [number, number]);
        return (
          <>
            <KeyFigures items={[
              { label: t("analysis.economic_pipe.best"), kind: "number", value: r.best ?? null, digits: 2 },
              { label: t("analysis.economic_pipe.diameter"), kind: "diameter", value: r.values?.diameter?.value ?? null },
              { label: t("analysis.economic_pipe.velocity"), kind: "velocity", value: r.values?.velocity?.value ?? null, digits: 2 },
              { label: t("analysis.economic_pipe.total_cost"), kind: "number", value: r.values?.total_cost?.value ?? null, digits: 0 },
            ]} />
            <Card title={t("analysis.economic_pipe.chart")}>
              <XYChart title={t("analysis.economic_pipe.chart")} xLabel={t("analysis.economic_pipe.nps_axis")} yLabel={t("analysis.economic_pipe.cost_axis")}
                lines={[
                  { id: "total", name: t("analysis.economic_pipe.total_cost"), color: "var(--opd-series-1)", points: money("total_cost") },
                  { id: "energy", name: t("analysis.economic_pipe.energy_cost"), color: "var(--opd-series-2)", dashed: true, points: money("energy_cost") },
                  { id: "capital", name: t("analysis.economic_pipe.capital_cost"), color: "var(--opd-series-3)", dashed: true, points: money("capital_cost") },
                ]} />
            </Card>
            <Card title={t("analysis.economic_pipe.table")}>
              <Table rows={rows} columns={[{ key: "nps", label: t("analysis.economic_pipe.nps"), digits: 2 },
                { key: "velocity", label: t("analysis.economic_pipe.velocity"), kind: "velocity", digits: 2 },
                { key: "pressure_drop", label: t("analysis.network.pressure_drop"), kind: "pressure_difference" },
                { key: "energy_cost", label: t("analysis.economic_pipe.energy_cost"), digits: 0 },
                { key: "capital_cost", label: t("analysis.economic_pipe.capital_cost"), digits: 0 },
                { key: "total_cost", label: t("analysis.economic_pipe.total_cost"), digits: 0 }]} />
            </Card>
            <p className="text-xs text-subtle">{t("analysis.economic_pipe.note", { factor: formatNumber(r.values?.annual_factor?.value ?? 0, i18n.resolvedLanguage, 4) })}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
