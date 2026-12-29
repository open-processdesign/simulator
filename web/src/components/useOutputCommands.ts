import { useRef } from "react";
import { useIssues } from "@/flowsheet/useIssues";
import { commandButton, type Command, type OutputContext } from "@/lib/commands";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { goToNextInput, nextInput } from "./nextInput";
import { useExports } from "./useExports";

export function useOutputCommands() {
  const { doc } = useFlowsheet();
  const { setSelection } = useSelection();
  const next = nextInput(doc, useIssues(doc));
  const context: OutputContext = { exports: useExports(), next: next ? () => goToNextInput(next, setSelection) : null };
  const latest = useRef(context);
  latest.current = context;
  return (command: Command<OutputContext, undefined>) => commandButton(command, context, undefined, () => latest.current);
}
