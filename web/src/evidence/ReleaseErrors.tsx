import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Grid } from "@/analysis/CostTools";
import { Card } from "@/analysis/shared";
import { useEngine } from "@/engine/EngineProvider";
import { cn } from "@/lib/utils";
import { useErrorWords } from "./ErrorTable";
import type { ChangeKind, ChangesAnswer } from "./types";

interface Release { label: string; date: string; commit: string; cases: Record<string, unknown> }
const FILES = import.meta.glob("../../../validation/releases/*.json", { import: "default" }) as Record<string, () => Promise<Release>>;
const KINDS: ChangeKind[] = ["smaller", "larger", "other", "new", "lost", "reference", "same"];
const SHOWN = 12;

/** Errors of the same published cases in two states of the engine, with both values (T1406). */
export function ReleaseErrors() {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const words = useErrorWords();
  const id = useId();
  const [releases, setReleases] = useState<Release[]>([]);
  const [chosen, setChosen] = useState<[number, number] | null>(null);
  const [answer, setAnswer] = useState<ChangesAnswer | null>(null);
  const [failed, setFailed] = useState("");
  const [all, setAll] = useState(false);
  const ready = status.state === "ready", language = i18n.resolvedLanguage === "tr" ? "tr" : "en";

  useEffect(() => {
    let current = true;
    void Promise.all(Object.values(FILES).map((load) => load())).then((files) => {
      if (!current) return;
      setReleases(files.sort((a, b) => a.date.localeCompare(b.date)));
      setChosen([files.length - 2, files.length - 1]); // the last two
    });
    return () => { current = false; };
  }, []);
  useEffect(() => {
    if (!client || !ready || !chosen) return;
    let current = true;
    client.calculate("evidence_changes", null, { older: releases[chosen[0]], newer: releases[chosen[1]] }).then(
      (found) => { if (current) { setAnswer(found as unknown as ChangesAnswer); setFailed(""); } }, (error: unknown) => { if (current) setFailed(String(error)); });
    return () => { current = false; };
  }, [client, ready, releases, chosen]);

  if (!chosen) return null;
  const name = (r: Release) => (r.label === r.date ? t("evidence.releases.state", { date: r.date }) : `${r.label} (${r.date})`);
  const pick = (side: 0 | 1) => (
    <span className="flex items-center gap-2 text-sm">
      <label htmlFor={id + side} className="text-muted">{t(`evidence.releases.${side ? "newer" : "older"}`)}</label>
      <select id={id + side} value={chosen[side]} className="h-9 rounded-sm border border-border-strong bg-surface px-2"
        onChange={(e) => setChosen(side ? [chosen[0], Number(e.target.value)] : [Number(e.target.value), chosen[1]])}>
        {releases.map((r, k) => <option key={r.label} value={k} disabled={side ? k <= chosen[0] : k >= chosen[1]}>{name(r)}</option>)}
      </select>
    </span>
  );
  const lines = answer?.lines ?? [], shown = all ? lines : lines.slice(0, SHOWN);
  return (
    <Card title={t("evidence.releases.title")}>
      <div className="flex flex-wrap gap-4">{pick(0)}{pick(1)}</div>
      {failed && <p role="alert" className="text-sm text-error">{failed}</p>}
      {answer && <p className="text-sm">{KINDS.filter((k) => answer.counts[k]).map((k) => `${t(`evidence.releases.kinds.${k}`)}: ${answer.counts[k]}`).join(" · ")}</p>}
      {shown.length > 0 && (
        <Grid headers={[...["case", "quantity", "method", "evidence"].map((k) => t(`evidence.${k === "case" ? "releases" : "errors"}.${k}`)),
          releases[chosen[0]].label, releases[chosen[1]].label, t("evidence.releases.change")]}
          rows={shown.map((x) => ({ key: [x.case, x.quantity, x.method].join("|"), cells: [
            x.title[language], t(`evidence.errors.quantities.${x.quantity}`), words.method(x.method), t(`analysis.validation.kinds.${x.evidence}`),
            x.before ? words.size(x.before, x.before.mean_absolute) : "–", x.after ? words.size(x.after, x.after.mean_absolute) : "–",
            <span key="c" className={cn("font-sans", (x.change === "larger" || x.change === "lost") && "text-accent-strong")}>{t(`evidence.releases.kinds.${x.change}`)}</span>] }))} />
      )}
      {lines.length > SHOWN && <button type="button" aria-expanded={all} className="self-start text-sm text-accent-strong hover:underline" onClick={() => setAll(!all)}>
        {all ? t("evidence.releases.less") : t("evidence.releases.all", { count: lines.length })}</button>}
      <p className="text-xs text-subtle">{t("evidence.releases.help")}</p>
    </Card>
  );
}
