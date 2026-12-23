import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useRef, useLayoutEffect } from "react";
import { useTranslation } from "react-i18next";
import { Loader2, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { setWorkspace } from "@/state/workspace";
import { stepFromHash } from "@/steps";
/**
 * Primary action: run the flowsheet. On the canvas the results open in the bottom panel, so the
 * flowsheet stays in view (T161); from another view, and for assignments, the Results view opens.
 */
export function RunButton({ size = "md", tour }) {
    const { t } = useTranslation();
    const { status } = useEngine();
    const { run, start } = useRun();
    const { doc } = useFlowsheet();
    const mounted = useRef(true);
    useLayoutEffect(() => {
        mounted.current = true;
        return () => { mounted.current = false; };
    }, []);
    const busy = run.state === "running";
    return (_jsxs(Button, { size: size, "data-tour": tour, disabled: status.state !== "ready" || busy, onClick: async () => {
            const outcome = await start();
            if (!mounted.current)
                return;
            if (stepFromHash(window.location.hash) === "flowsheet" && !doc.assignment) {
                setWorkspace({ dockOpen: true, dockTab: outcome === "solved" ? "streams" : "messages" });
            }
            else
                window.location.hash = "#/results";
        }, children: [busy ? _jsx(Loader2, { "aria-hidden": true, className: "animate-spin" }) : _jsx(Play, { "aria-hidden": true }), busy ? t("run.running") : t("actions.run")] }));
}
