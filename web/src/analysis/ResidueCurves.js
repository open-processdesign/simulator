import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { TernaryChart } from "./charts";
import { Card, Choice, ToolLayout, rowsOf, useCalculation } from "./shared";
/** Residue curve map of three components with azeotropes, boundaries and the two-liquid region. */
export function ResidueCurves() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { outcome, run, ready } = useCalculation("diagram");
    const [ids, setIds] = useState([0, 1, 2].map((k) => doc.components[k]?.id ?? ""));
    const [pressure, setPressure] = useState(101325);
    const [asked, setAsked] = useState(ids);
    const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => { setAsked(ids); void run(doc, { type: "residue_curves", components: ids, pressure }); }, blocked: options.length < 3 ? t("analysis.need_components", { count: 3 }) : new Set(ids).size < 3 ? t("analysis.different") : undefined, inputs: _jsxs(_Fragment, { children: [ids.map((id, k) => (_jsx(Choice, { label: t(`analysis.residue.corner_${k + 1}`), value: id, options: options, onChange: (v) => setIds(ids.map((old, j) => (j === k ? v : old))) }, k))), _jsx(QuantityField, { label: t("flowsheet.specs.pressure"), name: "pressure", value: pressure, onCommit: (v) => v && setPressure(v) })] }), children: (result) => _jsx(ResidueMap, { result: result, ids: asked, names: asked.map((id) => doc.components.find((c) => c.id === id)?.name ?? id) }) }));
}
function ResidueMap({ result, ids, names }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const lang = i18n.resolvedLanguage;
    const T = (v) => `${formatNumber(units.toDisplay("temperature", v), lang, 1)} ${units.unit("temperature")}`;
    const phases = (result.boiling_tie_lines ?? []).map((c) => [1, 2].map((p) => rowsOf(c, ids.map((id) => `x${p}_${id}`))));
    const ties = phases.flatMap(([a, b]) => a.map((x, k) => ({ points: [x, b[k]], kind: "tie" })).filter((_, k) => k % 5 === 0));
    const points = result.singular_points ?? [];
    const x = (p) => ids.map((id) => p.composition[id].value);
    return (_jsxs("div", { className: "flex flex-col gap-4 2xl:flex-row 2xl:items-start", children: [_jsxs(Card, { children: [_jsx(TernaryChart, { title: t("analysis.residue.title"), names: names, region: phases.map(([a, b]) => [...a, ...[...b].reverse()]), paths: [...ties, ...(result.curves ?? []).map((c) => ({ kind: c.kind, points: rowsOf(c.columns, ids.map((id) => `x_${id}`)) }))], marks: points.map((p) => ({ x: x(p), kind: p.type, label: T(p.temperature.value) })) }), _jsxs("ul", { className: "flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted", children: [_jsxs("li", { className: "flex items-center gap-1.5", children: [_jsx("span", { className: "h-0.5 w-4 bg-[var(--opd-series-1)]" }), t("analysis.residue.curve")] }), _jsxs("li", { className: "flex items-center gap-1.5", children: [_jsx("span", { className: "h-[3px] w-4 bg-text" }), t("analysis.residue.boundary")] }), ties.length > 0 && _jsxs("li", { className: "flex items-center gap-1.5", children: [_jsx("span", { className: "h-3 w-4 border border-[var(--opd-series-2)] bg-[color-mix(in_srgb,var(--opd-series-2)_15%,transparent)]" }), t("analysis.residue.two_liquids")] })] })] }), _jsx(Card, { title: t("analysis.residue.points"), children: _jsxs("table", { className: "text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsx("tr", { children: [t("analysis.residue.point"), ...names, units.unit("temperature")].map((h, k) => _jsx("th", { className: `px-2 py-1.5 font-medium ${k ? "text-right" : "text-left"}`, children: h }, h)) }) }), _jsx("tbody", { children: points.map((p, k) => (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsxs("td", { className: "px-2 py-1", children: [t(p.azeotrope ? (p.liquid_phases === 2 ? "analysis.residue.heteroazeotrope" : "analysis.azeotrope") : "analysis.residue.pure"), _jsx("span", { className: "block text-xs text-muted", children: t(`analysis.residue.${p.type}`) })] }), x(p).map((v, j) => _jsx("td", { className: "num px-2 py-1 text-right", children: formatNumber(v, lang, 3) }, j)), _jsx("td", { className: "num px-2 py-1 text-right", children: formatNumber(units.toDisplay("temperature", p.temperature.value), lang, 1) })] }, k))) })] }) })] }));
}
