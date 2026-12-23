import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { Lightbulb } from "lucide-react";
import { Button } from "@/components/ui/button";
const GUIDE = "https://github.com/open-processdesign/simulator/blob/main/docs/";
/** Suggested property method with its reason (T101); the user applies it with the button. */
export function ThermoSuggestion({ suggestion, current, henry, missingPairs, onUse }) {
    const { t, i18n } = useTranslation();
    const name = t(`thermo.packages.${suggestion.package}.name`);
    const f = suggestion.families;
    const list = (xs) => (xs ?? []).join(", ");
    const inUse = current === suggestion.package && (suggestion.henry ?? []).every((id) => henry.includes(id));
    const guide = i18n.resolvedLanguage === "tr" ? `${GUIDE}USER_GUIDE.tr.md#2-termodinamik` : `${GUIDE}USER_GUIDE.md#2-thermodynamics`;
    const warnings = [...suggestion.warnings.map((w) => t(`thermo.suggest.warnings.${w}`, { names: list(f.electrolyte) }))];
    if (inUse && missingPairs > 0)
        warnings.push(t("thermo.suggest.warnings.missing_pairs", { count: missingPairs }));
    return (_jsxs("section", { "aria-label": t("thermo.suggest.badge"), className: "flex flex-col gap-2 rounded-md border border-border bg-surface p-4", children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsxs("h2", { className: "flex items-center gap-2 text-base font-semibold", children: [_jsx(Lightbulb, { "aria-hidden": true, className: "size-4 text-accent" }), t("thermo.suggest.title", { name })] }), inUse ? (_jsx("span", { className: "rounded-sm bg-accent-soft px-2 py-0.5 text-xs text-accent", children: t("thermo.suggest.in_use") })) : (_jsx(Button, { size: "sm", variant: "secondary", onClick: () => onUse(suggestion.package, suggestion.henry), children: t("thermo.suggest.use", { name }) }))] }), _jsx("p", { className: "text-sm", children: t(`thermo.suggest.reasons.${suggestion.reason}`, {
                    names: suggestion.reason === "nonpolar" ? list([...(f.hydrocarbon ?? []), ...(f.light_gas ?? [])]) : list([...(f.polar ?? []), ...(f.water ?? [])]),
                    gases: list(f.light_gas),
                }) }), warnings.length > 0 && (_jsx("ul", { className: "list-disc pl-5 text-sm text-warn", children: warnings.map((w) => _jsx("li", { children: w }, w)) })), _jsxs("p", { className: "text-xs text-subtle", children: [t("thermo.suggest.note"), " ", _jsx("a", { href: guide, target: "_blank", rel: "noreferrer", className: "text-accent underline", children: t("thermo.suggest.guide") })] })] }));
}
