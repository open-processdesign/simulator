import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const TEMPERATURES = ["hot_water_temperature", "cold_water_temperature", "wet_bulb_temperature", "dry_bulb_temperature"];

/** Heat and water balances of a counter-flow wet cooling tower by Merkel's method (T216). */
export function CoolingTower() {
  const { t } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("cooling_tower");
  const [f, setF] = useState<Record<string, number | undefined>>({ water_flow: 100, hot_water_temperature: 313.15, cold_water_temperature: 303.15,
    wet_bulb_temperature: 298.15, dry_bulb_temperature: 305.15, pressure: 101325, ratio_to_minimum: 1.3, drift: 0.0002, cycles: 4 });
  const [air, setAir] = useState("ratio_to_minimum");
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.cooling_tower.${key}`)} name={kind} value={f[key]}
      onCommit={(v) => setF({ ...f, [key]: v === null ? undefined : v })} />
  );
  const missing = ["water_flow", ...TEMPERATURES, air].some((k) => f[k] === undefined);
  const request = () => {
    const { liquid_gas_ratio, ratio_to_minimum, ...rest } = f;
    return { ...Object.fromEntries(Object.entries(rest).filter(([, v]) => v !== undefined)),
      ...(air === "liquid_gas_ratio" ? { liquid_gas_ratio } : { ratio_to_minimum }) };
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={missing ? t("analysis.cooling_tower.need_inputs") : undefined}
      onRun={() => void run(null, request())}
      inputs={<>
        {field("water_flow", "mass_flow")}
        {TEMPERATURES.map((key) => field(key, "temperature"))}
        {field("pressure", "pressure")}
        <Choice label={t("analysis.cooling_tower.air")} value={air} onChange={setAir}
          options={["ratio_to_minimum", "liquid_gas_ratio"].map((value) => ({ value, label: t(`analysis.cooling_tower.air_${value}`) }))} />
        {field(air, "number")}
        {field("drift", "fraction")}
        {field("cycles", "number")}
        <p className="text-xs text-subtle">{t("analysis.cooling_tower.help")}</p>
      </>}>
      {(r) => {
        const v = (key: string) => r.values![key]?.value ?? null;
        const profile = r.profile as { temperature: number; saturated_enthalpy: number; air_enthalpy: number }[];
        const title = t("analysis.cooling_tower.chart");
        const line = (id: "saturated_enthalpy" | "air_enthalpy", color: number, dashed = false) => ({ id, name: t(`analysis.cooling_tower.${id}`),
          color: `var(--opd-series-${color})`, dashed, points: profile.map((p): [number, number] => [units.toDisplay("temperature", p.temperature), p[id] / 1e3]) });
        return (
          <>
            <KeyFigures items={[
              { label: t("analysis.cooling_tower.heat_load"), kind: "power", value: v("heat_load") },
              { label: t("analysis.cooling_tower.merkel_number"), kind: "number", value: v("merkel_number"), digits: 3 },
              { label: t("analysis.cooling_tower.liquid_gas_ratio"), kind: "number", value: v("liquid_gas_ratio"), digits: 3 },
              { label: t("analysis.cooling_tower.air_flow"), kind: "mass_flow", value: v("air_flow"), digits: 0 },
              { label: t("analysis.cooling_tower.air_volume_flow"), kind: "volumetric_flow", value: v("air_volume_flow"), digits: 0 },
              { label: t("analysis.cooling_tower.outlet_air_temperature"), kind: "temperature", value: v("outlet_air_temperature") },
              { label: t("analysis.cooling_tower.evaporation"), kind: "mass_flow", value: v("evaporation") },
              { label: t("analysis.cooling_tower.drift_loss"), kind: "mass_flow", value: v("drift_loss") },
              { label: t("analysis.cooling_tower.blowdown"), kind: "mass_flow", value: v("blowdown") },
              { label: t("analysis.cooling_tower.makeup"), kind: "mass_flow", value: v("makeup") },
            ]} />
            <Card title={title}>
              <XYChart title={title} xLabel={`${t("analysis.cooling_tower.water_temperature")} [${units.unit("temperature")}]`} yLabel={t("analysis.cooling_tower.enthalpy")}
                lines={[line("saturated_enthalpy", 1), line("air_enthalpy", 2)]} />
              <p className="text-xs text-subtle">{t("analysis.cooling_tower.chart_help")}</p>
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
