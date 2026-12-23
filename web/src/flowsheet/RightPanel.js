import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { Palette } from "./Palette";
/** Right pane (T170): the unit palette, or the properties of what is selected. A fixed flowsheet has only properties. */
export function RightPanel({ tab, onTab, onAdd, readOnly, children }) {
    const { t } = useTranslation();
    const tabs = readOnly ? ["properties"] : ["palette", "properties"];
    const shown = readOnly ? "properties" : tab;
    return (_jsxs("div", { className: "side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface", children: [_jsx("div", { role: "tablist", "aria-label": t("studio.right"), className: "flex h-[34px] shrink-0 border-b border-border bg-surface-muted", children: tabs.map((key) => (_jsx("button", { type: "button", role: "tab", "aria-selected": shown === key, onClick: () => onTab(key), className: cn("flex-1 border-b-2 text-xs", shown === key ? "border-accent bg-surface font-medium" : "border-transparent text-muted hover:text-text"), children: t(key === "palette" ? "flowsheet.palette" : "studio.right") }, key))) }), shown === "palette"
                ? _jsx("aside", { "aria-label": t("flowsheet.palette"), className: "flex min-h-0 flex-1 flex-col", children: _jsx(Palette, { onAdd: onAdd }) })
                : children] }));
}
