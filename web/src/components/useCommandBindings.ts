import { FileText, Settings2 } from "lucide-react";
import { commandButton, commands, OPEN_FIND } from "@/lib/commands";
import { unitDef } from "@/flowsheet/catalog";
import { useRunCommand } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRibbonTools } from "./ribbonTools";

/** Other command surfaces use the ribbon's live context plus file, history and canvas-menu bindings. */
export function useCommandBindings(...args: Parameters<typeof useRibbonTools>) {
  const { pages, next, routes, canvas, target } = useRibbonTools(...args);
  const document = useFlowsheet();
  const { doc } = document;
  const run = useRunCommand();
  const object = target.length === 1 ? target[0] : undefined;
  const outlet = object?.kind === "unit" && unitDef(doc.units.find(u => u.id === object.id)?.type ?? "")?.outlets[0];
  const used = outlet && doc.streams.find(s => s.from.unit === object?.id && s.from.port === outlet);
  const files = [
    ...[commands.newFile, commands.openFile, commands.examples, commands.recent, commands.saveAs, commands.makeCopy,
      commands.import, commands.print, commands.documentInfo, commands.closeFile].map(cmd => commandButton(cmd, undefined, undefined)),
    commandButton(commands.export, document, undefined), commandButton(commands.save, document, undefined),
  ].map(button => ({ ...button, icon: FileText }));
  const other = [
    commandButton(commands.undo, document, undefined), commandButton(commands.redo, document, undefined), run.button, next,
    ...[commands.resetStart, commands.solveStep, commands.resumeSolve, commands.canvas].map(cmd => commandButton(cmd, undefined, undefined)),
    commandButton(commands.find, () => window.dispatchEvent(new Event(OPEN_FIND)), undefined),
    ...[commands.resultsStreams, commands.resultsUnits, commands.instruments, commands.equipment, commands.economics]
      .map(cmd => commandButton(cmd, routes, undefined)),
    ...(canvas ? [
      canvas.bind(commands.left, undefined), canvas.bind(commands.side, undefined),
      ...[commands.openBlock, commands.keepBlock, commands.dissolveBlock, commands.makeBlock, commands.settings,
        commands.results, commands.drawing, commands.instrument, commands.source, commands.target]
        .map(cmd => canvas.bind(cmd, target)),
      canvas.bind(commands.insert, { to: { stream: object?.kind === "stream" ? object.id : "" } }),
      canvas.bind(commands.addAfter, { to: used ? { stream: used.id } : { unit: object?.id ?? "", port: outlet || "" } }),
    ] : []),
  ].map(button => ({ ...button, icon: Settings2 }));
  return { pages, next, files, other };
}
