import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { XYChart } from "./charts";
import { Grid, useShow } from "./CostTools";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

/** Operation entered in kg/h and ppm, as water pinch tables are usually written. */
type Row = { name: string; load: number; inlet: number; outlet: number };
/** Fixed source or sink of water, in t/h and ppm. */
type Flow = { flow: number; ppm: number };
const PPM = 1e-6, HOUR = 3600, T_H = 1000 / 3600;
/** Wang and Smith's first example, as a start. */
const EXAMPLE: Row[] = [{ name: "1", load: 2, inlet: 0, outlet: 100 }, { name: "2", load: 5, inlet: 50, outlet: 100 },
  { name: "3", load: 30, inlet: 50, outlet: 800 }, { name: "4", load: 4, inlet: 400, outlet: 800 }];
const CASES = ["without_reuse", "direct_reuse", "regeneration_reuse"] as const;
const REMOVE = "text-muted disabled:opacity-40";

/** The sources or the sinks: a flow and a concentration on each row. */
function Flows({ kind, rows, onChange }: { kind: "source" | "sink"; rows: Flow[]; onChange: (rows: Flow[]) => void }) {
  const { t } = useTranslation();
  const name = (key: string) => t(`analysis.water_pinch.${key}`);
  const edit = (k: number, part: Partial<Flow>) => onChange(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  return (
    <>
      <h2 className="text-sm font-semibold">{name(`${kind}s`)}</h2>
      {!!rows.length && (
        <div className="grid grid-cols-[3rem_1fr_1fr_1.5rem] gap-1 text-xs text-muted">
          <span /><span>{name("flow")}</span><span>{name(kind === "source" ? "concentration" : "limit")}</span><span />
          {rows.map((r, k) => (
            <div key={k} className="contents">
              <span className="self-center">{k + 1}</span>
              <NumberCell label={`${name(kind)} ${k + 1} ${name("flow")}`} value={r.flow} onCommit={(v) => edit(k, { flow: v ?? 0 })} />
              <NumberCell label={`${name(kind)} ${k + 1} ppm`} value={r.ppm} onCommit={(v) => edit(k, { ppm: v ?? 0 })} />
              <button type="button" aria-label={`${name("remove")} ${name(kind)} ${k + 1}`} className={REMOVE}
                onClick={() => onChange(rows.filter((_, j) => j !== k))}>×</button>
            </div>
          ))}
        </div>
      )}
      <Button type="button" variant="secondary" className="self-start" onClick={() => onChange([...rows, { flow: 10, ppm: 100 }])}>{name(`add_${kind}`)}</Button>
    </>
  );
}

/** Fresh water targets of water-using operations, sources and sinks, with reuse and regeneration (T256). */
export function WaterPinch() {
  const { t } = useTranslation();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("water_pinch");
  const [rows, setRows] = useState<Row[]>(EXAMPLE);
  const [sources, setSources] = useState<Flow[]>([]);
  const [sinks, setSinks] = useState<Flow[]>([]);
  const [fresh, setFresh] = useState(0);
  const [regeneration, setRegeneration] = useState<number | null>(null);
  /** The inputs of the shown answer, for the operations' place against its pinch. */
  const [asked, setAsked] = useState<Row[]>(EXAMPLE);
  const name = (key: string) => t(`analysis.water_pinch.${key}`);
  const edit = (k: number, part: Partial<Row>) => setRows(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  const cell = "h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  const number = (k: number, key: "load" | "inlet" | "outlet") => (
    <NumberCell label={`${rows[k].name} ${name(key)}`} value={rows[k][key]} onCommit={(v) => edit(k, { [key]: v ?? 0 })} />
  );
  const blocked = rows.some((r) => r.load <= 0 || r.outlet <= r.inlet) ? name("limits")
    : regeneration === null && [...rows.map((r) => r.inlet), ...sinks.map((s) => s.ppm)].some((limit) => limit < fresh) ? name("fresh_dirty") : undefined;
  const flows = (list: Flow[]) => list.map((f) => ({ flow: f.flow * T_H, concentration: f.ppm * PPM }));
  const tonnes = (v: number | undefined) => show("number", v === undefined ? undefined : v / T_H, 2);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => {
        setAsked(rows);
        void run(null, { fresh_concentration: fresh * PPM, ...(regeneration === null ? {} : { regeneration_concentration: regeneration * PPM }),
          operations: rows.map((r) => ({ load: r.load / HOUR, inlet_max: r.inlet * PPM, outlet_max: r.outlet * PPM })),
          sources: flows(sources), sinks: flows(sinks) });
      }}
      inputs={<>
        <div className="grid grid-cols-[3rem_1fr_1fr_1fr_1.5rem] gap-1 text-xs text-muted">
          <span>{name("operation")}</span><span>{name("load")}</span><span>{name("inlet")}</span><span>{name("outlet")}</span><span />
          {rows.map((r, k) => (
            <div key={k} className="contents">
              <input aria-label={`${name("operation")} ${k + 1}`} className={cell} value={r.name} onChange={(e) => edit(k, { name: e.target.value })} />
              {number(k, "load")}{number(k, "inlet")}{number(k, "outlet")}
              <button type="button" aria-label={`${name("remove")} ${r.name}`} className={REMOVE} disabled={rows.length + sources.length + sinks.length < 2}
                onClick={() => setRows(rows.filter((_, j) => j !== k))}>×</button>
            </div>
          ))}
        </div>
        <Button type="button" variant="secondary" className="self-start"
          onClick={() => setRows([...rows, { name: String(rows.length + 1), load: 1, inlet: 0, outlet: 100 }])}>{name("add")}</Button>
        <Flows kind="source" rows={sources} onChange={setSources} />
        <Flows kind="sink" rows={sinks} onChange={setSinks} />
        <QuantityField label={name("fresh")} name="number" value={fresh} onCommit={(v) => v !== null && v >= 0 && setFresh(v)} />
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={regeneration !== null} onChange={(e) => setRegeneration(e.target.checked ? 10 : null)} />{name("regeneration")}
        </label>
        {regeneration !== null && <QuantityField label={name("regeneration_outlet")} name="number" value={regeneration} onCommit={(v) => v !== null && v >= 0 && setRegeneration(v)} />}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const direct = result.direct_reuse, regenerated = result.regeneration_reuse, before = result.without_reuse;
        const pinch = direct?.pinch_concentration ?? null;
        const curve = (result.composite_curve ?? []).map((p) => [p.net_load * HOUR, p.concentration / PPM] as [number, number]);
        const start = (result.composite_curve ?? []).filter((p) => p.concentration >= fresh * PPM);
        const last = start[start.length - 1];
        const region = (r: Row) => (pinch === null ? "–" : name(`regions.${r.outlet * PPM <= pinch * (1 + 1e-9) ? "below" : r.inlet * PPM >= pinch * (1 - 1e-9) ? "above" : "across"}`));
        // The supply line carries the whole load at the flow of the target, or stops at the highest concentration.
        const top = direct && direct.fresh_water > 0 && last ? Math.min(direct.fresh_water * (last.concentration - start[0].concentration), Math.max(...start.map((p) => p.net_load))) : 0;
        return (
          <>
            <KeyFigures items={[
              ...(direct ? [{ label: name("fresh_water"), kind: "number", value: direct.fresh_water / T_H, digits: 2 }] : []),
              ...(regenerated ? [{ label: name("fresh_regeneration"), kind: "number", value: regenerated.fresh_water / T_H, digits: 2 }] : []),
              ...(before ? [{ label: name("no_reuse"), kind: "number", value: before.fresh_water / T_H, digits: 2 }] : []),
              ...(pinch !== null ? [{ label: name("pinch"), kind: "number", value: pinch / PPM, digits: 0 }] : []),
              ...(direct && before && before.fresh_water > 0 ? [{ label: name("saving"), kind: "fraction", value: 1 - direct.fresh_water / before.fresh_water, digits: 3 }] : [])]} />
            <Card title={name("chart")}>
              <XYChart title={name("chart")} xLabel={name("cumulative")} yLabel={name("concentration")} lines={[
                { id: "curve", name: name("curve"), color: "var(--opd-series-1)", points: curve },
                ...(direct && top > 0 ? [{ id: "supply", name: name("supply"), color: "var(--opd-series-2)", dashed: true,
                  points: [[0, start[0].concentration / PPM], [top * HOUR, (start[0].concentration + top / direct.fresh_water) / PPM]] as [number, number][] }] : [])]} />
            </Card>
            <Card title={name("targets")}>
              <Grid headers={[name("case"), name("fresh_water"), name("wastewater"), name("regenerated")]}
                rows={CASES.flatMap((id) => {
                  const target = result[id];
                  return target ? [{ key: id, cells: [name(`cases.${id}`), tonnes(target.fresh_water), tonnes(target.wastewater),
                    "regenerated_water" in target && id === "regeneration_reuse" ? tonnes(target.regenerated_water as number) : "–"] }] : [];
                })} />
            </Card>
            {!!asked.length && <Card title={name("operations")}>
              <Grid headers={[name("operation"), name("region"), name("limiting_flow")]}
                rows={asked.map((r, k) => ({ key: String(k), cells: [r.name, region(r), show("number", r.load / (r.outlet - r.inlet) / PPM / 1000, 2)] }))} />
            </Card>}
          </>
        );
      }}
    </ToolLayout>
  );
}
