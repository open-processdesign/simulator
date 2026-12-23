import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { Info } from "lucide-react";
import { HINT_SOURCES } from "./hints";
/**
 * Side-panel hint for the selected unit (T100): which inputs define it is always shown;
 * typical values, common mistakes and sources fold out. Text from `hints.units.<type>`.
 */
export function UnitHints({ type }) {
    const { t, i18n } = useTranslation();
    if (!i18n.exists(`hints.units.${type}.define`))
        return null;
    const hint = t(`hints.units.${type}`, { returnObjects: true });
    const sources = HINT_SOURCES[type] ?? [];
    const more = hint.ranges.length > 0 || hint.mistakes.length > 0;
    return (_jsxs("section", { "aria-label": t("hints.title"), className: "flex flex-col gap-1.5 rounded-md border border-border bg-surface p-3 text-sm", children: [_jsxs("h3", { className: "flex items-center gap-1.5 font-semibold", children: [_jsx(Info, { "aria-hidden": true, className: "size-4 text-accent" }), t("hints.title")] }), _jsx("p", { children: hint.define }), more && (_jsxs("details", { children: [_jsx("summary", { className: "cursor-pointer text-muted", children: t("hints.more") }), _jsxs("div", { className: "mt-1.5 flex flex-col gap-1.5", children: [hint.ranges.length > 0 && _jsx(HintList, { title: t("hints.ranges"), items: hint.ranges }), hint.mistakes.length > 0 && _jsx(HintList, { title: t("hints.mistakes"), items: hint.mistakes }), sources.length > 0 && (_jsxs("p", { className: "text-xs text-subtle", children: [t("hints.sources"), ": ", sources.map((s) => t(`hints.refs.${s}`)).join("; ")] }))] })] }))] }));
}
function HintList({ title, items }) {
    return (_jsxs("div", { children: [_jsx("h4", { className: "text-xs font-medium text-muted", children: title }), _jsx("ul", { className: "list-disc pl-4", children: items.map((x) => _jsx("li", { children: x }, x)) })] }));
}
