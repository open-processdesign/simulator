import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { Card, KeyFigures, ToolLayout, useCalculation } from "./shared";
const HOUR = 3600;
const select = "h-7 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";
export function useSolved() {
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const { t } = useTranslation();
    const results = run.state === "done" && !stale ? run.results : null;
    return { document: { ...doc, results }, blocked: results ? undefined : t("analysis.hydraulics.need_run") };
}
/** Writes an answer to the economics inputs of the flowsheet. */
function UseInEconomics({ input, label }) {
    const { t } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    if (readOnly || doc.assignment)
        return null;
    const saved = Object.entries(input).every(([k, v]) => doc.economics?.[k] === v);
    return (_jsxs("div", { className: "flex items-center gap-3", children: [_jsx(Button, { type: "button", size: "sm", disabled: saved, onClick: () => dispatch({ type: "set_economics", input }), children: label }), _jsx("span", { role: "status", className: "text-sm text-muted", children: saved && t("analysis.costs.saved") })] }));
}
export function Grid({ headers, rows }) {
    return (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsx("tr", { children: headers.map((h, k) => _jsx("th", { className: `px-2 py-1.5 font-medium ${k < 2 ? "text-left" : "text-right"}`, children: h }, h)) }) }), _jsx("tbody", { children: rows.map(({ key, cells }) => (_jsx("tr", { className: "border-b border-border last:border-b-0", children: cells.map((c, k) => _jsx("td", { className: `px-2 py-1 ${k < 2 ? "text-left" : "num text-right"}`, children: c }, k)) }, key))) })] }) }));
}
export function useShow() {
    const { i18n } = useTranslation();
    const units = useUnits();
    return (kind, value, digits) => value === undefined ? "–" : formatNumber(units.toDisplay(kind, value), i18n.resolvedLanguage, digits ?? units.digits(kind));
}
/** Utilities for every duty and power, with their yearly cost and CO₂ (T153B). */
export function Utilities() {
    const { t } = useTranslation();
    const units = useUnits();
    const show = useShow();
    const { document, blocked } = useSolved();
    const { outcome, run, ready } = useCalculation("utilities");
    const [settings, setSettings] = useState({ approach: 10, operating_time: 8000 * HOUR, motor_efficiency: 0.95 });
    const [prices, setPrices] = useState({});
    const [assignments, setAssignments] = useState({});
    const [catalogue, setCatalogue] = useState();
    const calculate = async (chosen = assignments) => {
        // A choice for a load that is no longer on the flowsheet would be refused.
        const present = Object.fromEntries(Object.entries(chosen).filter(([id]) => document.units.some((u) => id.startsWith(`${u.id}/`))));
        const result = await run(document, { ...settings, assignments: present,
            utilities: Object.fromEntries(Object.entries(prices).map(([id, price]) => [id, { price }])) });
        if (result?.catalogue)
            setCatalogue(result.catalogue);
        // A changed flowsheet can turn a chosen utility into a wrong one; the next calculation starts from the automatic choice.
        if (result && !result.ok)
            setAssignments({});
    };
    const assign = (load, utility) => {
        const { [load]: _old, ...rest } = assignments;
        const next = utility ? { ...rest, [load]: utility } : rest;
        setAssignments(next);
        void calculate(next);
    };
    const name = (id) => t(`analysis.utilities.names.${id}`);
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void calculate(), inputs: _jsxs(_Fragment, { children: [_jsx(QuantityField, { label: t("analysis.utilities.hours"), name: "number", value: settings.operating_time / HOUR, onCommit: (v) => v && setSettings({ ...settings, operating_time: v * HOUR }) }), _jsx(QuantityField, { label: t("analysis.utilities.approach"), name: "temperature_difference", value: settings.approach, onCommit: (v) => v && setSettings({ ...settings, approach: v }) }), _jsx(QuantityField, { label: t("analysis.utilities.motor_efficiency"), name: "fraction", value: settings.motor_efficiency, onCommit: (v) => v && setSettings({ ...settings, motor_efficiency: v }) }), _jsxs("details", { className: "text-sm", children: [_jsx("summary", { className: "cursor-pointer text-muted", children: t("analysis.utilities.prices") }), _jsx("div", { className: "mt-2 flex flex-col gap-2", children: catalogue ? Object.entries(catalogue).map(([id, u]) => (_jsx(QuantityField, { label: name(id), name: "energy_price", value: prices[id] ?? u.price.value, onCommit: (v) => v !== null && setPrices({ ...prices, [id]: v }) }, id))) : _jsx("p", { className: "text-xs text-subtle", children: t("analysis.utilities.prices_later") }) })] }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.utilities.help") })] }), children: (result) => (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [
                        { label: t("analysis.utilities.annual_cost"), kind: "money", value: result.totals.annual_cost.value },
                        { label: t("analysis.utilities.annual_co2"), kind: "emission", value: result.totals.annual_co2.value }
                    ] }), _jsxs(Card, { title: t("analysis.utilities.loads"), children: [_jsx(Grid, { headers: [t("analysis.utilities.load"), t("analysis.utilities.utility"), `${t("flowsheet.specs.duty")} [${units.unit("power")}]`,
                                `${t("analysis.utilities.range")} [${units.unit("temperature")}]`, `${t("analysis.utilities.flow")} [${units.unit("mass_flow")}]`,
                                `${t("analysis.utilities.cost")} [${units.unit("money")}]`, `CO₂ [${units.unit("emission")}]`], rows: result.loads.map((load) => ({ key: load.id, cells: [
                                    `${load.unit} · ${t(`flowsheet.specs.${load.result}`)}`,
                                    load.kind === "heating" || load.kind === "cooling" ? (_jsxs("select", { "aria-label": `${t("analysis.utilities.utility")} ${load.id}`, className: select, value: assignments[load.id] ?? "", onChange: (e) => assign(load.id, e.target.value), children: [_jsx("option", { value: "", children: t("analysis.utilities.automatic", { name: assignments[load.id] || !load.utility ? "" : `: ${name(load.utility)}` }) }), Object.entries(result.catalogue).filter(([, u]) => u.kind === load.kind).map(([id]) => _jsx("option", { value: id, children: name(id) }, id))] })) : load.utility ? name(load.utility) : t(`analysis.utilities.${load.kind}`),
                                    show("power", load.duty.value),
                                    load.low_temperature ? [load.low_temperature, load.high_temperature].map((T) => show("temperature", T.value, 0)).filter((v, k, all) => !k || v !== all[0]).join(" … ") : "–",
                                    show("mass_flow", load.mass_flow?.value), show("money", load.annual_cost?.value), show("emission", load.annual_co2?.value)
                                ] })) }), _jsx(UseInEconomics, { label: t("analysis.utilities.use"), input: { annual_opex: Math.round(result.totals.annual_cost.value) } })] })] })) }));
}
/** Cost of every item of equipment and the capital it adds up to (T154B). */
export function EquipmentCosts() {
    const { t } = useTranslation();
    const show = useShow();
    const { document, blocked } = useSolved();
    const { outcome, run, ready } = useCalculation("costing");
    const [settings, setSettings] = useState(() => ({
        cepci: document.economics?.estimate_cepci ?? 397, heat_transfer_coefficient: 500, column_extra_height: 4
    }));
    const [materials, setMaterials] = useState({});
    const calculate = (chosen = materials) => run(document, { ...settings,
        materials: Object.fromEntries(Object.entries(chosen).filter(([id]) => document.units.some((u) => u.id === id))) });
    const field = (key, kind) => (_jsx(QuantityField, { label: t(`analysis.costs.${key}`), name: kind, value: settings[key], onCommit: (v) => v && setSettings({ ...settings, [key]: v }) }));
    const size = (row) => `${show("number", row.size.value)} ${row.size.unit.replace(/(\D)2$/, "$1²").replace(/(\D)3$/, "$1³")}`;
    return (_jsx(ToolLayout, { outcome: outcome, ready: ready, blocked: blocked, onRun: () => void calculate(), inputs: _jsxs(_Fragment, { children: [field("cepci", "number"), _jsx("p", { className: "-mt-1 text-xs text-subtle", children: t("analysis.costs.cepci_help") }), field("heat_transfer_coefficient", "htc"), field("column_extra_height", "length"), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.costs.help") })] }), children: (result) => {
            const totals = result.totals, purchase = totals.purchase_cost.value;
            return (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: ["purchase_cost", "bare_module_cost", "total_module_cost", "grassroots_cost"].map((key) => ({ label: t(`analysis.costs.${key}`), kind: "money", value: totals[key].value })) }), _jsxs(Card, { title: t("analysis.costs.table"), children: [_jsx(Grid, { headers: [t("flowsheet.unit"), t("analysis.costs.item"), t("analysis.costs.count"), t("analysis.costs.size"), t("analysis.costs.material"),
                                    `${t("analysis.costs.purchase")} [USD]`, `${t("analysis.costs.installed")} [USD]`], rows: result.equipment.map((row, k) => ({ key: String(k), cells: [row.unit, t(`analysis.costs.names.${row.equipment}`), row.items, size(row),
                                        result.equipment.findIndex((r) => r.unit === row.unit) === k ? (_jsx("select", { "aria-label": `${t("analysis.costs.material")} ${row.unit}`, className: select, value: materials[row.unit] ?? "CS", onChange: (e) => { const next = { ...materials, [row.unit]: e.target.value }; setMaterials(next); void calculate(next); }, children: ["CS", "SS"].map((m) => _jsx("option", { value: m, children: t(`analysis.costs.${m}`) }, m)) })) : t(`analysis.costs.${row.material}`),
                                        show("money", row.purchase_cost.value), show("money", row.bare_module_cost.value)] })) }), purchase > 0 && (_jsxs(_Fragment, { children: [_jsx("p", { className: "text-xs text-subtle", children: t("analysis.costs.use_help") }), _jsx(UseInEconomics, { label: t("analysis.costs.use"), input: { equipment_cost_source: "quoted", currency: "USD", reference_purchase_cost: Math.round(purchase),
                                            reference_cepci: result.cepci, estimate_cepci: result.cepci, installation_factor: Number((totals.total_module_cost.value / purchase).toFixed(4)) } })] }))] })] }));
        } }));
}
