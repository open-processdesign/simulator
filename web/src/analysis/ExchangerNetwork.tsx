import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { NetworkMatch } from "@/engine/bootstrap";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { networkOrder } from "./networkGrid";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

/** Stream entered in °C and kW/K, as pinch tables are usually written. */
type Row = { name: string; side: "hot" | "cold"; supply: number; target: number; flow: number };
type Side = { id: string; side: "hot" | "cold" };
/** Linnhoff and Hindmarsh's four-stream problem, as a start. */
const EXAMPLE: Row[] = [{ name: "H1", side: "hot", supply: 170, target: 60, flow: 3 }, { name: "H2", side: "hot", supply: 150, target: 30, flow: 1.5 },
  { name: "C1", side: "cold", supply: 20, target: 135, flow: 2 }, { name: "C2", side: "cold", supply: 80, target: 140, flow: 4 }];
const ZERO = 273.15;
const FIELDS = ["supply", "target", "flow"] as const;

/** Grid diagram: hot streams run to the right, cold streams to the left, an exchanger joins two of them. */
function Diagram({ matches, title }: { matches: NetworkMatch[]; title: string }) {
  const { t } = useTranslation();
  const show = useShow();
  const streams: Side[] = (["hot", "cold"] as const).flatMap((side) => [...new Set(matches.flatMap((m) => (m[side] === null ? [] : [m[side]])))].sort().map((id) => ({ id, side })));
  const order = networkOrder(matches);
  const STEP = 74, LEFT = 120, ROW = 46, TOP = 34;
  const W = LEFT + order.length * STEP + 96, H = TOP + streams.length * ROW + 20;
  const yOf = (id: string, side: "hot" | "cold") => TOP + streams.findIndex((s) => s.id === id && s.side === side) * ROW;
  const color = { hot: "var(--opd-series-8)", cold: "var(--opd-series-1)" };
  const end = (id: string, side: "hot" | "cold", hottest: boolean) => {
    const own = matches.filter((m) => m[side] === id), values = own.flatMap((m) => (side === "hot" ? [m.hot_in, m.hot_out] : [m.cold_in, m.cold_out]));
    return show("temperature", hottest ? Math.max(...values) : Math.min(...values), 1);
  };
  return (
    <div className="overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} style={{ minWidth: W * 0.7, maxWidth: W * 1.3 }} className="w-full" role="img" aria-label={title}>
        {streams.map(({ id, side }) => {
          const y = yOf(id, side), x0 = LEFT - 26, x1 = W - 70, right = side === "hot";
          return (
            <g key={side + id}>
              <line x1={x0} x2={x1} y1={y} y2={y} stroke={color[side]} strokeWidth={2} />
              <path d={right ? `M${x1} ${y - 5}l9 5l-9 5z` : `M${x0} ${y - 5}l-9 5l9 5z`} fill={color[side]} />
              <text x={4} y={y} dy="0.32em" fontSize={11} fill="var(--opd-text)">{id}</text>
              <text x={x0 + 2} y={y - 7} fontSize={10} fontFamily="var(--opd-font-num)" fill="var(--opd-text-muted)">{end(id, side, true)}</text>
              <text x={x1 + 14} y={y} dy="0.32em" fontSize={10} fontFamily="var(--opd-font-num)" fill="var(--opd-text-muted)">{end(id, side, false)}</text>
            </g>
          );
        })}
        {order.map((k, n) => {
          const m = matches[k], x = LEFT + 40 + n * STEP;
          const previous = n > 0 ? matches[order[n - 1]] : null;
          const ys = [m.hot === null ? null : yOf(m.hot, "hot"), m.cold === null ? null : yOf(m.cold, "cold")].filter((v): v is number => v !== null);
          const letter = m.hot === null ? t("analysis.exchanger_network.heater_letter") : m.cold === null ? t("analysis.exchanger_network.cooler_letter") : String(n + 1);
          const fill = m.hot === null ? color.hot : m.cold === null ? color.cold : "var(--opd-surface)";
          return (
            <g key={k}>
              {previous && previous.region !== m.region && <line x1={x - STEP / 2} x2={x - STEP / 2} y1={10} y2={H - 14} stroke="var(--opd-text-subtle)" strokeDasharray="4 4" />}
              {ys.length === 2 && <line x1={x} x2={x} y1={ys[0]} y2={ys[1]} stroke="var(--opd-text)" strokeWidth={1.5} />}
              {ys.map((y) => (
                <g key={y}>
                  <circle cx={x} cy={y} r={10} fill={fill} stroke="var(--opd-text)" strokeWidth={1.5} />
                  <text x={x} y={y} dy="0.34em" textAnchor="middle" fontSize={10} fill={ys.length === 2 ? "var(--opd-text)" : "var(--opd-surface)"}>{letter}</text>
                </g>
              ))}
              <text x={x} y={Math.max(...ys) + 22} textAnchor="middle" fontSize={10} fontFamily="var(--opd-font-num)" fill="var(--opd-text-muted)"
                stroke="var(--opd-surface)" strokeWidth={3} paintOrder="stroke">{show("power", m.duty, 1)}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/** Exchangers that recover the most heat, from the pinch targets (T253). */
export function ExchangerNetwork() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("exchanger_network");
  const [source, setSource] = useState<"flowsheet" | "table">("table");
  const [approach, setApproach] = useState(10);
  const [rows, setRows] = useState<Row[]>(EXAMPLE);
  const name = (key: string) => t(`analysis.exchanger_network.${key}`);
  const edit = (k: number, part: Partial<Row>) => setRows(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  const cell = "h-7 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";
  const wrong = source === "table" && (new Set(rows.map((r) => r.name)).size < rows.length
    || rows.some((r) => !r.name || r.flow <= 0 || (r.side === "hot" ? r.target >= r.supply : r.target <= r.supply))) ? name("wrong") : undefined;
  const power = `[${units.unit("power")}]`, warm = `[${units.unit("temperature")}]`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={source === "flowsheet" ? blocked : wrong}
      onRun={() => void run(source === "flowsheet" ? document : null, { approach, ...(source === "flowsheet" ? {} : { streams: rows.map((r) => ({ id: r.name, side: r.side,
        supply_temperature: r.supply + ZERO, target_temperature: r.target + ZERO, heat_capacity_flow: r.flow * 1000 })) }) })}
      inputs={<>
        <Choice label={name("source")} value={source} onChange={(v) => setSource(v as "table")}
          options={["table", "flowsheet"].map((value) => ({ value, label: name(`sources.${value}`) }))} />
        {source === "table" && <>
          <div className="grid grid-cols-[2.75rem_4.75rem_1fr_1fr_1fr_1rem] gap-1 text-xs text-muted">
            <span>{name("stream")}</span><span>{name("side")}</span>{FIELDS.map((f) => <span key={f}>{name(f)}</span>)}<span />
            {rows.map((r, k) => (
              <div key={k} className="contents">
                <input aria-label={`${name("stream")} ${k + 1}`} className={cell} value={r.name} onChange={(e) => edit(k, { name: e.target.value })} />
                <select aria-label={`${r.name} ${name("side")}`} className={cell} value={r.side} onChange={(e) => edit(k, { side: e.target.value as "hot" })}>
                  <option value="hot">{name("hot")}</option><option value="cold">{name("cold")}</option>
                </select>
                {FIELDS.map((f) => <NumberCell key={f} label={`${r.name} ${name(f)}`} value={r[f]} onCommit={(v) => edit(k, { [f]: v ?? 0 })} />)}
                <button type="button" aria-label={`${name("remove")} ${r.name}`} className="text-muted disabled:opacity-40" disabled={rows.length < 2}
                  onClick={() => setRows(rows.filter((_, j) => j !== k))}>×</button>
              </div>
            ))}
          </div>
          <Button type="button" variant="secondary" className="self-start" onClick={() => setRows([...rows, { name: `S${rows.length + 1}`, side: "hot", supply: 120, target: 40, flow: 1 }])}>{name("add")}</Button>
        </>}
        <QuantityField label={name("approach")} name="temperature_difference" value={approach} onCommit={(v) => v !== null && v > 0 && setApproach(v)} />
        <p className="text-xs text-subtle">{name(source === "table" ? "help" : "help_flowsheet")}</p>
      </>}>
      {(result) => {
        const matches = result.matches ?? [], order = networkOrder(matches);
        const recovered = matches.filter((m) => m.hot !== null && m.cold !== null).reduce((sum, m) => sum + m.duty, 0);
        const share = (v: number | null) => (v === null || v > 1 - 1e-9 ? "" : ` (${show("number", 100 * v, 0)} %)`);
        const span = (from: number, to: number) => `${show("temperature", from, 1)} → ${show("temperature", to, 1)}`;
        return (
          <>
            <KeyFigures items={[
              { label: name("heating"), kind: "power", value: result.targets!.heating }, { label: name("cooling"), kind: "power", value: result.targets!.cooling },
              { label: name("recovered"), kind: "power", value: recovered }, { label: name("units"), kind: "number", value: result.units ?? null, digits: 0 },
              ...result.targets!.pinches.map((p) => ({ label: name("pinch"), kind: "temperature", value: (p.hot + p.cold) / 2 }))]} />
            {!!matches.length && <>
              <Card title={name("chart")}>
                <Diagram matches={matches} title={name("chart")} />
                <p className="text-xs text-subtle">{name("reading")}</p>
              </Card>
              <Card title={name("exchangers")}>
                <Grid headers={["#", name("hot_stream"), name("cold_stream"), `${name("duty")} ${power}`, `${name("hot_side")} ${warm}`, `${name("cold_side")} ${warm}`]}
                  rows={order.map((k, n) => {
                    const m = matches[k];
                    return { key: String(k), cells: [n + 1, m.hot === null ? name("heater") : m.hot + share(m.hot_fraction), m.cold === null ? name("cooler") : m.cold + share(m.cold_fraction),
                      show("power", m.duty), m.hot === null ? "–" : span(m.hot_in, m.hot_out), m.cold === null ? "–" : span(m.cold_in, m.cold_out)] };
                  })} />
              </Card>
            </>}
          </>
        );
      }}
    </ToolLayout>
  );
}
