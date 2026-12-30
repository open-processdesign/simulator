/**
 * The report of a comparison of distillation sequences (T1375, D773): puts the codes and figures of the engine
 * (`opd_engine/synthesis/report.py`, shape in its docstring) into sentences and tables, in the language and units of the
 * user. The sentences are fixed templates, `sequence_report` in `locales/tools.json`. Nothing is calculated here.
 *
 * For a screen: `lineText` for a note or reason, `figureText` and `quantityName` for a number, `statusText` and `partText` for the
 * words of a verdict and of a part; `exportSequenceReport` (export.ts) prints the whole or saves it as a Word file.
 */
import type { TFunction } from "i18next";
import { issueText } from "@/flowsheet/SidePanel";
import { formatExponent, formatNumber } from "@/lib/format";
import { COUNTS, traceKind } from "@/results/traceCatalog";
import type { ReportModel, Table, Units } from "./model";
import type { Block, Part } from "./parts";

export interface SequenceFigure { quantity: string; value: number; unit: string; source: number; component?: string }
export interface SequenceLine { code: string; params: Record<string, string | string[]>; figures: SequenceFigure[] }
export interface SequenceSource { kind: "calculation" | "input" | "literature"; ref: string; unit?: string; stream?: string }
export interface SequenceCandidate {
  id: string;
  structure: string;
  columns: { unit: string; light_key: string; heavy_key: string }[];
  status: "accepted" | "rejected" | "undecided" | "pending";
  reasons: SequenceLine[];
  evidence: { part: "screening" | "rigorous" | "cost"; status: string; reasons: SequenceLine[]; figures: SequenceFigure[] }[];
  /** The condenser of one column heats the reboiler of the other (T1514). */
  heat_integration?: { status: "unresolved" | "coupled" | "cost_incomplete"; donor: string; receiver: string; issues: string[]; figures: SequenceFigure[] };
}
export interface SequenceReport {
  version: string;
  origin: "calculated" | "fixture";
  validation: "ternary" | "not_validated";
  notes: SequenceLine[];
  halted: SequenceLine[];
  components: { id: string; name: string; letter: string }[];
  /** Components that leave in one product, from light to heavy (T1515). */
  product_groups?: string[][];
  problem: SequenceFigure[];
  basis: SequenceFigure[];
  currency?: string;
  cost_year?: string;
  candidates: SequenceCandidate[];
  sources: SequenceSource[];
}

/** What every text needs: the language, the units and the names of the components. `sequence` names a candidate; without it that is its id. */
export interface SequenceTexts { report: SequenceReport; t: TFunction; units: Units; lang: string | undefined; sequence?: (id: string) => string }

const FRACTIONS = new Set(["purity", "design_purity", "recovery", "mole_fraction", "liquid_fraction", "vapor_fraction", "required", "reached"]);
const own = (t: TFunction, key: string, options: Record<string, unknown> = {}): string => t(`sequence_report.${key}`, options);
const words = (code: string) => code.replace(/_/g, " ");

const nameOf = ({ report }: SequenceTexts, id: string) => report.components.find((c) => c.id === id)?.name ?? id;
/** Parameters that hold ids of candidates. */
const SEQUENCES = new Set(["best", "other", "others", "candidates"]);
const listOf = (lang: string | undefined, items: string[]) => new Intl.ListFormat(lang, { type: "conjunction" }).format(items);

/** The engine names the composition of an azeotrope or a second liquid `x_<component id>`. */
const plainFigure = (f: SequenceFigure): SequenceFigure =>
  (f.quantity.startsWith("x_") ? { ...f, quantity: "liquid_fraction", component: f.quantity.slice(2) } : f);

/** Costs are named after the equipment or the utility: `kettle_reboiler`, `lp_steam_cost`, `lp_steam_price`. */
function costName(t: TFunction, quantity: string): string {
  const equipment = t(`analysis.costs.names.${quantity}`, { defaultValue: "" });
  if (equipment) return own(t, "equipment_cost", { name: equipment });
  const [, id, kind] = /^(.+)_(cost|price)$/.exec(quantity) ?? [];
  const utility = id && t(`analysis.utilities.names.${id}`, { defaultValue: "" });
  return utility ? own(t, `utility_${kind}`, { name: utility }) : "";
}

export function quantityName({ t, ...rest }: SequenceTexts, figure: SequenceFigure): string {
  const f = plainFigure(figure);
  const quantity = t([`sequence_report.quantities.${f.quantity}`, `flowsheet.specs.${f.quantity}`, `trace.values.${f.quantity}`], { defaultValue: "" })
    || costName(t, f.quantity) || words(f.quantity);
  return f.component ? own(t, "of", { quantity, component: nameOf({ t, ...rest }, f.component) }) : quantity;
}

