import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation, ValueTable } from "./shared";
const TRAYS = {
    tray_spacing: ["length", 0.6], weir_height: ["diameter", 0.05], hole_diameter: ["diameter", 0.005], hole_area_fraction: ["fraction", 0.1],
    downcomer_area_fraction: ["fraction", 0.12], tray_efficiency: ["fraction", 0.7], flooding_target: ["fraction", 0.8]
};
/** The surface and constants are the example packing of Stichlmair, Bravo and Fair (1989); users enter their own. */
const PACKING = {
    hetp: ["length", 0.5], specific_area: ["number", 260], voidage: ["fraction", 0.68], c1: ["number", 32], c2: ["number", 7], c3: ["number", 1],
    flooding_target: ["fraction", 0.7]
};
const RATES = { packing_size: ["diameter", 0.025], critical_tension: ["number", 61] };
const FIELDS = { trays: TRAYS, packing: PACKING };
const defaults = (internals) => Object.fromEntries(Object.entries(FIELDS[internals]).map(([k, [, v]]) => [k, v]));
/** Sieve tray or packing check of a solved rigorous column. */
export function ColumnHydraulics() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run: solved, stale } = useRun();
    const { outcome, run, ready } = useCalculation("hydraulics");
    const columns = doc.units.filter((u) => u.type === "distillation_column");
    const [unit, setUnit] = useState(columns[0]?.id ?? "");
    const [internals, setInternals] = useState("trays");
    const [diameter, setDiameter] = useState(null);
    const [settings, setSettings] = useState(() => defaults("trays"));
    const [source, setSource] = useState("hetp");
    const [rates, setRates] = useState(() => Object.fromEntries(Object.entries(RATES).map(([k, [, v]]) => [k, v])));
    const [light, setLight] = useState("");
    const [heavy, setHeavy] = useState("");
    const byRates = internals === "packing" && source === "rates";
    const names = [{ value: "", label: t("analysis.hydraulics.automatic") }, ...doc.components.map((c) => ({ value: c.id, label: c.name }))];
    const request = { unit, internals, ...settings, ...(diameter ? { diameter } : {}),
        ...(byRates ? { height_from: "rates", packing_size: rates.packing_size, critical_tension: rates.critical_tension / 1000, ...(light ? { light } : {}), ...(heavy ? { heavy } : {}) } : {}) };
    const results = solved.state === "done" && !stale ? solved.results : null;
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run({ ...doc, results }, request), blocked: !columns.length ? t("analysis.hydraulics.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined, inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.hydraulics.column"), value: unit, options: columns.map((u) => ({ value: u.id, label: u.id })), onChange: setUnit }), _jsx(Choice, { label: t("analysis.hydraulics.internals"), value: internals, options: Object.keys(FIELDS).map((v) => ({ value: v, label: t(`analysis.hydraulics.${v}`) })), onChange: (v) => { setInternals(v); setSettings(defaults(v)); } }), _jsx(QuantityField, { label: t("analysis.hydraulics.diameter"), name: "length", value: diameter ?? undefined, onCommit: setDiameter }), _jsx("p", { className: "-mt-1 text-xs text-subtle", children: t("analysis.hydraulics.diameter_help") }), internals === "packing" && _jsx(Choice, { label: t("analysis.hydraulics.height_from"), value: source, options: ["hetp", "rates"].map((v) => ({ value: v, label: t(`analysis.hydraulics.from_${v}`) })), onChange: (v) => setSource(v) }), Object.entries(FIELDS[internals]).filter(([key]) => !(byRates && key === "hetp")).map(([key, [kind]]) => (_jsx(QuantityField, { label: t(`analysis.hydraulics.${key}`), name: kind, value: settings[key], onCommit: (v) => v !== null && setSettings({ ...settings, [key]: v }) }, internals + key))), byRates && _jsxs(_Fragment, { children: [Object.entries(RATES).map(([key, [kind]]) => (_jsx(QuantityField, { label: t(`analysis.hydraulics.${key}`), name: kind, value: rates[key], onCommit: (v) => v !== null && setRates({ ...rates, [key]: v }) }, key))), _jsx(Choice, { label: t("analysis.hydraulics.light"), value: light, options: names, onChange: setLight }), _jsx(Choice, { label: t("analysis.hydraulics.heavy"), value: heavy, options: names, onChange: setHeavy }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.hydraulics.rates_help") })] }), internals === "packing" && _jsx("p", { className: "text-xs text-subtle", children: t("analysis.hydraulics.packing_help") })] }), children: (result) => _jsx(Hydraulics, { result: result }) }));
}
function Hydraulics({ result }) {
    const { t } = useTranslation();
    const c = result.columns, v = result.values;
    const stage = c.stage.values;
    const trays = !!c.weeping;
    const names = trays ? ["flooding", "weeping", "downcomer_backup"] : ["flooding"];
    const lines = names.map((n, k) => ({ id: n, name: t(`analysis.hydraulics.${n}`), color: `var(--opd-series-${k + 1})`,
        points: stage.map((s, j) => [s, 100 * c[n].values[j]]) }));
    const top = Math.max(100, ...lines.flatMap((l) => l.points.map((p) => p[1]))) * 1.08;
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                    { label: t("analysis.hydraulics.diameter"), kind: "length", value: v.diameter.value, digits: 2 },
                    ...(trays ? [{ label: t("analysis.hydraulics.actual_trays"), kind: "number", value: v.actual_trays.value, digits: 0 }] : []),
                    { label: t(trays ? "analysis.hydraulics.height" : "analysis.hydraulics.packed_height"), kind: "length", value: v.height.value, digits: 1 },
                    ...(v.mean_hetp ? [{ label: t("analysis.hydraulics.mean_hetp"), kind: "length", value: v.mean_hetp.value, digits: 2 }] : []),
                    { label: t("analysis.hydraulics.total_drop"), kind: "pressure_difference", value: v.pressure_drop?.value ?? null }
                ] }), _jsx(Card, { title: t("analysis.hydraulics.chart"), children: _jsx(XYChart, { title: t("analysis.hydraulics.chart"), xLabel: t("profiles.stage"), yLabel: t("analysis.hydraulics.share"), yRange: [0, top], lines: [...lines,
                        { id: "limit", name: t("analysis.hydraulics.limit"), color: "var(--opd-error)", dashed: true, points: [[stage[0], 100], [stage[stage.length - 1], 100]] }] }) }), c.hetp && _jsx(Card, { title: t("analysis.hydraulics.heights"), children: _jsx(XYChart, { title: t("analysis.hydraulics.heights"), xLabel: t("profiles.stage"), yLabel: "m", lines: ["hetp", "gas_height", "liquid_height"].map((n, k) => ({
                        id: n, name: t(`analysis.hydraulics.${n}`), color: `var(--opd-series-${k + 1})`, points: stage.map((s, j) => [s, c[n].values[j]])
                    })) }) }), _jsx(Card, { title: t("analysis.hydraulics.table"), children: _jsx(ValueTable, { columns: [{ label: t("profiles.stage"), kind: "number", digits: 0 }, ...names.map((n) => ({ label: t(`analysis.hydraulics.${n}`), kind: "fraction", digits: 3 })),
                        trays ? { label: t("flowsheet.specs.pressure_drop"), kind: "pressure_difference" } : { label: `${t("analysis.columns.pressure_gradient")} [Pa/m]`, kind: "number", digits: 0 },
                        ...(c.hetp ? [{ label: t("analysis.hydraulics.hetp"), kind: "length", digits: 3 }, { label: t("analysis.hydraulics.wetted_share"), kind: "fraction", digits: 3 }] : [])], rows: stage.map((s, j) => [s, ...names.map((n) => c[n].values[j]), (c.pressure_drop ?? c.pressure_gradient).values[j],
                        ...(c.hetp ? [c.hetp.values[j], c.wetted_share.values[j]] : [])]) }) })] }));
}
