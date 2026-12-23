import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const FUELS = ["methane", "ethane", "propane", "hydrogen"];

/** The heaters of the last run that cool (sign −1) or heat (sign 1) their stream. */
function useSolvedHeater(sign: 1 | -1) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const [chosen, setChosen] = useState("");
  const results = run.state === "done" && !stale ? run.results : null;
  const duty = (u: Unit) => (results?.units?.[u.id]?.duty as { value: number } | undefined)?.value ?? 0;
  const units = doc.units.filter((u) => u.type === "heater" && duty(u) * sign > 0);
  const unit = units.find((u) => u.id === chosen)?.id ?? units[0]?.id ?? "";
  return {
    unit, solved: { ...doc, results },
    blocked: !results ? t("analysis.hydraulics.need_run") : unit ? undefined : t(sign < 0 ? "analysis.heat.no_cooler" : "analysis.heat.no_heater"),
    picker: <Choice label={t("analysis.heat.unit")} value={unit} onChange={setChosen} options={units.map((u) => ({ value: u.id, label: u.id }))} />,
  };
}

const figures = (result: AnalysisResult, t: (key: string) => string, tool: string, rows: [key: string, kind: string, digits?: number][]) =>
  rows.map(([key, kind, digits]) => ({ label: t(`analysis.${tool}.${key}`), kind, value: result.values![key]?.value ?? null, digits }));

/** Finned-tube bundle, air flow and fan power for a cooler or condenser (T159D). */
export function AirCooler() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("heat_equipment");
  const { unit, solved, blocked, picker } = useSolvedHeater(-1);
  const [f, setF] = useState<Record<string, number>>({ air_temperature: 308.15, process_coefficient: 1000, face_velocity: 3, tube_length: 9, fan_efficiency: 0.65 });
  const [rows, setRows] = useState("4");
  const [passes, setPasses] = useState("1");
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.air_cooler.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
  );
  const numbers = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, k) => ({ value: String(from + k), label: String(from + k) }));
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run(solved, { type: "air_cooler", unit, rows: Number(rows), passes: Number(passes), ...f })}
      inputs={<>
        {picker}
        {field("air_temperature", "temperature")}
        {field("process_coefficient", "htc")}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.air_cooler.coefficient_help")}</p>
        <Choice label={t("analysis.air_cooler.rows")} value={rows} options={numbers(3, 8)}
          onChange={(v) => { setRows(v); if (Number(passes) > Number(v)) setPasses(v); }} />
        <Choice label={t("analysis.air_cooler.passes")} value={passes} onChange={setPasses} options={numbers(1, Number(rows))} />
        {field("face_velocity", "velocity")}
        {field("tube_length", "length")}
        {field("fan_efficiency", "fraction")}
        <p className="text-xs text-subtle">{t("analysis.air_cooler.help")}</p>
      </>}>
      {(r) => (
        <>
          <KeyFigures items={figures(r, t, "air_cooler", [
            ["duty", "power"], ["area", "area", 1], ["tubes", "number", 0], ["width", "length", 2],
            ["air_flow", "mass_flow", 0], ["air_outlet_temperature", "temperature", 1], ["fan_power", "power", 1],
            ["u_overall", "htc", 0], ["air_coefficient", "htc", 0], ["mean_temperature_difference", "temperature_difference", 1],
            ["f_correction", "number", 2],
          ])} />
          <p className="text-xs text-subtle">{t("analysis.air_cooler.note")}</p>
        </>
      )}
    </ToolLayout>
  );
}

/** Fuel, air and flue gas of a fired heater (T159D). */
export function FiredHeater() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("heat_equipment");
  const { unit, solved, blocked, picker } = useSolvedHeater(1);
  const [fuel, setFuel] = useState("methane");
  const [f, setF] = useState<Record<string, number>>({ excess_air: 0.15, stack_temperature: 473.15, air_temperature: 298.15, heat_loss: 0.02 });
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.fired_heater.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(solved, { type: "fired_heater", unit, fuel, ...f })}
      inputs={<>
        {picker}
        <Choice label={t("analysis.fired_heater.fuel")} value={fuel} onChange={setFuel} options={FUELS.map((v) => ({ value: v, label: t(`analysis.fired_heater.fuels.${v}`) }))} />
        {field("excess_air", "fraction")}
        {field("stack_temperature", "temperature")}
        {field("air_temperature", "temperature")}
        {field("heat_loss", "fraction")}
        <p className="text-xs text-subtle">{t("analysis.fired_heater.help")}</p>
      </>}>
      {(r) => (
        <>
          <KeyFigures items={figures(r, t, "fired_heater", [
            ["duty", "power"], ["fuel_energy", "power"], ["efficiency", "fraction", 3], ["fuel_flow", "mass_flow", 1],
            ["air_flow", "mass_flow", 0], ["flue_flow", "mass_flow", 0], ["co2_flow", "mass_flow", 1],
            ["flame_temperature", "temperature", 0], ["dew_temperature", "temperature", 0], ["stack_loss", "power"],
            ["casing_loss", "power"], ["flue_oxygen", "fraction", 3],
          ])} />
          <p className="text-xs text-subtle">{t("analysis.fired_heater.note")}</p>
        </>
      )}
    </ToolLayout>
  );
}

