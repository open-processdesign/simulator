import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { cn } from "@/lib/utils";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { ErrorTable } from "./ErrorTable";
import { useEvidence } from "./load";
import { OriginTable } from "./OriginTable";
import type { CaseMatch, ErrorLine, MatchItem } from "./types";
import { useEvidenceWords, type EvidenceLine } from "./words";

const SHOWN = 2; // cases of an item before "more"

/** What supports a solution and what does not, line by line; each line opens what is behind it (T1404). */
export function EvidenceSection({ doc, results, go }: { doc: Flowsheet; results: RunResults; go: (section: string) => void }) {
  const { t } = useTranslation();
  const state = useEvidence(doc, results);
  const words = useEvidenceWords();
  if (state?.error) return <p role="alert" className="text-sm text-error">{t("evidence.panel.failed", { error: state.error })}</p>;
  if (!state?.evidence) return <p role="status" className="text-sm text-muted">{t("evidence.panel.loading")}</p>;
  const { items, lines } = state.evidence;
  const behind: Record<EvidenceLine["key"], ReactNode> = {
    balances: <button type="button" className="self-start text-sm text-accent-strong hover:underline" onClick={() => go("balance")}>{t("evidence.panel.balances_link")}</button>,
    ranges: <OriginTable lines={lines.filter((x) => x.beyond || (x.range === null && x.origin === "data"))} all />,
    parameters: <OriginTable lines={lines} />,
    cases: <Cases items={items.filter((x) => x.verdict !== "none")} />,
    gaps: <Items items={items.filter((x) => x.verdict === "none")} />,
  };
  return (
    <>
      <ul aria-label={t("results.sections.evidence.title")} className="flex flex-col gap-2">
        {words.lines(state.evidence, results).map((line) => (
          <li key={line.key}>
            <details className="rounded-md border border-border bg-surface">
              <summary className="cursor-pointer px-4 py-3 text-sm marker:text-subtle">
                <span className="font-medium">{line.title}</span>{": "}
                <span className={cn(line.look && "text-accent-strong")}>{line.text}</span>
              </summary>
              <div className="flex flex-col gap-3 border-t border-border px-4 py-3">{behind[line.key]}</div>
            </details>
          </li>
        ))}
      </ul>
      <p className="max-w-3xl text-xs text-subtle">{t("evidence.panel.no_score")}</p>
    </>
  );
}

function Items({ items }: { items: MatchItem[] }) {
  const { t } = useTranslation();
  const words = useEvidenceWords();
  return (
    <ul className="flex flex-col gap-3 text-sm">
      {items.map((x) => (
        <li key={x.subject + x.unit} className="flex flex-col gap-1">
          <p><span className="font-medium">{words.itemName(x)}</span>{" · "}
            <span className={cn(x.verdict === "none" && "text-accent-strong")}>{t(`evidence.match.verdicts.${x.verdict}`)}</span></p>
          {x.verdict === "none" ? <p className="text-muted">{words.without(x).join(" ")}</p> : <CaseList cases={x.cases} />}
        </li>
      ))}
    </ul>
  );
}

function CaseList({ cases }: { cases: CaseMatch[] }) {
  const { t } = useTranslation();
  const words = useEvidenceWords();
  const [all, setAll] = useState(false);
  return (
    <ul className="flex flex-col gap-1 border-l-2 border-border pl-3">
      {(all ? cases : cases.slice(0, SHOWN)).map((c) => (
        <li key={c.case}>
          {c.source.url ? <a href={c.source.url} title={c.source.text} target="_blank" rel="noreferrer" className="text-accent-strong underline">{c.title[words.language]}</a>
            : <span title={c.source.text}>{c.title[words.language]}</span>}
          <span className="text-muted">{` (${words.evidence(c.evidence)}). ${words.caseText(c).join("; ")}`}</span>
        </li>
      ))}
      {!all && cases.length > SHOWN && <li><button type="button" className="text-accent-strong hover:underline" onClick={() => setAll(true)}>
        {t("evidence.match.more_cases", { count: cases.length - SHOWN })}</button></li>}
    </ul>
  );
}

/** The items with a case, and on request how far the engine is from these cases. */
function Cases({ items }: { items: MatchItem[] }) {
  const { t } = useTranslation();
  const { client } = useEngine();
  const words = useEvidenceWords();
  const [running, setRunning] = useState<{ done: number; name: string } | null>(null);
  const [errors, setErrors] = useState<ErrorLine[] | null>(null);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const named = [...new Set(items.flatMap((x) => x.cases.slice(0, SHOWN).map((c) => c.case)))];

  const solve = async () => {
    if (!client) return;
    setErrors(null);
    const { CASES, exampleOf } = await import("@/analysis/validationCases");
    const chosen = CASES.filter((c) => named.includes(c.id)), solved: unknown[] = [];
    try {
      for (const [k, c] of chosen.entries()) {
        if (!mounted.current) return;
        setRunning({ done: k + 1, name: c.title[words.language] });
        solved.push({ case: { id: c.id, group: c.group, source: c.source, calculation: c.calculation }, answer: await client.calculate("benchmark", exampleOf(c), c) });
      }
      const answer = (await client.calculate("evidence_errors", null, { results: solved })) as unknown as { statistics: ErrorLine[] };
      if (mounted.current) setErrors(answer.statistics);
    } finally {
      if (mounted.current) setRunning(null);
    }
  };
  if (!items.length) return <p className="text-sm">{t("evidence.match.verdicts.none")}</p>;
  return (
    <>
      <Items items={items} />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" size="sm" disabled={running !== null} onClick={() => void solve()}>{t("evidence.match.solve")}</Button>
        <span role="status" className="text-sm text-muted">{running ? t("evidence.match.solving", { ...running, all: named.length }) : ""}</span>
      </div>
      <p className="text-xs text-subtle">{t("evidence.match.solve_help", { count: named.length })}</p>
      {errors && <ErrorTable lines={errors} />}
    </>
  );
}
