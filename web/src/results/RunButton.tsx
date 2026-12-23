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
export function RunButton({ size = "md", tour, iconOnly = false }: { size?: "sm" | "md"; tour?: string; iconOnly?: boolean }) {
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
  return (
    <Button
      size={size}
      data-tour={tour}
      className={iconOnly ? "size-10 rounded-md p-0 [&_svg]:size-5" : undefined}
      aria-label={iconOnly ? (busy ? t("run.running") : t("actions.run")) : undefined}
      disabled={status.state !== "ready" || busy}
      onClick={async () => {
        const outcome = await start();
        if (!mounted.current) return;
        const step = stepFromHash(window.location.hash);
        if (step === "flowsheet" && !doc.assignment) {
          setWorkspace({ dockOpen: true, dockTab: outcome === "solved" ? "streams" : "messages" });
        } else if (step !== "results") window.location.hash = "#/results"; // an open section stays open
      }}
    >
      {busy ? <Loader2 aria-hidden className="animate-spin" /> : <Play aria-hidden />}
      {!iconOnly && (busy ? t("run.running") : t("actions.run"))}
    </Button>
  );
}
