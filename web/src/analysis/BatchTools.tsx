import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { rateUnit } from "@/flowsheet/rateUnit";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { Component } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { BatchExtras, extrasRequest, NO_EXTRAS } from "./BatchExtras";
import { XYChart, type Line } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

interface RateLaw { stoichiometry: Record<string, number>; k0: number; Ea?: number; orders?: Record<string, number>; per?: string }

const color = (k: number) => `var(--opd-series-${(k % 8) + 1})`;
const heading = "mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle";

function Charge({ components, value, onChange }: { components: Component[]; value: Record<string, number>; onChange: (v: Record<string, number>) => void }) {
  const { t } = useTranslation();
  return (
    <>
      <h3 className={heading}>{t("analysis.batch.charge")}</h3>
      {components.map((c) => (
        <QuantityField key={c.id} label={c.name} name="amount" value={value[c.id]} onCommit={(v) => {
          const { [c.id]: _old, ...rest } = value;
          onChange(v === null ? rest : { ...rest, [c.id]: v });
        }} />
      ))}
    </>
  );
}

/** Batch reactor with the rate laws of a reactor on the flowsheet, or its own (T151B). */
export function BatchReactor() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("batch");
  const source = doc.units.find((u) => (u.type === "cstr" || u.type === "pfr") && Array.isArray(u.options?.reactions) && u.options.reactions.length);
  const [laws, setLaws] = useState<RateLaw[]>(() => structuredClone((source?.options?.reactions as RateLaw[] | undefined) ?? [{ stoichiometry: {}, k0: 0.01, Ea: 0, orders: {} }]));
  const [charge, setCharge] = useState<Record<string, number>>(() =>
    Object.fromEntries(Object.entries(laws[0].stoichiometry).filter(([, v]) => v < 0).map(([id, v]) => [id, -100 * v])));
  const [choice, setChoice] = useState({ phase: (source?.options?.phase as string | undefined) ?? "gas", constant: "volume", energy: "isothermal" });
  const [f, setF] = useState<Record<string, number>>({ temperature: source?.specs?.temperature?.value ?? 400, pressure: source?.specs?.pressure?.value ?? 101325, time: source?.type === "pfr" ? 5 : 600, duty: 0, catalyst_mass: 1 });
  const [extras, setExtras] = useState(NO_EXTRAS);
  const field = (key: string, name = key) => (
    <QuantityField key={key} label={t(`analysis.batch.${key}`)} name={name} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
  );
  const select = (key: "phase" | "constant" | "energy", values: string[]) => (
    <Choice label={t(`analysis.batch.${key}`)} value={choice[key]} onChange={(v) => setChoice({ ...choice, [key]: v })}
      options={values.map((v) => ({ value: v, label: t(`analysis.batch.${key}_${v}`) }))} />
  );
  const update = (k: number, patch: Partial<RateLaw>) => setLaws(laws.map((law, i) => (i === k ? { ...law, ...patch } : law)));
  const catalyst = laws.some((law) => law.per === "catalyst_mass");
  const setMap = (k: number, key: "stoichiometry" | "orders", id: string, v: number | null) => {
    const { [id]: _old, ...rest } = laws[k][key] ?? {};
    update(k, { [key]: v ? { ...rest, [id]: v } : rest });
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={doc.components.length ? undefined : t("analysis.need_components", { count: 1 })}
      onRun={() => void run(doc, { type: "reactor", charge, ...choice, temperature: f.temperature, pressure: f.pressure, time: f.time,
        ...(choice.energy === "duty" ? { duty: f.duty } : {}), ...(catalyst ? { catalyst_mass: f.catalyst_mass } : {}), reactions: laws, ...extrasRequest(extras, choice.energy === "duty") })}
      inputs={<>
        {select("phase", ["gas", "liquid"])}
        {choice.phase === "gas" && select("constant", ["volume", "pressure"])}
        {select("energy", ["isothermal", "duty"])}
        {choice.energy === "duty" && field("duty")}
        {field("temperature")}{field("pressure")}{field("time")}
        {catalyst && field("catalyst_mass")}
        <Charge components={doc.components} value={charge} onChange={setCharge} />
        <BatchExtras components={doc.components} value={extras} onChange={setExtras} jacket={choice.energy === "duty"} />
        <p className="text-xs text-subtle">{source ? t("analysis.batch.from_unit", { id: source.id }) : t("flowsheet.rate_hint")}</p>
        {laws.map((law, k) => (
          <fieldset key={k} className="flex flex-col gap-2 border-t border-border pt-2.5">
            <div className="flex items-center justify-between text-xs font-medium text-subtle">
              {t("flowsheet.reaction_n", { n: k + 1 })}
              {laws.length > 1 && <Button type="button" variant="ghost" size="sm" aria-label={t("flowsheet.remove_reaction", { n: k + 1 })}
                onClick={() => setLaws(laws.filter((_, i) => i !== k))}><Trash2 aria-hidden /></Button>}
            </div>
            <table className="text-sm">
              <thead className="text-xs text-muted"><tr>
                <th className="text-left font-medium">{t("analysis.batch.component")}</th><th className="font-medium">ν</th><th className="font-medium">{t("analysis.batch.order")}</th>
              </tr></thead>
              <tbody>{doc.components.map((c) => (
                <tr key={c.id}>
                  <td className="pr-2 text-muted">{c.name}</td>
                  {(["stoichiometry", "orders"] as const).map((key) => (
                    <td key={key} className="py-0.5 pl-1">
                      <input type="number" step="any" value={law[key]?.[c.id] ?? ""} aria-label={key === "orders" ? t("flowsheet.order_of", { name: c.name }) : `ν ${c.name}`}
                        onChange={(e) => setMap(k, key, c.id, Number.isFinite(e.target.valueAsNumber) ? e.target.valueAsNumber : null)}
                        className="num h-7 w-20 rounded-sm border border-border-strong bg-surface px-2 text-right text-text" />
                    </td>
                  ))}
                </tr>
              ))}</tbody>
            </table>
            <QuantityField label={t("flowsheet.k0")} name="rate_constant" suffix={rateUnit(law, law.orders, i18n.resolvedLanguage)} value={law.k0} onCommit={(v) => update(k, { k0: v ?? 0 })} />
            <QuantityField label={t("flowsheet.Ea")} name="activation_energy" value={law.Ea ?? 0} onCommit={(v) => update(k, { Ea: v ?? 0 })} />
          </fieldset>
        ))}
        <Button type="button" variant="secondary" size="sm" className="self-start" onClick={() => setLaws([...laws, { stoichiometry: {}, k0: 0.01, Ea: 0, orders: {} }])}>
          {t("flowsheet.add_reaction")}
        </Button>
      </>}>
      {(result) => <ReactorResult result={result} components={doc.components} />}
    </ToolLayout>
  );
}

