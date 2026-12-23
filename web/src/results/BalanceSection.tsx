import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";
import type { Balance } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { balanceTable, componentTable, type BalanceTable } from "./balance";

/** Material and energy balance check of the last run (T146). */
export function BalanceSection({ balance, doc }: { balance: Balance; doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  return (
    <section className="flex flex-col gap-2" aria-label={t("balance.title")}>
      <h2 className="text-base font-semibold">{t("balance.title")}</h2>
      <p className="text-sm text-muted">{t("balance.note")}</p>
      <DataTable label={t("balance.title")} table={balanceTable(balance, t, units, lang)} />
      <DataTable label={t("balance.components")} table={componentTable(balance, doc.components, t, units, lang)} />
    </section>
  );
}

function DataTable({ label, table }: { label: string; table: BalanceTable }) {
  return (
    <div className="overflow-x-auto rounded-md border border-border bg-surface">
      <table aria-label={label} className="w-full text-sm">
        <thead className="bg-surface-muted text-muted">
          <tr>
            {table.head.map((h, i) => (
              <th key={h} scope="col" className={i ? "px-3 py-1.5 text-right font-medium" : "px-3 py-1.5 text-left font-medium"}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((r) => (
            <tr key={r[0]} className="border-t border-border">
              <th scope="row" className="whitespace-nowrap px-3 py-1 text-left font-normal">{r[0]}</th>
              {r.slice(1).map((c, i) => <td key={i} className="num whitespace-nowrap px-3 py-1 text-right">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
