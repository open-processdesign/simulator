import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { Redo2, X, type LucideIcon } from "lucide-react";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { commandButton, commands } from "@/lib/commands";
import type { Step } from "@/steps";
import { OfflineInfo } from "./OfflineInfo";
import { LanguageSelect, UnitSetSelect } from "./Preferences";
import { useCommandBindings } from "./useCommandBindings";
import type { useOutputCommands } from "./useOutputCommands";
import { usePrefs } from "@/lib/commandPrefs";

function Row({ icon: Icon, label, pressed, disabled, title, onClick, "aria-description": reason }: {
  icon: LucideIcon; label: string; pressed?: boolean; disabled?: boolean; title?: string; "aria-description"?: string; onClick: () => void;
}) {
  return (
    <button type="button" aria-label={label} aria-pressed={pressed} aria-description={reason} disabled={disabled} title={disabled ? title : undefined} onClick={onClick}
      className={cn("flex min-h-11 items-center gap-2.5 rounded-md border px-3 text-left text-sm disabled:opacity-45",
        pressed ? "border-accent bg-accent-soft" : "border-border")}>
      <Icon aria-hidden className={cn("size-[18px] shrink-0", pressed ? "text-accent-strong" : "text-muted")} />
      <span className="min-w-0 break-words">{label}{disabled && reason && <small aria-hidden className="block">{reason}</small>}</span>
    </button>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="pb-1.5 text-xs font-medium text-muted">{title}</h3>
      <div className="grid grid-cols-2 gap-2">{children}</div>
    </section>
  );
}

/** What the ribbon and the title bar hold on a larger screen. */
export function MoreSheet({ step, onClose, output }: {
  step: Step; onClose: () => void; output: ReturnType<typeof useOutputCommands>;
}) {
  const { t } = useTranslation();
  const redo = commandButton(commands.redo, useFlowsheet(), undefined);
  const { next, pages, files, other } = useCommandBindings(step, true, output);
  const { quick } = usePrefs();
  const tools = [...other, ...files, ...pages.flatMap(page => page.groups.flatMap(group => group.tools))];
  const root = useRef<HTMLDivElement>(null);
  const lastFocus = useRef<HTMLElement>(null);
  const act = (button: Pick<ReturnType<typeof commandButton>, "label" | "disabled" | "title" | "aria-description"> & { onClick?: () => void }) =>
    ({ ...button, onClick: () => { onClose(); button.onClick?.(); } });

  useEffect(() => { root.current?.focus(); }, []);
  useLayoutEffect(() => {
    if (lastFocus.current && !lastFocus.current.isConnected && document.activeElement === document.body) root.current?.focus();
  });

  return createPortal(
    <>
      <button type="button" aria-label={t("studio.close")} tabIndex={-1} className="phone-mask" onClick={onClose} />
      <div ref={root} role="dialog" aria-modal="true" aria-label={t("phone.more")} tabIndex={-1} className="phone-sheet"
        onFocusCapture={(e) => { lastFocus.current = e.target; }}
        onKeyDown={(e) => e.key === "Escape" && onClose()}>
        <header>
          <h2>{t("phone.more")}</h2>
          <button type="button" aria-label={t("studio.close")} onClick={onClose}><X aria-hidden className="size-5" /></button>
        </header>
        <div className="flex min-h-0 flex-col gap-4 overflow-y-auto p-4">
          {quick.length > 0 && <Section title={t("ribbon.quick")}>
            {quick.map(id => {
              const item = tools.find(tool => tool.id === id);
              return item && <Row key={id} {...item} {...act(item)} />;
            })}
          </Section>}
          <Section title={t("studio.edit")}>
            <Row {...next} {...act(next)} />
            <Row icon={Redo2} {...act(redo)} />
            {pages[0].groups.find(({ id }) => id === "edit")?.tools.map((item) => <Row key={item.label} {...item} {...act(item)} />)}
          </Section>
          {pages.slice(1).map((page) => (
            <Section key={page.id} title={page.label}>
              {page.groups.flatMap(({ tools }) => tools).map((item) => <Row key={item.label} {...item} {...act(item)} />)}
              {page.groups.some(({ symbols }) => symbols) && <div className="flex min-h-11 items-center rounded-md border border-border px-1"><SymbolMenu /></div>}
            </Section>
          ))}
          <Section title={t("phone.preferences")}>
            <label className="flex flex-col gap-1 text-xs text-muted">{t("shell.units")}
              <UnitSetSelect className="h-11 rounded-md border border-border-strong bg-surface px-2 text-text" /></label>
            <label className="flex flex-col gap-1 text-xs text-muted">{t("shell.language")}
              <LanguageSelect className="h-11 rounded-md border border-border-strong bg-surface px-2 text-text" /></label>
          </Section>
          <OfflineInfo onAction={onClose} />
          <p className="text-xs text-muted">{t("app.disclaimer")}</p>
        </div>
      </div>
    </>,
    document.body,
  );
}