/** A figure in the unit set of the user; `extra` decimals tell apart two numbers that would read the same. */
export function figureValue({ t, units, lang }: SequenceTexts, figure: SequenceFigure, extra = 0): { text: string; unit: string } {
  const f = plainFigure(figure);
  const plain = (v: number) => (v !== 0 && Math.abs(v) < 1e-4 ? formatExponent(v, lang, 1 + extra) : Math.abs(v) >= 1000 || (COUNTS.has(f.quantity) && Number.isInteger(v))
    ? formatNumber(v, lang, extra) : v.toLocaleString(lang, { maximumSignificantDigits: 4 + extra }));
  // Shares: of the lowest estimate, and of the annual cost.
  if (["screening_error", "relative_uncertainty"].includes(f.quantity) && f.unit === "1") return { text: f.value.toLocaleString(lang, { style: "percent", maximumFractionDigits: 1 + extra }), unit: "" };
  if (f.unit === "1") return { text: FRACTIONS.has(f.quantity) ? formatNumber(f.value, lang, 4 + extra) : plain(f.value), unit: "" };
  const price = /^([A-Z]{3})\/J$/.exec(f.unit); // of energy, per joule in the engine
  if (price) return { text: plain(f.value * 1e9), unit: `${price[1]}/GJ` };
  const kind = traceKind(f.quantity, f.unit);
  if (kind === "fraction") {
    const yearly = /^(.+)\/(?:year|yr|a)$/.exec(f.unit);
    return { text: plain(f.value), unit: yearly ? own(t, "per_year", { unit: yearly[1] }) : f.unit };
  }
  return { text: formatNumber(units.toDisplay(kind, f.value), lang, units.digits(kind) + extra), unit: units.unit(kind) };
}

/** A figure with its unit, for a sentence. */
export function figureText(texts: SequenceTexts, f: SequenceFigure, extra = 0): string {
  const { text, unit } = figureValue(texts, f, extra);
  return unit && unit !== "–" ? `${text} ${unit}` : text;
}

export const statusText = (t: TFunction, status: SequenceCandidate["status"]) => own(t, `statuses.${status}`);

/** The words for a part of the calculation and what became of it. */
export const partText = (t: TFunction, part: string, status: string) =>
  ({ part: own(t, `parts.${part}`), status: own(t, `part_statuses.${status}`, { defaultValue: words(status) }) });

/** The text of an issue or assumption named in a reason, without its full stop. */
function codeText(texts: SequenceTexts, code: string, unit: string): string {
  const { t } = texts;
  const text = own(t, `issues.${code}`, { defaultValue: "" });
  if (text) return text;
  // The messages of the engine fit here only if they name nothing but the unit, because a reason holds no other values.
  const template = t(`issues.${code}`, { defaultValue: "", skipInterpolation: true });
  const complete = template && [...template.matchAll(/{{(\w+)}}/g)].every((m) => m[1] === "target");
  const issue = { severity: "error" as const, code, message_key: `issues.${code}`, target: { kind: "unit" as const, id: unit }, params: {} };
  return (complete ? issueText(t, issue).replace(`${unit}: `, "") : words(code)).replace(/\.$/, "");
}

/**
 * The sentence of a note or reason. With `marks`, every number is followed by the number of its source. Numbers for which
 * the sentence has no place, such as the composition of an azeotrope, follow it by name.
 */
export function lineText(texts: SequenceTexts, line: SequenceLine, group: "notes" | "reasons", marks = false): string {
  const { t, lang, report } = texts;
  const values: Record<string, string> = {};
  const template = own(t, `${group}.${line.code}`, { defaultValue: "", skipInterpolation: true });
  const more: string[] = [];
  for (const [name, value] of Object.entries(line.params)) {
    const named = (id: string) => (SEQUENCES.has(name) ? texts.sequence?.(id) ?? id : nameOf(texts, id));
    values[name] = Array.isArray(value) ? listOf(lang, value.map(named))
      : name === "component" || SEQUENCES.has(name) ? named(value)
        : name === "balance" ? own(t, `balances.${value}`, { defaultValue: words(value) })
          : name === "issue" || name === "assumption" ? codeText(texts, value, String(line.params.unit ?? ""))
            : value;
  }
  let extra = 0;
  const shown = () => line.figures.map((f) => ({ f, text: figureText(texts, f, extra) }));
  const alike = () => shown().some((a, i, all) => all.slice(i + 1).some((b) => a.text === b.text && a.f.value !== b.f.value));
  while (extra < 6 && alike()) extra += 1;
  for (const { f, text } of shown()) {
    const mark = marks && report.sources[f.source - 1] ? ` [${f.source}]` : "";
    if (template.includes(`{{${f.quantity}}}`)) values[f.quantity] = text + mark;
    else more.push(`${quantityName(texts, f)}: ${text}${mark}`);
  }
  const sentence = own(t, `${group}.${line.code}`, { ...values, defaultValue: words(line.code) });
  return more.length ? `${sentence} ${more.join("; ")}.` : sentence;
}

