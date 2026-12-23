import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Pencil, Plus, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { COMPONENT_SOURCE, componentByCas, searchComponents } from "@/components-db/search";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { OwnComponentForm } from "./OwnComponentForm";
import { useUnits } from "@/units/UnitSetProvider";
/** Step 1: choose the chemical components of the process. */
export function ComponentsPage() {
    const { t, i18n } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const [query, setQuery] = useState("");
    const results = useMemo(() => searchComponents(query, 12), [query]);
    const selectedCas = new Set(doc.components.map((c) => c.cas));
    /** The form for an own component: null closed, "" a new one, otherwise the id being edited. */
    const [form, setForm] = useState(null);
    const inputId = useId();
    const lang = i18n.resolvedLanguage;
    const units = useUnits();
    return (_jsxs("div", { className: "mx-auto flex max-w-4xl flex-col gap-6 px-6 py-8", children: [_jsx("h1", { className: "font-display text-2xl font-medium", children: t("pages.components.title") }), _jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("label", { htmlFor: inputId, className: "text-sm font-medium", children: t("components.search_label") }), _jsxs("div", { className: "flex items-center gap-2 rounded-md border border-border-strong bg-surface px-3 focus-within:shadow-[var(--opd-focus)]", children: [_jsx(Search, { "aria-hidden": true, className: "size-4 text-subtle" }), _jsx("input", { id: inputId, type: "search", autoComplete: "off", value: query, onChange: (e) => setQuery(e.target.value), placeholder: t("components.search_placeholder"), className: "h-9 w-full bg-transparent text-sm outline-none placeholder:text-subtle focus-visible:shadow-none [&::-webkit-search-cancel-button]:appearance-none" })] }), query.trim() && (_jsxs("ul", { "aria-label": t("components.search_label"), className: "divide-y divide-border overflow-hidden rounded-md border border-border bg-surface", children: [results.length === 0 && _jsx("li", { className: "px-3 py-2 text-sm text-muted", children: t("components.no_results", { query }) }), results.map((c) => {
                                const added = selectedCas.has(c.cas);
                                return (_jsxs("li", { className: "flex items-center gap-3 px-3 py-1.5 text-sm", children: [_jsx("span", { className: "flex-1", children: c.name }), _jsx("span", { className: "num w-24 text-muted", children: c.formula }), _jsx("span", { className: "num w-24 text-muted", children: c.cas }), added ? (_jsx("span", { className: "w-20 text-right text-xs text-muted", children: t("components.added") })) : (_jsxs(Button, { variant: "secondary", size: "sm", className: "w-20", "aria-label": t("components.add", { name: c.name }), onClick: () => dispatch({ type: "add_component", name: c.name, cas: c.cas, formula: c.formula }), children: [_jsx(Plus, { "aria-hidden": true }), t("actions.add")] }))] }, c.cas));
                            })] }))] }), form === null
                ? _jsxs(Button, { variant: "secondary", size: "sm", className: "self-start", onClick: () => setForm(""), children: [_jsx(Plus, { "aria-hidden": true }), t("components.own.new")] })
                : _jsx(OwnComponentForm, { component: doc.components.find((c) => c.id === form), onClose: () => setForm(null) }, form), _jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("h2", { className: "text-base font-semibold", children: t("components.selected", { count: doc.components.length }) }), doc.components.length === 0 ? (_jsx("p", { className: "text-sm text-muted", children: t("components.none_selected") })) : (_jsxs("table", { className: "w-full overflow-hidden rounded-md border border-border bg-surface text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-left text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-1.5 font-medium", children: t("components.name") }), _jsx("th", { className: "px-3 py-1.5 font-medium", children: t("components.formula") }), _jsx("th", { className: "px-3 py-1.5 font-medium", children: t("components.cas") }), _jsxs("th", { className: "px-3 py-1.5 text-right font-medium", children: [t("components.mw"), " [g/mol]"] }), _jsxs("th", { className: "px-3 py-1.5 text-right font-medium", children: [t("components.tb"), " [", units.unit("temperature"), "]"] }), _jsx("th", { className: "w-20" })] }) }), _jsx("tbody", { children: doc.components.map((c) => {
                                    const data = c.cas ? componentByCas(c.cas) : undefined;
                                    const mw = (c.petroleum?.molar_mass_kg_mol ?? c.user?.molar_mass_kg_mol ?? NaN) * 1000 || data?.mw;
                                    const tb = c.petroleum?.mean_boiling_point_K ?? c.user?.boiling_point_K ?? data?.tb;
                                    return (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "px-3 py-1.5", children: c.name }), _jsx("td", { className: "num px-3 py-1.5", children: c.formula ?? data?.formula ?? "–" }), _jsx("td", { className: "num px-3 py-1.5", children: c.cas ?? t(c.user ? "components.user_defined" : "components.assay_cut") }), _jsx("td", { className: "num px-3 py-1.5 text-right", children: mw !== undefined ? formatNumber(mw, lang, 2) : "–" }), _jsx("td", { className: "num px-3 py-1.5 text-right", children: tb !== undefined ? formatNumber(units.toDisplay("temperature", tb), lang, 2) : "–" }), _jsxs("td", { className: "whitespace-nowrap px-1 text-right", children: [c.user && (_jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("components.own.edit", { name: c.name }), onClick: () => setForm(c.id), children: _jsx(Pencil, { "aria-hidden": true }) })), _jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("components.remove", { name: c.name }), onClick: () => dispatch({ type: "remove_component", id: c.id }), children: _jsx(X, { "aria-hidden": true }) })] })] }, c.id));
                                }) })] })), _jsx("p", { className: "text-xs text-subtle", children: t("components.source", { source: COMPONENT_SOURCE }) })] })] }));
}
