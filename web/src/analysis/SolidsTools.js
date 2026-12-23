import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { useSolvedStream } from "./SafetyTools";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";
const MINUTE = 60;
const HOUR = 3600;
function useInputs(tool, inputs) {
    const { t } = useTranslation();
    const [values, setValues] = useState(() => Object.fromEntries(inputs.map(([key, , value]) => [key, value])));
    const field = (key) => (_jsx(QuantityField, { label: t(`analysis.${tool}.${key}`), name: inputs.find((i) => i[0] === key)[1], value: values[key], onCommit: (v) => v !== null && setValues({ ...values, [key]: v }) }, key));
    return { values, field, fields: inputs.map(([key]) => field(key)) };
}
/** Key figures, one curve and a note. `figures`: label key, unit kind, digits, engine name and divisor when they differ. */
function Answer({ tool, result, figures, x, y, note }) {
    const { t } = useTranslation();
    const units = useUnits();
    const axis = (key, kind) => t(`analysis.${tool}.${key}`) + (kind && units.unit(kind) !== "–" ? ` [${units.unit(kind)}]` : "");
    const show = (kind, divide = 1) => (v) => (kind ? units.toDisplay(kind, v) : v / divide);
    const title = t(`analysis.${tool}.curve`);
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: figures.map(([key, kind, digits, from = key, divide = 1]) => {
                    const value = result.values[from]?.value;
                    return { label: t(`analysis.${tool}.${key}`), kind, value: value === undefined ? null : value / divide, digits };
                }) }), _jsx(Card, { title: title, children: _jsx(XYChart, { title: title, xLabel: axis("x", x.kind), yLabel: axis("y", y.kind), lines: [{ id: tool, name: t(`analysis.${tool}.y`), color: "var(--opd-series-1)",
                            points: pointsOf(result.columns[x.column], result.columns[y.column], show(x.kind, x.divide), show(y.kind)) }] }) }), note && _jsx("p", { className: "text-xs text-subtle", children: t(`analysis.${tool}.note`) })] }));
}
const Help = ({ tool }) => _jsx("p", { className: "text-xs text-subtle", children: useTranslation().t(`analysis.${tool}.help`) });
/** Yield and crystal size (T159B). */
export function Crystallizer() {
    const { outcome, run, ready } = useCalculation("solids");
    const { values: { hours, ...values }, fields } = useInputs("crystallizer", [
        ["feed", "mass_flow", 1], ["solute_fraction", "fraction", 0.3], ["solubility", "number", 0.215], ["evaporated", "fraction", 0],
        ["hydrate_ratio", "number", 1], ["growth_rate", "growth_rate", 2e-8], ["hours", "number", 1], ["crystal_density", "density", 1500]
    ]);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run({}, { type: "crystallizer", ...values, residence_time: hours * HOUR }), inputs: _jsxs(_Fragment, { children: [fields, _jsx(Help, { tool: "crystallizer" })] }), children: (r) => _jsx(Answer, { tool: "crystallizer", result: r, note: true, x: { column: "size", kind: "particle_size" }, y: { column: "passing" }, figures: [
                ["crystals", "mass_flow"], ["yield", "fraction", 3], ["liquor", "mass_flow"], ["evaporated_flow", "mass_flow", undefined, "evaporated"],
                ["liquor_fraction", "fraction", 3], ["dominant_size", "particle_size", 0], ["median_size", "particle_size", 0], ["nuclei", "nuclei_rate"]
            ] }) }));
}
/** Cake filtration at constant pressure (T159B). */
export function Filter() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("solids");
    const [spec, setSpec] = useState("area");
    const { values: { minutes, area, ...values }, field } = useInputs("filter", [
        ["area", "area", 10], ["minutes", "number", 30], ["filtrate_volume", "volume", 5], ["pressure_drop", "pressure_difference", 3e5],
        ["viscosity", "viscosity", 1e-3], ["solids_per_filtrate", "density", 25], ["cake_resistance", "cake_resistance", 1e11],
        ["medium_resistance", "medium_resistance", 1e10], ["compressibility", "fraction", 0], ["solid_density", "density", 2600], ["cake_porosity", "fraction", 0.5]
    ]);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run({}, { type: "filter", ...values, ...(spec === "area" ? { area } : { time: minutes * MINUTE }) }), inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.filter.spec"), value: spec, onChange: setSpec, options: ["area", "time"].map((v) => ({ value: v, label: t(`analysis.filter.spec_${v}`) })) }), field(spec === "area" ? "area" : "minutes"), Object.keys(values).map(field), _jsx(Help, { tool: "filter" })] }), children: (r) => _jsx(Answer, { tool: "filter", result: r, x: { column: "time", divide: MINUTE }, y: { column: "filtrate", kind: "volume" }, figures: [
                ["minutes", "number", 1, "time", MINUTE], ["area", "area"], ["dry_cake", "mass", 1], ["cake_thickness", "diameter", 1],
                ["final_flow", "volumetric_flow", 3], ["medium_share", "fraction", 3], ["actual_resistance", "cake_resistance", undefined, "cake_resistance"]
            ] }) }));
}
/** Batch drying in warm air (T159B). */
export function Dryer() {
    const { outcome, run, ready } = useCalculation("solids");
    const { values, fields } = useInputs("dryer", [
        ["dry_solid", "mass", 100], ["area", "area", 5], ["air_temperature", "temperature", 338.15], ["humidity", "number", 0.01], ["coefficient", "htc", 50],
        ["moisture_start", "number", 0.4], ["moisture_end", "number", 0.05], ["moisture_critical", "number", 0.2], ["moisture_equilibrium", "number", 0.01]
    ]);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run({}, { type: "dryer", ...values }), inputs: _jsxs(_Fragment, { children: [fields, _jsx(Help, { tool: "dryer" })] }), children: (r) => _jsx(Answer, { tool: "dryer", result: r, note: true, x: { column: "time", divide: HOUR }, y: { column: "moisture" }, figures: [
                ["hours", "number", 2, "time", HOUR], ["constant_hours", "number", 2, "constant_time", HOUR], ["falling_hours", "number", 2, "falling_time", HOUR],
                ["rate", "mass_flux"], ["surface_temperature", "temperature", 1], ["water", "mass", 1], ["heat", "energy", 0]
            ] }) }));
}
/** Cyclones for a gas stream (T159B). */
export function Cyclone() {
    const { t } = useTranslation();
    const { outcome, run, ready } = useCalculation("solids");
    const { stream, solved, blocked, picker } = useSolvedStream();
    const [count, setCount] = useState("1");
    const { values, fields } = useInputs("cyclone", [
        ["inlet_velocity", "velocity", 18], ["particle_density", "density", 2000], ["median_size", "particle_size", 2e-5], ["spread", "number", 2], ["turns", "number", 6]
    ]);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void run(solved, { type: "cyclone", stream, count: Number(count), ...values }), inputs: _jsxs(_Fragment, { children: [picker, _jsx(Choice, { label: t("analysis.cyclone.count"), value: count, onChange: setCount, options: ["1", "2", "3", "4", "6", "8", "12", "16", "24", "36", "50", "100"].map((v) => ({ value: v, label: v })) }), fields, _jsx(Help, { tool: "cyclone" })] }), children: (r) => _jsx(Answer, { tool: "cyclone", result: r, note: true, x: { column: "size", kind: "particle_size" }, y: { column: "efficiency" }, figures: [
                ["diameter", "length", 2], ["height", "length", 2], ["cut_size", "particle_size", 1], ["efficiency", "fraction", 3],
                ["pressure_drop", "pressure_difference"], ["power", "power", 1]
            ] }) }));
}
