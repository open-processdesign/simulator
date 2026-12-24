import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { useSolvedStream } from "./SafetyTools";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

type Tables = Required<Pick<AnalysisResult, "schedules" | "sizes" | "surfaces" | "fittings" | "methods">>;
type Fitting = { key: string; count: number };
const ENTERED = "__entered__";

/** Pipe data of the engine (T302, T303): schedules, sizes of one schedule, surfaces and fittings. */
function usePipeTables(schedule: string) {
  const { client, status } = useEngine();
  const [tables, setTables] = useState<Tables | null>(null);
  useEffect(() => {
    if (!client || status.state !== "ready") return;
    let live = true;
    void client.calculate("piping", {}, { type: "tables", schedule }).then((r) => {
      if (live && r.ok) setTables(r as unknown as Tables);
    });
    return () => { live = false; };
  }, [client, status.state, schedule]);
  return tables;
}

/** Pressure drop of a line for a solved stream: straight pipe, fittings and height (T204, T206). */
export function PipeLine() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("piping");
  const { stream, solved, blocked, picker } = useSolvedStream();
  const [sizing, setSizing] = useState("schedule");
  const [schedule, setSchedule] = useState("40");
  const [nps, setNps] = useState("2");
  const [group, setGroup] = useState("Seamless steel tubes");
  const [surface, setSurface] = useState("New and unused");
  const [choice, setChoice] = useState({ entrance: "yes", exit: "no", method: "Beggs-Brill" });
  const [f, setF] = useState<Record<string, number | undefined>>({ length: 100, rise: 0, diameter: 0.05, roughness: 4.6e-5 });
  const [fittings, setFittings] = useState<Fitting[]>([]);
  const tables = usePipeTables(schedule);
  const groups = tables ? [...new Set(tables.surfaces.map((s) => s.group))] : [];
  const surfaces = tables ? tables.surfaces.filter((s) => s.group === group) : [];
  const fittingOptions = (tables?.fittings ?? []).map((x) => ({ value: `${x.method}|${x.name}`, label: `${x.name} (${x.method})` }));
  const lang = i18n.resolvedLanguage;

  const field = (key: string, kind: string, label = t(`analysis.pipeline.${key}`)) => (
    <QuantityField key={key} label={label} name={kind} value={f[key]} onCommit={(v) => setF({ ...f, [key]: v ?? undefined })} />
  );
  const yesNo = (key: "entrance" | "exit") => (
    <Choice label={t(`analysis.pipeline.${key}`)} value={choice[key]} onChange={(v) => setChoice({ ...choice, [key]: v })}
      options={["yes", "no"].map((v) => ({ value: v, label: t(`analysis.pipeline.${v}`) }))} />
  );
  const request = () => ({
    type: "line", stream, length: f.length, rise: f.rise ?? 0,
    ...(sizing === "schedule" ? { nps: Number(nps), schedule } : { diameter: f.diameter }),
    ...(group === ENTERED ? { roughness: f.roughness } : { surface: { group, surface } }),
    fittings: fittings.filter((x) => x.count > 0).map((x) => {
      const [method, ...name] = x.key.split("|");
      return { method, name: name.join("|"), count: x.count };
    }),
    entrance: choice.entrance === "yes", exit: choice.exit === "yes", method: choice.method,
  });

  return (
    <ToolLayout outcome={outcome} ready={ready && !!tables} blocked={blocked} onRun={() => void run(solved, request())}
      inputs={<>
        {picker}
        {field("length", "length")}
        <Choice label={t("analysis.pipeline.sizing")} value={sizing} onChange={setSizing}
          options={["schedule", "diameter"].map((v) => ({ value: v, label: t(`analysis.pipeline.sizing_${v}`) }))} />
        {sizing === "schedule" ? <>
          <Choice label={t("analysis.pipeline.schedule")} value={schedule} onChange={setSchedule}
            options={(tables?.schedules ?? [schedule]).map((v) => ({ value: v, label: v }))} />
          <Choice label={t("analysis.pipeline.nps")} value={nps} onChange={setNps}
            options={(tables?.sizes ?? []).map((s) => ({ value: String(s.nps),
              label: `${s.nps} in · ${formatNumber(units.toDisplay("diameter", s.inner), lang, units.digits("diameter"))} ${units.unit("diameter")}` }))} />
        </> : field("diameter", "diameter")}
        <Choice label={t("analysis.pipeline.surface_group")} value={group}
          onChange={(v) => { setGroup(v); setSurface(tables?.surfaces.find((s) => s.group === v)?.surface ?? ""); }}
          options={[...groups.map((g) => ({ value: g, label: g })), { value: ENTERED, label: t("analysis.pipeline.entered") }]} />
        {group === ENTERED ? field("roughness", "roughness")
          : <Choice label={t("analysis.pipeline.surface")} value={surface} onChange={setSurface}
            options={surfaces.map((s) => ({ value: s.surface, label: s.surface }))} />}
        {field("rise", "length")}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.pipeline.rise_help")}</p>
        {yesNo("entrance")}
        {yesNo("exit")}
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          <legend className="text-sm font-medium">{t("analysis.pipeline.fittings")}</legend>
          {fittings.map((x, k) => (
            <div key={k} className="flex flex-col gap-1">
              <Choice label={t("analysis.pipeline.fitting", { n: k + 1 })} value={x.key} options={fittingOptions}
                onChange={(v) => setFittings(fittings.map((y, j) => (j === k ? { ...y, key: v } : y)))} />
              <div className="flex items-center justify-between gap-2">
                <QuantityField label={t("analysis.pipeline.count")} name="number" value={x.count}
                  onCommit={(v) => setFittings(fittings.map((y, j) => (j === k ? { ...y, count: Math.max(0, Math.round(v ?? 0)) } : y)))} />
                <Button type="button" variant="ghost" size="sm" onClick={() => setFittings(fittings.filter((_, j) => j !== k))}>
                  {t("analysis.pipeline.remove", { n: k + 1 })}
                </Button>
              </div>
            </div>
          ))}
          <Button type="button" variant="secondary" size="sm" className="self-start" disabled={!fittingOptions.length}
            onClick={() => setFittings([...fittings, { key: fittingOptions[0].value, count: 1 }])}>{t("analysis.pipeline.add_fitting")}</Button>
        </fieldset>
        <Choice label={t("analysis.pipeline.method")} value={choice.method} onChange={(v) => setChoice({ ...choice, method: v })}
          options={(tables?.methods ?? [choice.method]).map((v) => ({ value: v, label: v.replace(/_/g, " ").replace("-", "–") }))} />
        <p className="text-xs text-subtle">{t("analysis.pipeline.help")}</p>
      </>}>
      {(r) => {
        const v = (key: string) => r.values?.[key]?.value ?? null;
        const figure = (key: string, kind: string, digits?: number, value = key) => ({ label: t(`analysis.pipeline.${key}`), kind, value: v(value), digits });
        return (
          <>
            <KeyFigures items={[
              figure("pressure_drop", "pressure_difference"), figure("friction", "pressure_difference"),
              figure("fittings_drop", "pressure_difference", undefined, "fittings"), figure("elevation", "pressure_difference"),
              figure("outlet_pressure", "pressure"), figure("outlet_temperature", "temperature", 1),
              figure("outlet_vapor_fraction", "fraction", 3), figure("diameter", "diameter"),
              figure("velocity_in", "velocity", 2), figure("velocity_max", "velocity", 2),
              figure("erosional_velocity", "velocity", 1), figure("reynolds", "number", 0),
              figure("darcy_factor", "number", 4), figure("fittings_k", "number", 2), figure("roughness", "roughness"),
            ]} />
            {r.regime && <Card title={t("analysis.pipeline.regime")}><p className="text-lg font-medium">{t(`analysis.pipeline.regimes.${r.regime}`, { defaultValue: r.regime })}</p>
              <p className="text-sm text-muted">{t("analysis.pipeline.regime_help")}</p></Card>}
            {!!r.fitting_losses?.length && (
              <Card title={t("analysis.pipeline.fittings")}>
                <table className="w-full text-sm">
                  <thead className="border-b border-border text-xs text-muted">
                    <tr><th className="px-2 py-1.5 text-left font-medium">{t("analysis.pipeline.fitting_name")}</th>
                      <th className="px-2 py-1.5 text-right font-medium">{t("analysis.pipeline.count")}</th>
                      <th className="px-2 py-1.5 text-right font-medium">K</th>
                      <th className="px-2 py-1.5 text-right font-medium">{t("analysis.pipeline.equivalent_length", { unit: units.unit("length") })}</th></tr>
                  </thead>
                  <tbody>{r.fitting_losses.map((x) => (
                    <tr key={`${x.method}${x.name}`} className="border-b border-border last:border-b-0">
                      <td className="px-2 py-1.5">{x.name} ({x.method})</td>
                      <td className="num px-2 py-1.5 text-right">{x.count}</td>
                      <td className="num px-2 py-1.5 text-right">{formatNumber(x.K, lang, 3)}</td>
                      <td className="num px-2 py-1.5 text-right">{x.equivalent_length === null ? "–" : formatNumber(units.toDisplay("length", x.equivalent_length), lang, 2)}</td>
                    </tr>))}</tbody>
                </table>
              </Card>
            )}
            {r.columns && r.columns.position.values.length > 2 && (
              <Card title={t("analysis.pipeline.profile")}>
                <XYChart title={t("analysis.pipeline.profile")} xLabel={t("analysis.pipeline.position", { unit: units.unit("length") })}
                  yLabel={t("analysis.pipeline.pressure_axis", { unit: units.unit("pressure") })}
                  lines={[{ id: "pressure", name: t("analysis.pipeline.outlet_pressure"), color: "var(--opd-series-1)",
                    points: pointsOf(r.columns.position, r.columns.pressure, (x) => units.toDisplay("length", x), (p) => units.toDisplay("pressure", p)) }]} />
              </Card>
            )}
            <p className="text-xs text-subtle">{t("analysis.pipeline.note")}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
