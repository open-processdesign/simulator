import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";
/** McCabe–Thiele construction for a solved binary column (T144B). */
export function McCabeThiele() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run: solved, stale } = useRun();
    const { outcome, run, ready } = useCalculation("diagram");
    const columns = doc.units.filter((u) => u.type === "distillation_column" || u.type === "shortcut_column");
    const [unit, setUnit] = useState(columns[0]?.id ?? "");
    const results = solved.state === "done" && !stale ? solved.results : null;
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run({ ...doc, results }, { type: "mccabe_thiele", unit }), blocked: !columns.length ? t("analysis.mccabe.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined, inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.hydraulics.column"), value: unit, options: columns.map((u) => ({ value: u.id, label: u.id })), onChange: setUnit }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.mccabe.help") })] }), children: (result) => _jsx(Construction, { result: result, name: doc.components.find((c) => c.id === result.light)?.name ?? "" }) }));
}
function Construction({ result, name }) {
    const { t } = useTranslation();
    const c = result.columns, v = result.values;
    const at = (key) => v[key].value;
    const crossing = [at("crossing_x"), at("crossing_y")];
    const line = (id, color, points, extra = {}) => ({ id, name: t(`analysis.mccabe.${id}`), color, points, ...extra });
    const corner = (key) => [at(key), at(key)];
    const lines = [
        line("equilibrium", "var(--opd-series-1)", pointsOf(c.x, c.y)),
        line("operating", "var(--opd-series-3)", [corner("distillate_fraction"), crossing, corner("bottoms_fraction")]),
        line("feed", "var(--opd-series-4)", [corner("feed_fraction"), crossing]),
        ...(c.step_x.values.length ? [line("steps", "var(--opd-series-2)", pointsOf(c.step_x, c.step_y))] : []),
        ...(c.column_x ? [line("column", "var(--opd-text)", pointsOf(c.column_x, c.column_y), { dots: true })] : []),
        { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] }
    ];
    const figures = [["stages", 1], ["minimum_stages", 1], ["feed_stage", 0], ["feed_quality", 2],
        ["reflux_ratio", 2], ["minimum_reflux_ratio", 2], ["distillate_fraction", 4], ["bottoms_fraction", 4]];
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: figures.map(([key, digits]) => ({ label: t(`analysis.mccabe.${key}`), kind: "number", value: v[key]?.value ?? null, digits })) }), _jsxs(Card, { title: t("analysis.mccabe.chart"), children: [_jsx(XYChart, { title: t("analysis.mccabe.chart"), square: true, xRange: [0, 1], yRange: [0, 1], lines: lines, xLabel: t("analysis.phase.liquid", { name }), yLabel: t("analysis.phase.vapor", { name }) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.mccabe.note") })] })] }));
}
