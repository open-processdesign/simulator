import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";
/** T–x–y and P–x–y diagrams of a pair, each with its x–y diagram. */
export function PhaseDiagram() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { outcome, run, ready } = useCalculation("diagram");
    const [type, setType] = useState("txy");
    const [pair, setPair] = useState([doc.components[0]?.id ?? "", doc.components[1]?.id ?? ""]);
    const [pressure, setPressure] = useState(101325);
    const [temperature, setTemperature] = useState(350);
    const [asked, setAsked] = useState({ type: "txy", name: "" });
    const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
    const submit = () => {
        setAsked({ type, name: doc.components.find((c) => c.id === pair[0])?.name ?? pair[0] });
        void run(doc, { type, i: pair[0], j: pair[1], ...(type === "txy" ? { pressure } : { temperature }) });
    };
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: submit, blocked: options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different") : undefined, inputs: _jsxs(_Fragment, { children: [_jsx(Choice, { label: t("analysis.phase.type"), value: type, onChange: (v) => setType(v), options: ["txy", "pxy"].map((v) => ({ value: v, label: t(`analysis.phase.${v}`) })) }), _jsx(Choice, { label: t("analysis.phase.first"), value: pair[0], options: options, onChange: (v) => setPair([v, pair[1]]) }), _jsx(Choice, { label: t("analysis.phase.second"), value: pair[1], options: options, onChange: (v) => setPair([pair[0], v]) }), type === "txy"
                    ? _jsx(QuantityField, { label: t("flowsheet.specs.pressure"), name: "pressure", value: pressure, onCommit: (v) => v && setPressure(v) })
                    : _jsx(QuantityField, { label: t("flowsheet.specs.temperature"), name: "temperature", value: temperature, onCommit: (v) => v && setTemperature(v) })] }), children: (result) => _jsx(Diagrams, { result: result, ...asked }) }));
}
function Diagrams({ result, type, name }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const kind = type === "txy" ? "temperature" : "pressure";
    const c = result.columns;
    const show = (v) => units.toDisplay(kind, v);
    const points = (x, y, map = show) => c[x].values.flatMap((v, k) => (v === null || c[y].values[k] === null ? [] : [[v, map(c[y].values[k])]]));
    const lines = [
        { id: "bubble", name: t("analysis.phase.bubble"), color: "var(--opd-series-1)", points: points("x", "bubble") },
        { id: "dew", name: t("analysis.phase.dew"), color: "var(--opd-series-2)", points: points("y", "dew") }
    ];
    const azeotropes = (result.azeotropes ?? []).map((a) => ({ x: a.x.value, value: a[kind].value }));
    const label = (a) => `${t("analysis.azeotrope")} ${formatNumber(a.x, i18n.resolvedLanguage, 3)} · ${formatNumber(show(a.value), i18n.resolvedLanguage, units.digits(kind))} ${units.unit(kind)}`;
    return (_jsxs("div", { className: "grid gap-4 2xl:grid-cols-2", children: [_jsx(Card, { title: t(`analysis.phase.${type}`), children: _jsx(XYChart, { title: t(`analysis.phase.${type}`), lines: lines, xRange: [0, 1], xLabel: t("analysis.phase.fraction", { name }), yLabel: `${t(`flowsheet.specs.${kind}`)} [${units.unit(kind)}]`, marks: azeotropes.map((a) => ({ x: a.x, y: show(a.value), label: label(a) })) }) }), _jsx(Card, { title: t("analysis.phase.xy"), children: _jsx(XYChart, { title: t("analysis.phase.xy"), square: true, xRange: [0, 1], yRange: [0, 1], xLabel: t("analysis.phase.liquid", { name }), yLabel: t("analysis.phase.vapor", { name }), lines: [{ id: "xy", name: t("analysis.phase.equilibrium"), color: "var(--opd-series-1)", points: points("x", "y", (v) => v) },
                        { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] }], marks: azeotropes.map((a) => ({ x: a.x, y: a.x, label: t("analysis.azeotrope") })) }) })] }));
}
