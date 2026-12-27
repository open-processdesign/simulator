import { useTranslation } from "react-i18next";
import { Lightbulb } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ThermoPackage } from "@/opd/types";
import type { Suggestion } from "./suggest";

const GUIDE = "https://github.com/open-processdesign/simulator/blob/main/docs/";

/** Suggested property method with its reason (T101); the user applies it with the button. */
export function ThermoSuggestion({ suggestion, current, henry, missingPairs, onUse }: {
  suggestion: Suggestion;
  current: ThermoPackage;
  /** Dissolved gases set in the document. */
  henry: string[];
  missingPairs: number;
  onUse: (id: ThermoPackage, henry?: string[]) => void;
}) {
  const { t, i18n } = useTranslation();
  const name = t(`thermo.packages.${suggestion.package}.name`);
  const f = suggestion.families;
  const list = (xs?: string[]) => (xs ?? []).join(", ");
  const inUse = current === suggestion.package && (suggestion.henry ?? []).every((id) => henry.includes(id));
  const guide = i18n.resolvedLanguage === "tr" ? `${GUIDE}USER_GUIDE.tr.md#2-termodinamik` : i18n.resolvedLanguage === "en" ? `${GUIDE}USER_GUIDE.md#2-thermodynamics` : `${GUIDE}USER_GUIDE.${i18n.resolvedLanguage}.md`;
  const warnings = [...suggestion.warnings.map((w) => t(`thermo.suggest.warnings.${w}`, { names: list(f.electrolyte) }))];
  if (inUse && missingPairs > 0) warnings.push(t("thermo.suggest.warnings.missing_pairs", { count: missingPairs }));

  return (
    <section aria-label={t("thermo.suggest.badge")} className="flex flex-col gap-2 rounded-md border border-border bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <Lightbulb aria-hidden className="size-4 text-accent-strong" />
          {t("thermo.suggest.title", { name })}
        </h2>
        {inUse ? (
          <span className="rounded-sm bg-accent-soft px-2 py-0.5 text-xs text-accent-strong">{t("thermo.suggest.in_use")}</span>
        ) : (
          <Button size="sm" variant="secondary" onClick={() => onUse(suggestion.package, suggestion.henry)}>{t("thermo.suggest.use", { name })}</Button>
        )}
      </div>
      <p className="text-sm">
        {t(`thermo.suggest.reasons.${suggestion.reason}`, {
          names: suggestion.reason === "nonpolar" ? list([...(f.hydrocarbon ?? []), ...(f.light_gas ?? [])]) : list([...(f.polar ?? []), ...(f.water ?? [])]),
          gases: list(f.light_gas),
        })}
      </p>
      {warnings.length > 0 && (
        <ul className="list-disc pl-5 text-sm text-warn-text">
          {warnings.map((w) => <li key={w}>{w}</li>)}
        </ul>
      )}
      <p className="text-xs text-subtle">
        {t("thermo.suggest.note")}{" "}
        <a href={guide} target="_blank" rel="noreferrer" className="text-accent-strong underline">{t("thermo.suggest.guide")}</a>
      </p>
    </section>
  );
}
