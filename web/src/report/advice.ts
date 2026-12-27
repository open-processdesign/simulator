import type { TFunction } from "i18next";
import type { Book } from "@/advice/load";
import type { Found } from "@/advice/types";
import { adviceWords, sorted } from "@/advice/words";
import type { Units } from "./model";
import type { Block, Part } from "./parts";

/** The advice as *Results → Advice* shows it (T1430). The report calculates nothing itself: what was not tried is listed as such. */
export function advicePart(found: Found | { error: string }, book: Book, hidden: readonly string[], t: TFunction, units: Units, lang: string | undefined): Part {
  const part = (blocks: Block[]): Part => ({ key: "advice", title: t("results.sections.advice.title"), blocks });
  if ("error" in found) return part([{ kind: "text", text: t("advice.failed", { error: found.error }) }]);
  const { calculated, open, hidden: left } = sorted(found, book.tried, hidden);
  const { words, outcome, rows, head, notes, own } = adviceWords(t, units, lang);
  const rule = (id: string) => found.rules.find((r) => r.id === id)!;
  return part([
    ...(calculated.length + open.length ? [] : [{ kind: "text" as const, text: t("advice.none") }]),
    ...calculated.flatMap((a): Block[] => {
      const { title, found: seen, change } = words(a, rule(a.rule)), tried = book.tried[a.id], table = rows(tried);
      return [{ kind: "heading", text: `${title}: ${outcome(tried)}` }, { kind: "text", text: `${seen} ${t("advice.proposal")}: ${change}` },
        ...(table.length ? [{ kind: "table" as const, table: { head, rows: table, numeric: head.map((_, k) => k > 0) } }] : []),
        { kind: "list", items: [...notes(tried), `${t("advice.drawback")}: ${own(rule(a.rule).drawback)}`] }];
    }),
    ...(open.length ? [{ kind: "heading" as const, text: t("advice.open") }, { kind: "list" as const, items: open.map((a) => {
      const { title, found: seen, estimate } = words(a, rule(a.rule));
      return `${title}. ${seen}${estimate ? ` ${t("advice.estimate")}: ${estimate}` : ""}`;
    }) }] : []),
    ...(left.length ? [{ kind: "note" as const, text: t("advice.report.hidden", { count: left.length }) }] : []),
  ]);
}
