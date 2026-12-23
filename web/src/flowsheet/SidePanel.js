import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Trash2, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import { UnitResultList } from "@/results/UnitResults";
import { useRun } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { UnitSymbol, symbolKey } from "./icons";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { specUnit, unitDef } from "./catalog";
import { issuesForUnit } from "./useIssues";
import { SymbolPicker } from "./SymbolPicker";
import { UnitHints } from "./UnitHints";
import { RateLawTerms } from "./RateLawTerms";
import { SharesEditor } from "./SharesEditor";
import { massFractions, meanMolarMass, moleFractions, withoutMolarMass } from "@/opd/mass";
import { GoalCard } from "@/goals/DesignGoals";
import { goalFor } from "@/goals/goals";
import { isOpen } from "@/assignment/assignment";
import { useSelection } from "@/state/SelectionProvider";
/** Right-hand panel: settings of the selected unit or stream. A double click opens them in a window (T169). */
export function SidePanel({ selection, issues, onDeleted }) {
    const { t } = useTranslation();
    const { doc, readOnly } = useFlowsheet();
    const unit = selection?.kind === "unit" ? doc.units.find((u) => u.id === selection.id) : undefined;
    const stream = selection?.kind === "stream" ? doc.streams.find((s) => s.id === selection.id) : undefined;
    const goal = goalFor(doc);
    const { settings } = useSelection();
    // One place to edit at a time: while its window is open, the panel only names the unit.
    const inWindow = !!settings && settings.kind === selection?.kind && settings.id === selection.id;
    const { sideTab } = useWorkspace();
    const { run, stale } = useRun();
    const results = run.state === "done" && !stale ? run.results : null;
    const hasResults = !!(unit && Object.keys(results?.units[unit.id] ?? {}).length > 0) || !!(stream && results?.streams[stream.id]);
    // A calculated stream has no inputs, so it goes straight to its results.
    const calculated = !!stream && doc.units.find((u) => u.id === stream.from.unit)?.type !== "feed";
    const tabbed = hasResults && !calculated;
    const showResults = hasResults && (calculated || sideTab === "results");
    return (_jsxs("aside", { "data-inspector": true, tabIndex: -1, "aria-label": unit ? `${t("flowsheet.unit")} ${unit.id}` : stream ? `${t("flowsheet.stream")} ${stream.id}` : t("flowsheet.unit"), className: "flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto bg-surface-muted p-4", children: [(unit || stream) && _jsx(PanelHeader, { unit: unit, stream: stream, onDeleted: onDeleted }), inWindow ? _jsx("p", { className: "text-sm text-muted", children: t("settings.in_window") }) : _jsxs(_Fragment, { children: [tabbed && (_jsx("div", { role: "tablist", "aria-label": t("panel.tabs"), className: "-mt-1 flex border-b border-border-strong", children: ["inputs", "results"].map((key) => (_jsx("button", { type: "button", role: "tab", "aria-selected": sideTab === key, onClick: () => setWorkspace({ sideTab: key }), className: cn("-mb-px border-b-2 px-3 py-1 text-sm", sideTab === key ? "border-accent font-medium" : "border-transparent text-muted hover:text-text"), children: t(`panel.${key}`) }, key))) })), showResults && stream ? _jsx(StreamResults, { state: results.streams[stream.id], doc: doc })
                        : showResults && unit ? _jsx("div", { className: "rounded-md border border-border bg-surface p-3", children: _jsx(UnitResultList, { values: results.units[unit.id] }) })
                            : null, _jsx("fieldset", { disabled: readOnly, hidden: showResults, className: cn("m-0 min-w-0 flex-col gap-4 border-0 p-0", showResults ? "hidden" : "flex"), children: unit ? (_jsx(UnitPanel, { unit: unit, issues: issues })) : stream ? (_jsx(StreamInputs, { stream: stream })) : (_jsxs(_Fragment, { children: [goal && _jsx(GoalCard, { goal: goal, doc: doc }), _jsxs("div", { className: "flex items-center gap-2 text-sm font-semibold", children: [_jsx(SlidersHorizontal, { size: 16, className: "text-accent" }), t("studio.right")] }), _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.panel_empty") }), _jsx("dl", { className: "rounded-lg border border-border bg-surface px-3 text-xs", children: [["components", doc.components.length], ["thermo", doc.thermo.package], ["flowsheet", doc.units.length]]
                                        .map(([key, value]) => _jsxs("div", { className: "flex justify-between border-b border-border py-3 last:border-none", children: [_jsx("dt", { children: key === "flowsheet" ? t("flowsheet.palette") : t(`steps.${key}`) }), _jsx("dd", { className: "num font-medium", children: value })] }, key)) })] })) })] })] }));
}
/** Drawing, name and id of the selected unit or stream, with the delete button. */
function PanelHeader({ unit, stream, onDeleted }) {
    const { t } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    const { run, stale } = useRun();
    const key = unit && symbolKey(unit, run.state === "done" && !stale ? run.results?.units[unit.id] : undefined, doc.layout?.[unit.id]?.symbol);
    const text = unit ? t("flowsheet.delete_unit") : t("flowsheet.delete_stream");
    return (_jsxs("header", { className: "flex items-start gap-3", children: [key && _jsx("span", { className: "flex h-16 w-16 shrink-0 items-center justify-center rounded-md border border-border bg-surface p-1", children: _jsx(UnitSymbol, { type: key, color: doc.layout?.[unit.id]?.color, className: "size-full" }) }), _jsxs("div", { className: "min-w-0 flex-1", children: [_jsx("p", { className: "text-xs text-muted", children: unit ? t(`units.${unit.type}`) : t("flowsheet.stream") }), _jsx("h2", { className: "num text-lg font-semibold leading-6", children: (unit ?? stream).id }), unit?.label && _jsx("p", { className: "truncate text-xs text-muted", children: unit.label }), stream && (_jsx("p", { className: "num text-xs text-muted", children: t("flowsheet.from_to", { from: `${stream.from.unit}.${stream.from.port}`, to: `${stream.to.unit}.${stream.to.port}` }) }))] }), _jsx(Button, { variant: "ghost", size: "sm", "aria-label": text, title: text, disabled: readOnly || !!doc.assignment, onClick: () => { dispatch(unit ? { type: "remove_unit", id: unit.id } : { type: "remove_stream", id: stream.id }); onDeleted(); }, children: _jsx(Trash2, { "aria-hidden": true }) })] }));
}
/** State and composition of a solved stream. */
export function StreamResults({ state, doc }) {
    const { i18n } = useTranslation();
    const quantities = Object.fromEntries(["temperature", "pressure", "molar_flow", "vapor_fraction"]
        .flatMap((name) => (state[name] ? [[name, state[name]]] : [])));
    return (_jsxs("div", { className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-3", children: [_jsx(UnitResultList, { values: quantities }), _jsx("dl", { className: "grid grid-cols-[1fr_auto] gap-x-2 border-t border-border pt-2 text-sm", children: doc.components.map((c) => (_jsxs("div", { className: "contents", children: [_jsxs("dt", { className: "text-muted", children: ["x ", c.name] }), _jsx("dd", { className: "num text-right", children: formatNumber(state.mole_fractions?.[c.id] ?? 0, i18n.resolvedLanguage, 4) })] }, c.id))) })] }));
}
function UnitPanel({ unit, issues }) {
    return (_jsxs(_Fragment, { children: [_jsx(SymbolPicker, { unit: unit }, `${unit.id}-symbol`), _jsx(UnitInputs, { unit: unit }), hasSpecific(unit.type) && _jsx(UnitSpecific, { unit: unit }), _jsx(UnitIssues, { unit: unit, issues: issues })] }));
}
/** Inputs every unit has: label, specifications, feed or split. */
export function UnitInputs({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const def = unitDef(unit.type);
    // Rates per kg of catalyst size the reactor by its catalyst mass; the volume is then optional.
    const laws = unit.type === "cstr" || unit.type === "pfr" ? unit.options?.reactions ?? [] : [];
    const byCatalyst = laws.length > 0 && laws.every((law) => law.per === "catalyst_mass");
    const assigned = !!doc.assignment;
    const columnMetric = unit.type === "distillation_column" ? unit.options?.column_target_metric : undefined;
    const adjusted = columnMetric === "purity" ? "reflux_ratio" : columnMetric === "recovery" ? "distillate_rate" : undefined;
    return (_jsxs(_Fragment, { children: [_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.label"), _jsx("input", { defaultValue: unit.label ?? "", onBlur: (e) => dispatch({ type: "set_label", id: unit.id, label: e.target.value }), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text" }, unit.id)] }), _jsx(UnitHints, { type: unit.type }), assigned && _jsx("p", { className: "rounded-md border border-border bg-surface px-3 py-2 text-xs text-muted", children: t("assignment.panel_note") }), def?.groups.filter((g) => g.key !== adjusted).map((g) => _jsx(SpecGroupEditor, { unit: unit, group: g.key === "volume" && byCatalyst ? { ...g, optional: true } : g, locked: assigned && !g.options.some((o) => isOpen(doc, "unit", unit.id, o)) }, `${unit.id}-${g.key}-${byCatalyst}`)), unit.type === "distillation_column" && ["in2", "in3"]
                .filter((port) => doc.streams.some((stream) => stream.to.unit === unit.id && stream.to.port === port))
                .map((port) => {
                const name = `feed_stage_${port}`;
                return _jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: "feed_stage", value: unit.specs?.[name]?.value, disabled: assigned && !isOpen(doc, "unit", unit.id, name), onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                        quantity: value === null ? null : { value, unit: "1" } }) }, `${unit.id}-${name}`);
            }), unit.type === "distillation_column" && ["liquid_side_draw", "vapor_side_draw"]
                .filter((port) => doc.streams.some((stream) => stream.from.unit === unit.id && stream.from.port === port))
                .map((port) => (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t(`flowsheet.ports.${port}`) }), ["stage", "rate"].map((field) => {
                        const name = `${port}_${field}`;
                        return _jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: field === "stage" ? "feed_stage" : "molar_flow", value: unit.specs?.[name]?.value, disabled: assigned && !isOpen(doc, "unit", unit.id, name), onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                                quantity: value === null ? null : { value, unit: field === "stage" ? "1" : "mol/s" } }) }, `${unit.id}-${name}`);
                    })] }, port))), unit.type === "splitter" && _jsx(SplitterEditor, { unit: unit }), unit.type === "feed" && _jsx(FeedEditor, { unit: unit })] }));
}
/** Unit types with settings of their own: reactions, kinetics, geometry, sizing, column design. */
const SPECIFIC = new Set(["conversion_reactor", "equilibrium_reactor", "cstr", "pfr", "shortcut_column", "distillation_column",
    "component_splitter", "yield_reactor", "heat_exchanger", "flash", "valve", "pump", "compressor", "polytropic_compressor", "multistage_compressor"]);
