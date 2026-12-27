import type { TFunction } from "i18next";
import { formatNumber } from "@/lib/format";
import type { Units } from "@/report/model";
import { FIGURES, type Advice, type FigureName, type Found, type Outcome, type Rule, type Texts, type Tried, type Value } from "./types";

/** From the best answer to the worst; advice with the same answer follows the yearly cost, then the running cost. */
const ORDER: Outcome[] = ["better", "running_cost_lower", "simpler", "faster", "closes", "trade_off", "matters", "cost_unknown", "does_not_matter", "still_open", "no_gain", "product_lost", "not_solved"];
export const HELPS: readonly Outcome[] = ORDER.slice(0, 5);

/** Advice by calculated benefit, and apart from it what was not calculated, in the order of the rules. */
export function sorted(found: Found, tried: Record<string, Tried>, hidden: readonly string[]) {
  const shown = found.advice.filter((a) => !hidden.includes(a.rule));
  const rank = (a: Advice) => { const k = ORDER.indexOf(tried[a.id].outcome as Outcome); return k < 0 ? ORDER.length : k; };
  const saved = (a: Advice, name: FigureName) => tried[a.id].figures[name]?.difference ?? 0;
  return {
    calculated: shown.filter((a) => tried[a.id]).sort((a, b) => rank(a) - rank(b) || saved(a, "annual_cost") - saved(b, "annual_cost") || saved(a, "running_cost") - saved(b, "running_cost")),
    open: shown.filter((a) => !tried[a.id]),
    hidden: found.rules.filter((r) => hidden.includes(r.id)),
  };
}

const PERCENT = /_share$|^(fraction|purge|proposed_purge|together|efficiency)$/;
const DIFFERENCE = /^(approach|excess_temperature|beyond|kept_drop|valve_drop|pressure_increase)$/;
const KIND: Record<string, string> = { K: "temperature", Pa: "pressure", W: "power", USD: "money" };
const FIGURE_KIND: Record<FigureName, string> = { heating: "power", cooling: "power", power: "power", running_cost: "money", co2: "emission", capital: "money", annual_cost: "money" };

/** The sentences of the advice. Screen and report take them from here, so that they cannot differ (T1430). */
export function adviceWords(t: TFunction, units: Units, lang: string | undefined) {
  const number = (v: number, digits: number) => formatNumber(v, lang, digits);
  const short = (v: number) => (Number.isInteger(v) ? number(v, 0) : v.toLocaleString(lang, { maximumSignificantDigits: 3 }));
  const measured = (kind: string, v: number, digits = units.digits(kind)) => `${number(units.toDisplay(kind, v), digits)} ${units.unit(kind)}`;
  const own = (texts: Texts) => texts[lang === "tr" ? "tr" : "en"];
  const said = (name: string, { value, unit }: Value) => {
    if (unit === "1") return PERCENT.test(name) ? short(Number((value * 100).toPrecision(3))) : short(value);
    const kind = KIND[unit];
    if (kind === "temperature") return DIFFERENCE.test(name) ? measured("temperature_difference", value, 0) : measured(kind, value, 0);
    return measured(kind === "pressure" && DIFFERENCE.test(name) ? "pressure_difference" : kind, value);
  };
  const words = (a: Advice, rule: Rule) => {
    const feed = a.change.find((step) => step.name === "feed_stage")?.value;
    const params = { ...Object.fromEntries(Object.entries({ ...rule.limits, ...a.values }).map(([k, v]) => [k, said(k, v)])), first: a.units[0] ?? "", second: a.units[1] ?? "", about: a.about ?? "",
      feed: feed && typeof feed === "object" ? short(feed.value) : "" };
    const text = (what: string) => t(`advice.rules.${a.rule}.${what}`, params);
    return { title: text("title"), found: text((a.values.beyond?.value ?? 0) > 0 ? "found_beyond" : "found"), change: text("change"),
      estimate: Object.entries(a.estimate).map(([k, v]) => `${t(`advice.figures.${k}`)} ${change(k as FigureName, v.value)}`).join("; ") };
  };
  /** A difference with its sign. */
  const change = (name: FigureName, v: number) => `${v > 0 ? "+" : ""}${measured(FIGURE_KIND[name], v)}`;
  const outcome = (x: Tried) => t(`advice.outcomes.${x.outcome ?? "not_solved"}`);
  /** Rows of the comparison; what is zero on both sides is left out. */
  const rows = (x: Tried) => FIGURES.filter((k) => x.figures[k] && (x.figures[k]!.before || x.figures[k]!.after)).map((k) => {
    const f = x.figures[k]!;
    return [`${t(`advice.figures.${k}`)} [${units.unit(FIGURE_KIND[k])}]`, ...[f.before, f.after, f.difference].map((v) => (v === null ? "–" : number(units.toDisplay(FIGURE_KIND[k], v), units.digits(FIGURE_KIND[k]))))];
  });
  const head = ["", ...["before", "after", "difference"].map((k) => t(`advice.${k}`))];
  /** Everything that the numbers do not say by themselves. */
  const notes = (x: Tried): string[] => {
    const facts = x.facts ?? {}, list = (items: string[]) => items.join(", ");
    const largest = facts.largest ?? "", [unit, what] = largest.split("/");
    return [
      x.payback !== null && x.payback > 0 && t("advice.payback", { years: short(Number(x.payback.toPrecision(2))) }),
      facts.break_even && t("advice.break_even", { price: short(facts.break_even.value) }),
      facts.lost && Object.keys(facts.lost).length > 0 && t("advice.lost", { items: list(Object.entries(facts.lost).map(([c, m]) => `${c} ${measured("mass", m.value, 0)}`)) }),
      facts.passes && t("advice.passes", { items: list(Object.entries(facts.passes).map(([k, n]) => `${k === "now" || k === "start" ? t(`advice.passes_${k}`) : t(`analysis.diagnostics.methods.${k}`)} ${n ?? t("advice.passes_none")}`)) }),
      facts.open && facts.open.length > 0 && t("advice.still_open", { items: list(facts.open) }),
      largest && t("advice.largest", { name: what ? t(`advice.product_${what}`, { unit }) : t(`advice.figures.${largest}`), value: short((facts.moved?.[largest] ?? 0) * 100) }),
      ...(x.outcome === "product_lost" ? x.products.filter((p) => !p.kept).map((p) => t("advice.lost_product", { product: p.product, component: p.component,
        flow_before: measured("molar_flow", p.flow.before), flow_after: measured("molar_flow", p.flow.after), before: number(p.fraction.before, 4), after: number(p.fraction.after, 4) })) : []),
      x.missing && x.missing.utilities.length > 0 && t("advice.missing_utilities", { items: list(x.missing.utilities) }),
      x.missing && x.missing.equipment.length > 0 && t("advice.missing_equipment", { items: list(x.missing.equipment) }),
      x.economics && [t("advice.new_plant", { years: short(x.economics.operating_years), rate: short(x.economics.discount_rate * 100) }), x.economics.assumed && t("advice.assumed")].filter(Boolean).join(" "),
    ].filter((line): line is string => !!line);
  };
  return { words, outcome, rows, head, notes, own };
}
