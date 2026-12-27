/** The words and numbers of the comparison of methods, the same on the screen and in its report (T1419 to T1422). Nothing is calculated here. */
import type { TFunction } from "i18next";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import type { Units } from "@/report/model";
import { resultName } from "@/results/UnitResults";
import type { AccuracyCase, DecisionRow, MethodCost, MethodDecisions, MethodDifference, MethodErrors, MethodSolution, UnitDifference } from "./methodSolve";

export interface CostLine { key: string; label: string; /** Absent for the heading of a group. */ cells?: string[]; strong?: boolean }
export type MethodTexts = ReturnType<typeof methodTexts>;

export function methodTexts(t: TFunction, units: Units, lang: string | undefined, doc: Pick<Flowsheet, "components">) {
  const method = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const methods = (all: ThermoPackage[]) => all.map(method).join(", ");
  const number = (v: number, digits: number) => formatNumber(v, lang, digits);
  const amount = (quantity: string, v: number) => number(units.toDisplay(quantity, v), units.digits(quantity));
  const show = (quantity: string, v: number) => `${amount(quantity, v)} ${units.unit(quantity)}`;
  const power = (unit: string) => unit.replace(/2$/, "²").replace(/3$/, "³");
  const language: "en" | "tr" = lang === "tr" ? "tr" : "en";

  /** Why a method has no solution. */
  const failure = (s: MethodSolution) => {
    const issue = s.issues.find((x) => x.severity === "error") ?? s.issues[0];
    return s.error ?? (issue ? issueText(t, issue) : t("analysis.compare.no_result"));
  };

  const part = (key: string, o: Record<string, unknown> = {}) => t(`method_parting.${key}`, o);
  const parting = {
    /** What differs in a unit that got the same inlets. */
    unit: (u: UnitDifference) => u.status === "failed" ? (u.issue ? issueText(t, u.issue) : "") : u.status === "not_compared" ? part("not_compared")
      : u.why.map((w) => w === "flow" ? part("flow", { value: number(100 * u.flow!, 1) })
        : w === "heat" ? part("heat", { name: resultName(t, u.heat!.name), first: show("duty", u.heat!.first), second: show("duty", u.heat!.second) })
        : part(w, { stream: u[w]!.stream, value: w === "temperature" ? show("temperature_difference", u[w]!.value) : number(u[w]!.value, 3) })).join("; "),
    first: (d: MethodDifference) => {
      const first = d.units.find((u) => u.unit === d.first);
      return first ? part(first.status === "failed" ? "first_failed" : first.loop ? "first_loop" : "first", { unit: first.unit }) : part("none");
    },
    help: ({ thresholds: limits }: MethodDifference) => part("help", { flow: number(100 * limits.flow, 0), temperature: show("temperature_difference", limits.temperature), vapour: number(limits.vapor_fraction, 2), heat: number(100 * limits.heat, 0) }),
  };

  const money = (v: number | undefined) => (v === undefined ? "–" : number(v, 0));
  /** Every item of equipment and every duty that some method has; the same item of a unit is one line. */
  const costs = (all: MethodCost[]): CostLine[] => {
    const text = (k: string) => t(`method_costs.${k}`);
    const items = [...new Map(all.flatMap((c) => c.equipment.map((e) => [`${e.unit}|${e.equipment}`, e] as const)))];
    const loads = [...new Map(all.flatMap((c) => c.loads.map((l) => [l.id, l] as const)))];
    return [
      ...(["annual", "capital", "utilities"] as const).map((k) => ({ key: k, label: text(k), cells: all.map((c) => money(c.totals[k]?.value)), strong: k === "annual" })),
      ...(items.length ? [{ key: "sizes", label: text("sizes") }] : []),
      ...items.map(([key, e]) => ({ key, label: `${e.unit} · ${t(`analysis.costs.names.${e.equipment}`)} [${power(e.size.unit)}]`, cells: all.map((c) => {
        const own = c.equipment.find((x) => `${x.unit}|${x.equipment}` === key);
        return own ? `${own.items > 1 ? `${own.items} × ` : ""}${number(own.size.value, 1)}` : "–";
      }) })),
      ...(loads.length ? [{ key: "loads", label: `${text("loads")} [${units.unit("duty")}]` }] : []),
      ...loads.map(([key, l]) => ({ key, label: `${l.unit} · ${t(`flowsheet.specs.${l.result}`)}`, cells: all.map((c) => {
        const own = c.loads.find((x) => x.id === key);
        return own ? `${amount("duty", own.duty.value)}${own.utility ? ` · ${t(`analysis.utilities.names.${own.utility}`)}` : ""}` : "–";
      }) })),
    ];
  };

  const decide = (key: string, o: Record<string, unknown> = {}) => t(`method_decisions.${key}`, o);
  const decisions = {
    label: (r: DecisionRow) => {
      const where = r.stream ?? r.unit;
      const what = r.quantity === "purity" ? `x ${doc.components.find((c) => c.id === r.component)?.name ?? r.component}`
        : r.quantity === "size" ? `${t(`analysis.costs.names.${r.name}`)} [${power(r.measure!)}]`
        : r.quantity === "duty" ? `${t(`flowsheet.specs.${r.name}`)} [${units.unit("duty")}]`
        : r.quantity === "stages" ? decide(`names.${r.name}`) : decide(`names.${r.quantity}`);
      return where ? `${where} · ${what}` : what;
    },
    value: (r: DecisionRow, m: ThermoPackage) => {
      const v = r.values[m];
      if (v === null || v === undefined) return "–";
      if (typeof v === "string") return decide(`phases.${v}`);
      return r.quantity === "purity" ? number(v, 4) : r.quantity === "size" ? number(v, 1) : r.quantity === "duty" ? amount("duty", v) : number(v, 0);
    },
    spread: (r: DecisionRow) => r.spread === null ? "–" : r.quantity === "purity" ? number(r.spread, 4) : r.quantity === "stages" ? number(r.spread, 0) : `${number(100 * r.spread, 1)} %`,
    limit: (r: DecisionRow, { thresholds }: MethodDecisions) => r.quantity === "phase" ? decide("limits.phase") : r.quantity === "purity" ? number(thresholds.purity, 3)
      : decide(r.quantity === "stages" ? "limits.stages" : "limits.share", { value: number(100 * thresholds[r.quantity], 0) }),
    summary: (d: MethodDecisions) => d.changes ? decide("changing", { count: d.changes, total: d.rows.length }) : decide("nothing", { total: d.rows.length }),
    head: (d: MethodDecisions) => [decide("result"), ...d.methods.map(method), decide("spread"), decide("threshold")],
  };

  const measured = (key: string, o: Record<string, unknown> = {}) => t(`method_accuracy.${key}`, o);
  /** An error in the unit of the source: K, kPa or a mole fraction. */
  const error = (e: MethodErrors, quantity: string, which: "mean" | "largest") => {
    const q = e.quantities[quantity];
    if (!q || q[which] === null) return "–";
    const relative = quantity === "pressure";
    return `${number((relative ? 100 : 1) * q[which], quantity === "y" ? 3 : 2)}${relative ? " %" : quantity === "y" ? "" : ` ${q.unit === "degC" ? "K" : q.unit}`}`;
  };
  const accuracy = {
    quantity: (q: string) => measured(`quantities.${q}`),
    quantities: (c: AccuracyCase) => [...new Set(c.methods.flatMap((m) => Object.keys(m.quantities)))],
    title: (c: AccuracyCase) => c.title[language],
    where: (c: AccuracyCase) => measured("where", { units: c.units.join(", ") }),
    /** What of the flowsheet lies outside the measurements. */
    outside: (c: AccuracyCase) => c.differences.map((d) => {
      const ends = ([a, b]: [number, number]) => d.what === "composition" ? `${number(a, 3)} – ${number(b, 3)}` : `${amount(d.what, a)} – ${show(d.what, b)}`;
      return measured("outside", { what: d.what === "composition" ? `x ${d.name}` : t(`flowsheet.specs.${d.what}`), here: ends(d.here), there: ends(d.case) });
    }),
    head: (c: AccuracyCase) => [t("analysis.compare.model"), ...accuracy.quantities(c).flatMap((q) => [measured("mean", { quantity: measured(`quantities.${q}`) }), measured("largest")]), measured("independent")],
    row: (c: AccuracyCase, e: MethodErrors) => [method(e.method), ...accuracy.quantities(c).flatMap((q) => [error(e, q, "mean"), error(e, q, "largest")]),
      e.status === "compared" ? measured(`independence.${e.independence}`) : measured(e.status)],
    points: (c: AccuracyCase) => Math.max(0, ...c.methods.flatMap((m) => Object.values(m.quantities).map((q) => q.points))),
    orders: (c: AccuracyCase) => Object.entries(c.order).map(([q, all]) => measured("order", { quantity: measured(`quantities.${q}`), title: c.title[language], names: methods(all) })),
  };
  return { method, methods, number, show, failure, parting, costs, decisions, accuracy, language };
}
