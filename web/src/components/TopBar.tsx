import { useTranslation } from "react-i18next";
import { Redo2, Save, Undo2, type LucideIcon } from "lucide-react";
import { LANGUAGES, rememberLanguage, type Language } from "@/i18n";
import { ProcessName } from "@/components/FileMenu";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument } from "@/state/persistence";
import { useUnits } from "@/units/UnitSetProvider";
import { UNIT_SETS } from "@/units/units";

function Quick({ icon: Icon, label, keys, disabled, onClick }: { icon: LucideIcon; label: string; keys?: string; disabled?: boolean; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} title={keys ? `${label} (${keys})` : label} disabled={disabled} onClick={onClick}
      className="rounded-sm p-1.5 text-chrome-text hover:bg-chrome-raised disabled:opacity-35">
      <Icon aria-hidden className="size-4" />
    </button>
  );
}

/** Title strip (T170): logo · quick access (save, undo, redo) · process name · unit set · language. */
export function TopBar() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { doc, undo, redo, canUndo, canRedo, readOnly } = useFlowsheet();

  return (
    <header className="flex h-topbar min-w-0 shrink-0 items-center gap-2 bg-chrome px-3 text-chrome-text">
      <img src="./favicon.svg" alt="" className="size-5 shrink-0" />
      <span className="hidden whitespace-nowrap text-sm font-semibold lg:inline">{t("app.name")}</span>
      <div role="group" aria-label={t("ribbon.quick")} className="flex shrink-0 items-center border-l border-chrome-raised pl-1.5 lg:ml-1">
        <Quick icon={Save} label={t("file.save")} onClick={() => downloadDocument(doc)} />
        <Quick icon={Undo2} label={t("studio.undo")} keys="Ctrl+Z" disabled={readOnly || !canUndo} onClick={undo} />
        <Quick icon={Redo2} label={t("studio.redo")} keys="Ctrl+Y" disabled={readOnly || !canRedo} onClick={redo} />
      </div>
      <div className="flex min-w-0 flex-1 justify-center"><ProcessName /></div>

      <label className="flex shrink-0 items-center">
        <span className="sr-only">{t("shell.units")}</span>
        <select
          title={t(`shell.unit_sets_long.${units.set}`)}
          className="h-7 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised"
          value={units.set}
          onChange={(event) => units.setSet(event.target.value as (typeof UNIT_SETS)[number])}
        >
          {UNIT_SETS.map((u) => (
            <option key={u} value={u}>{t(`shell.unit_sets.${u}`)}</option>
          ))}
        </select>
      </label>

      <label className="flex shrink-0 items-center">
        <span className="sr-only">{t("shell.language")}</span>
        <select
          className="h-7 rounded-sm border border-chrome-raised bg-chrome px-1.5 text-xs text-chrome-text hover:bg-chrome-raised"
          value={i18n.resolvedLanguage}
          onChange={(event) => {
            const lng = event.target.value as Language;
            rememberLanguage(lng);
            void i18n.changeLanguage(lng);
          }}
        >
          {LANGUAGES.map((lng) => (
            <option key={lng} value={lng}>
              {t(`languages.${lng}`)}
            </option>
          ))}
        </select>
      </label>
    </header>
  );
}
