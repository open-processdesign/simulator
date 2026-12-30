import { useEffect, useLayoutEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { useCanvas } from "@/state/canvas";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { STEPS, type Step } from "@/steps";
import { useCommandBindings } from "@/components/useCommandBindings";
import { useOutputCommands } from "@/components/useOutputCommands";
import { commandEntries, isCommandId, keysOf, usePrefs } from "@/lib/commandPrefs";
import type { ObjectRef } from "@/lib/commands";
import { matchesCommandKey } from "@/lib/shortcuts";
import { QuickFind, type FindItem } from "./QuickFind";
import { CommandPreferences } from "./CommandPreferences";
import { WorkspaceAction, panelNames } from "./WorkspaceAction";

interface Panel { action: string; value?: unknown }

export default function WorkspaceCommands({ step, compact, panel, close }: {
  step: Step; compact: boolean; panel?: Panel; close: () => void;
}) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { actions } = useCanvas();
  const { setSelection } = useSelection();
  const { pages, files, other } = useCommandBindings(step, compact, useOutputCommands());
  const prefs = usePrefs();
  const dialog = useRef<HTMLDialogElement>(null);
  const bindings = new Map(
    [...other.map(button => [button.id, { button, place: t("studio.tools") }] as const),
      ...pages.flatMap(page => page.groups.flatMap(group =>
        group.tools.map(button => [button.id, { button, place: page.label }] as const))),
      ...files.map(button => [button.id, { button, place: t("file.menu") }] as const)],
  );

  useLayoutEffect(() => {
    const root = dialog.current;
    if (!panel || !root) return;
    root.showModal();
    if (panel.action === "find") root.querySelector<HTMLInputElement>('input[type="search"]')?.focus();
    return () => { if (root.open) root.close(); };
  }, [panel]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const id = Object.keys(prefs.keys).find(id => isCommandId(id) && matchesCommandKey({ keys: keysOf(id).slice(0, 1) }, e));
      // Canvas and history already handle their own keys and native editing behavior.
      if (!id || ["find", "copy", "cut", "paste", "duplicate", "remove", "undo", "redo"].includes(id)) return;
      const binding = bindings.get(id);
      if (!binding?.button.onClick) return;
      e.preventDefault();
      binding.button.onClick();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });

  const locate = (object: ObjectRef) => {
    if (step === "flowsheet" && actions?.locate) actions.locate(object);
    else {
      window.location.hash = "#/flowsheet";
      if (object.kind === "unit" || object.kind === "stream") setSelection({ kind: object.kind, id: object.id });
    }
  };
  const entries: FindItem[] = [];
  if (panel?.action === "find") {
    for (const [id, info] of commandEntries) {
      const binding = bindings.get(id);
      const label = binding?.button.label ?? t(info.name);
      entries.push({
        id, kind: "command", names: [label, id], label, name: info.name,
        shortcut: isCommandId(id) ? keysOf(id).join(" / ") : undefined,
        place: binding?.place ?? t(info.targetKind === "objects" ? "ribbon.open" : "studio.tools"),
        reason: binding?.button["aria-description"] ?? (!binding ? t(id === "expandScope" ? "scope.selection" : "studio.pick") : undefined),
        run: binding?.button.onClick ?? (() => {}),
      });
    }
    for (const unit of doc.units) {
      const name = `units.${unit.type}`;
      const label = [unit.id, unit.label || t(name)].join(" · ");
      entries.push({ id: unit.id, kind: "unit", names: [label, unit.id, unit.type], label, name, place: t("steps.flowsheet"),
        run: () => locate({ kind: "unit", id: unit.id }) });
    }
    for (const stream of doc.streams) {
      const label = `${stream.id} · ${stream.from.unit} → ${stream.to.unit}`;
      entries.push({ id: stream.id, kind: "stream", names: [label], label, name: "dock.streams", place: t("steps.flowsheet"),
        run: () => locate({ kind: "stream", id: stream.id }) });
    }
    for (const step of STEPS) {
      const name = `steps.${step}`;
      entries.push({ id: step, kind: "page", names: [t(name)], label: t(name), name, place: t("command.label"),
        run: () => { window.location.hash = `#/${step}`; } });
    }
  }

  const toolbar = document.getElementById("quick-access-pins");
  const title = panel && t(panelNames[panel.action] ?? "studio.find");
  return <>
    {toolbar && createPortal(prefs.quick.map(id => {
      const binding = bindings.get(id)?.button;
      const info = commandEntries.find(([key]) => key === id)?.[1];
      if (!info) return null;
      const label = binding?.label ?? t(info.name);
      return <button key={id} type="button" disabled={!binding || binding.disabled}
        className="shrink-0 rounded-sm px-2 py-1 text-xs hover:bg-chrome-raised disabled:opacity-35"
        aria-description={binding?.["aria-description"] ?? (!binding ? t("studio.pick") : undefined)}
        title={[label, ...keysOf(id)].join(" · ")} onClick={binding?.onClick}>{label}</button>;
    }), toolbar)}
    {panel && <dialog ref={dialog} className="quick-find" aria-label={title}
      onCancel={e => { e.preventDefault(); close(); }} onClick={e => { if (e.target === dialog.current) close(); }}>
      <header className="flex justify-between gap-2 border-b border-border px-4 py-3">
        <h2 className="font-semibold">{title}</h2>
        <button type="button" aria-label={t("studio.close")} onClick={close}><X size={18} /></button>
      </header>
      {panel.action === "find" ? <QuickFind items={entries} dialog={dialog} close={close} />
        : panel.action === "quickAccess" || panel.action === "shortcuts"
          ? <CommandPreferences key={panel.action} quick={panel.action === "quickAccess"} bindings={bindings} />
          : <WorkspaceAction key={panel.action} {...panel} close={close} />}
    </dialog>}
  </>;
}
