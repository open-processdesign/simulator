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
export function RunButton({ size = "md", tour }: { size?: "sm" | "md"; tour?: string }) {
  const { t } = useTranslation();
  const { status } = useEngine();
  const { run, start } = useRun();
  const { doc } = useFlowsheet();
  const busy = run.state === "running";
  return (
    <Button
      size={size}
      data-tour={tour}
      disabled={status.state !== "ready" || busy}
      onClick={async () => {
        const outcome = await start();
        if (stepFromHash(window.location.hash) === "flowsheet" && !doc.assignment) {
          setWorkspace({ dockOpen: true, dockTab: outcome === "solved" ? "streams" : "messages" });
        } else window.location.hash = "#/results";
      }}
    >
      {busy ? <Loader2 aria-hidden className="animate-spin" /> : <Play aria-hidden />}
      {busy ? t("run.running") : t("actions.run")}
    </Button>
  );
}