export function sourceText(texts: SequenceTexts, s: SequenceSource): string {
  const { t } = texts;
  const input = s.ref.split(".").pop()!; // "problem.targets.purity", "cost_and_search.operating_hours"
  const ref = s.kind !== "input" ? s.ref : own(t, `inputs.${input}`, { defaultValue: "" }) || quantityName(texts, { quantity: input, value: 0, unit: "1", source: 0 });
  return [own(t, `source_kinds.${s.kind}`, { ref }), s.unit, s.stream].filter(Boolean).join(", ");
}

/** The name of a number says which column or, without a component, which stream it belongs to. */
function rowName(texts: SequenceTexts, f: SequenceFigure): string {
  const source = texts.report.sources[f.source - 1];
  return [quantityName(texts, f), source?.unit ?? (f.component ? undefined : source?.stream)].filter(Boolean).join(", ");
}

function figureTable(texts: SequenceTexts, figures: SequenceFigure[]): Table {
  const { t } = texts;
  return {
    head: ["quantity", "value", "unit", "source"].map((key) => own(t, key)), numeric: [false, true, false, false],
    rows: figures.map((f) => {
      const { text, unit } = figureValue(texts, f);
      return [rowName(texts, f), text, unit || "–", `[${f.source}]`];
    }),
  };
}

function candidateBlocks(texts: SequenceTexts, c: SequenceCandidate): Block[] {
  const { t } = texts;
  const lines = (reasons: SequenceLine[]) => reasons.map((r) => lineText(texts, r, "reasons", true));
  const verdict = lines(c.reasons);
  return [
    { kind: "heading", text: `${c.id}: ${statusText(t, c.status)}`, note: c.structure },
    ...(verdict.length ? [{ kind: "list" as const, items: verdict }] : []),
    { kind: "note", text: `${own(t, "columns")}: ${c.columns.map((s) => `${s.unit} ${nameOf(texts, s.light_key)} / ${nameOf(texts, s.heavy_key)}`).join("; ")}` },
    ...c.evidence.flatMap((e): Block[] => {
      const { part, status } = partText(t, e.part, e.status);
      const more = lines(e.reasons).filter((text) => !verdict.includes(text)); // said once is enough
      return [
        { kind: "step", text: `${part}: ${status}` },
        ...more.map((text) => ({ kind: "text" as const, text })),
        ...(e.figures.length ? [{ kind: "table" as const, table: figureTable(texts, e.figures) }] : []),
      ];
    }),
  ];
}

export type PrintedReport = Pick<ReportModel, "title" | "subtitle" | "meta" | "disclaimer">;

/** The whole report, for the renderers of the other reports (render.ts). */
export function sequenceReport(texts: SequenceTexts, now = new Date()): { model: PrintedReport; parts: Omit<Part, "key">[] } {
  const { report, t, lang } = texts;
  const invented = report.origin === "fixture" ? own(t, "notes.fixture") : undefined;
  const basis = [report.currency && `${own(t, "currency")}: ${report.currency}`, report.cost_year && `${own(t, "cost_year")}: ${report.cost_year}`].filter(Boolean);
  return {
    model: { title: own(t, "title"), subtitle: invented, disclaimer: t("app.disclaimer"), meta: [
      [t("report.date"), now.toLocaleString(lang, { dateStyle: "medium", timeStyle: "short" })],
      [own(t, "components"), report.components.map((c) => `${c.letter} = ${c.name}`).join(", ")]] },
    parts: [
      { title: own(t, "result"), blocks: [{ kind: "list", items: [
        ...report.notes.map((n) => lineText(texts, n, "notes", true)), ...report.halted.map((r) => lineText(texts, r, "reasons", true))] }] },
      { title: own(t, "problem"), blocks: [{ kind: "table", table: figureTable(texts, report.problem) }] },
      ...(report.basis.length ? [{ title: own(t, "basis"), blocks: [
        ...(basis.length ? [{ kind: "text" as const, text: basis.join("; ") }] : []),
        { kind: "table" as const, table: figureTable(texts, report.basis) }] }] : []),
      { title: own(t, "candidates"), blocks: [
        { kind: "note", text: `${own(t, "structure_help")}${report.basis.length ? ` ${own(t, "uncertainty_help")}` : ""}` },
        ...report.candidates.flatMap((c) => candidateBlocks(texts, c))] },
      { title: own(t, "source_list"), blocks: report.sources.map((s, k) => ({ kind: "text", text: `[${k + 1}] ${sourceText(texts, s)}` })) },
    ],
  };
}
