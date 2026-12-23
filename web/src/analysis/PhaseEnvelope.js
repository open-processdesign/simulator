import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";
/** P–T envelope of a mixture with its critical point (T143B). */
export function PhaseEnvelope() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { outcome, run, ready } = useCalculation("diagram");
    const [fractions, setFractions] = useState(() => {
        const feed = doc.streams.find((s) => s.state?.mole_fractions)?.state?.mole_fractions;
        return feed ? { ...feed } : Object.fromEntries(doc.components.map((c) => [c.id, 1 / doc.components.length]));
    });
    const used = doc.components.filter((c) => (fractions[c.id] ?? 0) > 0);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, onRun: () => void run(doc, { type: "envelope", mole_fractions: fractions }), blocked: !["PR", "SRK", "PCSAFT", "CPA"].includes(doc.thermo.package) ? t("issues.envelope_needs_eos") : used.length < 2 ? t("issues.envelope_needs_mixture") : undefined, inputs: _jsxs(_Fragment, { children: [doc.components.map((c) => (_jsx(QuantityField, { label: c.name, name: "fraction", value: fractions[c.id], onCommit: (v) => setFractions({ ...fractions, [c.id]: v ?? 0 }) }, c.id))), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.envelope.help") })] }), children: (result) => _jsx(Envelope, { result: result }) }));
}
function Envelope({ result }) {
    const { t } = useTranslation();
    const units = useUnits();
    const { temperature, pressure } = result.columns;
    const points = temperature.values.map((T, k) => [units.toDisplay("temperature", T), units.toDisplay("pressure", pressure.values[k])]);
    const split = result.bubble_from;
    const { critical } = result;
    const xs = points.map((p) => p[0]);
    return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                    { label: t("analysis.envelope.critical_temperature"), kind: "temperature", value: critical?.temperature.value ?? null },
                    { label: t("analysis.envelope.critical_pressure"), kind: "pressure", value: critical?.pressure.value ?? null },
                    { label: t("analysis.envelope.cricondentherm"), kind: "temperature", value: result.cricondentherm?.temperature.value ?? null },
                    { label: t("analysis.envelope.cricondenbar"), kind: "pressure", value: result.cricondenbar?.pressure.value ?? null }
                ] }), _jsx(Card, { title: t("analysis.envelope.title"), children: _jsx(XYChart, { title: t("analysis.envelope.title"), xRange: [Math.min(...xs), Math.max(...xs)], xLabel: `${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`, yLabel: `${t("flowsheet.specs.pressure")} [${units.unit("pressure")}]`, lines: [{ id: "bubble", name: t("analysis.phase.bubble"), color: "var(--opd-series-1)", points: points.slice(Math.max(split - 1, 0)).reverse() },
                        { id: "dew", name: t("analysis.phase.dew"), color: "var(--opd-series-2)", points: points.slice(0, split) }], marks: critical ? [{ x: units.toDisplay("temperature", critical.temperature.value), y: units.toDisplay("pressure", critical.pressure.value), label: t("analysis.envelope.critical") }] : [] }) })] }));
}
