import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const CORRELATIONS = ["HEI2633", "Seider", "Ryans_Croll", "Coker_Worthington"];
const LOAD: Record<string, [kind: string, value: number | null]> = {
  volume: ["volume", 10], pressure: ["pressure", 5000], temperature: ["temperature", 298.15], process_gas: ["mass_flow", 0], speed: ["volumetric_flow", null]};
/** A jet pump with the nozzle, throat, motive flow and both inlet pressures known; it finds the suction flow and outlet pressure. */
const JET: Record<string, [kind: string, value: number]> = {
  d_nozzle: ["diameter", 0.022], d_mixing: ["diameter", 0.045], primary_flow: ["volumetric_flow", 0.01], motive_pressure: ["pressure", 426000],
  suction_pressure: ["pressure", 133600], primary_density: ["density", 998], secondary_density: ["density", 1098]};

/** Air leakage and the load on a vacuum system, pump-down time, and liquid jet pumps (T215). */
export function VacuumTool() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("vacuum");
  const [mode, setMode] = useState<"load" | "liquid_jet">("load");
  const [load, setLoad] = useState(() => Object.fromEntries(Object.entries(LOAD).map(([k, [, v]]) => [k, v])));
  const [jet, setJet] = useState(() => Object.fromEntries(Object.entries(JET).map(([k, [, v]]) => [k, v])));
  const [correlation, setCorrelation] = useState("HEI2633");
  const [saturated, setSaturated] = useState(true);
  const name = (key: string) => t(`analysis.vacuum.${key}`);
  const request = mode === "load"
    ? { type: "load", correlation, saturated, ...Object.fromEntries(Object.entries(load).filter(([, v]) => v !== null)) }
    : { type: "liquid_jet", ...jet };
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={() => void run(null, request)}
      inputs={<>
        <Choice label={name("mode")} value={mode} onChange={(v) => setMode(v as typeof mode)}
          options={(["load", "liquid_jet"] as const).map((value) => ({ value, label: name(`modes.${value}`) }))} />
        {mode === "load" ? <>
          {Object.entries(LOAD).map(([key, [kind]]) => (
            <QuantityField key={key} label={name(key)} name={kind} value={load[key] ?? undefined} onCommit={(v) => setLoad({ ...load, [key]: v })} />
          ))}
          <Choice label={name("correlation")} value={correlation} onChange={setCorrelation}
            options={CORRELATIONS.map((value) => ({ value, label: name(`correlations.${value}`) }))} />
          <label className="flex items-center gap-2 text-sm text-muted">
            <input type="checkbox" checked={saturated} onChange={(e) => setSaturated(e.target.checked)} />
            {name("saturated")}
          </label>
          <p className="text-xs text-subtle">{name("load_help")}</p>
        </> : <>
          {Object.entries(JET).map(([key, [kind]]) => (
            <QuantityField key={key} label={name(key)} name={kind} value={jet[key]} onCommit={(v) => v !== null && setJet({ ...jet, [key]: v })} />
          ))}
          <p className="text-xs text-subtle">{name("jet_help")}</p>
        </>}
      </>}>
      {(result) => {
        const v = result.values!;
        const figure = (key: string, kind: string, digits?: number) => ({ label: name(key), kind, value: v[key]?.value ?? null, digits });
        return mode === "load" || v.total_load ? (
          <>
            <KeyFigures items={[figure("total_load", "mass_flow"), figure("air_leak", "mass_flow"), figure("water_vapour", "mass_flow"),
              figure("suction_volume_flow", "volumetric_flow"), ...(v.pump_down_time ? [figure("pump_down_time", "time", 0)] : []),
              ...(v.lowest_pressure ? [figure("lowest_pressure", "pressure")] : [])]} />
            <section aria-label={name("compare")} className="flex flex-col gap-3 rounded-md border border-border bg-surface p-4">
              <h2 className="text-sm font-semibold">{name("compare")}</h2>
              <KeyFigures items={CORRELATIONS.map((c) => ({ label: name(`correlations.${c}`), kind: "mass_flow", value: v[`leak_${c}`]?.value ?? null }))} />
            </section>
          </>
        ) : (
          <KeyFigures items={[figure("secondary_flow", "volumetric_flow"), figure("discharge_pressure", "pressure"), figure("efficiency", "fraction", 3),
            figure("flow_ratio", "number", 3), figure("area_ratio", "number", 3), figure("head_ratio", "number", 3)]} />
        );
      }}
    </ToolLayout>
  );
}