function ReactorResult({ result, components }: { result: AnalysisResult; components: Component[] }) {
  const { t } = useTranslation();
  const units = useUnits();
  const c = result.columns!, v = result.values!;
  const time = (s: number) => units.toDisplay("time", s);
  const axis = `${t("analysis.batch.time")} [${units.unit("time")}]`;
  const chart = (kind: string, title: string, lines: Line[]) => (
    <Card title={title}><XYChart title={title} xLabel={axis} yLabel={`${title} [${units.unit(kind)}]`} lines={lines} xRange={[0, time(c.time.values.at(-1)!)]} /></Card>
  );
  const amounts = components.filter((k) => c[`n_${k.id}`]?.values.some((n) => n! > 0));
  const end = (key: string) => c[key].values.at(-1) ?? null;
  const single = (key: "temperature" | "pressure", k: number): Line[] =>
    [{ id: key, name: t(`flowsheet.specs.${key}`), color: color(k), points: pointsOf(c.time, c[key], time, (y) => units.toDisplay(key, y)) }];
  return (
    <>
      <KeyFigures items={[
        ...components.filter((k) => (v[`conversion_${k.id}`]?.value ?? 0) > 1e-9).slice(0, 3)
          .map((k) => ({ label: t("analysis.batch.conversion", { name: k.name }), kind: "fraction", value: v[`conversion_${k.id}`]!.value })),
        { label: t("analysis.batch.final_temperature"), kind: "temperature", value: end("temperature"), digits: 1 },
        { label: t("analysis.batch.final_pressure"), kind: "pressure", value: end("pressure") },
        { label: t("analysis.batch.volume"), kind: "volume", value: end("volume") },
        { label: t("analysis.batch.heat"), kind: "energy", value: end("heat") },
        ...["highest_temperature", "largest_volume", "mass_in", "mass_removed", "mass_error"].filter((key) => v[key]).map((key) => (
          { label: t(`analysis.semibatch.${key}`), kind: { highest_temperature: "temperature", largest_volume: "volume", mass_error: "fraction" }[key] ?? "mass", value: v[key]!.value, ...(key === "mass_error" ? { digits: 9 } : {}) }))]} />
      <div className="grid gap-4 2xl:grid-cols-2">
        {chart("amount", t("analysis.batch.amounts"), amounts.map((k, n) => ({ id: k.id, name: k.name, color: color(n),
          points: pointsOf(c.time, c[`n_${k.id}`], time, (y) => units.toDisplay("amount", y)) })))}
        {chart("temperature", t("flowsheet.specs.temperature"), [...single("temperature", 1), ...(["coolant", "coolant_inlet"] as const).flatMap((key, n) => (c[key]
          ? [{ id: key, name: t(`analysis.semibatch.${key}`), color: color(n + 3), points: pointsOf(c.time, c[key], time, (y) => units.toDisplay("temperature", y)) }] : []))])}
        {c.duty && chart("power", t("analysis.semibatch.duty"), [{ id: "duty", name: t("analysis.semibatch.duty"), color: color(5), points: pointsOf(c.time, c.duty, time, (y) => units.toDisplay("power", y)) }])}
        {v.mass_in && chart("volume", t("analysis.batch.volume"), [{ id: "volume", name: t("analysis.batch.volume"), color: color(6), points: pointsOf(c.time, c.volume, time, (y) => units.toDisplay("volume", y)) }])}
        {chart("pressure", t("flowsheet.specs.pressure"), single("pressure", 2))}
      </div>
    </>
  );
}

