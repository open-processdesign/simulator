import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
/**
 * Column stage profiles as two small multiples (one y-axis each, never dual-axis):
 * temperature and liquid mole fractions against stage number, with a crosshair tooltip
 * and a table view. Series colours follow the component order (validated categorical
 * palette, --opd-series-*); text stays in text tokens.
 */
export function ProfileCharts({ unitId, profile, doc }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const [table, setTable] = useState(false);
    const lang = i18n.resolvedLanguage;
    const isStage = profile.axis.name === "stage";
    const stages = isStage ? profile.axis.values : profile.axis.values.map((v) => units.toDisplay(profile.axis.name, v));
    const axisLabel = isStage ? t("profiles.stage") : `${t(`flowsheet.specs.${profile.axis.name}`, { defaultValue: profile.axis.name })} [${units.unit(profile.axis.name)}]`;
    const temps = profile.series.temperature?.values.map((v) => units.toDisplay("temperature", v)) ?? [];
    const comps = doc.components
        .map((c, k) => ({ id: c.id, name: c.name, color: `var(--opd-series-${(k % 8) + 1})`, values: profile.series[`x_${c.id}`]?.values }))
        .filter((c) => !!c.values)
        .slice(0, 8);
    if (profile.series.hot_temperature && profile.series.cold_temperature) {
        return _jsx(HeatCurves, { unitId: unitId, profile: profile, duties: stages, axisLabel: axisLabel });
    }
    return (_jsxs("section", { "aria-label": t("profiles.title", { id: unitId }), className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsxs("h3", { className: "text-sm font-semibold", children: [_jsx("span", { className: "num", children: unitId }), " \u00B7 ", t(isStage ? "profiles.title_short" : "profiles.title_length")] }), _jsx("button", { type: "button", className: "text-xs text-accent hover:underline", onClick: () => setTable((v) => !v), children: table ? t("profiles.show_chart") : t("profiles.show_table") })] }), table ? (_jsx("div", { className: "max-h-80 overflow-auto", children: _jsxs("table", { className: "w-full text-xs", children: [_jsx("thead", { className: "sticky top-0 bg-surface-muted text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1 text-left font-medium", children: axisLabel }), _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: ["T [", units.unit("temperature"), "]"] }), isStage && _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: ["L [", units.unit("molar_flow"), "]"] }), isStage && _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: ["V [", units.unit("molar_flow"), "]"] }), comps.map((c) => _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: ["x ", c.name] }, c.id))] }) }), _jsx("tbody", { children: stages.map((s, j) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "num px-2 py-0.5", children: isStage ? s : formatNumber(s, lang, 4) }), _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(temps[j], lang, 2) }), isStage && _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(units.toDisplay("molar_flow", profile.series.liquid_flow?.values[j] ?? 0), lang, 3) }), isStage && _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(units.toDisplay("molar_flow", profile.series.vapor_flow?.values[j] ?? 0), lang, 3) }), comps.map((c) => _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(c.values[j], lang, 4) }, c.id))] }, s))) })] }) })) : (_jsxs("div", { className: "grid grid-cols-1 gap-3 lg:grid-cols-2", children: [_jsx(LineChart, { title: `${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`, stages: stages, series: [{ id: "T", name: t("flowsheet.specs.temperature"), color: "var(--opd-series-1)", values: temps }], digits: 2, lang: lang, stageLabel: axisLabel }), _jsx(LineChart, { title: t(isStage ? "profiles.liquid_composition" : "profiles.composition"), stages: stages, series: comps, digits: 4, lang: lang, stageLabel: axisLabel, yMin: 0, yMax: 1 })] })), isStage && _jsx("p", { className: "text-xs text-subtle", children: t("profiles.note") })] }));
}
/** Heat-exchanger T–Q diagram: hot and cold curves against duty from the cold end, one y-axis. */
function HeatCurves({ unitId, profile, duties, axisLabel }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const [table, setTable] = useState(false);
    const lang = i18n.resolvedLanguage;
    const hot = profile.series.hot_temperature.values.map((v) => units.toDisplay("temperature", v));
    const cold = profile.series.cold_temperature.values.map((v) => units.toDisplay("temperature", v));
    const dts = profile.series.hot_temperature.values.map((v, j) => units.toDisplay("lmtd", v - profile.series.cold_temperature.values[j]));
    const tUnit = units.unit("temperature");
    return (_jsxs("section", { "aria-label": t("profiles.title", { id: unitId }), className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsxs("h3", { className: "text-sm font-semibold", children: [_jsx("span", { className: "num", children: unitId }), " \u00B7 ", t("profiles.title_heat")] }), _jsx("button", { type: "button", className: "text-xs text-accent hover:underline", onClick: () => setTable((v) => !v), children: table ? t("profiles.show_chart") : t("profiles.show_table") })] }), table ? (_jsx("div", { className: "max-h-80 overflow-auto", children: _jsxs("table", { className: "w-full text-xs", children: [_jsx("thead", { className: "sticky top-0 bg-surface-muted text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-2 py-1 text-left font-medium", children: axisLabel }), _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: [t("flowsheet.specs.hot_temperature"), " [", tUnit, "]"] }), _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: [t("flowsheet.specs.cold_temperature"), " [", tUnit, "]"] }), _jsxs("th", { className: "px-2 py-1 text-right font-medium", children: [t("profiles.delta_t"), " [", units.unit("lmtd"), "]"] })] }) }), _jsx("tbody", { children: duties.map((q, j) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "num px-2 py-0.5", children: formatNumber(q, lang, 4) }), _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(hot[j], lang, 2) }), _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(cold[j], lang, 2) }), _jsx("td", { className: "num px-2 py-0.5 text-right", children: formatNumber(dts[j], lang, 2) })] }, j))) })] }) })) : (_jsx(LineChart, { title: `${t("flowsheet.specs.temperature")} [${tUnit}]`, stages: duties, series: [
                    { id: "hot", name: t("flowsheet.specs.hot_temperature"), color: "var(--opd-series-1)", values: hot },
                    { id: "cold", name: t("flowsheet.specs.cold_temperature"), color: "var(--opd-series-2)", values: cold },
                ], digits: 2, lang: lang, stageLabel: axisLabel })), _jsx("p", { className: "text-xs text-subtle", children: t("profiles.heat_note") })] }));
}
function niceTicks(min, max, count = 5) {
    if (max === min)
        return [min];
    const raw = (max - min) / count;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
    const out = [];
    for (let v = Math.ceil(min / step) * step; v <= max + 1e-9 * step; v += step)
        out.push(Number(v.toPrecision(12)));
    return out;
}
/** Direct labels at line ends, pushed apart so they never overlap (min 12 px). */
function endLabels(labels) {
    const sorted = [...labels].sort((a, b) => a.y - b.y);
    for (let k = 1; k < sorted.length; k++)
        sorted[k].y = Math.max(sorted[k].y, sorted[k - 1].y + 12);
    return sorted;
}
function LineChart({ title, stages, series, digits, lang, stageLabel, yMin, yMax }) {
    const clip = useId();
    const [hover, setHover] = useState(null);
    const W = 460, H = 220, m = { l: 48, r: series.length > 1 && series.length <= 4 ? 84 : 12, t: 10, b: 30 };
    const all = series.flatMap((s) => s.values);
    const lo = yMin ?? Math.min(...all), hi = yMax ?? Math.max(...all);
    const pad = yMin === undefined ? (hi - lo || 1) * 0.08 : 0;
    const y0 = lo - pad, y1 = hi + pad;
    const sx = (s) => m.l + ((s - stages[0]) / (stages[stages.length - 1] - stages[0] || 1)) * (W - m.l - m.r);
    const sy = (v) => m.t + (1 - (v - y0) / (y1 - y0 || 1)) * (H - m.t - m.b);
    const yTicks = useMemo(() => niceTicks(y0, y1, 4), [y0, y1]);
    const step = yTicks.length > 1 ? yTicks[1] - yTicks[0] : 1;
    const tickDecimals = (String(Number(step.toPrecision(6))).split(".")[1] ?? "").length;
    const xStep = (stages[stages.length - 1] - stages[0]) / 6 || 1;
    const xDecimals = Math.min(4, Math.max(0, -Math.floor(Math.log10(xStep)) + 1));
    const integerAxis = stages.every((v) => Number.isInteger(v));
    const xTicks = useMemo(() => niceTicks(stages[0], stages[stages.length - 1], 6).filter((v) => !integerAxis || Number.isInteger(v)), [stages, integerAxis]);
    const onMove = (e) => {
        const rect = e.currentTarget.ownerSVGElement.getBoundingClientRect();
        const px = ((e.clientX - rect.left) / rect.width) * W;
        let best = 0;
        stages.forEach((s, j) => { if (Math.abs(sx(s) - px) < Math.abs(sx(stages[best]) - px))
            best = j; });
        setHover(best);
    };
    return (_jsxs("figure", { className: "relative m-0", children: [_jsx("figcaption", { className: "mb-1 text-xs font-medium text-muted", children: title }), series.length > 1 && (_jsx("ul", { className: "mb-1 flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted", "aria-hidden": true, children: series.map((s) => (_jsxs("li", { className: "flex items-center gap-1", children: [_jsx("span", { className: "inline-block h-0.5 w-3 rounded", style: { background: s.color } }), s.name] }, s.id))) })), _jsxs("svg", { viewBox: `0 0 ${W} ${H}`, className: "w-full", role: "img", "aria-label": title, children: [_jsx("defs", { children: _jsx("clipPath", { id: clip, children: _jsx("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b }) }) }), yTicks.map((v) => (_jsxs("g", { children: [_jsx("line", { x1: m.l, x2: W - m.r, y1: sy(v), y2: sy(v), stroke: "var(--opd-border)", strokeWidth: 1 }), _jsx("text", { x: m.l - 6, y: sy(v), dy: "0.32em", textAnchor: "end", fontSize: 10, fill: "var(--opd-text-muted)", fontFamily: "var(--opd-font-num)", children: formatNumber(v, lang, tickDecimals) })] }, v))), xTicks.map((v) => (_jsx("text", { x: sx(v), y: H - m.b + 14, textAnchor: "middle", fontSize: 10, fill: "var(--opd-text-muted)", fontFamily: "var(--opd-font-num)", children: formatNumber(v, lang, integerAxis ? 0 : xDecimals) }, v))), _jsx("text", { x: (m.l + W - m.r) / 2, y: H - 2, textAnchor: "middle", fontSize: 10, fill: "var(--opd-text-muted)", children: stageLabel }), _jsx("g", { clipPath: `url(#${clip})`, children: series.map((s) => (_jsx("polyline", { fill: "none", stroke: s.color, strokeWidth: 2, strokeLinejoin: "round", strokeLinecap: "round", points: s.values.map((v, j) => `${sx(stages[j])},${sy(v)}`).join(" ") }, s.id))) }), series.length > 1 && series.length <= 4 && endLabels(series.map((s) => ({ id: s.id, name: s.name, y: sy(s.values[s.values.length - 1]) }))).map((l) => (_jsx("text", { x: W - m.r + 6, y: l.y, dy: "0.32em", fontSize: 10, fill: "var(--opd-text-muted)", children: l.name }, l.id))), hover !== null && (_jsxs("g", { pointerEvents: "none", children: [_jsx("line", { x1: sx(stages[hover]), x2: sx(stages[hover]), y1: m.t, y2: H - m.b, stroke: "var(--opd-text-subtle)", strokeWidth: 1 }), series.map((s) => (_jsx("circle", { cx: sx(stages[hover]), cy: sy(s.values[hover]), r: 4, fill: s.color, stroke: "var(--opd-surface)", strokeWidth: 2 }, s.id)))] })), _jsx("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent", onMouseMove: onMove, onMouseLeave: () => setHover(null) })] }), hover !== null && (_jsxs("div", { role: "tooltip", style: sx(stages[hover]) > W * 0.55 ? { left: `${(m.l / W) * 100 + 1}%` } : { right: `${(m.r / W) * 100 + 1}%` }, className: "pointer-events-none absolute top-10 rounded-sm border border-border bg-surface px-2 py-1 text-xs shadow-[var(--opd-shadow)]", children: [_jsxs("div", { className: "text-muted", children: [stageLabel, " ", _jsx("span", { className: "num text-text", children: formatNumber(stages[hover], lang, integerAxis ? 0 : 4) })] }), series.map((s) => (_jsxs("div", { className: "flex items-center gap-1.5", children: [_jsx("span", { className: "inline-block size-2 rounded-full", style: { background: s.color } }), _jsx("span", { className: "text-muted", children: s.name }), _jsx("span", { className: "num ml-auto pl-2 text-text", children: formatNumber(s.values[hover], lang, digits) })] }, s.id)))] }))] }));
}
