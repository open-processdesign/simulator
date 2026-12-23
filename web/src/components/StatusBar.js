import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { useIssues } from "@/flowsheet/useIssues";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { EngineStatus } from "./EngineStatus";
import { goToNextInput, nextInput } from "./nextInput";
function Cell({ children, className }) {
    return _jsx("span", { className: cn("flex h-full shrink-0 items-center gap-1.5 whitespace-nowrap border-r border-border px-3", className), children: children });
}
/** Status bar (T161): engine, inputs, last run, size and method of the case, and the disclaimer. */
export function StatusBar() {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const { setSelection } = useSelection();
    const issues = useIssues(doc);
    const missing = issues?.filter((i) => i.severity === "error").length ?? 0;
    const next = nextInput(doc, issues);
    const state = run.state === "running" ? { text: t("run.running"), dot: "animate-pulse bg-warn" }
        : run.state === "failed" ? { text: t("status_bar.failed"), dot: "bg-error" }
            : run.state === "idle" ? { text: t("status_bar.not_run"), dot: "bg-border-strong" }
                : !run.converged ? { text: t("status_bar.not_converged"), dot: "bg-error" }
                    : stale ? { text: t("status_bar.stale"), dot: "bg-warn" }
                        : { text: t("status_bar.converged"), dot: "bg-ok" };
    return (_jsxs("footer", { className: "flex h-statusbar shrink-0 items-center overflow-hidden border-t border-border bg-surface-muted text-xs text-muted", children: [_jsx(Cell, { children: _jsx(EngineStatus, {}) }), _jsxs(Cell, { children: [_jsx("span", { "aria-hidden": true, className: cn("size-2 rounded-full", state.dot) }), _jsx("span", { "data-testid": "run-state", children: state.text })] }), doc.units.length > 0 && issues && (_jsx(Cell, { children: missing > 0 && next ? (_jsx("button", { type: "button", className: "text-accent-strong hover:underline", onClick: () => goToNextInput(next, setSelection), children: t("status_bar.missing", { count: missing }) })) : t("status_bar.complete") })), _jsx(Cell, { className: "hidden md:flex", children: _jsx("span", { className: "num", children: t("status_bar.size", { units: doc.units.length, streams: doc.streams.length }) }) }), _jsx(Cell, { className: "hidden md:flex", children: _jsx("span", { className: "num", children: doc.thermo.package }) }), _jsx("span", { className: "ml-auto truncate px-3", title: t("app.disclaimer"), children: t("app.disclaimer") })] }));
}
