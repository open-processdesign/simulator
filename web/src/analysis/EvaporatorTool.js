import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation, ValueTable } from "./shared";
const FIELDS = {
    mass_flow: ["mass_flow", 6.3], temperature: ["temperature", 299.85], solute_fraction: ["fraction", 0.1], product_fraction: ["fraction", 0.5],
    steam_pressure: ["pressure", 205500], last_pressure: ["pressure", 13400]
};
/** Single- and multiple-effect evaporator; starts with a sugar solution in three effects. */
export function EvaporatorTool() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { outcome, run, ready } = useCalculation("evaporator");
    const [arrangement, setArrangement] = useState("forward");
    const [f, setF] = useState(() => Object.fromEntries(Object.entries(FIELDS).map(([k, [, v]]) => [k, v])));
    const [U, setU] = useState([3123, 1987, 1136]);
    const [rise, setRise] = useState([1.78, 6.22]);
    const [cp, setCp] = useState([4190, -2350]);
    const pair = (values, set, key, labels) => labels.map((label, k) => (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t(`analysis.evaporator.${key}`), " \u00B7 ", label, _jsx("input", { type: "number", step: "any", value: values[k], onChange: (e) => Number.isFinite(e.target.valueAsNumber) && set(values.map((v, j) => (j === k ? e.target.valueAsNumber : v))), className: "num h-7 w-40 rounded-sm border border-border-strong bg-surface px-2 text-right text-sm text-text" })] }, label)));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run(doc, {
            arrangement, feed: { mass_flow: f.mass_flow, temperature: f.temperature, solute_fraction: f.solute_fraction },
            product_fraction: f.product_fraction, steam_pressure: f.steam_pressure, last_pressure: f.last_pressure,
            heat_transfer_coefficients: U, heat_capacity: cp, boiling_point_rise: rise
        }), inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.evaporator.arrangement"), value: arrangement, onChange: setArrangement, options: ["forward", "backward"].map((v) => ({ value: v, label: t(`analysis.evaporator.${v}`) })) }), _jsx(Choice, { label: t("analysis.evaporator.effects"), value: String(U.length), onChange: (n) => setU(Array.from({ length: Number(n) }, (_, k) => U[k] ?? U[U.length - 1])), options: [1, 2, 3, 4, 5, 6].map((n) => ({ value: String(n), label: String(n) })) }), Object.entries(FIELDS).map(([key, [kind]]) => (_jsx(QuantityField, { label: t(`analysis.evaporator.${key}`), name: kind, value: f[key], onCommit: (v) => v !== null && setF({ ...f, [key]: v }) }, key))), U.map((u, k) => (_jsx(QuantityField, { label: t("analysis.evaporator.coefficient", { n: k + 1 }), name: "htc", value: u, onCommit: (v) => v && setU(U.map((old, j) => (j === k ? v : old))) }, k))), _jsxs("details", { className: "text-sm", children: [_jsx("summary", { className: "cursor-pointer text-muted", children: t("analysis.evaporator.solution") }), _jsxs("div", { className: "mt-2 flex flex-col gap-2", children: [pair(cp, setCp, "heat_capacity", ["a", "b"]), pair(rise, setRise, "rise", ["a", "b"]), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.evaporator.solution_help") })] })] })] }), children: (result) => _jsx(Effects, { result: result }) }));
}
function Effects({ result }) {
    const { t } = useTranslation();
    const v = result.values;
    const columns = [["temperature", "temperature", 1], ["pressure", "pressure"], ["evaporation", "mass_flow"],
        ["liquid", "mass_flow"], ["fraction", "fraction", 3], ["driving_force", "temperature_difference", 1], ["duty", "power"]];
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                    { label: t("analysis.evaporator.area"), kind: "area", value: v.area.value, digits: 1 },
                    { label: t("analysis.evaporator.steam"), kind: "mass_flow", value: v.steam.value },
                    { label: t("analysis.evaporator.economy"), kind: "number", value: v.steam_economy.value },
                    { label: t("analysis.evaporator.evaporated"), kind: "mass_flow", value: v.evaporation.value }
                ] }), _jsx(Card, { title: t("analysis.evaporator.table"), children: _jsx(ValueTable, { columns: [{ label: t("analysis.evaporator.effect"), kind: "number", digits: 0 },
                        ...columns.map(([key, kind, digits]) => ({ label: t(`analysis.evaporator.columns.${key}`), kind, digits }))], rows: result.effects.map((e) => [e.effect, ...columns.map(([key]) => e[key].value)]) }) })] }));
}
