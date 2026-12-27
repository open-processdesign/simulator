import { useTranslation } from "react-i18next";
import { LANGUAGES, rememberLanguage, type Language } from "@/i18n";
import { NAMES } from "@/i18n/languages";
import { useUnits } from "@/units/UnitSetProvider";
import { UNIT_SETS } from "@/units/units";

/** Choice of the unit set. */
export function UnitSetSelect({ className }: { className: string }) {
  const { t } = useTranslation();
  const units = useUnits();
  return (
    <select title={t(`shell.unit_sets_long.${units.set}`)} className={className} value={units.set}
      onChange={(event) => units.setSet(event.target.value as (typeof UNIT_SETS)[number])}>
      {UNIT_SETS.map((u) => <option key={u} value={u}>{t(`shell.unit_sets.${u}`)}</option>)}
    </select>
  );
}

/** Choice of the language, remembered for the next visit. */
export function LanguageSelect({ className }: { className: string }) {
  const { i18n } = useTranslation();
  return (
    <select className={className} value={i18n.resolvedLanguage}
      onChange={(event) => {
        const lng = event.target.value as Language;
        rememberLanguage(lng);
        void i18n.changeLanguage(lng);
      }}>
      {LANGUAGES.map((lng) => <option key={lng} value={lng}>{[NAMES[lng].name, NAMES[lng].note].filter(Boolean).join(" · ")}</option>)}
    </select>
  );
}
