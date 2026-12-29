import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import type { Quantity } from "@/opd/types";
import { resultName } from "@/results/UnitResults";
import { useUnits } from "@/units/UnitSetProvider";

const MOST = 5;

/** The first calculated values of the equipment, right below its inputs; grey, since they cannot be typed. */
export function MainResults({ values, entered, note }: { values: Record<string, Quantity> | undefined; entered: string[]; note: string }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const shown = Object.entries(values ?? {}).filter(([name]) => !entered.includes(name)).slice(0, MOST);
  return (
    <section aria-label={t("equipment_window.calculated")} className="rounded-md border border-border px-3 py-2 text-sm text-muted">
      <h3 className="text-xs font-semibold">{t("equipment_window.calculated")}</h3>
      {shown.length === 0 ? <p className="text-xs">{note}</p> : (
        <dl className="grid grid-cols-[1fr_auto_auto] items-baseline gap-x-2">
          {shown.map(([name, q]) => (
            <div key={name} className="contents">
              <dt>{resultName(t, name)}</dt>
              <dd className="num text-right">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))}</dd>
              <dd className="num min-w-12 text-xs">{units.unit(name)}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
