import type { TFunction } from "i18next";
import { formatNumber } from "@/lib/format";
import type { Component } from "@/opd/types";
import type { Balance } from "@/state/RunProvider";

interface UnitFormat {
  unit: (name: string) => string;
  digits: (name: string) => number;
  toDisplay: (name: string, si: number) => number;
}

export interface BalanceTable {
  head: string[];
  rows: string[][];
}

/** Round-off is shown as 0; an error is a percentage of the flow or of the largest energy term. */
function percent(value: number | undefined, lang: string | undefined): string {
  if (value === undefined) return "–";
  const shown = Math.abs(value) < 5e-7 ? 0 : value * 100;
  return formatNumber(shown, lang, 4);
}

/** The whole flowsheet first, then each unit; shared by Results and the report (T146). */
export function balanceTable(balance: Balance, t: TFunction, units: UnitFormat, lang: string | undefined): BalanceTable {
  const flow = (name: string, v?: number) => (v === undefined ? "–" : formatNumber(units.toDisplay(name, v), lang, units.digits(name)));
  const row = (label: string, e: Balance["overall"]) => [label,
    flow("mass_flow", e.mass_in?.value), flow("mass_flow", e.mass_out?.value), percent(e.mass_error?.value, lang),
    flow("power", e.heat?.value), flow("power", e.work?.value), percent(e.energy_error?.value, lang)];
  const mass = units.unit("mass_flow");
  const power = units.unit("power");
  return {
    head: [t("balance.scope"), `${t("balance.mass_in")} (${mass})`, `${t("balance.mass_out")} (${mass})`, `${t("balance.mass_error")} (%)`,
      `${t("balance.heat")} (${power})`, `${t("balance.work")} (${power})`, `${t("balance.energy_error")} (%)`],
    rows: [row(t("balance.overall"), balance.overall), ...Object.entries(balance.units).map(([id, e]) => row(id, e))],
  };
}

/** Mass flow of each solid entering and leaving the flowsheet. */
export function solidsTable(balance: Balance, t: TFunction, units: UnitFormat, lang: string | undefined): BalanceTable {
  const flow = (v?: number) => (v === undefined ? "–" : formatNumber(units.toDisplay("mass_flow", v), lang, units.digits("mass_flow")));
  const u = units.unit("mass_flow");
  return {
    head: [t("balance.solid"), `${t("balance.in")} (${u})`, `${t("balance.out")} (${u})`],
    rows: Object.entries(balance.solid_components ?? {}).map(([name, e]) => [name, flow(e.in?.value), flow(e.out?.value)]),
  };
}

/** Component flows entering, formed by reaction and leaving the flowsheet. */
export function componentTable(balance: Balance, components: Component[], t: TFunction, units: UnitFormat,
  lang: string | undefined): BalanceTable {
  const flow = (v?: number) => (v === undefined ? "–" : formatNumber(units.toDisplay("molar_flow", v), lang, units.digits("molar_flow")));
  const u = units.unit("molar_flow");
  return {
    head: [t("balance.component"), `${t("balance.in")} (${u})`, `${t("balance.generated")} (${u})`, `${t("balance.out")} (${u})`],
    rows: components.filter((c) => balance.components[c.id]).map((c) => {
      const e = balance.components[c.id];
      return [c.name, flow(e.in?.value), flow(e.generated?.value), flow(e.out?.value)];
    }),
  };
}
