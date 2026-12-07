import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { calculateEconomics } from "./economics";

const FIELDS = [
  "reference_purchase_cost", "reference_cepci", "estimate_cepci", "installation_factor", "other_capex",
  "annual_opex", "annual_revenue", "operating_years", "discount_rate",
] as const;

export function EconomicsSection() {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const input = doc.economics ?? {};
  const result = calculateEconomics(input);
  const money = result && new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "currency", currency: input.currency, currencyDisplay: "code",
  });

  return (
    <details className="rounded-md border border-border bg-surface p-4">
      <summary className="cursor-pointer font-semibold">{t("economics.title")}</summary>
      <p className="my-3 text-sm text-muted">{t("economics.basis")}</p>
      <div className="grid gap-x-8 gap-y-2 md:grid-cols-2">
        <label className="flex items-center justify-between gap-2 text-sm text-muted">
          {t("economics.currency")}
          <input className="num h-7 w-40 rounded-sm border border-border-strong bg-surface px-2 text-right"
            value={input.currency ?? ""} maxLength={3} disabled={readOnly}
            onChange={(e) => dispatch({ type: "set_economics", input: { currency: e.target.value.toUpperCase() } })} />
        </label>
        {FIELDS.map((name) => (
          <QuantityField key={name} label={t(`economics.${name}`)} name={name} value={input[name]} disabled={readOnly}
            onCommit={(value) => dispatch({ type: "set_economics", input: { [name]: value ?? undefined } })} />
        ))}
      </div>
      {result && money ? (
        <dl className="mt-4 grid gap-x-8 gap-y-2 border-t border-border pt-4 text-sm md:grid-cols-2">
          {Object.entries(result).map(([name, value]) => (
            <div key={name} className="flex justify-between gap-4">
              <dt>{t(`economics.${name}`)}</dt>
              <dd className="num text-right">{money.format(value)}</dd>
            </div>
          ))}
        </dl>
      ) : <p className="mt-3 text-sm text-muted">{t("economics.requirements")}</p>}
    </details>
  );
}
