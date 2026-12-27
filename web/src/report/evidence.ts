import type { TFunction } from "i18next";
import { originWords } from "@/evidence/originWords";
import { needsLook, type CaseMatch, type Evidences } from "@/evidence/types";
import { evidenceWords } from "@/evidence/words";
import type { RunResults } from "@/state/RunProvider";
import type { Units } from "./model";
import type { Block, Part } from "./parts";

const SHOWN = 2; // cases of an item, as on the screen before "more"

/** The evidence, or why it could not be looked up: a report must not be silent about that. */
export type ReportEvidence = { evidence: Evidences } | { error: string };

/** The list of *Results → Evidence* on paper (T1405), with its limits; the design report adds what is behind the lines. */
export function evidencePart(found: ReportEvidence, results: RunResults, full: boolean, t: TFunction, units: Units, lang: string | undefined): Part {
  const limits: Block = { kind: "note", text: t("evidence.panel.no_score") };
  const part = (blocks: Block[], wide = false): Part => ({ key: "evidence", title: t("results.sections.evidence.title"), wide, blocks });
  if ("error" in found) return part([{ kind: "text", text: t("evidence.panel.failed", { error: found.error }) }, limits]);
  const words = evidenceWords(t, units, lang), origin = originWords(t, units, lang);
  const list: Block = { kind: "list", items: words.lines(found.evidence, results).map((x) => `${x.title}: ${x.text}`) };
  if (!full) return part([list, limits]);

  const look = found.evidence.lines.filter(needsLook);
  // Sources are numbered in the order in which the cases are named.
  const sources: string[] = [];
  const cite = ({ source }: CaseMatch) => {
    const text = [source.text, source.url].filter(Boolean).join(" ");
    if (!sources.includes(text)) sources.push(text);
    return `[${sources.indexOf(text) + 1}]`;
  };
  const rows = found.evidence.items.flatMap((x) => {
    const verdict = t(`evidence.match.verdicts.${x.verdict}`);
    if (x.verdict === "none") return [[words.itemName(x), verdict, "–", words.without(x).join(" ")]];
    const more = x.cases.length - SHOWN;
    return x.cases.slice(0, SHOWN).map((c, k) => [k ? "" : words.itemName(x), k ? "" : verdict, `${c.title[words.language]} (${words.evidence(c.evidence)}) ${cite(c)}`,
      [words.caseText(c).join("; "), k === SHOWN - 1 && more > 0 && `(${t("evidence.match.more_cases", { count: more })})`].filter(Boolean).join(" ")]);
  });
  const text = (head: string[], body: string[][]): Block => ({ kind: "table", table: { head, rows: body, numeric: head.map(() => false) } });
  return part([list, limits,
    { kind: "heading", text: t("evidence.report.cases") }, text(["item", "verdict", "case", "differs"].map((k) => t(`evidence.report.${k}`)), rows),
    { kind: "heading", text: t("evidence.report.parameters") },
    look.length ? text(["parameter", "source", "range", "used", "beyond", "value"].map((k) => t(`evidence.origins.${k}`)), look.map((x) => [
      origin.title(x) + (x.enters === "stream_table" ? `, ${t("evidence.origins.stream_table")}` : ""), [t(`evidence.origins.kinds.${x.origin}`), x.source].filter(Boolean).join(", "),
      origin.range(x), origin.used(x), [origin.beyond(x), x.above_critical && t("evidence.origins.above_critical")].filter(Boolean).join(", ") || "–", origin.value(x) || "–"]))
      : { kind: "text", text: t("evidence.origins.nothing") },
    { kind: "note", text: t("evidence.origins.help") },
    ...(sources.length ? [{ kind: "heading" as const, text: t("evidence.report.sources") }, { kind: "list" as const, items: sources.map((s, k) => `[${k + 1}] ${s}`) }] : [])], true);
}
