import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Check, GraduationCap, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fileName } from "@/state/persistence";
import { shareUrl } from "@/state/share";
import { useUnits } from "@/units/UnitSetProvider";
import { downloadText } from "@/results/csv";
import { buildAssignment, checkTarget, listInputs, listTargets, resultValue, } from "./assignment";
const key = (r) => `${r.kind}:${r.id}:${r.name}:${"component" in r ? r.component ?? "" : ""}`;
function quantityLabel(t, name, component) {
    if (name === "mole_fraction")
        return `x ${component ?? ""}`;
    if (name === "mole_fractions")
        return t("flowsheet.composition");
    if (name.startsWith("split_"))
        return t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) });
    return t(`flowsheet.specs.${name}`, { defaultValue: name });
}
export function refLabel(t, r) {
    return `${r.id} · ${quantityLabel(t, r.name, "component" in r ? r.component : undefined)}`;
}
/** Under the top bar while an assignment is open (student view). */
export function AssignmentBanner() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const a = doc.assignment;
    if (!a)
        return null;
    return (_jsxs("div", { role: "region", "aria-label": t("assignment.banner_label"), className: "flex flex-col gap-1 border-b border-border bg-surface px-4 py-1.5 text-sm", children: [_jsxs("div", { className: "flex items-center gap-2", children: [_jsx(GraduationCap, { "aria-hidden": true, className: "size-4 text-accent" }), _jsx("span", { className: "font-medium", children: t("assignment.banner", { title: a.title }) }), _jsx("span", { className: "text-muted", children: t("assignment.banner_help", { n: a.inputs.length }) }), _jsx("a", { href: "#/results", className: "ml-auto text-accent hover:underline", children: t("assignment.check_link") })] }), a.instructions && _jsx("p", { className: "whitespace-pre-line text-muted", children: a.instructions })] }));
}
/** Results view: which checked results are within tolerance, without showing the answers. */
export function AssignmentCheck({ doc, results }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const a = doc.assignment;
    const [status, setStatus] = useState(null);
    useEffect(() => {
        if (!a || !results) {
            setStatus(null);
            return;
        }
        let alive = true;
        void Promise.all(a.targets.map(async (target) => {
            const found = resultValue(results, target);
            return found ? checkTarget(target, found.value) : null;
        })).then((s) => alive && setStatus(s));
        return () => { alive = false; };
    }, [a, results]);
    if (!a)
        return null;
    const passed = status?.filter((s) => s === true).length ?? 0;
    return (_jsxs("section", { "aria-labelledby": "assignment-heading", className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-4", children: [_jsxs("h2", { id: "assignment-heading", className: "flex items-center gap-2 text-base font-semibold", children: [_jsx(GraduationCap, { "aria-hidden": true, className: "size-4 text-accent" }), t("assignment.check_title", { title: a.title })] }), !results || !status ? (_jsx("p", { className: "text-sm text-muted", children: t("assignment.run_first") })) : (_jsxs(_Fragment, { children: [_jsx("p", { role: "status", className: passed === a.targets.length ? "text-sm text-ok" : "text-sm text-muted", children: t("assignment.summary", { passed, total: a.targets.length }) }), _jsx("ul", { className: "flex flex-col gap-1 text-sm", children: a.targets.map((target, k) => {
                            const found = resultValue(results, target);
                            const kind = target.name === "mole_fraction" ? "fraction" : target.name;
                            return (_jsxs("li", { className: "flex items-center gap-2", children: [status[k] ? _jsx(Check, { "aria-hidden": true, className: "size-4 text-ok" }) : _jsx(X, { "aria-hidden": true, className: "size-4 text-error" }), _jsx("span", { className: "flex-1", children: refLabel(t, target) }), found && _jsxs("span", { className: "num text-muted", children: [formatNumber(units.toDisplay(kind, found.value), i18n.resolvedLanguage, units.digits(kind)), " ", units.unit(kind)] }), _jsx("span", { className: status[k] ? "text-ok" : "text-error", children: status[k] ? t("assignment.ok") : found ? t("assignment.not_ok") : t("assignment.missing") })] }, key(target)));
                        }) }), _jsx("p", { className: "text-xs text-subtle", children: t("assignment.tolerance_note") })] }))] }));
}
/** Results view, for instructors: turn the solved process into an assignment file or link. */
export function AssignmentBuilder({ doc, results }) {
    const { t } = useTranslation();
    const inputs = useMemo(() => listInputs(doc), [doc]);
    const targets = useMemo(() => listTargets(results, doc), [results, doc]);
    const [title, setTitle] = useState(doc.name);
    const [instructions, setInstructions] = useState("");
    const [tolerance, setTolerance] = useState(2);
    const [open, setOpen] = useState(new Set());
    const [checked, setChecked] = useState(new Set());
    const [link, setLink] = useState("");
    const toggle = (set, update, k) => {
        const next = new Set(set);
        if (next.has(k))
            next.delete(k);
        else
            next.add(k);
        update(next);
        setLink("");
    };
    const build = () => buildAssignment(doc, results, {
        title: title.trim() || doc.name, instructions,
        inputs: inputs.filter((i) => open.has(key(i))),
        targets: targets.filter((r) => checked.has(key(r))),
        tolerance: tolerance / 100,
    });
    const ready = checked.size > 0 && tolerance > 0;
    return (_jsxs("details", { className: "rounded-md border border-border bg-surface p-4", children: [_jsxs("summary", { className: "flex cursor-pointer items-center gap-2 text-base font-semibold", children: [_jsx(GraduationCap, { "aria-hidden": true, className: "size-4 text-accent" }), t("assignment.make")] }), _jsxs("div", { className: "mt-3 flex flex-col gap-4 text-sm", children: [_jsx("p", { className: "text-muted", children: t("assignment.make_intro") }), _jsxs("label", { className: "flex flex-col gap-1", children: [_jsx("span", { className: "text-muted", children: t("assignment.title_label") }), _jsx("input", { value: title, onChange: (e) => setTitle(e.target.value), className: "h-8 rounded-sm border border-border-strong bg-surface px-2" })] }), _jsxs("label", { className: "flex flex-col gap-1", children: [_jsx("span", { className: "text-muted", children: t("assignment.instructions_label") }), _jsx("textarea", { value: instructions, onChange: (e) => setInstructions(e.target.value), rows: 3, className: "rounded-sm border border-border-strong bg-surface px-2 py-1" })] }), _jsxs("div", { className: "grid grid-cols-1 gap-4 md:grid-cols-2", children: [_jsxs("fieldset", { className: "flex flex-col gap-1", children: [_jsx("legend", { className: "font-semibold", children: t("assignment.inputs_label") }), _jsx("p", { className: "text-xs text-muted", children: t("assignment.inputs_help") }), _jsx("div", { className: "max-h-64 overflow-y-auto rounded-sm border border-border p-2", children: inputs.map((i) => (_jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: open.has(key(i)), onChange: () => toggle(open, setOpen, key(i)), className: "accent-[var(--opd-accent)]" }), _jsx("span", { className: "num", children: refLabel(t, i) })] }, key(i)))) })] }), _jsxs("fieldset", { className: "flex flex-col gap-1", children: [_jsx("legend", { className: "font-semibold", children: t("assignment.targets_label") }), _jsx("p", { className: "text-xs text-muted", children: t("assignment.targets_help") }), _jsx("div", { className: "max-h-64 overflow-y-auto rounded-sm border border-border p-2", children: targets.map((r) => (_jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: checked.has(key(r)), onChange: () => toggle(checked, setChecked, key(r)), className: "accent-[var(--opd-accent)]" }), _jsx("span", { className: "num", children: refLabel(t, r) })] }, key(r)))) })] })] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("span", { className: "text-muted", children: t("assignment.tolerance_label") }), _jsx("input", { type: "number", min: 0.1, step: 0.5, value: tolerance, onChange: (e) => setTolerance(Number(e.target.value)), className: "num h-7 w-20 rounded-sm border border-border-strong bg-surface px-2 text-right" }), _jsx("span", { className: "text-muted", children: "%" })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx(Button, { size: "sm", disabled: !ready, onClick: async () => {
                                    const student = await build();
                                    downloadText(JSON.stringify(student, null, 2) + "\n", fileName(doc).replace(/\.opd\.json$/, "-assignment.opd.json"), "application/json");
                                }, children: t("assignment.save") }), _jsx(Button, { size: "sm", variant: "secondary", disabled: !ready, onClick: async () => {
                                    const url = await shareUrl(await build(), "copy", window.location.href);
                                    setLink(url);
                                    await navigator.clipboard?.writeText(url).catch(() => { });
                                }, children: t("assignment.copy_link") }), !ready && _jsx("span", { className: "text-xs text-muted", children: t("assignment.pick_target") })] }), link && (_jsx("input", { readOnly: true, "aria-label": t("assignment.link_label"), value: link, onFocus: (e) => e.target.select(), className: "num w-full rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs" })), _jsx("p", { className: "text-xs text-subtle", children: t("assignment.privacy") })] })] }));
}
