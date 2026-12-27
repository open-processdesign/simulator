/** The report of a comparison of property methods (T1422): the cards of *Model comparison*, in the same words and numbers (`thermo/methodTexts.ts`). */
import type { TFunction } from "i18next";
import type { Flowsheet } from "@/opd/types";
import type { CostRequest, MethodAccuracy, MethodCost, MethodDecisions, MethodDifference, MethodSolution } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import type { ReportModel, Table, Units } from "./model";
import type { Block, Part } from "./parts";

export interface MethodReport {
  doc: Flowsheet;
  /** All that were tried, the flowsheet's own method first. */
  solutions: MethodSolution[];
  basis: CostRequest;
  /** One for each converged solution after the first; a string is an error of the engine. */
  differences: (MethodDifference | string)[];
  /** One for each converged solution. */
  costs: (MethodCost | string)[];
  decisions?: MethodDecisions | string;
  accuracy?: MethodAccuracy | string;
}

export function methodReport(r: MethodReport, t: TFunction, units: Units, lang: string | undefined, now = new Date()):
{ model: Pick<ReportModel, "title" | "subtitle" | "meta" | "disclaimer">; parts: Omit<Part, "key">[] } {
  const texts = methodTexts(t, units, lang, r.doc), { method, number } = texts;
  const solved = r.solutions.filter((s) => s.results);
  const table = (head: string[], rows: string[][], numeric?: boolean[]): Block => ({ kind: "table", table: { head, rows, ...(numeric ? { numeric } : {}) } satisfies Table });
  const text = (kind: "text" | "note", value: string): Block => ({ kind, text: value });
  const failed = (value: string) => text("text", t("results.engine_error", { error: value }));
  const parts: Omit<Part, "key">[] = [{ title: t("method_processes.runs"), blocks: [
    table([t("analysis.compare.model"), t("method_processes.outcome")], r.solutions.map((s) => [method(s.method), s.results ? t("method_processes.solved") : texts.failure(s)]), [false, false])] }];

  if (r.differences.length) {
    parts.push({ title: t("method_parting.title"), blocks: r.differences.flatMap((d, k): Block[] => {
      const heading: Block = { kind: "heading", text: method(solved[k + 1].method), note: t("method_parting.against", { name: method(solved[0].method) }) };
      if (typeof d === "string") return [heading, failed(d)];
      if (!d.ok) return [heading];
      const rows = d.units.filter((u) => u.status !== "same");
      return [heading, text("text", texts.parting.first(d)), ...(rows.length ? [table([t("flowsheet.unit"), t("method_parting.what")], rows.map((u) => [u.unit, texts.parting.unit(u)]), [false, false])] : [])];
    }).concat(r.differences.flatMap((d) => (typeof d === "object" && d.ok ? [text("note", texts.parting.help(d))] : [])).slice(0, 1)) });
  }

  const costs = r.costs.flatMap((c, k) => (typeof c === "object" && c.ok ? [{ c, s: solved[k] }] : []));
  if (costs.length) {
    const missing = [...new Set(costs.flatMap(({ c }) => c.missing))];
    parts.push({ title: t("method_costs.title"), wide: costs.length > 4, blocks: [
      { kind: "list", items: [`${t("method_costs.operating_hours")}: ${number(r.basis.operating_hours, 0)}`, `${t("method_costs.capital_charge")}: ${number(100 * r.basis.capital_charge, 1)} %`, `${t("analysis.costs.cepci")}: ${number(r.basis.cepci, 1)}`] },
      table(["", ...costs.map(({ s }) => method(s.method))], texts.costs(costs.map(({ c }) => c)).map((l) => [l.label, ...(l.cells ?? costs.map(() => ""))])),
      ...(missing.length ? [text("text", t("method_costs.incomplete", { units: missing.join(", ") }))] : []),
      text("note", t("method_costs.help"))] });
  }

  if (r.decisions) {
    const d = r.decisions;
    parts.push({ title: t("method_decisions.title"), wide: solved.length > 3, blocks: typeof d === "string" ? [failed(d)] : [
      ...(d.unsolved.length ? [text("text", t("method_decisions.unsolved", { names: texts.methods(d.unsolved) }))] : []),
      text("text", texts.decisions.summary(d)),
      ...[true, false].flatMap((changes): Block[] => {
        const rows = d.rows.filter((row) => row.changes === changes);
        return rows.length ? [{ kind: "heading", text: changes ? t("method_decisions.changing_title") : t("method_decisions.steady", { count: rows.length }) },
          table(texts.decisions.head(d), rows.map((row) => [texts.decisions.label(row), ...d.methods.map((m) => texts.decisions.value(row, m)), texts.decisions.spread(row), texts.decisions.limit(row, d)]))] : [];
      }),
      text("note", t("method_decisions.help"))] });
  }

  if (r.accuracy) {
    const a = r.accuracy, { accuracy } = texts;
    parts.push({ title: t("method_accuracy.title"), blocks: typeof a === "string" ? [failed(a)] : !a.cases.length ? [text("text", t("method_accuracy.none"))] : [
      ...a.cases.flatMap((c): Block[] => [
        { kind: "heading", text: accuracy.title(c), note: `${c.source.text}${c.source.url ? `, ${c.source.url}` : ""}` },
        text("text", accuracy.where(c)),
        ...(c.differences.length ? [{ kind: "list" as const, items: accuracy.outside(c) }] : []),
        table(accuracy.head(c), c.methods.map((m) => accuracy.row(c, m)), accuracy.head(c).map((_, k, all) => k > 0 && k < all.length - 1)),
        ...accuracy.orders(c).map((line) => text("text", line))]),
      text("note", t("method_accuracy.help"))] });
  }
  return {
    model: { title: t("method_accuracy.report_title"), subtitle: r.doc.name, disclaimer: t("app.disclaimer"), meta: [
      [t("report.date"), now.toLocaleString(lang, { dateStyle: "medium", timeStyle: "short" })],
      [t("analysis.compare.models"), texts.methods(r.solutions.map((s) => s.method))]] },
    parts,
  };
}
