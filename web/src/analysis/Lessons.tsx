import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { applyChange, LESSONS, read, type Direction, type LessonStep } from "./lessonFiles";
import { Card, Choice, ToolLayout, type Outcome } from "./shared";

const DIRECTIONS: Direction[] = ["increase", "same", "decrease"];

/** Predict, run, compare, explain, on a copy of an example; the user's flowsheet is not touched (T158B). */
export function Lessons() {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const units = useUnits();
  const [id, setId] = useState(LESSONS[0].id);
  const [k, setStep] = useState(0);
  const [guess, setGuess] = useState<Direction | null>(null);
  const [outcome, setOutcome] = useState<Outcome>({ state: "idle" });
  const [found, setFound] = useState<{ before: number; after: number } | null>(null);
  const [right, setRight] = useState(0);
  const language = i18n.resolvedLanguage === "tr" ? "tr" : "en";
  const lesson = LESSONS.find((l) => l.id === id)!;
  const step = lesson.steps[k];
  const doc = EXAMPLES.find((e) => e.file === lesson.example)!.doc;
  const done = outcome.state === "done" && !!found;

  const go = (lessonId: string, index: number) => {
    setId(lessonId); setStep(index); setGuess(null); setFound(null); setOutcome({ state: "idle" });
    if (index === 0) setRight(0);
  };
  const solve = async (d: Flowsheet) => {
    const { result } = await client!.simulate(d);
    if (!result.converged) throw new Error(result.issues.map((i) => t(i.message_key, i.params)).join(" "));
    return result.document.results as RunResults;
  };
  const run = async () => {
    setOutcome({ state: "running" });
    try {
      const before = read(await solve(doc), step.watch), after = read(await solve(applyChange(doc, step.change)), step.watch);
      setFound({ before, after });
      if (guess === step.answer) setRight((n) => n + 1);
      setOutcome({ state: "done", result: { ok: true, issues: [] } });
    } catch (error) {
      setOutcome({ state: "failed", error: String(error) });
    }
  };

  const number = (name: string, v: number) => {
    const unit = units.unit(name);
    return units.toDisplay(name, v).toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 4 }) + (unit === "–" ? "" : ` ${unit}`);
  };
  const label = (item: LessonStep["watch"]) => {
    const component = doc.components.find((c) => c.id === item.component)?.name;
    const quantity = item.name.startsWith("extent_") ? t("flowsheet.extent_n", { n: item.name.slice(7) })
      : item.name.startsWith("split_") ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${item.name.slice(6)}`) })
      : component ? t("analysis.phase.fraction", { name: component }) : t(`flowsheet.specs.${item.name}`);
    return `${item.id} · ${quantity}`;
  };
  const start = (step.change.kind === "unit" ? doc.units.find((u) => u.id === step.change.id)?.specs : doc.streams.find((s) => s.id === step.change.id)?.state as Record<string, { value: number }> | undefined)?.[step.change.name];
  const last = k === lesson.steps.length - 1;
  return (
    <ToolLayout outcome={outcome} ready={status.state === "ready" && outcome.state !== "running" && !done} onRun={() => void run()}
      blocked={guess ? undefined : t("analysis.lessons.predict_first")} idle={t("analysis.lessons.idle")} action={t("analysis.lessons.check")}
      inputs={<>
        <Choice label={t("analysis.lessons.lesson")} value={id} options={LESSONS.map((l) => ({ value: l.id, label: `${l.order}. ${l.title[language]}` }))} onChange={(v) => go(v, 0)} />
        <p className="text-sm text-muted">{lesson.goal[language]}</p>
        <p className="text-xs text-subtle">{t("analysis.lessons.example", { name: doc.name })}</p>
        <h3 className="mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle">{t("analysis.lessons.step", { n: k + 1, count: lesson.steps.length })}</h3>
        <p className="text-sm">{step.question[language]}</p>
        {start && <p className="num text-xs text-muted">{label(step.change)}: {number(step.change.name, start.value)} → {number(step.change.name, step.change.value)}</p>}
        <fieldset disabled={done || outcome.state === "running"} className="flex flex-col gap-1.5">
          <legend className="mb-1 text-sm text-muted">{t("analysis.lessons.prediction")}</legend>
          {DIRECTIONS.map((d) => (
            <label key={d} className="flex items-center gap-2 text-sm">
              <input type="radio" name="prediction" checked={guess === d} onChange={() => setGuess(d)} />{t(`analysis.lessons.${d}`)}
            </label>
          ))}
        </fieldset>
      </>}>
      {() => found && (
        <Card title={t(guess === step.answer ? "analysis.lessons.right" : "analysis.lessons.wrong")}>
          <table className="max-w-xl text-sm">
            <thead className="border-b border-border text-xs text-muted"><tr>
              <th className="px-2 py-1.5 text-left font-medium">{t("analysis.lessons.watched")}</th>
              <th className="px-2 py-1.5 text-right font-medium">{t("analysis.lessons.before")}</th><th className="px-2 py-1.5 text-right font-medium">{t("analysis.lessons.after")}</th>
            </tr></thead>
            <tbody><tr>
              <td className="px-2 py-1.5">{label(step.watch)}</td>
              <td className="num px-2 py-1.5 text-right">{number(step.watch.name, found.before)}</td>
              <td className="num px-2 py-1.5 text-right">{number(step.watch.name, found.after)}</td>
            </tr></tbody>
          </table>
          <p className="max-w-prose text-sm">{step.explain[language]}</p>
          {last ? <p className="text-sm font-medium">{t("analysis.lessons.finished", { right, count: lesson.steps.length })}</p>
            : <Button type="button" size="sm" className="self-start" onClick={() => go(id, k + 1)}>{t("analysis.lessons.next")}</Button>}
        </Card>
      )}
    </ToolLayout>
  );
}
