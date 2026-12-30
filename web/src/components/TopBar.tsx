import { useTranslation } from "react-i18next";
import { Redo2, Save, Undo2, type LucideIcon } from "lucide-react";
import { LanguageSelect, UnitSetSelect } from "@/components/Preferences";
import { ProcessName } from "@/components/FileMenu";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { commandButton, commands } from "@/lib/commands";

function Quick({ icon: Icon, label, keys, disabled, onClick, "aria-description": reason }: { icon: LucideIcon; label: string; keys?: string; disabled?: boolean; "aria-description"?: string; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} aria-description={reason} title={keys ? `${label} (${keys})` : label} disabled={disabled} onClick={onClick}
      className="rounded-sm p-1.5 text-chrome-text hover:bg-chrome-raised disabled:opacity-35">
      <Icon aria-hidden className="size-4" />
    </button>
  );
}

/** Title strip (T170): logo · quick access (save, undo, redo) · process name · unit set · language. */
export function TopBar() {
  const { t } = useTranslation();
  const doc = useFlowsheet();

  return (
    <header className="flex h-topbar min-w-0 shrink-0 items-center gap-2 bg-chrome px-3 text-chrome-text">
      <img src="./favicon.svg" alt="" className="size-5 shrink-0" />
      <span className="hidden whitespace-nowrap text-sm font-semibold lg:inline">{t("app.name")}</span>
      <div role="group" aria-label={t("ribbon.quick")} className="flex shrink-0 items-center border-l border-chrome-raised pl-1.5 lg:ml-1">
        <Quick icon={Save} {...commandButton(commands.save, doc, undefined)} />
        <Quick icon={Undo2} {...commandButton(commands.undo, doc, undefined)} keys={commands.undo.keys[0]} />
        <Quick icon={Redo2} {...commandButton(commands.redo, doc, undefined)} keys={commands.redo.keys[0]} />
      </div>
      <div id="quick-access-pins" className="flex min-w-0 max-w-36 items-center overflow-x-auto empty:hidden" />
      <div className="flex min-w-0 flex-1 justify-center"><ProcessName /></div>

      <label className="flex shrink-0 items-center">
        <span className="sr-only">{t("shell.units")}</span>
        <UnitSetSelect className="h-7 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised" />
      </label>

      <label className="flex shrink-0 items-center">
        <span className="sr-only">{t("shell.language")}</span>
        <LanguageSelect className="h-7 w-36 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised" />
      </label>
    </header>
  );
}
