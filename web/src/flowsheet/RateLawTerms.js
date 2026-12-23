import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Trash2 } from "lucide-react";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
const directionOf = (law) => law.reverse ? "reverse" : law.equilibrium ? (law.equilibrium.ln_k ? "correlation" : "formation") : "forward";
function Select({ label, value, options, onChange }) {
    return (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [label, _jsx("select", { value: value, onChange: (e) => onChange(e.target.value), className: "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text", children: options.map((o) => _jsx("option", { value: o.value, children: o.label }, o.value)) })] }));
}
function OrderFields({ components, orders, onChange }) {
    const { t } = useTranslation();
    return components.map((c) => (_jsx(QuantityField, { label: t("flowsheet.order_of", { name: c.name }), name: "order", value: orders[c.id], onCommit: (v) => {
            const { [c.id]: _old, ...rest } = orders;
            onChange(v ? { ...rest, [c.id]: v } : rest);
        } }, c.id)));
}
/** Basis, reverse rate, equilibrium and adsorption of one reaction, closed until needed (T148B). */
export function RateLawTerms({ law, gas, components, onChange }) {
    const { t } = useTranslation();
    const label = (key) => t(`flowsheet.rate_law.${key}`);
    const direction = directionOf(law);
    // Options the phase does not allow stay listed while the file has them, so they can be undone.
    const directions = ["forward", "reverse", "formation", "correlation"].filter((d) => gas || d === "forward" || d === "reverse" || d === direction);
    const used = law.basis === "partial_pressure" || law.per === "catalyst_mass" || direction !== "forward" || !!law.adsorption;
    const [open] = useState(used); // only where it starts; the user opens and closes it after that
    const reverse = law.reverse, lnK = law.equilibrium?.ln_k, adsorption = law.adsorption;
    const setTerm = (k, patch) => onChange({ adsorption: { ...adsorption, terms: adsorption.terms.map((term, i) => (i === k ? { ...term, ...patch } : term)) } });
    return (_jsxs("details", { open: open, className: "rounded-sm border border-border bg-surface-muted px-2 py-1.5", children: [_jsx("summary", { className: "cursor-pointer text-sm font-medium", children: label("title") }), _jsxs("div", { className: "mt-2 flex flex-col gap-1.5", children: [(gas || law.basis === "partial_pressure") && (_jsx(Select, { label: label("basis"), value: law.basis ?? "concentration", onChange: (basis) => onChange({ basis }), options: ["concentration", "partial_pressure"].map((value) => ({ value, label: label(value) })) })), _jsx(Select, { label: label("per"), value: law.per ?? "volume", onChange: (per) => onChange({ per }), options: ["volume", "catalyst_mass"].map((value) => ({ value, label: label(`per_${value}`) })) }), _jsx(Select, { label: label("direction"), value: direction, options: directions.map((value) => ({ value, label: label(value) })), onChange: (d) => onChange({
                            reverse: d === "reverse" ? { k0: 0, Ea: 0, orders: {} } : undefined,
                            equilibrium: d === "formation" ? {} : d === "correlation" ? { ln_k: { a: 0 } } : undefined
                        }) }), reverse && (_jsxs("fieldset", { className: "flex flex-col gap-1.5 border-l-2 border-border-strong pl-2", children: [_jsx("legend", { className: "sr-only", children: label("reverse") }), _jsx(QuantityField, { label: t("flowsheet.k0"), name: "rate_constant", value: reverse.k0, onCommit: (v) => onChange({ reverse: { ...reverse, k0: v ?? 0 } }) }), _jsx(QuantityField, { label: t("flowsheet.Ea"), name: "activation_energy", value: reverse.Ea ?? 0, onCommit: (v) => onChange({ reverse: { ...reverse, Ea: v ?? 0 } }) }), _jsx(OrderFields, { components: components, orders: reverse.orders ?? {}, onChange: (orders) => onChange({ reverse: { ...reverse, orders } }) })] })), law.equilibrium && _jsx("p", { className: "text-xs text-muted", children: label("equilibrium_hint") }), lnK && ["a", "b", "c"].map((name) => (_jsx(QuantityField, { label: t(`flowsheet.k_coef_${name}`), name: "number", value: lnK[name], onCommit: (v) => {
                            const { [name]: _old, ...rest } = lnK;
                            const next = v ? { ...rest, [name]: v } : rest;
                            onChange({ equilibrium: { ln_k: Object.keys(next).length ? next : { a: 0 } } });
                        } }, name))), _jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: !!adsorption, className: "accent-[var(--opd-accent)]", onChange: (e) => onChange({ adsorption: e.target.checked ? { terms: [{ K0: 0, dH: 0, orders: {} }], exponent: 1 } : undefined }) }), label("adsorption")] }), adsorption && (_jsxs(_Fragment, { children: [_jsx("p", { className: "text-xs text-muted", children: label("adsorption_hint") }), _jsx(QuantityField, { label: label("exponent"), name: "number", value: adsorption.exponent ?? 1, onCommit: (v) => onChange({ adsorption: { ...adsorption, exponent: v ?? 1 } }) }), adsorption.terms.map((term, k) => (_jsxs("fieldset", { className: "flex flex-col gap-1.5 border-l-2 border-border-strong pl-2", children: [_jsxs("div", { className: "flex items-center justify-between text-sm font-medium", children: [t("flowsheet.rate_law.term", { n: k + 1 }), adsorption.terms.length > 1 && (_jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("flowsheet.rate_law.remove_term", { n: k + 1 }), onClick: () => onChange({ adsorption: { ...adsorption, terms: adsorption.terms.filter((_, i) => i !== k) } }), children: _jsx(Trash2, { "aria-hidden": true }) }))] }), _jsx(QuantityField, { label: label("K0"), name: "rate_constant", value: term.K0, onCommit: (v) => setTerm(k, { K0: v ?? 0 }) }), _jsx(QuantityField, { label: label("dH"), name: "activation_energy", value: term.dH ?? 0, onCommit: (v) => setTerm(k, { dH: v ?? 0 }) }), _jsx(OrderFields, { components: components, orders: term.orders ?? {}, onChange: (orders) => setTerm(k, { orders }) })] }, k))), _jsx(Button, { variant: "secondary", size: "sm", className: "self-start", onClick: () => onChange({ adsorption: { ...adsorption, terms: [...adsorption.terms, { K0: 0, dH: 0, orders: {} }] } }), children: label("add_term") })] }))] })] }));
}
