import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Library, X, ChevronLeft, ChevronRight } from "lucide-react";
import { EXAMPLES } from "@/examples";
import { UnitSymbol } from "@/flowsheet/icons";
const packages = [...new Set(EXAMPLES.map(e => e.doc.thermo.package))].sort();
const maxUnits = Math.max(...EXAMPLES.map(e => e.doc.units.length));
const pageSize = 6;
export function ExampleLibrary({ open }) {
    const { t } = useTranslation();
    const dialog = useRef(null);
    const [query, search] = useState("");
    const [method, filter] = useState("");
    const [limit, setLimit] = useState(maxUnits);
    const [page, go] = useState(0);
    const [selected, choose] = useState([]);
    const matches = EXAMPLES.filter(({ doc, file }) => (!method || doc.thermo.package === method) && doc.units.length <= limit &&
        [doc.name, file, doc.description, ...doc.components.map(c => c.name)].join(" ").toLowerCase().includes(query.toLowerCase().trim()));
    const pages = Math.max(1, Math.ceil(matches.length / pageSize));
    const start = page * pageSize;
    return _jsxs(_Fragment, { children: [_jsx("button", { type: "button", "aria-label": t("library.title"), title: t("library.title"), onClick: () => dialog.current?.showModal(), children: _jsx(Library, { size: 16 }) }), _jsxs("dialog", { ref: dialog, className: "quick-find example-library", "aria-label": t("library.title"), children: [_jsxs("header", { className: "flex items-center justify-between border-b border-border p-3", children: [_jsxs("h2", { className: "font-semibold", children: [t("library.title"), " \u00B7 ", matches.length] }), _jsx("button", { "aria-label": t("studio.close"), onClick: () => dialog.current?.close(), children: _jsx(X, { size: 18 }) })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2 bg-surface-muted p-3", children: [_jsx("input", { type: "search", autoFocus: true, placeholder: t("library.search"), "aria-label": t("library.search"), value: query, onChange: e => { search(e.target.value); go(0); }, className: "min-w-0 flex-1 rounded-md border border-border bg-surface px-2 py-1" }), _jsxs("select", { value: method, "aria-label": t("library.method"), className: "rounded-md border border-border bg-surface p-1", onChange: e => { filter(e.target.value); go(0); }, children: [_jsx("option", { value: "", children: t("library.method") }), packages.map(pkg => _jsx("option", { children: pkg }, pkg))] }), _jsxs("label", { className: "flex items-center gap-2 text-xs", children: [t("library.limit"), " ", limit, _jsx("input", { type: "range", min: 1, max: maxUnits, value: limit, className: "w-20 accent-accent", onChange: e => { setLimit(+e.target.value); go(0); } })] })] }), _jsxs("div", { className: "grid gap-2 overflow-y-auto p-3 sm:grid-cols-2", children: [!matches.length && _jsx("p", { children: t("library.empty") }), matches.slice(start, start + pageSize).map(({ doc, file }) => {
                                const checked = selected.includes(file);
                                return _jsxs("label", { className: "flex cursor-pointer flex-col gap-2 rounded-lg border border-border p-3 hover:border-accent has-checked:bg-accent-soft", children: [_jsxs("span", { className: "flex items-start gap-2 font-medium", children: [_jsx("input", { type: "checkbox", checked: checked, className: "mt-1 accent-accent", onChange: () => choose(checked ? selected.filter(x => x !== file) : [...selected, file]) }), doc.name] }), _jsx("span", { className: "flex gap-1", "aria-hidden": true, children: [...new Set(doc.units.map(u => u.type))].slice(0, 7).map(type => _jsx(UnitSymbol, { type: type, className: "size-7" }, type)) }), _jsxs("span", { className: "text-xs text-muted", children: [doc.thermo.package, " \u00B7 ", t("status_bar.size", { units: doc.units.length, streams: doc.streams.length })] })] }, file);
                            })] }), _jsxs("footer", { className: "flex items-center gap-1 border-t border-border p-2", children: [_jsx("button", { "aria-label": t("library.previous"), disabled: !page, onClick: () => go(page - 1), children: _jsx(ChevronLeft, { size: 16 }) }), _jsxs("span", { className: "num text-xs", children: [page + 1, " / ", pages] }), _jsx("button", { "aria-label": t("library.next"), disabled: page + 1 >= pages, onClick: () => go(page + 1), children: _jsx(ChevronRight, { size: 16 }) }), _jsx("button", { className: "ml-auto rounded-md bg-accent-strong", disabled: !selected.length, onClick: () => {
                                    dialog.current?.close();
                                    open(EXAMPLES.filter(e => selected.includes(e.file)).map(e => structuredClone(e.doc)));
                                }, children: t("library.open", { count: selected.length }) })] })] })] });
}
