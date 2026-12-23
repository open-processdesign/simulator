import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CircleX, Info } from "lucide-react";
import { issueText } from "@/flowsheet/SidePanel";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
/** Issues with a link to the unit or stream they concern (DESIGN_SYSTEM.md → Messages). */
export function IssueList({ issues }) {
    const { t } = useTranslation();
    const { setSelection } = useSelection();
    return (_jsx("ul", { className: "flex flex-col gap-1.5", children: issues.map((issue, k) => {
            const Icon = issue.severity === "error" ? CircleX : issue.severity === "warning" ? AlertTriangle : Info;
            const color = issue.severity === "error" ? "text-error" : issue.severity === "warning" ? "text-warn" : "text-info";
            const kind = issue.target?.kind;
            const target = issue.target?.id && (kind === "unit" || kind === "stream") ? { kind, id: issue.target.id } : null;
            return (_jsxs("li", { className: "flex items-start gap-2 text-sm", children: [_jsx(Icon, { "aria-label": t(`results.severity.${issue.severity}`), className: `mt-0.5 size-4 shrink-0 ${color}` }), _jsx("span", { className: "flex-1", children: issueText(t, issue) }), target && (_jsx("button", { type: "button", className: "text-xs text-accent hover:underline", onClick: () => showOnCanvas(setSelection, target), children: t("results.show_on_canvas", { id: target.id }) }))] }, k));
        }) }));
}
