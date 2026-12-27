import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import type { Units } from "@/report/model";
import type { RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import type { CaseMatch, Difference, Evidences, MatchItem, Span } from "./types";

export interface EvidenceLine { key: "balances" | "ranges" | "parameters" | "cases" | "gaps"; title: string; text: string; look: boolean }

/** The sentences of the evidence list. Screen and report take them from here, so that they cannot differ (T1405). */
export function evidenceWords(t: TFunction, units: Units, lang: string | undefined) {
  const language = lang === "tr" ? "tr" : "en";
  const number = (v: number, digits: number) => formatNumber(v, lang, digits);
  const percent = (v: number) => number(Math.abs(v) < 5e-7 ? 0 : Math.abs(v) * 100, 4);
  const span = (show: (v: number) => string, [low, high]: Span) => (show(low) === show(high) ? show(low) : `${show(low)}–${show(high)}`);
  const measured = (kind: "temperature" | "pressure", s: Span) =>
    `${span((v) => number(units.toDisplay(kind, v), kind === "temperature" ? 0 : units.digits(kind)), s)} ${units.unit(kind)}`;
  const method = (name: string) => t(`thermo.packages.${name}.name`);
  const itemName = (x: MatchItem) => {
    const name = x.label && x.label !== x.unit ? `${x.unit} · ${x.label}` : `${x.unit} · ${t(`units.${x.type}`)}`;
    return x.subject === "unit" ? name : `${name}, ${t("evidence.panel.equilibrium_of")}`;
  };
  const difference = (d: Difference) => {
    if (d.what === "parameters") return t("evidence.match.parameters");
    const said = (what: string, here: string, there: string) => t("evidence.match.here_case", { what, here, case: there });
    if (d.what === "method") return said(t("evidence.match.method"), d.here.map(method).join(" + "), d.case.map(method).join(", "));
    if (d.what === "composition") return said(t("evidence.match.fraction_of", { name: d.name }), span((v) => number(v, 3), d.here), span((v) => number(v, 3), d.case));
    return said(t(`evidence.match.${d.what}`), measured(d.what, d.here), measured(d.what, d.case));
  };
  const caseText = (c: CaseMatch) => (c.own ? [t("evidence.match.own")] : [
    ...c.differences.map(difference),
    ...(c.unknown.length ? [t("evidence.match.unknown", { list: c.unknown.map((u) => t(`evidence.match.${u}`).toLocaleLowerCase(language)).join(", ") })] : []),
    ...(c.differences.length + c.unknown.length ? [] : [t("evidence.match.same")])]);
  const pairs = (list: MatchItem["pairs"]) => list.map((p) => p.names.join("–")).join(", ");
  /** Why there is no case, and what is there instead. */
  const without = (x: MatchItem) => {
    if (x.without_case.length) return [t("evidence.match.no_component", { names: x.without_case.join(", ") })];
    const known = x.pairs.filter((p) => p.cases.length), open = x.pairs.filter((p) => !p.cases.length);
    return [t(x.subject === "unit" ? "evidence.match.no_unit" : "evidence.match.no_mixture"),
      ...(x.other_methods.length ? [t("evidence.match.other_methods", { methods: x.other_methods.map(method).join(", ") })] : []),
      ...(known.length ? [t("evidence.match.pairs", { list: pairs(known) }), ...(open.length ? [t("evidence.match.pairs_open", { list: pairs(open) })] : [])] : [])];
  };

  const lines = ({ items, counts, lines: origins }: Evidences, results: RunResults): EvidenceLine[] => {
    const overall = results.balance?.overall, mass = overall?.mass_error?.value, energy = overall?.energy_error?.value;
    const outside = origins.filter((x) => x.beyond), inBalance = outside.filter((x) => x.enters === "balance").length;
    const unknown = origins.filter((x) => x.range === null && x.origin === "data").length;
    const estimate = origins.filter((x) => x.origin === "estimate").length, missing = origins.filter((x) => x.origin === "missing").length;
    const gaps = items.filter((x) => x.verdict === "none"), absent = [...new Set(items.flatMap((x) => x.without_case))];
    const title = (key: EvidenceLine["key"]) => ({ key, title: t(`evidence.panel.${key}`) });
    return [
      { ...title("balances"), look: mass === undefined || energy === undefined, text: mass === undefined ? t("evidence.panel.balances_none")
        : energy === undefined ? t("evidence.panel.balances_open", { mass: percent(mass) }) : t("evidence.panel.balances_text", { mass: percent(mass), energy: percent(energy) }) },
      { ...title("ranges"), look: outside.length > 0, text: [outside.length ? t("evidence.panel.ranges_text", { balance: inBalance, table: outside.length - inBalance }) : t("evidence.panel.ranges_ok"),
        unknown > 0 && t("evidence.panel.ranges_unknown", { count: unknown })].filter(Boolean).join(" ") },
      { ...title("parameters"), look: estimate + missing > 0, text: t("evidence.panel.parameters_text", { lines: origins.length, estimate, missing }) },
      { ...title("cases"), look: false, text: t("evidence.panel.cases_text", { u_covered: counts.unit.covered, u_partly: counts.unit.partly, u_none: counts.unit.none,
        e_covered: counts.equilibrium.covered, e_partly: counts.equilibrium.partly, e_none: counts.equilibrium.none }) },
      { ...title("gaps"), look: gaps.length > 0, text: gaps.length === 0 ? t("evidence.panel.gaps_ok") : [t("evidence.panel.gaps_text", { count: gaps.length, all: items.length,
        list: gaps.map((x) => (x.subject === "unit" ? x.unit : `${x.unit} (${t("evidence.panel.equilibrium_of")})`)).join(", ") }),
        absent.length > 0 && t("evidence.panel.gaps_components", { names: absent.join(", ") })].filter(Boolean).join(" ") },
    ];
  };
  return { language, itemName, caseText, without, lines, evidence: (kind: CaseMatch["evidence"]) => t(`analysis.validation.kinds.${kind}`) } as const;
}

export function useEvidenceWords() {
  const { t, i18n } = useTranslation();
  return evidenceWords(t, useUnits(), i18n.resolvedLanguage);
}