const PLATE: [key: string, kind: string][] = [["chevron_angle", "number"], ["plate_width", "length"], ["plate_length", "length"],
  ["corrugation_depth", "diameter"], ["corrugation_pitch", "diameter"], ["plate_thickness", "diameter"], ["wall_conductivity", "conductivity"],
  ["port_diameter", "diameter"], ["fouling_hot", "fouling"], ["fouling_cold", "fouling"], ["max_pressure_drop", "pressure_difference"]];
const SIDE: [key: string, kind: string, digits?: number][] = [["channels", "number", 0], ["mass_flow", "mass_flow"], ["velocity", "velocity"],
  ["reynolds", "number", 0], ["coefficient", "htc"], ["port_velocity", "velocity"], ["channel_pressure_drop", "pressure_difference"],
  ["port_pressure_drop", "pressure_difference"], ["pressure_drop", "pressure_difference"]];

/** Chevron plates for a solved two-stream exchanger: number, area and pressure drops (T209). */
export function PlateExchanger() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run: solve, stale } = useRun();
  const { outcome, run, ready } = useCalculation("plate_exchanger");
  const results = solve.state === "done" && !stale ? solve.results : null;
  const units = doc.units.filter((u) => u.type === "heat_exchanger" && results?.units?.[u.id]?.duty);
  const [chosen, setChosen] = useState("");
  const unit = units.find((u) => u.id === chosen)?.id ?? units[0]?.id ?? "";
  const [f, setF] = useState<Record<string, number>>({ chevron_angle: 45, plate_width: 0.5, plate_length: 1.5, corrugation_depth: 0.003,
    corrugation_pitch: 0.01, plate_thickness: 0.0006, wall_conductivity: 16, port_diameter: 0.1, fouling_hot: 0, fouling_cold: 0, max_pressure_drop: 1e5 });
  const [plates, setPlates] = useState<number | undefined>(undefined);
  const blocked = !results ? t("analysis.hydraulics.need_run") : unit ? undefined : t("analysis.plate.no_exchanger");
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => void run({ ...doc, results }, { unit, ...f, ...(plates === undefined ? {} : { plates }) })}
      inputs={<>
        <Choice label={t("analysis.plate.unit")} value={unit} onChange={setChosen} options={units.map((u) => ({ value: u.id, label: u.label ? `${u.id} · ${u.label}` : u.id }))} />
        {PLATE.map(([key, kind]) => (
          <QuantityField key={key} label={t(`analysis.plate.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
        ))}
        <QuantityField label={t("analysis.plate.plates_given")} name="number" value={plates} onCommit={(v) => setPlates(v === null ? undefined : Math.round(v))} />
        <p className="text-xs text-subtle">{t("analysis.plate.help")}</p>
      </>}>
      {(r) => (
        <>
          <KeyFigures items={figures(r, t, "plate", [
            ["plates", "number", 0], ["area", "area", 1], ["u_overall", "htc", 0], ["duty", "power"], ["overdesign", "fraction", 2],
            ["mean_temperature_difference", "temperature_difference", 1], ["minimum_approach", "temperature_difference", 1], ["hydraulic_diameter", "diameter", 2],
          ])} />
          <Card title={t("analysis.plate.sides")}>
            <SideTable result={r} />
          </Card>
          <p className="text-xs text-subtle">{t("analysis.plate.note")}</p>
        </>
      )}
    </ToolLayout>
  );
}

function SideTable({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const show = useShow();
  const units = useUnits();
  const sides = result.sides!;
  return (
    <Grid headers={["", "", t("analysis.plate.hot"), t("analysis.plate.cold")]}
      rows={SIDE.map(([key, kind, digits]) => ({ key, cells: [t(`analysis.plate.${key}`), kind === "number" ? "" : units.unit(kind),
        show(kind, sides.hot[key]?.value, digits), show(kind, sides.cold[key]?.value, digits)] }))} />
  );
}
