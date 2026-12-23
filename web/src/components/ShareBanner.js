import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Button } from "@/components/ui/button";
/** Shown under the top bar while a shared process is open read-only, or a link was damaged (T133). */
export function ShareBanner() {
    const { t } = useTranslation();
    const { readOnly, makeCopy, shareError, dismissShareError } = useFlowsheet();
    if (shareError) {
        return (_jsxs("div", { role: "alert", className: "flex items-center gap-3 border-b border-error bg-surface px-4 py-1.5 text-sm text-error", children: [_jsx("span", { className: "flex-1", children: t("share.error") }), _jsx("button", { type: "button", className: "underline", onClick: dismissShareError, children: t("file.dismiss") })] }));
    }
    if (!readOnly)
        return null;
    return (_jsxs("div", { role: "status", className: "flex items-center gap-3 border-b border-border bg-accent-soft px-4 py-1.5 text-sm", children: [_jsx("span", { className: "flex-1", children: t("share.read_only") }), _jsx(Button, { size: "sm", variant: "secondary", onClick: makeCopy, children: t("share.make_copy") })] }));
}
