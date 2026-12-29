import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useCalculation } from "@/analysis/shared";
import { InputRow, InputTable } from "@/components/InputTable";
import { Button } from "@/components/ui/button";
import { IssueList } from "@/results/IssueList";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";

/** Cost of one equipment, calculated when asked for. */
export function WindowCost({ unitId, results }: { unitId: string; results: RunResults | null | undefined }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, ready, run } = useCalculation("costing");
  const [calculated, setCalculated] = useState<typeof results>();
  const shown = calculated === results ? outcome : undefined;
  const money = new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 0,
  });
  const estimate = () => {
    setCalculated(results);
    void run({ ...doc, results }, { cepci: doc.economics?.estimate_cepci ?? 397 });
  };
  const rows = shown?.state === "done" ? shown.result.equipment?.filter((r) => r.unit === unitId) : undefined;
  return <section className="space-y-2 rounded-md border border-border bg-surface p-3 text-sm">
    <h3 className="font-semibold">{t("analysis.costs.title")}</h3>
    {!results && <p className="text-muted">{t("analysis.hydraulics.need_run")}</p>}
    <Button type="button" size="sm" variant="secondary" disabled={!results || !ready} onClick={estimate}>{t("analysis.calculate")}</Button>
    <div aria-live="polite">
      {shown?.state === "running" && <p>{t("run.running")}</p>}
      {shown?.state === "failed" && <p className="text-error">{t("results.engine_error", { error: shown.error })}</p>}
      {shown?.state === "done" && <IssueList issues={shown.result.issues.filter((i) => !i.target?.id || i.target.id === unitId)} />}
      {rows?.length ? <InputTable label={t("analysis.costs.title")}>{rows.map((r, i) =>
        <InputRow key={i} label={t(`analysis.costs.names.${r.equipment}`)}>
          <div className="text-muted">{t("analysis.costs.purchase")} <output className="num">{money.format(r.purchase_cost.value)}</output></div>
          <div className="text-muted">{t("analysis.costs.installed")} <output className="num">{money.format(r.bare_module_cost.value)}</output></div>
        </InputRow>)}</InputTable> : shown?.state === "done" && <p className="text-muted">{t("dock.empty")}</p>}
    </div>
  </section>;
}
