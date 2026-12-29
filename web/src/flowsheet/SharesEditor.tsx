import { ComponentPicker } from "./ComponentPicker";
import { useTranslation } from "react-i18next";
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
  const sum = Object.values(shares).reduce((a, b) => a + b, 0);
  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t(`flowsheet.specs.${option}`)}</legend>
      <p className="text-xs text-muted">{t(`flowsheet.${option}_hint`)}</p>
      {doc.components.map((c) => (
        <QuantityField key={c.id} label={c.name} name="fraction" value={shares[c.id]}
          onCommit={(v) => {
            const { [c.id]: _old, ...rest } = shares;
            dispatch({ type: "set_options", id: unit.id, options: { [option]: v === null ? rest : { ...rest, [c.id]: v } } });
          }} />
      ))}
      <ComponentPicker />
      {option === "yields" && (
        <span className={Math.abs(sum - 1) > 1e-4 ? "num text-sm text-warn-text" : "num text-sm text-muted"}>
          {t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) })}
        </span>
      )}
    </fieldset>
  );
}
