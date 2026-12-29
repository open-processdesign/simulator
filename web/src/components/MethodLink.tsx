import { useTranslation } from "react-i18next";
import { hasAutomaticMethod, type Flowsheet } from "@/opd/types";
import { methodSuggestion } from "@/state/propertyMethod";

/** Compact method readout shared by the explorer and the status bar. */
export function MethodLink({ doc, className }: { doc: Flowsheet; className: string }) {
  const { t } = useTranslation();
  const automatic = hasAutomaticMethod(doc);
  const suggestion = automatic ? methodSuggestion(doc) : null;
  let title: string | undefined;
  if (suggestion) {
    const { families, reason } = suggestion;
    const names = reason === "nonpolar"
      ? [...(families.hydrocarbon ?? []), ...(families.light_gas ?? [])]
      : [...(families.polar ?? []), ...(families.water ?? [])];
    title = t(`thermo.suggest.reasons.${reason}`, { names: names.join(", "), gases: families.light_gas?.join(", ") ?? "" });
  } else if (automatic) {
    title = t("issues.no_components");
  }
  return <a href="#/thermo" className={className} title={title}>
    {doc.thermo.package}{automatic && <> · {t("automatic_method.label")}</>}
  </a>;
}
