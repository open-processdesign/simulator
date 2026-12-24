import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";

type Entry = { value: number | null; sigma: number | null };

/** Measured flows reconciled with the mass and energy balances, with gross error tests (T292). */
export function Reconcile() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("reconcile");
  const [entries, setEntries] = useState<Record<string, Entry>>({});
  const [share, setShare] = useState(0.02);
  const [energy, setEnergy] = useState(true);
  const results = document.results;
  // A measurement without its own standard deviation takes the default share of its value.
  const deviation = (flow: number) => Math.max(share * Math.abs(flow), 1e-9);
  const given = Object.fromEntries(Object.entries(entries).flatMap(([id, e]) =>
    e.value !== null ? [[id, { value: e.value, sigma: e.sigma !== null && e.sigma > 0 ? e.sigma : deviation(e.value) }]] : []));
  const rounded = (v: number, digits: number) => units.fromDisplay("mass_flow", Number(units.toDisplay("mass_flow", v).toPrecision(digits)));
  const fill = () => results && setEntries(Object.fromEntries(document.streams.flatMap((s) => {
    const flow = results.streams[s.id]?.mass_flow?.value;
    return flow === undefined ? [] : [[s.id, { value: rounded(flow, 7), sigma: rounded(deviation(flow), 3) }]];
  })));
  const set = (id: string, part: Partial<Entry>) => setEntries({ ...entries, [id]: { ...(entries[id] ?? { value: null, sigma: null }), ...part } });
  const flow = `[${units.unit("mass_flow")}]`;
  const shown = (kind: string, v: number | null | undefined) => (v === null || v === undefined ? "–" : show(kind === "stream" ? "mass_flow" : "power", v));
  const unit = (kind: string) => units.unit(kind === "stream" ? "mass_flow" : "power");
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? (Object.keys(given).length ? undefined : t("analysis.reconcile.need_measurements"))}
      onRun={() => void run(document, { measurements: given, energy })}
      inputs={<>
        <div className="flex items-end justify-between gap-2">
          <QuantityField label={t("analysis.reconcile.share")} name="fraction" value={share} onCommit={(v) => v !== null && v > 0 && setShare(v)} />
        </div>
        <Button type="button" variant="secondary" className="self-end" disabled={!results} onClick={fill}>{t("analysis.reconcile.fill")}</Button>
        <h2 className="text-sm font-semibold">{t("analysis.reconcile.measurements")} {flow}</h2>
        {document.streams.map((s) => (
          <div key={s.id} className="grid grid-cols-[3rem_1fr_1fr] items-center gap-2 text-sm text-muted">
            <span>{s.id}</span>
            {(["value", "sigma"] as const).map((key) => {
              const v = entries[s.id]?.[key] ?? null;
              return <NumberCell key={key} label={`${s.id} ${t(`analysis.reconcile.${key}`)}`} value={v === null ? null : units.toDisplay("mass_flow", v)}
                onCommit={(x) => set(s.id, x === null ? { [key]: null } : { [key]: units.fromDisplay("mass_flow", x) })} />;
            })}
          </div>
        ))}
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={energy} onChange={(e) => setEnergy(e.target.checked)} />
          {t("analysis.reconcile.energy")}
        </label>
        <p className="text-xs text-subtle">{t("analysis.reconcile.help")}</p>
      </>}>
      {(result) => {
        const v = result.values!, r = result.reconciliation!;
        return (
          <>
            <KeyFigures items={[
              { label: t("analysis.reconcile.global_test"), kind: "number", value: v.global_test.value, digits: 2 },
              { label: t("analysis.reconcile.degrees_of_freedom"), kind: "number", value: v.degrees_of_freedom.value, digits: 0 },
              { label: t("analysis.reconcile.p_value"), kind: "number", value: v.p_value.value, digits: 3 },
              { label: t("analysis.reconcile.suspects"), kind: "number", value: r.measured.filter((m) => m.suspect).length, digits: 0 }]} />
            <Card title={t("analysis.reconcile.measured_table")}>
              <Grid headers={[t("analysis.reconcile.item"), `${t("analysis.reconcile.measured")} ${flow}`, `${t("analysis.reconcile.reconciled")} ${flow}`, `${t("analysis.reconcile.adjustment")} ${flow}`,
                t("analysis.reconcile.z"), t("analysis.reconcile.status")]}
                rows={r.measured.map((m) => ({ key: m.id, cells: [m.id, shown(m.kind, m.measured.value), shown(m.kind, m.reconciled.value), shown(m.kind, m.adjustment.value),
                  show("number", m.z.value, 2), t(m.suspect ? "analysis.reconcile.suspect" : m.redundant ? "analysis.reconcile.redundant" : "analysis.reconcile.not_redundant")] }))} />
            </Card>
            {!!r.unmeasured.length && <Card title={t("analysis.reconcile.unmeasured_table")}>
              <Grid headers={[t("analysis.reconcile.item"), t("analysis.reconcile.estimate")]}
                rows={r.unmeasured.map((m) => ({ key: m.id, cells: [m.id, m.observable ? `${shown(m.kind, m.estimate.value)} ${unit(m.kind)}` : t("analysis.reconcile.unobservable")] }))} />
            </Card>}
          </>
        );
      }}
    </ToolLayout>
  );
}
