import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import type { Component } from "@/opd/types";

type Numbers = Record<string, number>;

/** The reaction as it is written on paper: `2 A + B → C`; empty while one side is missing. */
export function equation(components: Component[], coefficients: Numbers, number: (n: number) => string): string {
  const side = (sign: 1 | -1) => components.filter((c) => (coefficients[c.id] ?? 0) * sign > 0)
    .map((c) => `${Math.abs(coefficients[c.id]) === 1 ? "" : `${number(Math.abs(coefficients[c.id]))} `}${c.name}`).join(" + ");
  const [left, right] = [side(-1), side(1)];
  return left && right ? `${left} → ${right}` : "";
}

/** Coefficients of one reaction, and its orders where it has a rate, as one table with a row for each component (T1458). */
export function CoefficientTable({ components, coefficients, orders, onCoefficient, onOrder }: {
  components: Component[]; coefficients: Numbers; orders?: Numbers;
  onCoefficient: (id: string, value: number | null) => void; onOrder?: (id: string, value: number | null) => void;
}) {
  const { t, i18n } = useTranslation();
  const written = equation(components, coefficients, (n) => formatNumber(n, i18n.resolvedLanguage));
  return <>
    <table className="w-full table-fixed text-sm">
      <thead><tr className="text-xs text-muted">
        <th scope="col" className="text-start font-normal">{t("equipment_window.component")}</th>
        <th scope="col" className="w-28 text-end font-normal">{t("equipment_window.coefficient")}</th>
        {onOrder && <th scope="col" className="w-28 text-end font-normal">{t("equipment_window.order")}</th>}
      </tr></thead>
      <tbody>{components.map((c) => <tr key={c.id}>
        <th scope="row" className="break-words py-0.5 text-start font-normal text-muted">{c.name}</th>
        <td className="py-0.5 pl-2"><QuantityField bare label={`ν ${c.name}`} name="number" value={coefficients[c.id]} onCommit={(v) => onCoefficient(c.id, v)} /></td>
        {onOrder && <td className="py-0.5 pl-2"><QuantityField bare label={t("flowsheet.order_of", { name: c.name })} name="order" value={orders?.[c.id]} onCommit={(v) => onOrder(c.id, v)} /></td>}
      </tr>)}</tbody>
    </table>
    {written && <p className="num text-sm" data-equation>{written}</p>}
  </>;
}
