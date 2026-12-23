import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument } from "@/state/persistence";
import { LONG_LINK, shareUrl } from "@/state/share";
import { Button } from "@/components/ui/button";
/**
 * Share by link (T133): the link holds the whole process (no server, no account). The
 * receiver opens it read-only or as an editable copy; results are not included.
 */
export function SharePanel({ onClose }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const [mode, setMode] = useState("view");
    const [url, setUrl] = useState("");
    const [copied, setCopied] = useState(false);
    const name = useId();
    useEffect(() => {
        let alive = true;
        setCopied(false);
        void shareUrl(doc, mode, window.location.href).then((u) => alive && setUrl(u));
        return () => { alive = false; };
    }, [doc, mode]);
    useEffect(() => {
        const onKey = (e) => e.key === "Escape" && onClose();
        document.addEventListener("keydown", onKey);
        return () => document.removeEventListener("keydown", onKey);
    }, [onClose]);
    const copy = async () => {
        try {
            await navigator.clipboard.writeText(url);
            setCopied(true);
        }
        catch {
            setCopied(false); // clipboard blocked: the link stays selectable in the field
        }
    };
    return (_jsxs("section", { "aria-label": t("share.title"), className: "absolute left-0 top-9 z-50 flex w-96 flex-col gap-3 rounded-md border border-border bg-surface p-3 text-sm shadow-[var(--opd-shadow)]", children: [_jsx("h2", { className: "font-semibold", children: t("share.title") }), _jsxs("fieldset", { className: "flex flex-col gap-1", children: [_jsx("legend", { className: "sr-only", children: t("share.mode") }), ["view", "copy"].map((m) => (_jsxs("label", { className: "flex items-start gap-2", children: [_jsx("input", { type: "radio", name: name, value: m, checked: mode === m, onChange: () => setMode(m), className: "mt-1 accent-[var(--opd-accent)]" }), _jsxs("span", { children: [_jsx("span", { className: "font-medium", children: t(`share.modes.${m}`) }), " ", _jsx("span", { className: "text-muted", children: t(`share.modes_help.${m}`) })] })] }, m)))] }), _jsx("input", { readOnly: true, "aria-label": t("share.link"), value: url, onFocus: (e) => e.target.select(), className: "num w-full rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs" }), _jsx("p", { className: "text-xs text-muted", children: t("share.note", { n: url.length.toLocaleString() }) }), url.length > LONG_LINK && (_jsxs("p", { className: "text-xs text-warn", children: [t("share.long"), " ", _jsx("button", { type: "button", className: "underline", onClick: () => downloadDocument(doc), children: t("file.save") })] })), _jsxs("div", { className: "flex items-center justify-end gap-2", children: [copied && _jsx("span", { role: "status", className: "text-xs text-ok", children: t("share.copied") }), _jsx(Button, { size: "sm", variant: "secondary", onClick: onClose, children: t("file.dismiss") }), _jsx(Button, { size: "sm", onClick: copy, disabled: !url, children: t("share.copy") })] })] }));
}
