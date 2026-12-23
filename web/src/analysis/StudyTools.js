import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout } from "./shared";
import { inputOptions, keyOf, namesIn, outputOptions, spaced, withParts } from "./study";
const field = "h-7 w-full rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";
export function useNames() {
    const { t } = useTranslation();
    const units = useUnits();
    const short = (v) => v.kind === "formula" ? v.id : v.kind === "plant" ? t(`analysis.study.plant.${v.id}.${v.field}`)
        : t(`flowsheet.specs.${v.field}`, { defaultValue: t(`properties.${v.field}`, { defaultValue: v.field }) });
    return {
        short,
        label: (v) => (v.kind === "unit" || v.kind === "stream" ? `${v.id} · ${short(v)}` : short(v)),
        /** Display unit and value; a field without a unit kind keeps the engine's SI unit. */
        unit: (v, si = "1") => { const u = units.unit(v.field); return u !== "–" ? u : si === "1" ? "" : si; },
        show: (v, value) => units.toDisplay(v.field, value),
    };
}
/** One of the quantities of the flowsheet, grouped by unit and stream. */
export function VariableChoice({ label, value, options, onChange }) {
    const { t } = useTranslation();
    const names = useNames();
    const groups = [...new Set(options.map((o) => o.group))];
    const current = value ? keyOf(value) : "";
    return (_jsxs("label", { className: "flex flex-col gap-1 text-sm text-muted", children: [label, _jsxs("select", { className: field, value: current, onChange: (e) => onChange(options.find((o) => keyOf(o.variable) === e.target.value)), children: [_jsx("option", { value: "", children: t("analysis.study.choose") }), value && !options.some((o) => keyOf(o.variable) === current) && _jsx("option", { value: current, children: names.label(value) }), groups.map((g) => (_jsx("optgroup", { label: t(`analysis.study.groups.${g}`, { defaultValue: g }), children: options.filter((o) => o.group === g).map((o) => _jsx("option", { value: keyOf(o.variable), children: names.label(o.variable) }, keyOf(o.variable))) }, g)))] })] }));
}
export function List({ title, items, onChange, blank, max, children }) {
    const { t } = useTranslation();
    return (_jsxs(_Fragment, { children: [items.map((item, k) => (_jsxs("fieldset", { className: "flex flex-col gap-2 border-t border-border pt-2.5", children: [_jsxs("div", { className: "flex items-center justify-between text-xs font-medium text-subtle", children: [title, " ", k + 1, _jsx(Button, { type: "button", variant: "ghost", size: "sm", "aria-label": t("analysis.study.remove", { name: `${title} ${k + 1}` }), onClick: () => onChange(items.filter((_, i) => i !== k)), children: _jsx(Trash2, { "aria-hidden": true }) })] }), children(item, (patch) => onChange(items.map((old, i) => (i === k ? { ...old, ...patch } : old))))] }, k))), _jsxs(Button, { type: "button", variant: "secondary", size: "sm", className: "self-start", disabled: items.length >= max, onClick: () => onChange([...items, blank]), children: [_jsx(Plus, { "aria-hidden": true }), title] })] }));
}
/** Lower and upper value in the unit of `variable`. */
export function Range({ variable, item, set, labels = ["analysis.study.lower", "analysis.study.upper"] }) {
    const { t } = useTranslation();
    return _jsx(_Fragment, { children: ["lower", "upper"].map((k, n) => (_jsx(QuantityField, { label: t(labels[n]), name: variable?.field ?? "number", value: item[k], onCommit: (v) => set({ [k]: v ?? undefined }) }, k + (variable ? keyOf(variable) : "")))) });
}
/**
 * The four study tools edit a draft. Calculate writes it to the flowsheet and starts an ordinary
 * run, because the engine solves the study around the flowsheet.
 */
