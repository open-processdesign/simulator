import { useLayoutEffect, useRef, type MouseEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { EllipsisVertical, ListChecks, Maximize, Maximize2, Plus, Settings2, TableProperties, Target, Trash2, X, type LucideIcon } from "lucide-react";
import { commands, type Objects } from "@/lib/commands";
import type { CanvasActions } from "@/state/canvas";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { Selection } from "@/state/SelectionProvider";

function Tool({ icon: Icon, label, pressed, disabled, onClick, title, "aria-description": reason }: {
  icon: LucideIcon; label: string; pressed?: boolean; disabled?: boolean; title?: string; "aria-description"?: string; onClick: (e: MouseEvent) => void;
}) {
  return (
    <button type="button" aria-pressed={pressed} aria-description={reason} disabled={disabled} title={title} onClick={onClick}>
      <Icon aria-hidden className="size-5" /><span>{label}</span>
    </button>
  );
}

/**
 * Tools under the drawing on a phone (T172). While a unit or a stream is selected they are the ones for it,
 * since a finger has neither a double click nor a right button.
 */
export function PhoneTools({ selection, bind, target, readOnly, table, goal, focus, find, onAdd, onTable, onGoal, onMenu, onClear }: {
  selection: Selection;
  bind: CanvasActions["bind"];
  target: Objects;
  readOnly: boolean;
  table: boolean;
  goal: boolean;
  focus: boolean;
  /** The search button with its dialog. */
  find: ReactNode;
  onAdd: () => void;
  onTable: () => void;
  onGoal: () => void;
  onMenu: (e: MouseEvent) => void;
  onClear: () => void;
}) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const root = useRef<HTMLDivElement>(null);
  const lastFocus = useRef<HTMLElement>(null);
  const rememberFocus = (event: React.FocusEvent<HTMLElement>) => { lastFocus.current = event.target; };
  useLayoutEffect(() => {
    if (lastFocus.current && !lastFocus.current.isConnected && document.activeElement === document.body) {
      root.current?.querySelector<HTMLButtonElement>("button:enabled")?.focus();
    }
  });
  const unit = selection?.kind === "unit" ? doc.units.find((u) => u.id === selection.id) : undefined;
  if (selection && !focus) {
    return (
      <div ref={root} className="phone-tools" role="group" aria-label={selection.id} onFocusCapture={rememberFocus}>
        <button type="button" aria-label={t("phone.clear")} onClick={onClear}><X aria-hidden className="size-5" /></button>
        <p className="min-w-0 flex-1 pr-1">
          <strong className="num block truncate text-sm">{selection.id}</strong>
          <span className="block truncate text-[11px] text-muted">{unit ? unit.label || t(`units.${unit.type}`) : t("phone.stream")}</span>
        </p>
        <Tool icon={Settings2} {...bind(commands.settings, target)} label={t("phone.settings")} />
        <Tool icon={ListChecks} {...bind(commands.results, target)} label={t("steps.results")} />
        <Tool icon={Trash2} {...bind(commands.remove, target)} />
        <Tool icon={EllipsisVertical} label={t("phone.more")} onClick={onMenu} />
      </div>
    );
  }
  return (
    <div ref={root} className="phone-tools" role="group" aria-label={t("studio.tools")} onFocusCapture={rememberFocus}>
      {!focus && !readOnly && <Tool icon={Plus} label={t("phone.add")} onClick={onAdd} />}
      {!focus && goal && <Tool icon={Target} label={t("phone.goal")} onClick={onGoal} />}
      {!focus && doc.units.length > 0 && <Tool icon={TableProperties} label={t("phone.table")} pressed={table} onClick={onTable} />}
      {!focus && find}
      <Tool icon={Maximize} {...bind(commands.fit, undefined)} label={t("phone.fit")} />
      <Tool icon={focus ? X : Maximize2} {...bind(commands.focus, undefined)} label={focus ? t("studio.close") : t("phone.focus")} pressed={focus} />
    </div>
  );
}
