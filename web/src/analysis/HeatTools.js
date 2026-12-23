import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";
const FUELS = ["methane", "ethane", "propane", "hydrogen"];
/** The heaters of the last run that cool (sign −1) or heat (sign 1) their stream. */
function useSolvedHeater(sign) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const [chosen, setChosen] = useState("");
    const results = run.state === "done" && !stale ? run.results : null;
    const duty = (u) => results?.units?.[u.id]?.duty?.value ?? 0;
    const units = doc.units.filter((u) => u.type === "heater" && duty(u) * sign > 0);
    const unit = units.find((u) => u.id === chosen)?.id ?? units[0]?.id ?? "";
    return {
        unit, solved: { ...doc, results },
        blocked: !results ? t("analysis.hydraulics.need_run") : unit ? undefined : t(sign < 0 ? "analysis.heat.no_cooler" : "analysis.heat.no_heater"),
        picker: _jsx(Choice, { label: t("analysis.heat.unit"), value: unit, onChange: setChosen, options: units.map((u) => ({ value: u.id, label: u.id })) }),
    };
}
const figures = (result, t, tool, rows) => rows.map(([key, kind, digits]) => ({ label: t(`analysis.${tool}.${key}`), kind, value: result.values[key]?.value ?? null, digits }));
/** Finned-tube bundle, air flow and fan power for a cooler or condenser (T159D). */
export function AirCooler() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("heat_equipment");
    const { unit, solved, blocked, picker } = useSolvedHeater(-1);
    const [f, setF] = useState({ air_temperature: 308.15, process_coefficient: 1000, face_velocity: 3, tube_length: 9, fan_efficiency: 0.65 });
    const [rows, setRows] = useState("4");
    const [passes, setPasses] = useState("1");
    const field = (key, kind) => (_jsx(QuantityField, { label: t(`analysis.air_cooler.${key}`), name: kind, value: f[key], onCommit: (v) => v !== null && setF({ ...f, [key]: v }) }, key));
    const numbers = (from, to) => Array.from({ length: to - from + 1 }, (_, k) => ({ value: String(from + k), label: String(from + k) }));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void run(solved, { type: "air_cooler", unit, rows: Number(rows), passes: Number(passes), ...f }), inputs: _jsxs(_Fragment, { children: [picker, field("air_temperature", "temperature"), field("process_coefficient", "htc"), _jsx("p", { className: "-mt-1 text-xs text-subtle", children: t("analysis.air_cooler.coefficient_help") }), _jsx(Choice, { label: t("analysis.air_cooler.rows"), value: rows, options: numbers(3, 8), onChange: (v) => { setRows(v); if (Number(passes) > Number(v))
                        setPasses(v); } }), _jsx(Choice, { label: t("analysis.air_cooler.passes"), value: passes, onChange: setPasses, options: numbers(1, Number(rows)) }), field("face_velocity", "velocity"), field("tube_length", "length"), field("fan_efficiency", "fraction"), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.air_cooler.help") })] }), children: (r) => (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: figures(r, t, "air_cooler", [
                        ["duty", "power"], ["area", "area", 1], ["tubes", "number", 0], ["width", "length", 2],
                        ["air_flow", "mass_flow", 0], ["air_outlet_temperature", "temperature", 1], ["fan_power", "power", 1],
                        ["u_overall", "htc", 0], ["air_coefficient", "htc", 0], ["mean_temperature_difference", "temperature_difference", 1],
                        ["f_correction", "number", 2],
                    ]) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.air_cooler.note") })] })) }));
}
/** Fuel, air and flue gas of a fired heater (T159D). */
export function FiredHeater() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("heat_equipment");
    const { unit, solved, blocked, picker } = useSolvedHeater(1);
    const [fuel, setFuel] = useState("methane");
    const [f, setF] = useState({ excess_air: 0.15, stack_temperature: 473.15, air_temperature: 298.15, heat_loss: 0.02 });
    const field = (key, kind) => (_jsx(QuantityField, { label: t(`analysis.fired_heater.${key}`), name: kind, value: f[key], onCommit: (v) => v !== null && setF({ ...f, [key]: v }) }, key));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void run(solved, { type: "fired_heater", unit, fuel, ...f }), inputs: _jsxs(_Fragment, { children: [picker, _jsx(Choice, { label: t("analysis.fired_heater.fuel"), value: fuel, onChange: setFuel, options: FUELS.map((v) => ({ value: v, label: t(`analysis.fired_heater.fuels.${v}`) })) }), field("excess_air", "fraction"), field("stack_temperature", "temperature"), field("air_temperature", "temperature"), field("heat_loss", "fraction"), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.fired_heater.help") })] }), children: (r) => (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: figures(r, t, "fired_heater", [
                        ["duty", "power"], ["fuel_energy", "power"], ["efficiency", "fraction", 3], ["fuel_flow", "mass_flow", 1],
                        ["air_flow", "mass_flow", 0], ["flue_flow", "mass_flow", 0], ["co2_flow", "mass_flow", 1],
                        ["flame_temperature", "temperature", 0], ["dew_temperature", "temperature", 0], ["stack_loss", "power"],
                        ["casing_loss", "power"], ["flue_oxygen", "fraction", 3],
                    ]) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.fired_heater.note") })] })) }));
}
