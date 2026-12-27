import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";
import { economicsWithSteps } from "./economics";
import { StepButton } from "./StepButton";
import { CalculationSteps } from "./TraceView";
import { equipmentPurchaseCost, TURTON_BASE_CEPCI } from "./equipmentCost";

const FIELDS = [
  "reference_purchase_cost", "reference_cepci", "estimate_cepci", "installation_factor", "other_capex",
  "annual_opex", "annual_revenue", "operating_years", "discount_rate",
] as const;

export function EconomicsSection({ unitResults }: { unitResults?: RunResults["units"] }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const input = doc.economics ?? {};
  const useCorrelations = input.equipment_cost_source === "turton";
  const selected = new Set(input.costed_unit_ids);
  const eligible = new Map(doc.units.filter(({ type }) => type === "pump" || type === "heat_exchanger")
    .map((unit) => [unit.id, unit]));
  const equipmentIds = new Set([...eligible.keys(), ...selected]);
  const estimates = new Map([...equipmentIds].map((id) =>
    [id, equipmentPurchaseCost(eligible.get(id)?.type ?? "", unitResults?.[id])]));
  const selectedEstimates = [...selected].map((id) => estimates.get(id));
  const complete = selectedEstimates.length > 0 && selectedEstimates.every((item) => item?.status === "ready");
  const total = complete ? selectedEstimates.reduce((sum, item) => sum + item.cost, 0) : undefined;
  const basis = useCorrelations
    ? { ...input, currency: "USD", reference_cepci: TURTON_BASE_CEPCI, reference_purchase_cost: total }
    : input;
  const calculated = economicsWithSteps(basis);
  const result = calculated?.results;
  const money = result && new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "currency", currency: basis.currency, currencyDisplay: "code",
  });
  const baseUsd = new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 0,
  });

  return (
    <section aria-label={t("economics.title")} className="rounded-md border border-border bg-surface p-4">
      <p className="mb-3 text-sm text-muted">{t(useCorrelations ? "economics.correlation_basis" : "economics.basis")}</p>
      <label className="mb-3 flex items-center justify-between gap-2 text-sm text-muted">
        {t("economics.cost_source")}
        <select className="h-7 rounded-sm border border-border-strong bg-surface px-2" disabled={readOnly}
          value={useCorrelations ? "turton" : "quoted"}
          onChange={(e) => dispatch({ type: "set_economics", input: {
            equipment_cost_source: e.target.value === "turton" ? "turton" : "quoted",
          } })}>
          <option value="quoted">{t("economics.quoted")}</option>
          {/* Kept for saved files; the engine's estimate in the Analysis view covers every unit (D091). */}
          {useCorrelations && <option value="turton">{t("economics.turton")}</option>}
        </select>
      </label>
      {useCorrelations && (
        <fieldset className="mb-4 grid gap-2 rounded-sm border border-border p-3">
          <legend className="px-1 text-sm font-semibold">{t("economics.costed_units")}</legend>
          {!unitResults && <p className="text-sm text-muted">{t("economics.solve_for_costs")}</p>}
          {equipmentIds.size === 0 && <p className="text-sm text-muted">{t("economics.no_costed_units")}</p>}
          {[...estimates].map(([id, estimate]) => {
            const unit = eligible.get(id);
            const label = unit?.type === "pump" ? "centrifugal_pump"
              : unit?.type === "heat_exchanger" ? "fixed_tube_sheet" : "unavailable_unit";
            return (
              <label key={id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="flex items-center gap-2">
                  <input type="checkbox" checked={selected.has(id)} disabled={readOnly}
                    onChange={(e) => {
                      const ids = new Set(selected);
                      if (e.target.checked) ids.add(id);
                      else ids.delete(id);
                      dispatch({ type: "set_economics", input: { costed_unit_ids: [...ids] } });
                    }} />
                  {id} · {t(`economics.${label}`)}
                </span>
                <span className="num text-muted">
                  {estimate.status === "ready" ? baseUsd.format(estimate.cost)
                    : t(`economics.cost_${estimate.status}`)}
                </span>
              </label>
            );
          })}
          {total !== undefined && (
            <p className="flex justify-between gap-2 border-t border-border pt-2 text-sm font-semibold">
              <span>{t("economics.reference_purchase_cost")}</span><span className="num">{baseUsd.format(total)}</span>
            </p>
          )}
        </fieldset>
      )}
      <div className="grid gap-x-8 gap-y-2 md:grid-cols-2">
        {!useCorrelations && <label className="flex items-center justify-between gap-2 text-sm text-muted">
          {t("economics.currency")}
          <input className="num h-7 w-40 rounded-sm border border-border-strong bg-surface px-2 text-right"
            value={input.currency ?? ""} maxLength={3} disabled={readOnly}
            onChange={(e) => dispatch({ type: "set_economics", input: { currency: e.target.value.toUpperCase() } })} />
        </label>}
        {FIELDS.filter((name) => !useCorrelations || (name !== "reference_purchase_cost" && name !== "reference_cepci")).map((name) => (
          <QuantityField key={name} label={t(`economics.${name}`)} name={name} value={input[name]} disabled={readOnly}
            onCommit={(value) => dispatch({ type: "set_economics", input: { [name]: value ?? undefined } })} />
        ))}
      </div>
      {result && money ? (
        <dl className="mt-4 grid gap-x-8 gap-y-2 border-t border-border pt-4 text-sm md:grid-cols-2">
          {Object.entries(result).map(([name, value]) => (
            <div key={name} className="flex justify-between gap-4">
              <dt className="flex items-center gap-1">{t(`economics.${name}`)}
                <StepButton label={t(`economics.${name}`)} results={() => [{ id: name, label: t(`economics.${name}`), name, value, entered: name === "annual_opex",
                  sources: [{ label: t("trace.names.npv"), trace: calculated?.trace }] }]} /></dt>
              <dd className="num text-right">{money.format(value)}</dd>
            </div>
          ))}
        </dl>
      ) : <p className="mt-3 text-sm text-muted">
        {t(useCorrelations ? "economics.correlation_requirements" : "economics.requirements")}
      </p>}
      {calculated && <div className="mt-4"><CalculationSteps traces={{ npv: calculated.trace }} label={(id) => t(`trace.names.${id}`)} /></div>}
    </section>
  );
}
