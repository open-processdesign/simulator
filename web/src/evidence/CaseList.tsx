import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CaseMatch } from "./types";
import { useEvidenceWords } from "./words";

export const SHOWN = 2; // cases of an item before "more"

/** Published cases of a unit or equilibrium, each with what differs. */
export function CaseList({ cases }: { cases: CaseMatch[] }) {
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
