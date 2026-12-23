import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { XYChart } from "./charts";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

const DAY = 86400;

/** Activity decay of a catalyst, conversion over time and the best replacement cycle (T223, T229). */
export function CatalystLife() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("catalyst_life");
  const [order, setOrder] = useState(1);
  const [rate, setRate] = useState(0.002);
  const [damkohler, setDamkohler] = useState(3);
  const [minimum, setMinimum] = useState<number | null>(0.9);
  const [economics, setEconomics] = useState(true);
  const [money, setMoney] = useState({ feed_rate: 10, value: 0.05, catalyst_cost: 200000, shutdown_cost: 50000, shutdown_time: 5 });
  const name = (key: string) => t(`analysis.catalyst_life.${key}`);
  const field = (key: keyof typeof money, kind: string) => (
    <QuantityField key={key} label={name(key)} name={kind} value={money[key]} onCommit={(v) => v !== null && setMoney({ ...money, [key]: v })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run(null, { decay: { order, rate: rate / DAY }, damkohler, ...(minimum ? { minimum_conversion: minimum } : {}),
        ...(economics ? { economics: { ...money, shutdown_time: money.shutdown_time * DAY } } : {}) })}
      inputs={<>
        <QuantityField label={name("order")} name="number" value={order} onCommit={(v) => v !== null && v >= 0 && setOrder(v)} />
        <QuantityField label={name("rate")} name="number" value={rate} onCommit={(v) => v !== null && v > 0 && setRate(v)} />
        <QuantityField label={name("damkohler")} name="number" value={damkohler} onCommit={(v) => v !== null && v > 0 && setDamkohler(v)} />
        <QuantityField label={name("minimum")} name="fraction" value={minimum ?? undefined} onCommit={setMinimum} />
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={economics} onChange={(e) => setEconomics(e.target.checked)} />
          {name("economics")}
        </label>
        {economics && <>
          {field("feed_rate", "mass_flow")}{field("value", "number")}{field("catalyst_cost", "number")}{field("shutdown_cost", "number")}{field("shutdown_time", "number")}
        </>}
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const v = result.values!, c = result.catalyst!;
        const days = (key: string) => (v[key] ? v[key].value! / DAY : null);
        return (
          <>
            <KeyFigures items={[
              { label: name("fresh_conversion"), kind: "fraction", value: v.fresh_conversion.value, digits: 3 },
              ...(v.life_to_minimum ? [{ label: name("life_to_minimum"), kind: "number", value: days("life_to_minimum"), digits: 0 }] : []),
              ...(v.economic_cycle ? [{ label: name("economic_cycle"), kind: "number", value: days("economic_cycle"), digits: 0 },
                { label: name("gain_rate"), kind: "number", value: v.gain_rate.value! * DAY, digits: 0 }] : []),
              ...(v.cycle_mean_conversion ? [{ label: name("cycle_mean_conversion"), kind: "fraction", value: v.cycle_mean_conversion.value, digits: 3 }] : [])]} />
            <Card title={name("chart")}>
              <XYChart title={name("chart")} xLabel={name("days")} yLabel={name("share")} yRange={[0, 1]} lines={[
                { id: "activity", name: name("activity"), color: "var(--opd-series-1)", points: c.time.map((s, k) => [s / DAY, c.activity[k]]) },
                { id: "conversion", name: name("conversion"), color: "var(--opd-series-2)", points: c.time.map((s, k) => [s / DAY, c.conversion[k]]) }]} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
