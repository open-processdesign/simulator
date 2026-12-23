import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { readData, readFile } from "./regressionData";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";
const SYMBOL = { nrtl_alpha: "α", nrtl_b: "b", wilson_a: "a", wilson_b: "b", uniquac_b: "b", kij: "k" };
/** Fits the binary parameters of the document's property method to measured VLE data (T150B). */
export function RegressionTool() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const units = useUnits();
    const { outcome, run, ready } = useCalculation("regress");
    const [pair, setPair] = useState([doc.components[0]?.id ?? "", doc.components[1]?.id ?? ""]);
    const [layout, setLayout] = useState("isothermal");
    const [fixed, setFixed] = useState({ temperature: 323.15, pressure: 101325 });
    const [text, setText] = useState("");
    const [asked, setAsked] = useState({ pair, isothermal: true });
    const picker = useRef(null);
    const [problem, setProblem] = useState(null);
    const load = async (file) => {
        if (!file)
            return;
        const read = readFile(await file.text(), units.toDisplay, units.fromDisplay);
        setProblem("problem" in read ? read : null);
        if ("problem" in read)
            return;
        setLayout(read.layout);
        setText(read.text);
    };
    const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
    const constant = layout === "isobaric" ? "pressure" : "temperature";
    const data = readData(text, layout, fixed[constant], units.fromDisplay);
    const columns = [...(layout === "isothermal" ? [] : [`T [${units.unit("temperature")}]`]), ...(layout === "isobaric" ? [] : [`P [${units.unit("pressure")}]`]), "x", "y"];
    const blocked = options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different")
        : data.row !== null ? t("analysis.regression.bad_row", { row: data.row }) : !data.points.length ? t("analysis.regression.need_data") : undefined;
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => {
            setAsked({ pair, isothermal: new Set(data.points.map((p) => p.temperature)).size === 1 });
            void run(doc, { i: pair[0], j: pair[1], data: data.points });
        }, inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.phase.first"), value: pair[0], options: options, onChange: (v) => setPair([v, pair[1]]) }), _jsx(Choice, { label: t("analysis.phase.second"), value: pair[1], options: options, onChange: (v) => setPair([pair[0], v]) }), _jsx(Choice, { label: t("analysis.regression.layout"), value: layout, onChange: (v) => setLayout(v), options: ["isothermal", "isobaric", "both"].map((v) => ({ value: v, label: t(`analysis.regression.${v}`) })) }), layout !== "both" && _jsx(QuantityField, { label: t(`flowsheet.specs.${constant}`), name: constant, value: fixed[constant], onCommit: (v) => v && setFixed({ ...fixed, [constant]: v }) }), _jsxs("label", { className: "flex flex-col gap-1 text-sm text-muted", children: [t("analysis.regression.data"), ": ", columns.join(", "), _jsx("textarea", { value: text, onChange: (e) => setText(e.target.value), rows: 9, spellCheck: false, className: "num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" })] }), _jsxs("div", { children: [_jsx(Button, { type: "button", variant: "secondary", size: "sm", onClick: () => picker.current?.click(), children: t("analysis.regression.open_file") }), _jsx("input", { ref: picker, type: "file", hidden: true, accept: ".csv,.tsv,.txt,text/csv,text/plain", "aria-label": t("analysis.regression.open_file"), onChange: (e) => { void load(e.target.files?.[0]); e.target.value = ""; } })] }), problem && _jsx("p", { role: "alert", className: "text-xs text-error", children: t(`analysis.regression.file_${problem.problem}`, { ...problem }) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.regression.file_help") }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.regression.data_help", { name: options.find((o) => o.value === pair[0])?.label ?? "" }) })] }), children: (result) => _jsx(Fit, { result: result, ...asked }, JSON.stringify(result.parameters)) }));
}
function Fit({ result, pair, isothermal }) {
    const { t, i18n } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    const units = useUnits();
    const [saved, setSaved] = useState(false);
    const c = result.columns;
    const name = (id) => doc.components.find((k) => k.id === id)?.name ?? id;
    const P = (v) => units.toDisplay("pressure", v);
    const sorted = (points) => [...points].sort((a, b) => a[0] - b[0]);
    const liquid = t("analysis.phase.liquid", { name: name(pair[0]) });
    const measured = { dots: true, dashed: false };
    const vapour = c.y.values.some((v) => v !== null);
    const pressure = isothermal ? [
        { id: "bubble", name: t("analysis.regression.fit_x"), color: "var(--opd-series-1)", points: sorted(pointsOf(c.x, c.pressure_calculated, undefined, P)) },
        { id: "dew", name: t("analysis.regression.fit_y"), color: "var(--opd-series-2)", points: sorted(pointsOf(c.y_calculated, c.pressure_calculated, undefined, P)) },
        { id: "x", name: t("analysis.regression.measured_x"), color: "var(--opd-series-1)", ...measured, points: pointsOf(c.x, c.pressure, undefined, P) },
        ...(vapour ? [{ id: "y", name: t("analysis.regression.measured_y"), color: "var(--opd-series-2)", ...measured, points: pointsOf(c.y, c.pressure, undefined, P) }] : []),
    ] : [
        { id: "error", name: t("analysis.regression.deviation"), color: "var(--opd-series-1)", ...measured,
            points: c.x.values.map((x, k) => [x, 100 * (c.pressure_calculated.values[k] / c.pressure.values[k] - 1)]) },
        { id: "zero", name: "0", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 0]] }
    ];
    const title = t(isothermal ? "analysis.phase.pxy" : "analysis.regression.deviation");
    const number = (v, key) => formatNumber(v, i18n.resolvedLanguage, key.endsWith("_b") ? 2 : 4);
    const cell = "px-2 py-1 text-right";
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                    { label: t("analysis.regression.pressure_deviation"), kind: "percent", value: 100 * result.pressure_deviation },
                    { label: t("analysis.regression.vapor_deviation"), kind: "number", value: result.vapor_deviation ?? null, digits: 4 },
                    ...(result.consistency ? [{ label: t("analysis.regression.consistency"), kind: "number", value: result.consistency.index, digits: 0 }] : []),
                    { label: t("analysis.regression.points"), kind: "number", value: c.x.values.length, digits: 0 }
                ] }), _jsxs(Card, { title: t("analysis.regression.parameters", { package: doc.thermo.package }), children: [_jsxs("table", { className: "max-w-xl text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1.5 text-left font-medium", children: t("analysis.regression.parameter") }), _jsx("th", { className: cell, children: t("analysis.regression.value") }), _jsx("th", { className: cell, children: t("analysis.regression.error") })] }) }), _jsx("tbody", { children: result.parameters.map((p) => {
                                    const error = result.standard_errors?.find((e) => e.name === p.name && e.i === p.i && e.j === p.j)?.value;
                                    const both = p.name === "kij" || p.name === "nrtl_alpha";
                                    return (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsxs("td", { className: "px-2 py-1", children: [SYMBOL[p.name], " \u00B7 ", name(p.i), " ", both ? "–" : "→", " ", name(p.j), p.name.endsWith("_b") && " [K]"] }), _jsx("td", { className: `num ${cell}`, children: number(p.value, p.name) }), _jsx("td", { className: `num ${cell}`, children: error == null ? "–" : `± ${number(error, p.name)}` })] }, `${p.name}${p.i}${p.j}`));
                                }) })] }), !readOnly && !doc.assignment && (_jsxs("div", { className: "flex items-center gap-3", children: [_jsx(Button, { type: "button", size: "sm", disabled: saved, onClick: () => { dispatch({ type: "set_parameters", parameters: result.parameters }); setSaved(true); }, children: t("analysis.regression.save") }), _jsx("span", { role: "status", className: "text-sm text-muted", children: saved && t("analysis.regression.saved") })] }))] }), _jsxs("div", { className: "grid gap-4 2xl:grid-cols-2", children: [_jsx(Card, { title: title, children: _jsx(XYChart, { title: title, lines: pressure, xRange: [0, 1], xLabel: isothermal ? t("analysis.phase.fraction", { name: name(pair[0]) }) : liquid, yLabel: isothermal ? `${t("flowsheet.specs.pressure")} [${units.unit("pressure")}]` : "%" }) }), vapour && (_jsx(Card, { title: t("analysis.phase.xy"), children: _jsx(XYChart, { title: t("analysis.phase.xy"), square: true, xRange: [0, 1], yRange: [0, 1], xLabel: liquid, yLabel: t("analysis.phase.vapor", { name: name(pair[0]) }), lines: [{ id: "fit", name: t("analysis.regression.fit"), color: "var(--opd-series-1)", points: sorted(pointsOf(c.x, c.y_calculated)) },
                                { id: "data", name: t("analysis.regression.measured"), color: "var(--opd-series-2)", ...measured, points: pointsOf(c.x, c.y) },
                                { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] }] }) }))] })] }));
}
