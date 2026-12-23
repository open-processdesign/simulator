import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { useTranslation } from "react-i18next";
export function QuickFind({ commands }) {
    const { t, i18n } = useTranslation();
    const dialog = useRef(null);
    const [query, setQuery] = useState("");
    const open = () => { setQuery(""); dialog.current?.showModal(); };
    useEffect(() => {
        const key = (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
                e.preventDefault();
                open();
            }
        };
        window.addEventListener("keydown", key);
        return () => window.removeEventListener("keydown", key);
    }, []);
    const normalize = (s) => s.toLocaleLowerCase(i18n.resolvedLanguage);
    const matches = commands.filter(c => normalize(c.label).includes(normalize(query.trim())));
    const execute = (command) => { dialog.current?.close(); command.run(); };
    return _jsxs(_Fragment, { children: [_jsxs("button", { type: "button", title: t("studio.find") + " (Ctrl+K)", "aria-label": t("studio.find"), onClick: open, children: [_jsx(Search, { size: 16 }), _jsx("kbd", { children: "Ctrl K" })] }), _jsx("dialog", { ref: dialog, "aria-label": t("studio.find"), className: "quick-find", onClick: e => {
                    if (e.target === dialog.current)
                        dialog.current.close();
                }, children: _jsxs("div", { onKeyDown: e => {
                        if (!["ArrowDown", "ArrowUp"].includes(e.key))
                            return;
                        e.preventDefault();
                        const list = Array.from(e.currentTarget.querySelectorAll("input, [data-command]"));
                        list[(list.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length]?.focus();
                    }, children: [_jsxs("div", { className: "flex items-center gap-2 border-b border-border p-3", children: [_jsx(Search, { size: 18 }), _jsx("input", { autoFocus: true, type: "search", "aria-label": t("studio.find"), placeholder: t("studio.find"), value: query, className: "min-w-0 flex-1 p-1", onChange: e => setQuery(e.target.value), onKeyDown: e => { if (e.key === "Enter" && matches.length)
                                        execute(matches[0]); } }), _jsx("button", { "aria-label": t("studio.close"), onClick: () => dialog.current?.close(), children: _jsx(X, { size: 18 }) })] }), _jsxs("div", { className: "max-h-[50dvh] overflow-auto p-2", children: [!matches.length && _jsx("p", { className: "p-3 text-muted", children: t("studio.none") }), matches.map((item, i) => _jsx("button", { "data-command": true, className: "block w-full rounded-md px-3 py-2 text-left hover:bg-surface-muted focus:bg-accent-soft", onClick: () => execute(item), children: item.label }, i))] })] }) })] });
}
