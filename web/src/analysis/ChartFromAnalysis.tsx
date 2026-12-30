import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import { commandButton, commands } from "@/lib/commands";
import { chartAnalysis, type AnalysisKind } from "@/results/chartAnalysis";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";

export function ChartFromAnalysis({ kind, result }: { kind: AnalysisKind; result: AnalysisResult }) {
  const { doc } = useFlowsheet();
  const { document, snapshot, identity } = useRun();
  const [, refresh] = useState(0);
  useEffect(() => {
    const update = () => refresh(n => n + 1);
    window.addEventListener("opd:chart-data", update);
    return () => window.removeEventListener("opd:chart-data", update);
  }, []);
  const data = chartAnalysis(document, kind, doc, snapshot.objects ? identity?.id : undefined);
  if (data?.result !== result) return null;
  const { label, ...button } = commandButton(commands.chart, undefined, { source: { kind, key: data.key } });
  return <Button className="self-start" size="sm" variant="secondary" {...button}>{label}</Button>;
}
