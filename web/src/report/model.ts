/**
 * Report export (T132, D053): one report model, rendered as printable HTML (PDF through the
 * browser's print dialog) and as a Word file (`docx`, MIT, loaded only when used). All
 * numbers come from the last run; text is in the current language and unit set.
 */
import type { TFunction } from "i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { balanceBasis, balanceTable } from "@/results/balance";
import { propertyRows } from "@/results/streamProperties";
import type { RunResults } from "@/state/RunProvider";

export interface Units {
  unit: (name: string) => string;
  digits: (name: string) => number;
  toDisplay: (name: string, si: number) => number;
}

export interface Table {
  head: string[];
  rows: string[][];
  /** Which columns hold numbers and go to the right; by default all but the first. */
  numeric?: boolean[];
}

export interface ReportModel {
  title: string;
  subtitle?: string;
  description?: string;
  meta: [string, string][];
  disclaimer: string;
  components: Table;
  streams: Table;
  units: { id: string; type: string; table: Table }[];
  balance?: Table;
  balanceBasis?: string;
  issues: string[];
  labels: Record<"components" | "flowsheet" | "streams" | "units" | "balance" | "issues" | "no_issues", string>;
}

export function buildReport(doc: Flowsheet, results: RunResults, issues: EngineIssue[], t: TFunction,
  units: Units, lang: string | undefined, now = new Date()): ReportModel {
  const q = (name: string, v: number | undefined) => (v === undefined ? "–" : formatNumber(units.toDisplay(name, v), lang, units.digits(name)));
  const frac = (v: number | undefined) => (v === undefined ? "–" : formatNumber(v, lang, 4));
  const ids = doc.streams.map((s) => s.id).filter((id) => results.streams[id]);

  const streamRows: string[][] = [
    [t("results.from_to"), "", ...ids.map((id) => { const s = doc.streams.find((x) => x.id === id)!; return `${s.from.unit} → ${s.to.unit}`; })],
    ...(["temperature", "pressure", "molar_flow"] as const).map((f) =>
      [t(`flowsheet.specs.${f}`), units.unit(f), ...ids.map((id) => q(f, results.streams[id][f]?.value))]),
    [t("flowsheet.specs.vapor_fraction"), "–", ...ids.map((id) => frac(results.streams[id].vapor_fraction?.value))],
    ...doc.components.map((c) => [`x ${c.name}`, "–", ...ids.map((id) => frac(results.streams[id].mole_fractions?.[c.id]))]),
    ...propertyRows(results.streams, doc.components).map((r) => [t(`properties.${r.key}`, { name: r.component?.name }),
      r.quantity ? units.unit(r.quantity) : "–", ...ids.map((id) => (r.quantity ? q(r.quantity, r.value(id)) : frac(r.value(id))))]),
  ];

  const unitName = (name: string) =>
    name.startsWith("split_") ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) })
      : name.startsWith("extent_") ? t("flowsheet.extent_n", { n: name.slice(7) })
      : name.startsWith("equilibrium_constant_") ? `${t("flowsheet.specs.equilibrium_constant")} ${name.slice(21)}`
      : t(`flowsheet.specs.${name}`, { defaultValue: name });

  return {
    title: doc.name,
    description: doc.description,
    meta: [
      [t("report.date"), now.toLocaleString(lang, { dateStyle: "medium", timeStyle: "short" })],
      [t("report.property_method"), t(`thermo.packages.${doc.thermo.package}.name`, { defaultValue: doc.thermo.package })],
      [t("report.engine"), results.engine_version],
      [t("report.status"), results.converged ? t("report.converged") : t("report.not_converged")],
    ],
    disclaimer: t("app.disclaimer"),
    components: {
      head: [t("components.name"), t("components.cas"), t("components.formula")],
      rows: doc.components.map((c) => [c.name, c.cas ?? t(c.user ? "components.user_defined" : "components.assay_cut"), c.formula ?? "–"]),
    },
    streams: { head: [t("flowsheet.stream"), t("results.unit_col"), ...ids], rows: streamRows },
    units: Object.entries(results.units).map(([id, values]) => ({
      id,
      type: t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" }),
      table: {
        head: [t("csv.quantity"), t("csv.value"), t("results.unit_col")],
        rows: Object.entries(values).map(([name, v]) => [unitName(name), q(name, v.value), units.unit(name)]),
      },
    })),
    balanceBasis: results.balance && balanceBasis(results.balance, t, lang),
    balance: results.balance && balanceTable(results.balance, t, units, lang),
    issues: issues.map((i) => issueText(t, i)),
    labels: {
      components: t("report.components"), flowsheet: t("report.flowsheet"), streams: t("results.stream_table"),
      units: t("results.unit_results"), balance: t("balance.title"), issues: t("results.messages"), no_issues: t("report.no_issues"),
    },
  };
}