export const hasSpecific = (type) => SPECIFIC.has(type);
/** Settings only this kind of equipment has. */
export function UnitSpecific({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    return (_jsxs("fieldset", { disabled: !!doc.assignment, className: "m-0 flex min-w-0 flex-col gap-4 border-0 p-0", children: [unit.type === "conversion_reactor" && _jsx(ReactionsEditor, { unit: unit }), (unit.type === "component_splitter" || unit.type === "yield_reactor") && _jsx(SharesEditor, { unit: unit }, unit.id), unit.type === "shortcut_column" && _jsx(KeysEditor, { unit: unit }), unit.type === "distillation_column" && (_jsxs(_Fragment, { children: [_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.condenser_type.label"), _jsxs("select", { value: unit.options?.condenser_type === "partial" ? "partial" : "total", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { condenser_type: e.target.value } }), className: "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text", children: [_jsx("option", { value: "total", children: t("flowsheet.condenser_type.total") }), _jsx("option", { value: "partial", children: t("flowsheet.condenser_type.partial") })] })] }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.reboiler_type.label"), _jsxs("select", { value: unit.options?.reboiler_type === "thermosiphon" ? "thermosiphon" : "kettle", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { reboiler_type: e.target.value } }), className: "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text", children: [_jsx("option", { value: "kettle", children: t("flowsheet.reboiler_type.kettle") }), _jsx("option", { value: "thermosiphon", children: t("flowsheet.reboiler_type.thermosiphon") })] })] }), unit.options?.reboiler_type === "thermosiphon" && (_jsx(QuantityField, { label: t("flowsheet.specs.reboiler_vapor_fraction"), name: "vapor_fraction", value: unit.specs?.reboiler_vapor_fraction?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name: "reboiler_vapor_fraction",
                            quantity: value === null ? null : { value, unit: "1" } }) }))] })), unit.type === "distillation_column" && _jsx(ColumnTargetEditor, { unit: unit }), unit.type === "distillation_column" && _jsx(ColumnSizingEditor, { unit: unit }), (unit.type === "cstr" || unit.type === "pfr") && _jsx(KineticsEditor, { unit: unit }), unit.type === "equilibrium_reactor" && _jsx(EquilibriumEditor, { unit: unit }), unit.type === "heat_exchanger" && (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.flow_direction.label"), _jsxs("select", { value: unit.options?.flow === "co_current" ? "co_current" : "counter_current", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { flow: e.target.value } }), className: "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text", children: [_jsx("option", { value: "counter_current", children: t("flowsheet.flow_direction.counter_current") }), _jsx("option", { value: "co_current", children: t("flowsheet.flow_direction.co_current") })] })] })), unit.type === "heat_exchanger" && _jsx(GeometryEditor, { unit: unit }), unit.type === "heat_exchanger" && _jsx(ZonesEditor, { unit: unit }), unit.type === "flash" && _jsx(VesselSizingEditor, { unit: unit }), unit.type === "valve" && _jsx(ValveSizingEditor, { unit: unit }), ["pump", "compressor", "polytropic_compressor", "multistage_compressor"].includes(unit.type)
                && _jsx(DriverSizingEditor, { unit: unit })] }));
}
/** What the engine still misses, or reports, about a unit. */
export function UnitIssues({ unit, issues }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const own = issues ? issuesForUnit(unit.id, doc, issues) : null;
    if (!own)
        return null;
    return (_jsxs("section", { className: "flex flex-col gap-1", children: [_jsx("h3", { className: "text-sm font-semibold", children: t("flowsheet.issues") }), own.length === 0 ? (_jsx("p", { className: "text-sm text-ok", children: t("flowsheet.no_issues") })) : (_jsx("ul", { className: "flex flex-col gap-1 text-sm", children: own.map((i, k) => (_jsx("li", { className: i.severity === "error" ? "text-error" : "text-warn", children: issueText(t, i) }, k))) }))] }));
}
/** Translate an engine issue; list parameters are joined, spec names translated. */
export function issueText(t, issue) {
    const params = { target: issue.target?.id ?? "", ...issue.params };
    for (const [k, v] of Object.entries(params))
        if (Array.isArray(v))
            params[k] = v.join(", ");
    if (typeof params.spec === "string") {
        params.spec = params.spec
            .split(" / ")
            .map((s) => t(`flowsheet.specs.${s}`, { defaultValue: s }))
            .join(" / ");
    }
    return t(issue.message_key, params);
}
function ColumnTargetEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const metric = unit.options?.column_target_metric ?? "fixed";
    const config = (key, value) => {
        dispatch({ type: "set_options", id: unit.id, options: { [key]: value } });
    };
    const selectClass = "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text";
    const bounds = metric === "purity" ? ["target_reflux_min", "target_reflux_max"]
        : ["target_distillate_min", "target_distillate_max"];
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.column_target.label") }), _jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.column_target.metric"), _jsx("select", { value: String(metric), className: selectClass, onChange: (e) => config("column_target_metric", e.target.value), children: ["fixed", "purity", "recovery"].map((mode) => (_jsx("option", { value: mode, children: t(`flowsheet.column_target.${mode}`) }, mode))) })] }), (metric === "purity" || metric === "recovery") && (_jsxs(_Fragment, { children: [_jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.column_target.component"), _jsxs("select", { value: String(unit.options?.column_target_component ?? ""), className: selectClass, onChange: (e) => config("column_target_component", e.target.value), children: [_jsx("option", { value: "", children: t("flowsheet.column_target.choose") }), doc.components.map((c) => _jsx("option", { value: c.id, children: c.name }, c.id))] })] }), _jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.column_target.product"), _jsxs("select", { value: String(unit.options?.column_target_product ?? "distillate"), className: selectClass, onChange: (e) => config("column_target_product", e.target.value), children: [_jsx("option", { value: "distillate", children: t("flowsheet.ports.distillate") }), _jsx("option", { value: "bottoms", children: t("flowsheet.ports.bottoms") })] })] }), ["column_target_fraction", ...bounds].map((name) => (_jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: name, value: unit.specs?.[name]?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                            quantity: value === null ? null : { value, unit: specUnit(name) || "1" } }) }, `${unit.id}-${name}`)))] }))] }));
}
function SpecGroupEditor({ unit, group, locked }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const given = group.options.find((o) => unit.specs?.[o] !== undefined);
    const [choice, setChoice] = useState(given ?? (group.optional ? "" : group.options[0]));
    const active = given ?? choice;
    const single = group.options.length === 1;
    return (_jsxs("fieldset", { disabled: locked, className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t(`flowsheet.groups.${group.key}`) }), !(single && !group.optional) && (_jsxs("div", { role: "radiogroup", className: "flex flex-wrap gap-x-3 gap-y-1", children: [group.optional && (_jsxs("label", { className: "flex items-center gap-1 text-sm", children: [_jsx("input", { type: "radio", checked: active === "", className: "accent-[var(--opd-accent)]", onChange: () => { setChoice(""); if (given)
                                    dispatch({ type: "set_spec", id: unit.id, name: given, quantity: null }); } }), t(`flowsheet.none_label.${group.key}`, { defaultValue: t("flowsheet.none") })] })), group.options.map((o) => (_jsxs("label", { className: "flex items-center gap-1 text-sm", children: [_jsx("input", { type: "radio", checked: active === o, className: "accent-[var(--opd-accent)]", onChange: () => {
                                    setChoice(o);
                                    if (given && given !== o)
                                        dispatch({ type: "set_spec", id: unit.id, name: given, quantity: null });
                                } }), t(`flowsheet.specs.${o}`)] }, o)))] })), active && (_jsx(QuantityField, { label: t(`flowsheet.specs.${active}`), name: active, value: unit.specs?.[active]?.value, onCommit: (v) => dispatch({
                    type: "set_spec", id: unit.id, name: active,
                    quantity: v === null ? null : { value: v, unit: specUnit(active) },
                    exclusive: group.options.filter((o) => o !== active),
                }) }))] }));
}
function SplitterEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const connected = doc.streams.filter((s) => s.from.unit === unit.id).map((s) => s.from.port).sort();
    if (connected.length < 2)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.split_connect") });
    const rest = connected[connected.length - 1];
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [connected.slice(0, -1).map((port) => (_jsx(QuantityField, { label: t("flowsheet.split_to", { port: t(`flowsheet.ports.${port}`) }), name: "fraction", value: unit.specs?.[`split_${port}`]?.value, disabled: !isOpen(doc, "unit", unit.id, `split_${port}`), onCommit: (v) => dispatch({ type: "set_spec", id: unit.id, name: `split_${port}`, quantity: v === null ? null : { value: v, unit: "1" } }) }, port))), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.split_rest", { port: t(`flowsheet.ports.${rest}`) }) })] }));
}
function FeedEditor({ unit }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const stream = doc.streams.find((s) => s.from.unit === unit.id);
    if (!stream)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.feed_connect_first") });
    return _jsx(FeedStreamEditor, { stream: stream, doc: doc });
}
function FeedStreamEditor({ stream, doc }) {
    const { t, i18n } = useTranslation();
    const { dispatch } = useFlowsheet();
    const st = stream.state ?? {};
    const [thermal, setThermal] = useState(st.vapor_fraction ? "vapor_fraction" : "temperature");
    const fractions = st.mole_fractions ?? {};
    const sum = Object.values(fractions).reduce((a, b) => a + b, 0);
    const open = (name) => isOpen(doc, "stream", stream.id, name);
    const { feedBasis } = useWorkspace();
    const unknown = withoutMolarMass(doc.components);
    const mass = feedBasis === "mass" && unknown.length === 0;
    const shown = mass ? massFractions(fractions, doc.components) : fractions;
    const mean = meanMolarMass(fractions, doc.components);
    /** Mass basis: a new composition keeps the mass flow, so the molar flow follows. */
    const setComposition = (next) => {
        if (!Object.keys(next).length)
            return dispatch({ type: "set_composition", id: stream.id, fractions: null });
        const x = mass ? moleFractions(next, doc.components) : next;
        const after = meanMolarMass(x, doc.components);
        const flow = mass && mean && after && st.molar_flow && open("molar_flow") ? { molar_flow: { value: (st.molar_flow.value * mean) / after, unit: "mol/s" } } : {};
        dispatch({ type: "set_composition", id: stream.id, fractions: x, ...flow });
    };
    const setField = (field, v, exclusive) => dispatch({ type: "set_stream_state", id: stream.id, field, quantity: v === null ? null : { value: v, unit: specUnit(field) }, exclusive });
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsxs("legend", { className: "px-1 text-sm font-semibold", children: [t("flowsheet.feed_conditions"), " ", _jsxs("span", { className: "num font-normal text-muted", children: ["(", stream.id, ")"] })] }), _jsx("div", { role: "radiogroup", "aria-label": t("flowsheet.thermal_state"), className: "flex gap-3", children: ["temperature", "vapor_fraction"].map((o) => (_jsxs("label", { className: "flex items-center gap-1 text-sm", children: [_jsx("input", { type: "radio", checked: thermal === o, className: "accent-[var(--opd-accent)]", disabled: !!doc.assignment, onChange: () => { setThermal(o); const other = o === "temperature" ? "vapor_fraction" : "temperature"; if (st[other])
                                setField(other, null); } }), t(`flowsheet.specs.${o}`)] }, o))) }), _jsx(QuantityField, { label: t(`flowsheet.specs.${thermal}`), name: thermal, value: st[thermal]?.value, disabled: !open(thermal), onCommit: (v) => setField(thermal, v, [thermal === "temperature" ? "vapor_fraction" : "temperature"]) }), _jsx(QuantityField, { label: t("flowsheet.specs.pressure"), name: "pressure", value: st.pressure?.value, disabled: !open("pressure"), onCommit: (v) => setField("pressure", v) }), mass ? (_jsx(QuantityField, { label: t("properties.mass_flow"), name: "mass_flow", value: st.molar_flow && mean ? st.molar_flow.value * mean : undefined, disabled: !open("molar_flow") || !mean, onCommit: (v) => setField("molar_flow", v === null ? null : v / mean) })) : (_jsx(QuantityField, { label: t("flowsheet.specs.molar_flow"), name: "molar_flow", value: st.molar_flow?.value, disabled: !open("molar_flow"), onCommit: (v) => setField("molar_flow", v) })), _jsx("h4", { className: "mt-2 text-sm font-semibold", children: t(mass ? "flowsheet.composition_mass" : "flowsheet.composition") }), doc.components.length > 0 && (_jsx("div", { role: "radiogroup", "aria-label": t("flowsheet.basis.label"), className: "flex gap-3", children: ["mole", "mass"].map((o) => (_jsxs("label", { className: "flex items-center gap-1 text-sm", children: [_jsx("input", { type: "radio", checked: (mass ? "mass" : "mole") === o, className: "accent-[var(--opd-accent)]", disabled: o === "mass" && unknown.length > 0, onChange: () => setWorkspace({ feedBasis: o }) }), t(`flowsheet.basis.${o}`)] }, o))) })), mass && !mean && _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.basis.composition_first") }), unknown.length > 0 && _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.basis.no_molar_mass", { names: unknown.map((c) => c.name).join(", ") }) }), doc.components.length === 0 ? (_jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") })) : (_jsxs(_Fragment, { children: [doc.components.map((c) => (_jsx(QuantityField, { label: c.name, name: "fraction", value: shown[c.id], disabled: !open("mole_fractions"), onCommit: (v) => {
                            const next = { ...shown };
                            if (v === null)
                                delete next[c.id];
                            else
                                next[c.id] = v;
                            setComposition(next);
                        } }, c.id))), _jsxs("div", { className: "flex items-center justify-between", children: [_jsx("span", { className: Math.abs(sum - 1) > 1e-6 ? "num text-sm text-warn" : "num text-sm text-muted", children: t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) }) }), _jsx(Button, { variant: "secondary", size: "sm", disabled: !open("mole_fractions") || sum <= 0 || Math.abs(sum - 1) < 1e-12, onClick: () => dispatch({ type: "set_composition", id: stream.id,
                                    fractions: Object.fromEntries(Object.entries(fractions).map(([k, x]) => [k, x / sum])) }), children: t("flowsheet.normalize") })] })] }))] }));
}
export function StreamInputs({ stream }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const source = doc.units.find((u) => u.id === stream.from.unit);
    return (_jsx(_Fragment, { children: source?.type === "feed" ? _jsx(FeedStreamEditor, { stream: stream, doc: doc }) : _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.calculated") }) }));
}
function ReactionsEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const reactions = unit.options?.reactions ?? [];
    const save = (next) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
    const update = (k, patch) => save(reactions.map((r, i) => (i === k ? { ...r, ...patch } : r)));
    if (doc.components.length === 0)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") });
    return (_jsxs("fieldset", { className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.specs.reactions") }), reactions.map((r, k) => (_jsxs("div", { className: "flex flex-col gap-1.5 border-b border-border pb-3 last:border-0 last:pb-0", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsx("span", { className: "text-sm font-medium", children: t("flowsheet.reaction_n", { n: k + 1 }) }), _jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("flowsheet.remove_reaction", { n: k + 1 }), onClick: () => save(reactions.filter((_, i) => i !== k)), children: _jsx(Trash2, { "aria-hidden": true }) })] }), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.stoich_hint") }), doc.components.map((c) => (_jsx(QuantityField, { label: `ν ${c.name}`, name: "number", value: r.stoichiometry[c.id], onCommit: (v) => {
                            const stoich = { ...r.stoichiometry };
                            if (v === null || v === 0)
                                delete stoich[c.id];
                            else
                                stoich[c.id] = v;
                            update(k, { stoichiometry: stoich });
                        } }, c.id))), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.key_component"), _jsxs("select", { value: r.key, onChange: (e) => update(k, { key: e.target.value }), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: [_jsx("option", { value: "", children: "\u2013" }), doc.components.map((c) => _jsx("option", { value: c.id, children: c.name }, c.id))] })] }), _jsx(QuantityField, { label: t("flowsheet.conversion"), name: "fraction", value: r.conversion, onCommit: (v) => update(k, { conversion: v ?? 0 }) })] }, k))), _jsx(Button, { variant: "secondary", size: "sm", onClick: () => save([...reactions, { stoichiometry: {}, key: "", conversion: 0.5 }]), children: t("flowsheet.add_reaction") })] }));
}
function KeysEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    if (doc.components.length === 0)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") });
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.keys") }), ["light_key", "heavy_key"].map((key) => (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t(`flowsheet.specs.${key}`), _jsxs("select", { value: unit.options?.[key] ?? "", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { [key]: e.target.value || undefined } }), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: [_jsx("option", { value: "", children: "\u2013" }), doc.components.map((c) => _jsx("option", { value: c.id, children: c.name }, c.id))] })] }, key))), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.column_note") })] }));
}
function KineticsEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const reactions = unit.options?.reactions ?? [];
    const phase = unit.options?.phase ?? "gas";
    const save = (next) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
    const update = (k, patch) => save(reactions.map((r, i) => (i === k ? { ...r, ...patch } : r)));
    const setMap = (k, key, cid, v) => {
        const map = { ...reactions[k][key] };
        if (v === null || v === 0)
            delete map[cid];
        else
            map[cid] = v;
        update(k, { [key]: map });
    };
    if (doc.components.length === 0)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") });
    return (_jsxs("fieldset", { className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.kinetics") }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.phase"), _jsxs("select", { value: phase, onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { phase: e.target.value } }), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: [_jsx("option", { value: "gas", children: t("flowsheet.phase_gas") }), _jsx("option", { value: "liquid", children: t("flowsheet.phase_liquid") })] })] }), reactions.some((r) => r.per === "catalyst_mass") && (_jsx(QuantityField, { label: t("flowsheet.specs.catalyst_mass"), name: "catalyst_mass", value: unit.specs?.catalyst_mass?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name: "catalyst_mass", quantity: value === null ? null : { value, unit: "kg" } }) })), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.rate_hint") }), reactions.map((r, k) => (_jsxs("div", { className: "flex flex-col gap-1.5 border-t border-border pt-3", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsx("span", { className: "text-sm font-medium", children: t("flowsheet.reaction_n", { n: k + 1 }) }), _jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("flowsheet.remove_reaction", { n: k + 1 }), onClick: () => save(reactions.filter((_, i) => i !== k)), children: _jsx(Trash2, { "aria-hidden": true }) })] }), doc.components.map((c) => (_jsx(QuantityField, { label: `ν ${c.name}`, name: "number", value: r.stoichiometry[c.id], onCommit: (v) => setMap(k, "stoichiometry", c.id, v) }, `nu-${c.id}`))), _jsx(QuantityField, { label: t("flowsheet.k0"), name: "rate_constant", value: r.k0, onCommit: (v) => update(k, { k0: v ?? 0 }) }), _jsx(QuantityField, { label: t("flowsheet.Ea"), name: "activation_energy", value: r.Ea, onCommit: (v) => update(k, { Ea: v ?? 0 }) }), doc.components.map((c) => (_jsx(QuantityField, { label: t("flowsheet.order_of", { name: c.name }), name: "order", value: r.orders[c.id], onCommit: (v) => setMap(k, "orders", c.id, v) }, `n-${c.id}`))), _jsx(RateLawTerms, { law: r, gas: phase === "gas", components: doc.components, onChange: (patch) => update(k, patch) })] }, k))), _jsx(Button, { variant: "secondary", size: "sm", onClick: () => save([...reactions, { stoichiometry: {}, k0: 1, Ea: 0, orders: {} }]), children: t("flowsheet.add_reaction") })] }));
}
function EquilibriumEditor({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const reactions = unit.options?.reactions ?? [];
    const phase = unit.options?.phase ?? "gas";
    const save = (next) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
    const update = (k, r) => save(reactions.map((x, i) => (i === k ? r : x)));
    if (doc.components.length === 0)
        return _jsx("p", { className: "text-sm text-muted", children: t("flowsheet.no_components") });
    return (_jsxs("fieldset", { className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.specs.reactions") }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.phase"), _jsxs("select", { value: phase, onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { phase: e.target.value } }), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: [_jsx("option", { value: "gas", children: t("flowsheet.phase_gas") }), _jsx("option", { value: "liquid", children: t("flowsheet.phase_liquid") })] })] }), _jsx("p", { className: "text-xs text-muted", children: t(phase === "liquid" ? "flowsheet.equilibrium_hint_liquid" : "flowsheet.equilibrium_hint") }), reactions.map((r, k) => (_jsxs("div", { className: "flex flex-col gap-1.5 border-t border-border pt-3", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsx("span", { className: "text-sm font-medium", children: t("flowsheet.reaction_n", { n: k + 1 }) }), _jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("flowsheet.remove_reaction", { n: k + 1 }), onClick: () => save(reactions.filter((_, i) => i !== k)), children: _jsx(Trash2, { "aria-hidden": true }) })] }), doc.components.map((c) => (_jsx(QuantityField, { label: `ν ${c.name}`, name: "number", value: r.stoichiometry[c.id], onCommit: (v) => {
                            const st = { ...r.stoichiometry };
                            if (v === null || v === 0)
                                delete st[c.id];
                            else
                                st[c.id] = v;
                            update(k, { ...r, stoichiometry: st });
                        } }, c.id))), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.k_source"), _jsxs("select", { value: r.ln_k ? "correlation" : "formation", onChange: (e) => {
                                    const next = { stoichiometry: r.stoichiometry };
                                    if (e.target.value === "correlation")
                                        next.ln_k = { a: 0 };
                                    update(k, next);
                                }, className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: [_jsx("option", { value: "formation", children: t("flowsheet.k_formation") }), _jsx("option", { value: "correlation", children: t("flowsheet.k_correlation") })] })] }), r.ln_k && (_jsxs(_Fragment, { children: [_jsx("p", { className: "text-xs text-muted", children: t("flowsheet.k_correlation_hint") }), ["a", "b", "c"].map((name) => (_jsx(QuantityField, { label: t(`flowsheet.k_coef_${name}`), name: "number", value: r.ln_k?.[name], onCommit: (v) => {
                                    const lnk = { ...r.ln_k };
                                    if (v === null || v === 0)
                                        delete lnk[name];
                                    else
                                        lnk[name] = v;
                                    update(k, { ...r, ln_k: Object.keys(lnk).length ? lnk : { a: 0 } });
                                } }, name)))] }))] }, k))), _jsx(Button, { variant: "secondary", size: "sm", onClick: () => save([...reactions, { stoichiometry: {} }]), children: t("flowsheet.add_reaction") })] }));
}
/** Number of equal-duty zones of a heat exchanger (engine default 10; phase changes add zones). */
function ColumnSizingEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const internals = unit.options?.column_internals ?? "none";
    const fields = internals === "trays" ? ["column_vapor_velocity", "column_tray_spacing", "column_tray_efficiency"]
        : internals === "packing" ? ["column_vapor_velocity", "column_hetp"] : [];
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.column_sizing.label") }), _jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.column_sizing.internals"), _jsx("select", { value: String(internals), className: "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { column_internals: e.target.value } }), children: ["none", "trays", "packing"].map((mode) => (_jsx("option", { value: mode, children: t(`flowsheet.column_sizing.${mode}`) }, mode))) })] }), fields.map((name) => (_jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: name, value: unit.specs?.[name]?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                    quantity: value === null ? null : { value, unit: specUnit(name) } }) }, `${unit.id}-${name}`)))] }));
}
function VesselSizingEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const enabled = unit.options?.vessel_sizing === true;
    const fields = ["vessel_k_factor", "vessel_retention_time", "vessel_height_ratio", "vessel_liquid_level"];
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.vessel_sizing.label") }), _jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: enabled, className: "accent-[var(--opd-accent)]", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { vessel_sizing: e.target.checked } }) }), t("flowsheet.vessel_sizing.enable")] }), enabled && fields.map((name) => (_jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: name, value: unit.specs?.[name]?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                    quantity: value === null ? null : { value, unit: specUnit(name) || "1" } }) }, `${unit.id}-${name}`)))] }));
}
function ValveSizingEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const mode = unit.options?.valve_sizing ?? "none";
    const fields = ["valve_diameter", "valve_fl", "valve_fd"];
    if (mode === "gas")
        fields.push("valve_xt");
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.valve_sizing.label") }), _jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.valve_sizing.service"), _jsx("select", { value: String(mode), className: "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text", onChange: (e) => dispatch({ type: "set_options", id: unit.id, options: { valve_sizing: e.target.value } }), children: ["none", "liquid", "gas"].map((service) => (_jsx("option", { value: service, children: t(`flowsheet.valve_sizing.${service}`) }, service))) })] }), mode !== "none" && fields.map((name) => (_jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: name, value: unit.specs?.[name]?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                    quantity: value === null ? null : { value, unit: specUnit(name) } }) }, `${unit.id}-${name}`)))] }));
}
function DriverSizingEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.driver_sizing") }), ["shaft_design_factor", "driver_efficiency"].map((name) => (_jsx(QuantityField, { label: t(`flowsheet.specs.${name}`), name: name, value: unit.specs?.[name]?.value, onCommit: (value) => dispatch({ type: "set_spec", id: unit.id, name,
                    quantity: value === null ? null : { value, unit: specUnit(name) } }) }, `${unit.id}-${name}`)))] }));
}
function ZonesEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const zones = unit.options?.zones;
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.zone_analysis") }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.specs.zones"), _jsx("input", { type: "number", min: 1, max: 100, step: 1, inputMode: "numeric", placeholder: "10", value: zones ?? "", onChange: (e) => {
                            const v = e.target.value === "" ? undefined : Math.round(Number(e.target.value));
                            dispatch({ type: "set_options", id: unit.id, options: { zones: v !== undefined && Number.isFinite(v) ? v : undefined } });
                        }, className: "num h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-right text-sm text-text" })] }), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.zones_hint") })] }));
}
/** Starting geometry when the user switches shell-and-tube on (SI; 19 mm tubes, 2 passes). */
const DEFAULT_GEOMETRY = {
    tube_outer_diameter: 0.019, tube_inner_diameter: 0.0148, tube_length: 4.88, tube_count: 160, tube_passes: 2,
    pitch: 0.0254, layout: "triangular", shell_inner_diameter: 0.489, baffle_spacing: 0.2, tube_side: "cold",
};
const GEOMETRY_FIELDS = ["tube_outer_diameter", "tube_inner_diameter", "tube_length", "tube_count", "pitch",
    "shell_inner_diameter", "baffle_spacing", "wall_conductivity", "fouling_tube", "fouling_shell"];