/** Simple (Rayleigh) batch distillation (T151B). */
export function BatchDistillation() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("batch");
  const [charge, setCharge] = useState<Record<string, number>>(() => Object.fromEntries(doc.components.slice(0, 2).map((c) => [c.id, 50])));
  const [pressure, setPressure] = useState(101325);
  const [stop, setStop] = useState("distilled");
  const [fraction, setFraction] = useState(0.5);
  const [component, setComponent] = useState(doc.components[0]?.id ?? "");
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={doc.components.length < 2 ? t("analysis.need_components", { count: 2 }) : undefined}
      onRun={() => void run(doc, { type: "distillation", charge, pressure,
        stop: stop === "distilled" ? { distilled: fraction } : { component, still_fraction: fraction } })}
      inputs={<>
        <QuantityField label={t("analysis.batch.pressure")} name="pressure" value={pressure} onCommit={(v) => v && setPressure(v)} />
        <Choice label={t("analysis.batch.stop")} value={stop} onChange={setStop}
          options={["distilled", "still_fraction"].map((v) => ({ value: v, label: t(`analysis.batch.stop_${v}`) }))} />
        {stop === "still_fraction" && <Choice label={t("analysis.batch.component")} value={component} onChange={setComponent}
          options={doc.components.map((c) => ({ value: c.id, label: c.name }))} />}
        <QuantityField label={t(`analysis.batch.${stop}`)} name="fraction" value={fraction} onCommit={(v) => v !== null && setFraction(v)} />
        <Charge components={doc.components} value={charge} onChange={setCharge} />
      </>}>
      {(result) => <DistillationResult result={result} components={doc.components} />}
    </ToolLayout>
  );
}

function DistillationResult({ result, components }: { result: AnalysisResult; components: Component[] }) {
  const { t } = useTranslation();
  const units = useUnits();
  const c = result.columns!, v = result.values!;
  const present = components.filter((k) => c[`x_${k.id}`]?.values[0]! > 0);
  const range: [number, number] = [0, c.distilled.values.at(-1)!];
  const temperature = t("analysis.batch.still_temperature");
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.batch.distillate"), kind: "amount", value: v.distillate!.value },
        { label: t("analysis.batch.residue"), kind: "amount", value: v.residue!.value },
        { label: t("analysis.batch.still_end"), kind: "temperature", value: c.temperature.values.at(-1)!, digits: 1 },
        { label: t("analysis.batch.heat"), kind: "energy", value: v.heat!.value }]} />
      <div className="grid gap-4 2xl:grid-cols-2">
        <Card title={t("analysis.batch.compositions")}>
          <XYChart title={t("analysis.batch.compositions")} xLabel={t("analysis.batch.distilled")} yLabel={t("analysis.batch.mole_fraction")} xRange={range} yRange={[0, 1]}
            lines={present.flatMap((k, n): Line[] => [
              { id: `x_${k.id}`, name: t("analysis.batch.in_still", { name: k.name }), color: color(n), points: pointsOf(c.distilled, c[`x_${k.id}`]) },
              { id: `d_${k.id}`, name: t("analysis.batch.in_distillate", { name: k.name }), color: color(n), dashed: true, points: pointsOf(c.distilled, c[`distillate_${k.id}`]) }])} />
        </Card>
        <Card title={temperature}>
          <XYChart title={temperature} xLabel={t("analysis.batch.distilled")} yLabel={`${temperature} [${units.unit("temperature")}]`} xRange={range}
            lines={[{ id: "temperature", name: temperature, color: color(1), points: pointsOf(c.distilled, c.temperature, undefined, (y) => units.toDisplay("temperature", y)) }]} />
        </Card>
      </div>
    </>
  );
}
