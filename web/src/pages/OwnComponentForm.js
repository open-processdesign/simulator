import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { JOBACK_GROUPS } from "./jobackGroups";
/** Constants of the form: engine name, document field, unit kind, digits shown. */
const CONSTANTS = [
    ["molar_mass", "molar_mass_kg_mol", "molar_mass"],
    ["boiling_point", "boiling_point_K", "temperature"],
    ["critical_temperature", "critical_temperature_K", "temperature"],
    ["critical_pressure", "critical_pressure_Pa", "pressure"],
    ["critical_volume", "critical_volume_m3_mol", "molar_volume"],
    ["acentric_factor", "acentric_factor", "fraction"],
    ["heat_of_formation", "heat_of_formation_J_mol", "molar_energy"],
    ["gibbs_of_formation", "gibbs_of_formation_J_mol", "molar_energy"],
];
const SELECT = "h-7 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
/** A component the databases do not have: constants, groups, and what the engine makes of them (T149B). */
export function OwnComponentForm({ component, onClose }) {
    const { t, i18n } = useTranslation();
    const { dispatch } = useFlowsheet();
    const { client, status } = useEngine();
    const units = useUnits();
    const [name, setName] = useState(component?.name ?? "");
    const [formula, setFormula] = useState(component?.formula ?? "");
    const [user, setUser] = useState(component?.user ?? {});
    const [row, setRow] = useState(null);
    const groups = user.joback_groups ?? {};
    const given = Object.values(user).some((v) => v !== undefined) || !!formula;
    useEffect(() => {
        if (!client || status.state !== "ready" || !given)
            return setRow(null);
        let alive = true;
        const draft = { id: "own", name: name || "–", ...(formula ? { formula } : {}), user };
        client.componentProperties({ components: [draft] }).then(([r]) => alive && setRow(r)).catch(() => alive && setRow(null));
        return () => { alive = false; };
    }, [client, status.state, name, formula, user, given]);
    const set = (patch) => setUser((old) => Object.fromEntries(Object.entries({ ...old, ...patch }).filter(([, v]) => v !== undefined)));
    const setGroup = (key, n) => {
        const { [key]: _old, ...rest } = groups;
        const next = n > 0 ? { ...rest, [key]: n } : rest;
        set({ joback_groups: Object.keys(next).length ? next : undefined });
    };
    const { antoine, gas_heat_capacity: cp } = user;
    const input = "h-7 w-44 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
    const text = (label, value, change) => (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [label, _jsx("input", { value: value, onChange: (e) => change(e.target.value), className: input })] }));
    const range = (part, change) => ["T_min", "T_max"].map((key) => (_jsx(QuantityField, { label: t(`components.own.${key}`), name: "temperature", value: part[key], onCommit: (v) => v && change({ [key]: v }) }, key)));
    return (_jsxs("form", { "aria-label": t(component ? "components.own.edit" : "components.own.new", { name: component?.name }), className: "flex flex-col gap-4 rounded-md border border-border bg-surface p-4", onSubmit: (e) => {
            e.preventDefault();
            dispatch({ type: "set_own_component", ...(component ? { id: component.id } : {}), name: name.trim(), ...(formula.trim() ? { formula: formula.trim() } : {}), user });
            onClose();
        }, children: [_jsxs("div", { children: [_jsx("h2", { className: "text-base font-semibold", children: component ? t("components.own.edit", { name: component.name }) : t("components.own.new") }), _jsx("p", { className: "text-sm text-muted", children: t("components.own.intro") })] }), _jsxs("div", { className: "grid items-start gap-x-8 gap-y-4 md:grid-cols-2", children: [_jsxs("div", { className: "flex flex-col gap-2", children: [text(t("components.name"), name, setName), text(t("components.formula"), formula, setFormula), CONSTANTS.map(([key, field, kind]) => (_jsx(QuantityField, { label: t(`components.own.${key}`), name: kind, value: user[field], onCommit: (v) => set({ [field]: v ?? undefined }) }, key)))] }), _jsxs("div", { className: "flex flex-col gap-3", children: [_jsxs("div", { className: "flex flex-col gap-2", children: [_jsxs("label", { className: "flex flex-wrap items-center justify-between gap-2 text-sm text-muted", children: [t("components.own.groups"), _jsxs("select", { value: "", className: `${SELECT} w-44`, onChange: (e) => e.target.value && setGroup(e.target.value, (groups[e.target.value] ?? 0) + 1), children: [_jsx("option", { value: "", children: t("components.own.add_group") }), JOBACK_GROUPS.map((g) => _jsx("option", { children: g }, g))] })] }), Object.entries(groups).map(([g, n]) => (_jsxs("div", { className: "flex items-center justify-between gap-2 text-sm", children: [_jsx("span", { className: "num", children: g }), _jsxs("span", { className: "flex items-center gap-1", children: [_jsx("input", { type: "number", min: 1, step: 1, value: n, "aria-label": t("components.own.group_count", { group: g }), onChange: (e) => e.target.value && setGroup(g, Math.max(1, Math.round(Number(e.target.value)))), className: `num ${SELECT} w-16 text-right` }), _jsx(Button, { type: "button", variant: "ghost", size: "sm", "aria-label": t("components.own.remove_group", { group: g }), onClick: () => setGroup(g, 0), children: _jsx(X, { "aria-hidden": true }) })] })] }, g))), _jsx("p", { className: "text-xs text-subtle", children: t("components.own.groups_help") })] }), _jsxs("details", { open: !!(antoine || cp) || undefined, children: [_jsx("summary", { className: "cursor-pointer text-sm text-muted", children: t("components.own.more") }), _jsxs("div", { className: "mt-2 flex flex-col gap-2", children: [_jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: !!antoine, className: "accent-[var(--opd-accent)]", onChange: (e) => set({ antoine: e.target.checked ? { A: 0, B: 0, C: 0, T_min: 273.15, T_max: 373.15 } : undefined }) }), t("components.own.antoine")] }), antoine && _jsxs(_Fragment, { children: [["A", "B", "C"].map((k) => _jsx(QuantityField, { label: k === "A" ? "A" : `${k} [K]`, name: "number", value: antoine[k], onCommit: (v) => set({ antoine: { ...antoine, [k]: v ?? 0 } }) }, k)), range(antoine, (p) => set({ antoine: { ...antoine, ...p } }))] }), _jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: !!cp, className: "accent-[var(--opd-accent)]", onChange: (e) => set({ gas_heat_capacity: e.target.checked ? { coefficients: [0, 0, 0, 0], T_min: 273.15, T_max: 1000 } : undefined }) }), t("components.own.heat_capacity")] }), cp && _jsxs(_Fragment, { children: [cp.coefficients.map((c, k) => _jsx(QuantityField, { label: `c${k}`, name: "number", value: c, onCommit: (v) => set({ gas_heat_capacity: { ...cp, coefficients: cp.coefficients.map((old, i) => (i === k ? v ?? 0 : old)) } }) }, k)), range(cp, (p) => set({ gas_heat_capacity: { ...cp, ...p } }))] })] })] })] })] }), _jsxs("section", { "aria-live": "polite", className: "flex flex-col gap-1 border-t border-border pt-3", children: [_jsx("h3", { className: "text-sm font-semibold", children: t("components.own.used") }), !row ? _jsx("p", { className: "text-sm text-muted", children: t(status.state === "ready" ? "components.own.start" : "thermo.binary_waiting") })
                        : row.code ? _jsx("p", { className: "text-sm text-warn", children: t(`components.own.problems.${row.code}`) })
                            : (_jsx("table", { className: "max-w-xl text-sm", children: _jsx("tbody", { children: row.properties.map((p) => {
                                        const kind = CONSTANTS.find(([key]) => key === p.name)[2];
                                        return (_jsxs("tr", { className: "border-b border-border last:border-b-0", children: [_jsx("th", { scope: "row", className: "!bg-transparent py-1 pr-2 text-left font-normal text-muted", children: t(`components.own.${p.name}`) }), _jsx("td", { className: "num py-1 text-right", children: p.value === null ? "–" : formatNumber(units.toDisplay(kind, p.value), i18n.resolvedLanguage, units.digits(kind)) }), _jsx("td", { className: "num w-20 py-1 pl-1.5 text-xs text-muted", children: units.unit(kind) === "–" ? "" : units.unit(kind) }), _jsx("td", { className: "py-1 text-xs text-muted", children: t(`components.own.sources.${p.source}`) })] }, p.name));
                                    }) }) }))] }), _jsxs("div", { className: "flex justify-end gap-2", children: [_jsx(Button, { type: "button", variant: "secondary", size: "sm", onClick: onClose, children: t("components.own.cancel") }), _jsx(Button, { type: "submit", size: "sm", disabled: !name.trim() || !row || !!row.code, children: t(component ? "components.own.save" : "components.own.add") })] })] }));
}
