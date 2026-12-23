import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { useEngine } from "@/engine/EngineProvider";
/** Small status dot + text in the top bar. Never colour-only: the text says the state. */
export function EngineStatus() {
    const { t } = useTranslation();
    const { status } = useEngine();
    const text = status.state === "ready" ? t("engine.ready")
        : status.state === "failed" ? t("engine.failed")
            : status.step ? t("engine.loading_step", { step: status.step })
                : t("engine.loading");
    const title = status.state === "failed" ? t("engine.failed_detail", { error: status.error })
        : status.state === "ready" ? status.version : text;
    return (_jsxs("span", { role: "status", title: title, className: "flex max-w-56 items-center gap-1.5 truncate text-xs text-muted", children: [_jsx("span", { "aria-hidden": true, className: cn("size-2 shrink-0 rounded-full", status.state === "ready" ? "bg-ok" : status.state === "failed" ? "bg-error" : "animate-pulse bg-warn") }), _jsx("span", { className: "sr-only truncate xl:not-sr-only", children: text })] }));
}