function StudyTool({ owns, parts, saved, inputs, children }) {
    const { t } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    const { run, stale, start } = useRun();
    const { status } = useEngine();
    const { label } = useNames();
    const [pending, setPending] = useState(false);
    useEffect(() => {
        if (!pending)
            return;
        setPending(false);
        void start();
    }, [pending, start]);
    const outcome = run.state === "running" || pending ? { state: "running" } : run.state === "failed" ? { state: "failed", error: run.error }
        : run.state === "done" && !stale && doc.study ? { state: "done", result: { ok: !!run.results?.study, issues: run.issues, columns: owns.includes("sensitivity") ? columnsOf(run.results?.study?.sensitivity, label) : undefined } } : { state: "idle" };
    const others = Object.keys(doc.study ?? {}).filter((k) => !owns.includes(k));
    return (_jsx(ToolLayout, { outcome: outcome, ready: status.state === "ready" && run.state !== "running", blocked: readOnly || doc.assignment ? t("analysis.study.locked") : parts ? undefined : t("analysis.study.incomplete"), onRun: () => { dispatch({ type: "set_study", study: withParts(doc.study, parts) }); setPending(true); }, inputs: _jsxs(_Fragment, { children: [inputs, _jsx("p", { className: "text-xs text-subtle", children: t("analysis.study.help") }), others.length > 0 && _jsx("p", { className: "text-xs text-subtle", children: t("analysis.study.others", { names: others.map((k) => t(`analysis.study.parts.${k}`)).join(", ") }) }), saved && !readOnly && !doc.assignment && (_jsx(Button, { type: "button", variant: "ghost", size: "sm", className: "self-start", onClick: () => dispatch({ type: "set_study",
                        study: withParts(doc.study, Object.fromEntries(owns.map((k) => [k, undefined]))) }), children: t("analysis.study.delete") }))] }), children: () => run.state === "done" && run.results?.study && children(run.results.study) }));
}
/** The sweep as columns for the table and CSV; a point that failed has only its input. */
function columnsOf(sweep, label) {
    if (!sweep)
        return undefined;
    const first = sweep.rows.find((r) => "outputs" in r);
    return Object.fromEntries([["input", { label: label(sweep.input), unit: sweep.rows[0].input.unit, values: sweep.rows.map((r) => r.input.value) }],
        ...sweep.outputs.map((v, k) => [`output_${k}`, { label: label(v), unit: first && "outputs" in first ? first.outputs[k].unit : "1",
                values: sweep.rows.map((r) => ("outputs" in r ? r.outputs[k].value : null)) }])]);
}
export function useOptions() {
    const { doc } = useFlowsheet();
    const { run } = useRun();
    const inputs = inputOptions(doc);
    const solved = run.state === "done" ? run.results : null;
    return { inputs, outputs: outputOptions(doc, solved), solved: !!solved };
}
export function NeedRun({ show }) {
    const { t } = useTranslation();
    return show ? _jsx("p", { className: "text-sm text-muted", children: t("analysis.study.need_run") }) : null;
}
/** One input over a range and what follows (T141). */
export function Sensitivity() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const names = useNames();
    const { inputs, outputs, solved } = useOptions();
    const old = doc.study?.sensitivity;
    const [variable, setVariable] = useState(old?.variable);
    const [range, setRange] = useState({ lower: old?.values[0], upper: old?.values.at(-1) });
    const [points, setPoints] = useState(old?.values.length ?? 11);
    const [observe, setObserve] = useState(old?.observe.map((v) => ({ variable: v })) ?? [{}]);
    const chosen = observe.flatMap((o) => (o.variable ? [o.variable] : []));
    const complete = variable && range.lower !== undefined && range.upper !== undefined && range.lower !== range.upper && chosen.length > 0 && chosen.length === observe.length;
    const parts = complete ? { sensitivity: { variable, values: spaced(range.lower, range.upper, points), observe: chosen } } : undefined;
    return (_jsx(StudyTool, { owns: ["sensitivity"], parts: parts, saved: !!old, inputs: _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.input"), value: variable, options: inputs, onChange: (o) => {
                        setVariable(o?.variable);
                        setRange(o?.value ? { lower: 0.8 * o.value, upper: 1.2 * o.value } : {});
                    } }), _jsx(Range, { variable: variable, item: range, set: (patch) => setRange({ ...range, ...patch }), labels: ["analysis.study.from", "analysis.study.to"] }), _jsx(QuantityField, { label: t("analysis.study.points"), name: "number", value: points, onCommit: (v) => v && setPoints(Math.min(Math.max(Math.round(v), 2), 101)) }), _jsx(NeedRun, { show: !solved }), _jsx(List, { title: t("analysis.study.output"), items: observe, onChange: setObserve, blank: {}, max: 6, children: (item, set) => _jsx(VariableChoice, { label: t("analysis.study.result"), value: item.variable, options: outputs, onChange: (o) => set({ variable: o?.variable }) }) })] }), children: (study) => study.sensitivity && _jsx(Sweep, { sweep: study.sensitivity, names: names }) }));
}
function Sweep({ sweep, names }) {
    const { t } = useTranslation();
    const solved = sweep.rows.flatMap((r) => ("error" in r ? [] : [r]));
    const failed = sweep.rows.length - solved.length;
    const unit = (v, si) => { const u = names.unit(v, si); return names.label(v) + (u && ` [${u}]`); };
    const ends = sweep.rows.map((r) => names.show(sweep.input, r.input.value));
    return (_jsxs(_Fragment, { children: [failed > 0 && _jsx("p", { className: "text-sm text-muted", children: t("analysis.study.failed", { count: failed }) }), _jsx("div", { className: "grid gap-4 2xl:grid-cols-2", children: solved.length > 0 && sweep.outputs.map((v, k) => (_jsx(Card, { title: names.label(v), children: _jsx(XYChart, { title: names.label(v), xLabel: unit(sweep.input, sweep.rows[0].input.unit), yLabel: unit(v, solved[0].outputs[k].unit), xRange: [Math.min(...ends), Math.max(...ends)], lines: [{ id: "line", name: names.label(v), color: `var(--opd-series-${k + 1})`,
                                points: solved.map((r) => [names.show(sweep.input, r.input.value), names.show(v, r.outputs[k].value)]) }] }) }, k))) })] }));
}
/** Inputs found from wanted results (Adjust) and inputs tied to others (Set) (T141). */
export function Targets() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const names = useNames();
    const { inputs, outputs, solved } = useOptions();
    const old = doc.study;
    const [targets, setTargets] = useState(() => old?.adjust?.map((a) => ({ ...a, target: a.target.value, unit: a.target.unit })) ?? (old?.sets ? [] : [{}]));
    const [links, setLinks] = useState(() => old?.sets?.map((s) => ({ factor: 1, offset: 0, ...s })) ?? []);
    const complete = targets.length + links.length > 0
        && targets.every((x) => x.variable && x.observe && x.target !== undefined && x.lower !== undefined && x.upper !== undefined && x.lower < x.upper)
        && links.every((x) => x.source && x.destination);
    const parts = complete ? {
        adjust: targets.map((x) => ({ variable: x.variable, observe: x.observe, target: { value: x.target, unit: x.unit }, lower: x.lower, upper: x.upper })),
        sets: links.map((x) => ({ source: x.source, destination: x.destination, factor: x.factor, offset: x.offset }))
    } : undefined;
    return (_jsx(StudyTool, { owns: ["adjust", "sets"], parts: parts, saved: !!(old?.adjust ?? old?.sets), inputs: _jsxs(_Fragment, { children: [_jsx(NeedRun, { show: !solved }), _jsx(List, { title: t("analysis.study.target"), items: targets, onChange: setTargets, blank: {}, max: 10, children: (item, set) => _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.result"), value: item.observe, options: outputs, onChange: (o) => set({ observe: o?.variable, unit: o?.unit, target: o?.value }) }), _jsx(QuantityField, { label: t("analysis.study.wanted"), name: item.observe?.field ?? "number", value: item.target, onCommit: (v) => set({ target: v ?? undefined }) }, item.observe && keyOf(item.observe)), _jsx(VariableChoice, { label: t("analysis.study.by_changing"), value: item.variable, options: inputs, onChange: (o) => set({ variable: o?.variable, lower: o?.value && 0.5 * o.value, upper: o?.value && 1.5 * o.value }) }), _jsx(Range, { variable: item.variable, item: item, set: set })] }) }), _jsx(List, { title: t("analysis.study.link"), items: links, onChange: setLinks, blank: { factor: 1, offset: 0 }, max: 20, children: (item, set) => _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.destination"), value: item.destination, options: inputs, onChange: (o) => set({ destination: o?.variable }) }), _jsx(VariableChoice, { label: t("analysis.study.source"), value: item.source, options: inputs, onChange: (o) => set({ source: o?.variable }) }), _jsx(QuantityField, { label: t("analysis.study.factor"), name: "number", value: item.factor, onCommit: (v) => v !== null && set({ factor: v }) }), _jsx(QuantityField, { label: t("analysis.study.offset"), name: "number", value: item.offset, onCommit: (v) => v !== null && set({ offset: v }) })] }) })] }), children: (study) => study.adjustments.length > 0 && (_jsx(Card, { title: t("analysis.study.found"), children: _jsx(Values, { rows: study.adjustments.flatMap((a) => [{ variable: a.input, q: a.value }, { variable: a.output, q: a.observed }]), names: names }) })) }));
}
function Values({ rows, names }) {
    const { i18n } = useTranslation();
    return (_jsx("table", { className: "max-w-xl text-sm", children: _jsx("tbody", { children: rows.map(({ variable, q, note }, k) => (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsxs("td", { className: "px-2 py-1.5", children: [names.label(variable), note && _jsx("span", { className: "block text-xs text-muted", children: note })] }), _jsx("td", { className: "num px-2 py-1.5 text-right", children: names.show(variable, q.value).toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 6 }) }), _jsx("td", { className: "num px-2 py-1.5 text-xs text-muted", children: names.unit(variable, q.unit) })] }, k))) }) }));
}
/** Own indicators, or inputs calculated from other inputs (T155B). */
export function Formulas() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const names = useNames();
    const { inputs, outputs, solved } = useOptions();
    const old = doc.study?.formulas;
    const [formulas, setFormulas] = useState(() => old?.map((f) => ({ unit: "1", variables: {}, ...f })) ?? [{ id: "F1", expression: "", unit: "1", variables: {} }]);
    const used = (f) => Object.fromEntries(namesIn(f.expression).flatMap((n) => (f.variables[n] ? [[n, f.variables[n]]] : [])));
    const complete = formulas.length > 0 && new Set(formulas.map((f) => f.id)).size === formulas.length
        && formulas.every((f) => /^[A-Za-z][\w-]*$/.test(f.id) && f.expression.trim() && Object.keys(used(f)).length === namesIn(f.expression).length);
    const next = Array.from({ length: formulas.length + 1 }, (_, k) => `F${k + 1}`).find((id) => !formulas.some((f) => f.id === id));
    const text = (label, value, onChange) => (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [label, _jsx("input", { className: "num h-7 w-44 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", value: value, onChange: (e) => onChange(e.target.value) })] }));
    return (_jsx(StudyTool, { owns: ["formulas"], parts: complete ? { formulas: formulas.map((f) => ({ ...f, unit: f.unit.trim() || "1", variables: used(f) })) } : undefined, saved: !!old, inputs: _jsxs(_Fragment, { children: [_jsx(NeedRun, { show: !solved }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.study.formula_help") }), _jsx(List, { title: t("analysis.study.formula"), items: formulas, onChange: setFormulas, blank: { id: next, expression: "", unit: "1", variables: {} }, max: 20, children: (item, set) => _jsxs(_Fragment, { children: [text(t("analysis.study.name"), item.id, (id) => set({ id })), _jsxs("label", { className: "flex flex-col gap-1 text-sm text-muted", children: [t("analysis.study.expression"), _jsx("input", { className: `num ${field}`, value: item.expression, placeholder: "a / (a + b)", onChange: (e) => set({ expression: e.target.value }) })] }), namesIn(item.expression).map((n) => (_jsx(VariableChoice, { label: `${n} =`, value: item.variables[n], options: item.destination ? inputs : outputs, onChange: (o) => { const { [n]: _old, ...rest } = item.variables; set({ variables: o ? { ...rest, [n]: o.variable } : rest }); } }, n))), text(t("analysis.study.unit"), item.unit, (unit) => set({ unit })), _jsx(VariableChoice, { label: t("analysis.study.write_to"), value: item.destination, options: inputs, onChange: (o) => set({ destination: o?.variable, ...(!!o === !!item.destination ? {} : { variables: {} }) }) })] }) })] }), children: (study) => (study.formulas?.length ?? 0) > 0 && (_jsx(Card, { title: t("analysis.study.values"), children: _jsx(Values, { rows: study.formulas.map((f) => ({ variable: { kind: "formula", id: f.id, field: "value" }, q: f.value })), names: names }) })) }));
}
/** Best values of up to five inputs (T155B). */
export function Optimiser() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const names = useNames();
    const { inputs, outputs, solved } = useOptions();
    const old = doc.study?.optimize;
    const [goal, setGoal] = useState(old?.goal ?? "minimize");
    const [objective, setObjective] = useState(old?.objective);
    const [variables, setVariables] = useState(old?.variables ?? [{}]);
    const [constraints, setConstraints] = useState(old?.constraints ?? []);
    const ordered = (x) => x.lower === undefined || x.upper === undefined || x.lower < x.upper;
    const complete = objective && variables.length > 0 && variables.every((x) => x.variable && x.lower !== undefined && x.upper !== undefined && ordered(x))
        && constraints.every((x) => x.observe && (x.lower !== undefined || x.upper !== undefined) && ordered(x));
    const parts = complete ? { optimize: { goal, objective, variables: variables, constraints: constraints } } : undefined;
    return (_jsx(StudyTool, { owns: ["optimize"], parts: parts, saved: !!old, inputs: _jsxs(_Fragment, { children: [_jsx(NeedRun, { show: !solved }), _jsx(Choice, { label: t("analysis.study.goal"), value: goal, onChange: (v) => setGoal(v), options: ["minimize", "maximize"].map((v) => ({ value: v, label: t(`analysis.study.${v}`) })) }), _jsx(VariableChoice, { label: t("analysis.study.objective"), value: objective, options: outputs, onChange: (o) => setObjective(o?.variable) }), _jsx(List, { title: t("analysis.study.input"), items: variables, onChange: setVariables, blank: {}, max: 5, children: (item, set) => _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.by_changing"), value: item.variable, options: inputs, onChange: (o) => set({ variable: o?.variable, lower: o?.value && 0.5 * o.value, upper: o?.value && 1.5 * o.value }) }), _jsx(Range, { variable: item.variable, item: item, set: set })] }) }), _jsx(List, { title: t("analysis.study.constraint"), items: constraints, onChange: setConstraints, blank: {}, max: 10, children: (item, set) => _jsxs(_Fragment, { children: [_jsx(VariableChoice, { label: t("analysis.study.result"), value: item.observe, options: outputs, onChange: (o) => set({ observe: o?.variable, lower: undefined, upper: undefined }) }), _jsx(Range, { variable: item.observe, item: item, set: set })] }) }), _jsx("p", { className: "text-xs text-subtle", children: t("analysis.study.optimiser_help") })] }), children: ({ optimum }) => optimum && (_jsxs(_Fragment, { children: [_jsx(KeyFigures, { items: [{ label: t("analysis.study.evaluations"), kind: "number", value: optimum.evaluations, digits: 0 },
                        { label: t("analysis.study.active"), kind: "number", value: optimum.active_constraints, digits: 0 }] }), _jsxs(Card, { title: t("analysis.study.best"), children: [_jsx(Values, { names: names, rows: [{ variable: optimum.objective.output, note: t(`analysis.study.${optimum.goal}`),
                                    q: { value: optimum.objective.value, unit: outputs.find((o) => keyOf(o.variable) === keyOf(optimum.objective.output))?.unit ?? "1" } },
                                ...optimum.variables.map((v) => ({ variable: v.input, q: v.value, note: v.at_bound ? t(`analysis.study.at_${v.at_bound}`) : undefined }))] }), optimum.failed > 0 && _jsx("p", { className: "text-xs text-subtle", children: t("analysis.study.failed", { count: optimum.failed }) })] })] })) }));
}
