import { useRef } from "react";
import { useIssues } from "@/flowsheet/useIssues";
import { commandButton, type Command, type OutputContext } from "@/lib/commands";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { getWorkspace } from "@/state/workspace";
import { goToNextInput, nextInput } from "./nextInput";
import { useExports } from "./useExports";

export function useOutputCommands() {
  const { doc } = useFlowsheet();
  const { runStatus } = useRun();
  const { setSelection, setSettings } = useSelection();
  const next = nextInput(doc, useIssues(doc));
  const context: OutputContext = { exports: useExports(),
    spreadsheetReason: runStatus === "running" ? "run.running"
      : runStatus === "partial" ? "xlsx.full" : runStatus === "stale" ? "table_view.stale" : undefined,
    next: next ? () => {
    if (next.view === "flowsheet" && getWorkspace().drawing === "pid") setSettings({ ...next.target, tab: "inputs" });
    goToNextInput(next, setSelection);
  } : null };
  const latest = useRef(context);
  latest.current = context;
  return (command: Command<OutputContext, undefined>) => commandButton(command, context, undefined, () => latest.current);
}