const BELL_FIELDS = ["crossflow_area", "crossflow_tube_fraction", "shell_leakage_area", "tube_leakage_area",
    "bundle_bypass_fraction", "seal_strips", "crossflow_rows", "total_rows"];
/** Optional shell-and-tube geometry. */
function GeometryEditor({ unit }) {
    const { t } = useTranslation();
    const { dispatch } = useFlowsheet();
    const geometry = unit.options?.geometry;
    const bell = geometry?.bell;
    const set = (next) => dispatch({ type: "set_options", id: unit.id, options: { geometry: next } });
    const select = "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
    return (_jsxs("fieldset", { className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-3", children: [_jsx("legend", { className: "px-1 text-sm font-semibold", children: t("flowsheet.geometry") }), _jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: !!geometry, onChange: (e) => set(e.target.checked ? { ...DEFAULT_GEOMETRY } : undefined) }), t("flowsheet.geometry_enable")] }), _jsx("p", { className: "text-xs text-muted", children: t("flowsheet.geometry_hint") }), geometry && (_jsxs(_Fragment, { children: [_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.geometry_fields.tube_side"), _jsxs("select", { value: geometry.tube_side ?? "cold", className: select, onChange: (e) => set({ ...geometry, tube_side: e.target.value }), children: [_jsx("option", { value: "cold", children: t("flowsheet.geometry_fields.side_cold") }), _jsx("option", { value: "hot", children: t("flowsheet.geometry_fields.side_hot") })] })] }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.geometry_fields.tube_passes"), _jsx("select", { value: String(geometry.tube_passes ?? 1), className: select, onChange: (e) => set({ ...geometry, tube_passes: Number(e.target.value) }), children: [1, 2, 4, 6, 8].map((n) => _jsx("option", { value: n, children: n }, n)) })] }), _jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [t("flowsheet.geometry_fields.layout"), _jsxs("select", { value: geometry.layout ?? "triangular", className: select, onChange: (e) => set({ ...geometry, layout: e.target.value }), children: [_jsx("option", { value: "triangular", children: t("flowsheet.geometry_fields.triangular") }), _jsx("option", { value: "square", children: t("flowsheet.geometry_fields.square") })] })] }), GEOMETRY_FIELDS.map((name) => (_jsx(QuantityField, { label: t(`flowsheet.geometry_fields.${name}`), name: name, value: geometry[name], onCommit: (v) => {
                            const next = { ...geometry };
                            if (v === null)
                                delete next[name];
                            else
                                next[name] = name === "tube_count" ? Math.round(v) : v;
                            set(next);
                        } }, name))), _jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: !!bell, onChange: (e) => {
                                    const next = { ...geometry };
                                    if (e.target.checked)
                                        next.bell = { shell_leakage_area: 0, tube_leakage_area: 0,
                                            bundle_bypass_fraction: 0, seal_strips: 0 };
                                    else
                                        delete next.bell;
                                    set(next);
                                } }), t("flowsheet.bell.label")] }), bell && (_jsxs(_Fragment, { children: [_jsx("p", { className: "text-xs text-muted", children: t("flowsheet.bell.hint") }), BELL_FIELDS.map((name) => (_jsx(QuantityField, { label: t(`flowsheet.bell.${name}`), name: name, value: bell[name], onCommit: (v) => {
                                    const next = { ...bell };
                                    if (v === null)
                                        delete next[name];
                                    else
                                        next[name] = v;
                                    set({ ...geometry, bell: next });
                                } }, name)))] }))] }))] }));
}
