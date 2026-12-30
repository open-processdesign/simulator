import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { EllipsisVertical, Search, Undo2 } from "lucide-react";
import { useEngine } from "@/engine/EngineProvider";
import { cn } from "@/lib/utils";
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { commandButton, commands } from "@/lib/commands";
import type { Step } from "@/steps";
import { FileMenu, ProcessName } from "./FileMenu";
import { MoreSheet } from "@/views";
import { useRunState } from "./useRunState";
import { useOutputCommands } from "./useOutputCommands";

/** Top bar of a phone (T172): file · name and state · undo · run · everything else. */
export function PhoneBar({ step }: { step: Step }) {
  const { t } = useTranslation();
  const undo = commandButton(commands.undo, useFlowsheet(), undefined);
  const { status } = useEngine();
  const state = useRunState();
  const [more, setMore] = useState(false);
  const output = useOutputCommands();
  const moreButton = useRef<HTMLButtonElement>(null);
  const closeMore = () => { setMore(false); moreButton.current?.focus(); };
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
      <button type="button" className={button} aria-label={t("studio.find")}
        onClick={commandButton(commands.search, undefined, undefined).onClick}><Search aria-hidden className="size-5" /></button>
      <button ref={moreButton} type="button" className={button} aria-label={t("phone.more")} aria-haspopup="dialog" aria-expanded={more} onClick={() => setMore(true)}>
        <EllipsisVertical aria-hidden className="size-5" />
      </button>
      {more && <MoreSheet step={step} onClose={closeMore} output={output} />}
    </header>
  );
}
