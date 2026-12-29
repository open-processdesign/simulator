import { ComponentPicker } from "./ComponentPicker";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";

/** One number per component: recovery to the top of a splitter, or mass yield of a reactor (T145B). */
export function SharesEditor({ unit }: { unit: Unit }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const option = unit.type === "component_splitter" ? "recoveries" : "yields";
  const shares = (unit.options?.[option] as Record<string, number> | undefined) ?? {};
  const save = (next: Record<string, number>) => dispatch({ type: "set_options", id: unit.id, options: { [option]: next } });
  const sum = Object.values(shares).reduce((a, b) => a + b, 0);
  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t(`flowsheet.specs.${option}`)}</legend>
      <p className="text-xs text-muted">{t(`flowsheet.${option}_hint`)}</p>
      {option === "recoveries" && <>
        <div className="flex gap-2">
          {([1, 0] as const).map((all) => <Button key={all} type="button" variant="secondary" size="sm" onClick={() => save(Object.fromEntries(doc.components.map((c) => [c.id, all])))}>
            {t(all ? "equipment_window.all_one" : "equipment_window.all_zero")}</Button>)}
        </div>
        <div aria-hidden className="flex justify-between text-xs text-muted"><span /><span>{t("equipment_window.to_top")} · {t("equipment_window.to_bottom")}</span></div>
      </>}
      {doc.components.map((c) => (
        <div key={c.id} className="flex items-center gap-2">
          <div className="min-w-0 flex-1"><QuantityField label={c.name} name="fraction" value={shares[c.id]}
            onCommit={(v) => {
              const { [c.id]: _old, ...rest } = shares;
              save(v === null ? rest : { ...rest, [c.id]: v });
            }} /></div>
          {option === "recoveries" && <output aria-label={`${c.name}, ${t("equipment_window.to_bottom")}`} className="num w-14 text-right text-sm text-muted">
            {shares[c.id] === undefined ? "–" : formatNumber(1 - shares[c.id], i18n.resolvedLanguage, 4)}</output>}
        </div>
      ))}
      {option === "yields" && (
        <span className={Math.abs(sum - 1) > 1e-4 ? "num text-sm text-warn-text" : "num text-sm text-muted"}>
          {t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) })}
        </span>
      )}
    </fieldset>
  );
}
