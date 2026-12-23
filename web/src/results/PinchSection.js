import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { pinchAnalysis } from "./pinch";
export function PinchSection({ loads }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const [approach, setApproach] = useState(10);
    const [excluded, setExcluded] = useState([]);
    if (!loads.length)
        return null;
    const included = loads.filter((load) => !excluded.includes(load.id));
    const valid = approach !== null && Number.isFinite(approach) && approach >= 0;
    const bothSides = included.some(({ side }) => side === "hot") && included.some(({ side }) => side === "cold");
    const analysis = valid && bothSides ? pinchAnalysis(included, approach) : null;
    const value = (kind, si) => formatNumber(units.toDisplay(kind, si), i18n.resolvedLanguage, units.digits(kind));
    return (_jsxs("section", { "aria-label": t("pinch.title"), className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-4", children: [_jsx("h2", { className: "text-base font-semibold", children: t("pinch.title") }), _jsxs("label", { className: "flex flex-wrap items-center gap-2 text-sm", children: [t("pinch.approach"), " [", units.unit("temperature_difference"), "]", _jsx("input", { type: "number", min: "0", step: "any", "aria-invalid": !valid, value: approach === null ? "" : units.toDisplay("temperature_difference", approach), onChange: (event) => setApproach(event.target.value === "" ? null
                            : units.fromDisplay("temperature_difference", event.target.valueAsNumber)), className: "num w-24 rounded-sm border border-border bg-surface px-2 py-1" })] }), _jsxs("fieldset", { className: "flex flex-wrap gap-x-4 gap-y-1 text-sm", children: [_jsx("legend", { className: "pb-1 text-muted", children: t("pinch.included") }), loads.map(({ id, unitId, side }) => (_jsxs("label", { className: "flex gap-2", children: [_jsx("input", { type: "checkbox", checked: !excluded.includes(id), onChange: (event) => setExcluded(event.target.checked ? excluded.filter((x) => x !== id) : [...excluded, id]) }), _jsxs("span", { children: [_jsx("span", { className: "num", children: unitId }), " \u00B7 ", t(`pinch.${side}`)] })] }, id)))] }), !valid && _jsx("p", { className: "text-sm text-error", children: t("pinch.invalid_approach") }), valid && !bothSides && _jsx("p", { className: "text-sm text-muted", children: t("pinch.both_sides") }), analysis && (_jsxs(_Fragment, { children: [_jsxs("dl", { className: "grid gap-2 text-sm sm:grid-cols-3", children: [_jsxs("div", { children: [_jsx("dt", { className: "text-muted", children: t("pinch.heating") }), _jsxs("dd", { className: "num", children: [value("power", analysis.minimumHeating), " ", units.unit("power")] })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-muted", children: t("pinch.cooling") }), _jsxs("dd", { className: "num", children: [value("power", analysis.minimumCooling), " ", units.unit("power")] })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-muted", children: t("pinch.temperatures") }), analysis.pinchTemperatures.map(({ hot, cold }) => (_jsxs("dd", { className: "num", children: [value("temperature", hot), " / ", value("temperature", cold), " ", units.unit("temperature")] }, hot)))] })] }), _jsx(CompositeChart, { analysis: analysis, heatAxis: `${t("pinch.duty_axis")} [${units.unit("power")}]`, temperatureAxis: `${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`, formatHeat: (si) => value("power", si), formatTemperature: (si) => value("temperature", si) }), _jsx("p", { className: "text-xs text-muted", children: t("pinch.assumptions") })] }))] }));
}
function CompositeChart({ analysis, heatAxis, temperatureAxis, formatHeat, formatTemperature }) {
    const { t } = useTranslation();
    const points = [...analysis.hot, ...analysis.cold];
    const hi = Math.max(...points.map((point) => point.temperature));
    const lo = Math.min(...points.map((point) => point.temperature));
    const maxDuty = Math.max(...points.map((point) => point.duty));
    const x = (q) => 80 + 470 * q / maxDuty;
    const y = (temperature) => 190 - 170 * (temperature - lo) / (hi - lo || 1);
    return (_jsxs("figure", { className: "m-0", children: [_jsxs("figcaption", { className: "flex flex-wrap gap-x-4 text-xs text-muted", children: [_jsx("span", { children: temperatureAxis }), _jsx("span", { style: { color: "var(--opd-series-1)" }, children: t("pinch.hot") }), _jsx("span", { style: { color: "var(--opd-series-2)" }, children: t("pinch.cold") })] }), _jsxs("svg", { viewBox: "0 0 580 231", className: "w-full max-w-3xl", role: "img", "aria-label": t("pinch.curves"), children: [[0, 0.25, 0.5, 0.75, 1].map((fraction) => {
                        const temperature = lo + fraction * (hi - lo);
                        const yy = hi === lo ? 100 : y(temperature);
                        return (_jsxs("g", { children: [(hi !== lo || fraction === 0) && _jsxs(_Fragment, { children: [_jsx("line", { x1: 80, x2: 550, y1: yy, y2: yy, stroke: "var(--opd-border)" }), _jsx("text", { x: 74, y: yy, dy: ".32em", textAnchor: "end", fontSize: 10, fill: "currentColor", children: formatTemperature(temperature) })] }), _jsx("text", { x: x(fraction * maxDuty), y: 207, textAnchor: "middle", fontSize: 10, fill: "currentColor", children: formatHeat(fraction * maxDuty) })] }, fraction));
                    }), [analysis.hot, analysis.cold].map((curve, i) => (_jsx("polyline", { stroke: `var(--opd-series-${i + 1})`, strokeWidth: 2, fill: "none", points: curve.map((p) => `${x(p.duty)},${hi === lo ? 100 : y(p.temperature)}`).join(" ") }, i))), _jsx("text", { x: 315, y: 224, textAnchor: "middle", fontSize: 11, fill: "currentColor", children: heatAxis })] })] }));
}
