import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";
import { List, NeedRun, Range, VariableChoice, useNames, useOptions } from "./StudyTools";
const MAX_POINTS = 200; // of a curve in the chart
/** A first range: ± 5 K for a temperature, else ± 5 %. */
function around(option) {
    if (!option?.value)
        return { lower: undefined, upper: undefined };
    const half = option.unit === "K" ? 5 : 0.05 * Math.abs(option.value);
    return { lower: option.value - half, upper: option.value + half };
}
/** Spread of the results when inputs are not known exactly (T159I). */
export function Uncertainty() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { label } = useNames();
    const { inputs: options, outputs, solved } = useOptions();
    const { outcome, run, ready } = useCalculation("uncertainty");
    const [inputs, setInputs] = useState([{ distribution: "uniform" }]);
    const [observe, setObserve] = useState([{}]);
    const [samples, setSamples] = useState("100");
    const [asked, setAsked] = useState({ inputs: [], outputs: [] });
    const complete = inputs.length > 0 && inputs.every((i) => i.variable && i.lower !== undefined && i.upper !== undefined && i.lower < i.upper)
        && observe.length > 0 && observe.every((o) => o.variable);
    const calculate = () => {
        const chosen = { inputs: inputs.map((i) => i.variable), outputs: observe.map((o) => o.variable) };
        setAsked(chosen);
        void run(doc, { inputs, outputs: chosen.outputs, samples: Number(samples) });
    };
    // The engine names its columns input_0, output_0, …; the table and CSV show the quantities.
    const named = outcome.state !== "done" || !outcome.result.columns ? outcome : { state: "done", result: { ...outcome.result,
            columns: Object.fromEntries(Object.entries(outcome.result.columns).map(([key, column]) => {
                const [group, k] = key.split("_");
                const variable = (group === "input" ? asked.inputs : asked.outputs)[Number(k)];
                return [key, variable ? { ...column, label: label(variable) } : column];
            })) } };
    return (_jsx(ToolLayout, { outcome: named, ready: ready, blocked: complete ? undefined : t("analysis.study.incomplete"), onRun: calculate, inputs: _jsxs(_Fragment, { children: [_jsx(List, { title: t("analysis.uncertainty.input"), items: inputs, onChange: setInputs, blank: { distribution: "uniform" }, max: 8, children: (item, set) => _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.input"), value: item.variable, options: options, onChange: (o) => set({ variable: o?.variable, ...around(o) }) }), _jsx(Choice, { label: t("analysis.uncertainty.distribution"), value: item.distribution, onChange: (v) => set({ distribution: v }), options: ["uniform", "normal"].map((v) => ({ value: v, label: t(`analysis.uncertainty.${v}`) })) }), _jsx(Range, { variable: item.variable, item: item, set: set })] }) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.uncertainty.help") }), _jsx(NeedRun, { show: !solved }), _jsx(List, { title: t("analysis.study.output"), items: observe, onChange: setObserve, blank: {}, max: 6, children: (item, set) => _jsx(VariableChoice, { label: t("analysis.study.result"), value: item.variable, options: outputs, onChange: (o) => set({ variable: o?.variable }) }) }), _jsx(Choice, { label: t("analysis.uncertainty.samples"), value: samples, onChange: setSamples, options: ["50", "100", "200", "500"].map((v) => ({ value: v, label: v })) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.uncertainty.time") })] }), children: (result) => _jsx(Spread, { result: result, asked: asked }) }));
}
function Spread({ result, asked }) {
    const { t, i18n } = useTranslation();
    const names = useNames();
    const units = useUnits();
    const lang = i18n.resolvedLanguage;
    return (_jsx("div", { className: "grid gap-4 2xl:grid-cols-2", children: result.statistics.map((s, k) => {
            const variable = asked.outputs[k];
            const unit = names.unit(variable, s.unit);
            const show = (v) => names.show(variable, v);
            const digits = units.digits(variable.field);
            const values = result.columns[`output_${k}`].values.map(show).sort((a, b) => a - b);
            const step = Math.max(1, Math.ceil(values.length / MAX_POINTS));
            const title = t("analysis.uncertainty.distribution_of", { name: names.label(variable) });
            // A deviation is a difference: no offset between temperature scales.
            const figures = [["mean", show(s.mean)], ["deviation", Math.abs(show(s.mean + s.deviation) - show(s.mean))], ["low", show(s.low)], ["high", show(s.high)]];
            return (_jsxs(Card, { title: names.label(variable), children: [_jsx("dl", { className: "grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4", children: figures.map(([key, value]) => (_jsxs("div", { children: [_jsx("dt", { className: "text-xs text-muted", children: t(`analysis.uncertainty.${key}`) }), _jsxs("dd", { className: "num text-base", children: [formatNumber(value, lang, digits), unit && _jsx("span", { className: "ml-1 text-xs text-muted", children: unit })] })] }, key))) }), _jsx(XYChart, { title: title, xLabel: names.label(variable) + (unit && ` [${unit}]`), yLabel: t("analysis.uncertainty.share"), yRange: [0, 100], lines: [{ id: "share", name: names.label(variable), color: `var(--opd-series-${k + 1})`,
                                points: values.flatMap((v, n) => (n % step && n < values.length - 1 ? [] : [[v, (100 * (n + 0.5)) / values.length]])) }] }), _jsxs("table", { className: "text-sm", children: [_jsx("caption", { className: "pb-1 text-left text-xs font-medium text-subtle", children: t("analysis.uncertainty.influence") }), _jsx("tbody", { children: asked.inputs.map((input, n) => {
                                    const r = s.correlation[n];
                                    return (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsx("th", { scope: "row", className: "!bg-transparent py-1 pr-3 text-left font-normal text-muted", children: names.label(input) }), _jsx("td", { className: "num py-1 text-right", children: r === null ? t("analysis.uncertainty.no_influence") : `${r > 0 ? "+" : ""}${formatNumber(r, lang, 2)}` })] }, n));
                                }) })] }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.uncertainty.influence_help") })] }, k));
        }) }));
}
