import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Grid, useShow } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

/** Sinnott's kerosene–crude exchanger (example 12.2) as a starting point; users enter their own. */
const GEOMETRY: Record<string, [kind: string, value: number | null]> = {
  shell_inner_diameter: ["length", 0.894], tube_outer_diameter: ["diameter", 0.02], tube_inner_diameter: ["diameter", 0.016],
  tube_count: ["number", 918], tube_length: ["length", 4.83], pitch: ["diameter", 0.025], baffle_spacing: ["length", 0.356],
  baffle_cut: ["fraction", 0.25], bundle_clearance: ["diameter", 0.015], shell_baffle_clearance: ["diameter", null],
  tube_baffle_clearance: ["diameter", null], seal_strips: ["number", 0]};
const FLUID: Record<string, [kind: string, value: number]> = {
  mass_flow: ["mass_flow", 5.52], density: ["density", 730], viscosity: ["viscosity", 0.43e-3], heat_capacity: ["number", 2470], conductivity: ["conductivity", 0.13]};
const FACTORS = ["jc", "jl", "jb", "jr", "rl", "rb"];
const AREAS: [string, string][] = [["crossflow_area", "area"], ["window_area", "area"], ["tube_leakage_area", "area"], ["shell_leakage_area", "area"],
  ["bypass_area", "area"], ["crossflow_rows", "number"], ["window_rows", "number"], ["baffles", "number"]];
const DROPS = ["crossflow_drop", "window_drop", "end_drop"];

/** Bell–Delaware shell side with leakage and bypass from the geometry, and tube vibration checks (T208). */
export function ShellTube() {
  const { t } = useTranslation();
  const show = useShow();
  const { outcome, run, ready } = useCalculation("shell_tube");
  const [geometry, setGeometry] = useState(() => Object.fromEntries(Object.entries(GEOMETRY).map(([k, [, v]]) => [k, v])));
  const [layout, setLayout] = useState("triangular");
  const [fluid, setFluid] = useState(() => Object.fromEntries(Object.entries(FLUID).map(([k, [, v]]) => [k, v])));
  const [tubeDensity, setTubeDensity] = useState(1000);
  const [damping, setDamping] = useState(0.01);
  const [material, setMaterial] = useState("CS");
  const given = Object.fromEntries(Object.entries(geometry).filter(([, v]) => v !== null));
  const name = (key: string) => t(`analysis.shell_tube.${key}`);
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run(null, { geometry: { ...given, layout }, shell_fluid: fluid, tube_fluid_density: tubeDensity, damping_ratio: damping,
        tube_material: material === "CS" ? { kind: "CS" } : { kind: "aluminium", modulus: 1.1e11, density: 8900 } })}
      inputs={<>
        <h2 className="text-sm font-semibold">{name("geometry")}</h2>
        {Object.entries(GEOMETRY).map(([key, [kind]]) => (
          <QuantityField key={key} label={name(key)} name={kind} value={geometry[key] ?? undefined}
            onCommit={(v) => setGeometry({ ...geometry, [key]: v })} />
        ))}
        <p className="-mt-1 text-xs text-subtle">{name("clearance_help")}</p>
        <Choice label={name("layout")} value={layout} onChange={setLayout}
          options={["triangular", "square"].map((value) => ({ value, label: name(value) }))} />
        <h2 className="mt-1 text-sm font-semibold">{name("shell_fluid")}</h2>
        {Object.entries(FLUID).map(([key, [kind]]) => (
          <QuantityField key={key} label={name(key)} name={kind} value={fluid[key]} onCommit={(v) => v !== null && setFluid({ ...fluid, [key]: v })} />
        ))}
        <h2 className="mt-1 text-sm font-semibold">{name("vibration")}</h2>
        <Choice label={name("material")} value={material} onChange={setMaterial}
          options={["CS", "copper"].map((value) => ({ value, label: name(`materials.${value}`) }))} />
        <QuantityField label={name("tube_fluid_density")} name="density" value={tubeDensity} onCommit={(v) => v !== null && setTubeDensity(v)} />
        <QuantityField label={name("damping_ratio")} name="fraction" value={damping} onCommit={(v) => v !== null && setDamping(v)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => {
        const v = result.values!, detail = result.shell_tube!;
        const figure = (key: string, kind: string, digits?: number) => ({ label: name(key), kind, value: v[key]?.value ?? null, digits });
        return (
          <>
            <KeyFigures items={[figure("h", "htc"), figure("pressure_drop", "pressure_difference"), figure("velocity", "velocity", 3), figure("reynolds", "number", 0)]} />
            <Card title={name("factors")}>
              <KeyFigures items={FACTORS.map((key) => figure(key, "number", 3))} />
            </Card>
            <Card title={name("areas")}>
              <KeyFigures items={AREAS.map(([key, kind]) => figure(key, kind, kind === "number" ? 1 : undefined))} />
            </Card>
            <Card title={name("drops")}>
              <KeyFigures items={DROPS.map((key) => figure(key, "pressure_difference"))} />
            </Card>
            <Card title={name("spans")}>
              <Grid headers={[name("span"), `${name("length")} [m]`, `${name("natural_frequency")} [Hz]`, `${name("critical_velocity")} [m/s]`,
                name("velocity_ratio"), name("frequency_ratio")]}
                rows={detail.spans.map((s) => ({ key: s.span, cells: [name(`spans_${s.span}`), show("number", s.length.value, 3),
                  show("number", s.natural_frequency.value, 1), show("number", s.critical_velocity.value, 2),
                  show("number", s.velocity_ratio.value, 3), show("number", s.frequency_ratio.value, 3)] }))} />
            </Card>
            <Card title={name("bell")}>
              <p className="text-xs text-muted">{name("bell_help")}</p>
              <pre className="overflow-x-auto rounded-sm bg-surface-muted p-2 text-xs">{JSON.stringify({ bell: detail.bell }, null, 2)}</pre>
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
