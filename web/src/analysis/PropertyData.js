import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { formatNumber, parseNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { withCorrelation } from "@/state/flowsheet";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, ToolLayout, pointsOf, useCalculation } from "./shared";
/** Per property: its unit kind, the units handbooks print (label, factor to SI) and the usual equations. */
const PROPERTIES = {
    vapor_pressure: { kind: "pressure", units: [["Pa", 1], ["kPa", 1e3], ["bar", 1e5], ["mmHg", 133.322368]], equations: ["DIPPR101", "ANTOINE", "WAGNER25", "WAGNER36"] },
    heat_of_vaporization: { kind: "molar_energy", units: [["J/mol", 1], ["J/kmol", 1e-3], ["kJ/mol", 1e3]], equations: ["DIPPR106", "DIPPR100"] },
    gas_heat_capacity: { kind: "molar_heat_capacity", units: [["J/(mol·K)", 1], ["J/(kmol·K)", 1e-3], ["cal/(mol·K)", 4.184]], equations: ["DIPPR107", "DIPPR100", "DIPPR127"] },
    liquid_heat_capacity: { kind: "molar_heat_capacity", units: [["J/(mol·K)", 1], ["J/(kmol·K)", 1e-3], ["cal/(mol·K)", 4.184]], equations: ["DIPPR100", "DIPPR114"] },
    liquid_density: { kind: "molar_density", units: [["mol/m³", 1], ["kmol/m³", 1e3]], equations: ["DIPPR105", "DIPPR116", "DIPPR100"] },
    liquid_viscosity: { kind: "viscosity", units: [["Pa·s", 1], ["mPa·s", 1e-3]], equations: ["DIPPR101", "DIPPR100"] },
    gas_viscosity: { kind: "viscosity", units: [["Pa·s", 1], ["µPa·s", 1e-6]], equations: ["DIPPR102", "DIPPR100"] },
    liquid_conductivity: { kind: "conductivity", units: [["W/(m·K)", 1]], equations: ["DIPPR100"] },
    gas_conductivity: { kind: "conductivity", units: [["W/(m·K)", 1]], equations: ["DIPPR102", "DIPPR100"] },
    surface_tension: { kind: "surface_tension", units: [["N/m", 1], ["mN/m", 1e-3]], equations: ["DIPPR106", "DIPPR100"] },
};
const NAMES = Object.keys(PROPERTIES);
const FORMULAS = {
    DIPPR100: "A + B·T + C·T² + D·T³ + E·T⁴ + F·T⁵ + G·T⁶",
    DIPPR101: "exp(A + B/T + C·ln T + D·T^E)",
    DIPPR102: "A·T^B / (1 + C/T + D/T²)",
    DIPPR105: "A / B^(1 + (1 − T/C)^D)",
    DIPPR106: "A·(1 − Tr)^(B + C·Tr + D·Tr² + E·Tr³)",
    DIPPR107: "A + B·[(C/T)/sinh(C/T)]² + D·[(E/T)/cosh(E/T)]²",
    DIPPR114: "A²/τ + B − 2AC·τ − AD·τ² − C²·τ³/3 − CD·τ⁴/2 − D²·τ⁵/5,  τ = 1 − Tr",
    DIPPR116: "A + B·τ^0.35 + C·τ^(2/3) + D·τ + E·τ^(4/3),  τ = 1 − Tr",
    DIPPR127: "A + B·f(C/T) + D·f(E/T) + F·f(G/T),  f(x) = x²·eˣ/(eˣ − 1)²",
    ANTOINE: "log₁₀ P = A − B / (T + C)",
    WAGNER25: "ln(P/Pc) = (A·τ + B·τ^1.5 + C·τ^2.5 + D·τ⁵) / Tr",
    WAGNER36: "ln(P/Pc) = (A·τ + B·τ^1.5 + C·τ³ + D·τ⁶) / Tr",
};
const label = (equation) => equation.replace("DIPPR", "DIPPR ").replace("ANTOINE", "Antoine").replace("WAGNER25", "Wagner 2.5–5").replace("WAGNER36", "Wagner 3–6");
/** Numbers separated by spaces, semicolons or line ends; null if one is not a number. */
function readNumbers(text) {
    const values = text.trim().split(/[\s;]+/).filter(Boolean).map(parseNumber);
    return values.length && values.every((v) => v !== null) ? values : null;
}
/** Property correlations in use for a component, with their sources; own equations can be entered (T186). */
export function PropertyData() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { outcome, run, ready } = useCalculation("properties");
    const [component, setComponent] = useState(doc.components[0]?.id ?? "");
    const [property, setProperty] = useState("vapor_pressure");
    const [temperature, setTemperature] = useState(298.15);
    const [asked, setAsked] = useState(property);
    const calculate = (from = doc) => {
        setAsked(property);
        void run(from, { component, property, temperature });
    };
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: component ? undefined : t("analysis.need_components", { count: 1 }), onRun: () => calculate(), inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.properties.component"), value: component, onChange: setComponent, options: doc.components.map((c) => ({ value: c.id, label: c.name })) }), _jsx(Choice, { label: t("analysis.properties.property"), value: property, onChange: (v) => setProperty(v), options: NAMES.map((v) => ({ value: v, label: t(`analysis.properties.names.${v}`) })) }), _jsx(QuantityField, { label: t("analysis.properties.at"), name: "temperature", value: temperature, onCommit: (v) => v && setTemperature(v) }), component && _jsx(OwnEquation, { component: component, property: property, onSaved: calculate }, `${component}-${property}`)] }), children: (result) => _jsx(Overview, { result: result, property: asked }) }));
}
function OwnEquation({ component, property, onSaved }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const { units, equations } = PROPERTIES[property];
    const saved = doc.components.find((c) => c.id === component)?.correlations?.find((c) => c.property === property);
    const [equation, setEquation] = useState(saved?.equation ?? equations[0]);
    const [text, setText] = useState(saved?.coefficients.join(" ") ?? "");
    const [factor, setFactor] = useState(String(saved?.factor ?? 1));
    const [range, setRange] = useState({ T_min: saved?.T_min, T_max: saved?.T_max });
    const [reference, setReference] = useState(saved?.reference ?? "");
    const coefficients = readNumbers(text);
    const dimensionless = equation.startsWith("WAGNER");
    const complete = coefficients && range.T_min && range.T_max && range.T_min < range.T_max;
    const save = (correlation) => {
        dispatch({ type: "set_correlation", id: component, property, correlation });
        onSaved(withCorrelation(doc, component, property, correlation));
    };
    const options = units.some(([, f]) => String(f) === factor) ? units : [...units, [`× ${factor}`, Number(factor)]];
    const field = "rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
    return (_jsxs("details", { className: "text-sm", open: !!saved, children: [_jsx("summary", { className: "cursor-pointer text-muted", children: t("analysis.properties.own") }), _jsxs("div", { className: "mt-2 flex flex-col gap-2", children: [_jsx(Choice, { label: t("analysis.properties.equation"), value: equation, onChange: setEquation, options: (equations.includes(equation) ? equations : [...equations, equation]).map((v) => ({ value: v, label: label(v) })) }), FORMULAS[equation] && _jsx("p", { className: "num text-xs text-subtle", children: FORMULAS[equation] }), _jsxs("label", { className: "flex flex-col gap-1 text-muted", children: [t("analysis.properties.coefficients"), _jsx("textarea", { value: text, onChange: (e) => setText(e.target.value), rows: 2, spellCheck: false, "aria-invalid": text.trim() !== "" && !coefficients, className: `num py-1 ${field}` })] }), !dimensionless && _jsx(Choice, { label: t("analysis.properties.unit"), value: factor, onChange: setFactor, options: options.map(([name, f]) => ({ value: String(f), label: name })) }), _jsx(QuantityField, { label: t("analysis.properties.from"), name: "temperature", value: range.T_min, onCommit: (v) => setRange({ ...range, T_min: v ?? undefined }) }), _jsx(QuantityField, { label: t("analysis.properties.to"), name: "temperature", value: range.T_max, onCommit: (v) => setRange({ ...range, T_max: v ?? undefined }) }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-muted", children: [t("analysis.properties.reference"), _jsx("input", { value: reference, onChange: (e) => setReference(e.target.value), className: `h-7 w-44 ${field}` })] }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.properties.help") }), _jsxs("div", { className: "flex justify-end gap-2", children: [saved && _jsx(Button, { type: "button", variant: "secondary", onClick: () => save(null), children: t("analysis.properties.remove") }), _jsx(Button, { type: "button", variant: "secondary", disabled: !complete, onClick: () => save({ property, equation, coefficients: coefficients, ...(dimensionless || factor === "1" ? {} : { factor: Number(factor) }),
                                    T_min: range.T_min, T_max: range.T_max, ...(reference.trim() ? { reference: reference.trim() } : {}) }), children: t("analysis.properties.use") })] })] })] }));
}
function Overview({ result, property }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const lang = i18n.resolvedLanguage;
    const kind = PROPERTIES[property].kind;
    const name = t(`analysis.properties.names.${property}`);
    const { temperature, ...curves } = result.columns;
    const show = (k, v, digits) => (v === null ? "–" : formatNumber(units.toDisplay(k, v), lang, digits ?? units.digits(k)));
    const digits = (k) => (k === "conductivity" ? 4 : undefined);
    return (_jsxs(_Fragment, { children: [curves.in_use && (_jsx(Card, { title: name, children: _jsx(XYChart, { title: name, xLabel: `${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`, yLabel: `${name} [${units.unit(kind)}]`, lines: Object.entries(curves).map(([key, column], k) => ({ id: key, name: column.label ?? key, color: `var(--opd-series-${k + 1})`, dashed: key !== "in_use",
                        points: pointsOf(temperature, column, (v) => units.toDisplay("temperature", v), (v) => units.toDisplay(kind, v)) })).filter((l) => l.points.length) }) })), _jsxs(Card, { title: t("analysis.properties.sources"), children: [_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsx("tr", { children: ["property", "value", "range", "source"].map((key) => (_jsxs("th", { className: `px-2 py-1.5 font-medium ${key === "value" || key === "range" ? "text-right" : "text-left"}`, children: [t(`analysis.properties.${key}`), key === "range" && ` [${units.unit("temperature")}]`] }, key))) }) }), _jsx("tbody", { children: result.properties.map((row) => {
                                        const k = PROPERTIES[row.property].kind;
                                        return (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsx("th", { scope: "row", className: "!bg-transparent px-2 py-1 text-left font-normal", children: t(`analysis.properties.names.${row.property}`) }), _jsxs("td", { className: "num whitespace-nowrap px-2 py-1 text-right", children: [show(k, row.value, digits(k)), " ", row.value !== null && _jsx("span", { className: "text-xs text-muted", children: units.unit(k) })] }), _jsx("td", { className: "num whitespace-nowrap px-2 py-1 text-right", children: row.T_min === null ? "–" : `${show("temperature", row.T_min, 0)} … ${show("temperature", row.T_max, 0)}` }), _jsxs("td", { className: "px-2 py-1", children: [_jsx("span", { className: row.kind === "estimate" ? "text-warning" : "text-muted", children: t(`analysis.properties.kinds.${row.kind}`) }), row.source && ` · ${row.source}`] })] }, row.property));
                                    }) })] }) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.properties.outside") })] })] }));
}
