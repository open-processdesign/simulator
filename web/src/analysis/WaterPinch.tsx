import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import { XYChart } from "./charts";
import { Grid, useShow } from "./CostTools";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

/** Operation entered in kg/h and ppm, as water pinch tables are usually written. */
type Row = { name: string; load: number; inlet: number; outlet: number };
const PPM = 1e-6, HOUR = 3600;
/** Wang and Smith's first example, as a start. */
const EXAMPLE: Row[] = [{ name: "1", load: 2, inlet: 0, outlet: 100 }, { name: "2", load: 5, inlet: 50, outlet: 100 },
  { name: "3", load: 30, inlet: 50, outlet: 800 }, { name: "4", load: 4, inlet: 400, outlet: 800 }];

/** Fresh water target and pinch of fixed-load water-using operations (T256). */
export function WaterPinch() {
  const { t } = useTranslation();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("water_pinch");
  const [rows, setRows] = useState<Row[]>(EXAMPLE);
  const [fresh, setFresh] = useState(0);
  const name = (key: string) => t(`analysis.water_pinch.${key}`);
  const edit = (k: number, part: Partial<Row>) => setRows(rows.map((r, j) => (j === k ? { ...r, ...part } : r)));
  const cell = "h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  const number = (k: number, key: "load" | "inlet" | "outlet") => (
    <input aria-label={`${rows[k].name} ${name(key)}`} inputMode="decimal" className={cell} value={String(rows[k][key])}
      onChange={(e) => edit(k, { [key]: Number(e.target.value) || 0 })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run(null, { fresh_concentration: fresh * PPM,
        operations: rows.map((r) => ({ name: r.name, load: r.load / HOUR, inlet_max: r.inlet * PPM, outlet_max: r.outlet * PPM })) })}
      inputs={<>
        <div className="grid grid-cols-[3rem_1fr_1fr_1fr_1.5rem] gap-1 text-xs text-muted">
          <span>{name("operation")}</span><span>{name("load")}</span><span>{name("inlet")}</span><span>{name("outlet")}</span><span />
          {rows.map((r, k) => (
            <div key={k} className="contents">
              <input aria-label={`${name("operation")} ${k + 1}`} className={cell} value={r.name} onChange={(e) => edit(k, { name: e.target.value })} />
              {number(k, "load")}{number(k, "inlet")}{number(k, "outlet")}
              <button type="button" aria-label={`${name("remove")} ${r.name}`} className="text-muted" disabled={rows.length < 2}
                onClick={() => setRows(rows.filter((_, j) => j !== k))}>×</button>
            </div>
          ))}
        </div>
        <Button type="button" variant="secondary" className="self-start"
          onClick={() => setRows([...rows, { name: String(rows.length + 1), load: 1, inlet: 0, outlet: 100 }])}>{name("add")}</Button>
        <QuantityField label={name("fresh")} name="number" value={fresh} onCommit={(v) => v !== null && v >= 0 && setFresh(v)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const v = result.values!, w = result.water_pinch!;
        const toLine = (points: { concentration: number; load: number }[]) => points.map((p) => [p.load * HOUR, p.concentration / PPM] as [number, number]);
        return (
          <>
            <KeyFigures items={[
              { label: name("fresh_water"), kind: "number", value: v.fresh_water.value * HOUR / 1000, digits: 2 },
              { label: name("no_reuse"), kind: "number", value: v.no_reuse.value * HOUR / 1000, digits: 2 },
              { label: name("pinch"), kind: "number", value: v.pinch.value / PPM, digits: 0 },
              { label: name("saving"), kind: "fraction", value: v.saving.value, digits: 3 }]} />
            <Card title={name("chart")}>
              <XYChart title={name("chart")} xLabel={name("cumulative")} yLabel={name("concentration")} lines={[
                { id: "curve", name: name("curve"), color: "var(--opd-series-1)", points: toLine(w.curve) },
                { id: "supply", name: name("supply"), color: "var(--opd-series-2)", dashed: true, points: toLine(w.supply) }]} />
            </Card>
            <Card title={name("operations")}>
              <Grid headers={[name("operation"), name("limiting_flow"), name("region")]}
                rows={w.operations.map((o) => ({ key: o.name, cells: [o.name, show("number", o.limiting_flow * HOUR / 1000, 2), name(`regions.${o.region}`)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
