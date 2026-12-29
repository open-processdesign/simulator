import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { ClipboardList, ClipboardPaste, Download, EllipsisVertical, FileText, FileType, Grid3x3, Network, Redo2, StepForward, Tag, Undo2, X, type LucideIcon } from "lucide-react";
import { useEngine } from "@/engine/EngineProvider";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { cn } from "@/lib/utils";
import { RunButton } from "@/results/RunButton";
import { useCanvas } from "@/state/canvas";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { OVERLAYS, useWorkspace } from "@/state/workspace";
import { commandButton, commands } from "@/lib/commands";
import { useOutputCommands } from "./useOutputCommands";
import type { Step } from "@/steps";
import { FileMenu, ProcessName } from "./FileMenu";
import { OVERLAY_ICON } from "./overlayIcons";
import { OfflineInfo } from "./OfflineInfo";
import { LanguageSelect, UnitSetSelect } from "./Preferences";
import { useRunState } from "./useRunState";

/** Top bar of a phone (T172): file · name and state · undo · run · everything else. */
export function PhoneBar({ step }: { step: Step }) {
  const { t } = useTranslation();
  const undo = commandButton(commands.undo, useFlowsheet(), undefined);
  const { status } = useEngine();
  const state = useRunState();
  const [more, setMore] = useState(false);
  const button = "flex size-10 shrink-0 items-center justify-center rounded-md text-chrome-text disabled:opacity-35";
  return (
    <header className="phone-bar flex shrink-0 items-center gap-1 bg-chrome pr-1 text-chrome-text">
      <div className="flex h-12 shrink-0"><FileMenu /></div>
      <div className="min-w-0 flex-1 px-1">
        <ProcessName />
        <p role="status" className="flex items-center justify-center gap-1.5 text-[11px] leading-4 text-chrome-muted">
          <span aria-hidden className={cn("size-[7px] shrink-0 rounded-full", status.state === "ready" ? state.dot : status.state === "failed" ? "bg-error" : "animate-pulse bg-warn")} />
          <span data-testid="run-state" className="truncate">
            {status.state === "ready" ? state.text : status.state === "failed" ? t("engine.failed") : t("engine.loading")}
          </span>
        </p>
      </div>
      <button type="button" className={button} aria-label={undo.label} aria-description={undo["aria-description"]} disabled={undo.disabled} title={undo.title} onClick={undo.onClick}><Undo2 aria-hidden className="size-5" /></button>
      <RunButton iconOnly tour="run" />
      <button type="button" className={button} aria-label={t("phone.more")} aria-haspopup="dialog" aria-expanded={more} onClick={() => setMore(true)}>
        <EllipsisVertical aria-hidden className="size-5" />
      </button>
      {more && <MoreSheet step={step} onClose={() => setMore(false)} />}
    </header>
  );
}

function Row({ icon: Icon, label, pressed, disabled, title, onClick, "aria-description": reason }: {
  icon: LucideIcon; label: string; pressed?: boolean; disabled?: boolean; title?: string; "aria-description"?: string; onClick: () => void;
}) {
  return (
    <button type="button" aria-pressed={pressed} aria-description={reason} disabled={disabled} title={disabled ? title : undefined} onClick={onClick}
      className={cn("flex min-h-11 items-center gap-2.5 rounded-md border px-3 text-left text-sm disabled:opacity-45",
        pressed ? "border-accent bg-accent-soft" : "border-border")}>
      <Icon aria-hidden className={cn("size-[18px] shrink-0", pressed ? "text-accent-strong" : "text-muted")} />{label}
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
function MoreSheet({ step, onClose }: { step: Step; onClose: () => void }) {
  const { t } = useTranslation();
  const redo = commandButton(commands.redo, useFlowsheet(), undefined);
  const { actions } = useCanvas();
  const workspace = useWorkspace();
  const output = useOutputCommands();
  const root = useRef<HTMLDivElement>(null);
  const canvas = step === "flowsheet" ? actions : null;
  const act = (button: ReturnType<typeof commandButton>) => ({ ...button, onClick: () => { onClose(); button.onClick(); } });

  useEffect(() => { root.current?.focus(); }, []);

  return createPortal(
    <>
      <button type="button" aria-label={t("studio.close")} tabIndex={-1} className="phone-mask" onClick={onClose} />
      <div ref={root} role="dialog" aria-modal="true" aria-label={t("phone.more")} tabIndex={-1} className="phone-sheet"
        onKeyDown={(e) => e.key === "Escape" && onClose()}>
        <header>
          <h2>{t("phone.more")}</h2>
          <button type="button" aria-label={t("studio.close")} onClick={onClose}><X aria-hidden className="size-5" /></button>
        </header>
        <div className="flex min-h-0 flex-col gap-4 overflow-y-auto p-4">
          <Section title={t("studio.edit")}>
            <Row icon={StepForward} {...act(output(commands.next))} />
            <Row icon={Redo2} {...act(redo)} />
            {canvas && <>
              <Row icon={ClipboardPaste} {...act(canvas.bind(commands.paste, undefined))} />
              <Row icon={Network} {...act(canvas.bind(commands.arrange, undefined))} />
            </>}
          </Section>
          {canvas && <Section title={t("command.show")}>
            {OVERLAYS.map((o) => {
              const on = workspace.overlays.includes(o);
              return <Row key={o} icon={OVERLAY_ICON[o]} label={t(`flowsheet.specs.${o}`)} pressed={on}
                onClick={commandButton(commands.overlay, undefined, o).onClick} />;
            })}
            <Row icon={Tag} {...commandButton(commands.names, undefined, undefined)} pressed={workspace.names} />
            <Row icon={Grid3x3} {...commandButton(commands.grid, undefined, undefined)} pressed={workspace.grid} />
            <div className="flex min-h-11 items-center rounded-md border border-border px-1"><SymbolMenu /></div>
          </Section>}
          <Section title={t("command.report")}>
            <Row icon={FileText} {...act(output(commands.pdf))} label="PDF" />
            <Row icon={FileType} {...act(output(commands.word))} label="Word" />
            <Row icon={ClipboardList} {...act(output(commands.datasheets))} />
            <Row icon={Download} {...act(output(commands.csv))} label="CSV" />
          </Section>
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
