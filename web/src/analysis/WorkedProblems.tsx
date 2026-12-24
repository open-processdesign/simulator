import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import type { RunResults } from "@/state/RunProvider";
import { useDocuments } from "@/state/Documents";
import { PROBLEMS, read, useItemText } from "./lessonFiles";
import { Card, Choice, ToolLayout, type Outcome } from "./shared";

/** Exercises with a hand solution beside the results of the engine (T1031). */
export function WorkedProblems() {
  const { t, i18n } = useTranslation();
  const { client, status } = useEngine();
  const desk = useDocuments();
  const [id, setId] = useState(PROBLEMS[0].id);
  const [outcome, setOutcome] = useState<Outcome>({ state: "idle" });
  const [results, setResults] = useState<RunResults | null>(null);
  const language = i18n.resolvedLanguage === "tr" ? "tr" : "en";
  const problem = PROBLEMS.find((p) => p.id === id)!;
  const { label, number } = useItemText(problem.flowsheet);

  const choose = (next: string) => { setId(next); setResults(null); setOutcome({ state: "idle" }); };
  const run = async () => {
    setOutcome({ state: "running" });
    try {
      const { result } = await client!.simulate(problem.flowsheet);
      if (!result.converged) throw new Error(result.issues.map((i) => t(i.message_key, i.params)).join(" "));
      setResults(result.document.results as RunResults);
      setOutcome({ state: "done", result: { ok: true, issues: [] } });
    } catch (error) {
      setOutcome({ state: "failed", error: String(error) });
    }
  };

  return (
    <ToolLayout outcome={outcome} ready={status.state === "ready" && outcome.state !== "running"} onRun={() => void run()}
      idle={t("analysis.problems.idle")} action={t("analysis.problems.show")}
      inputs={<>
        <Choice label={t("analysis.problems.problem")} value={id} options={PROBLEMS.map((p) => ({ value: p.id, label: `${p.order}. ${p.title[language]}` }))} onChange={choose} />
        <p className="text-sm">{problem.statement[language]}</p>
        {desk && <Button type="button" size="sm" variant="secondary" className="self-start" onClick={() => desk.open([structuredClone(problem.flowsheet)])}>{t("analysis.problems.open")}</Button>}
      </>}>
      {() => results && (
        <Card title={t("analysis.problems.solution")}>
          <div className="overflow-x-auto">
            <table className="w-full max-w-4xl text-sm">
              <thead className="border-b border-border text-xs text-muted"><tr>
                <th className="px-2 py-1.5 text-left font-medium">{t("analysis.problems.step")}</th>
                <th className="px-2 py-1.5 text-right font-medium">{t("analysis.problems.by_hand")}</th>
                <th className="px-2 py-1.5 text-right font-medium">{t("analysis.problems.program")}</th>
              </tr></thead>
              <tbody>
                {problem.steps.map((step, k) => (
                  <tr key={k} className="border-b border-border align-top last:border-0">
                    <td className="px-2 py-2">
                      <p>{k + 1}. {step.text[language]}</p>
                      <p className="num mt-1 text-xs">{step.equation}</p>
                      {step.watch && <p className="mt-1 text-xs text-muted">{label(step.watch)}</p>}
                    </td>
                    <td className="num whitespace-nowrap px-2 py-2 text-right">{step.watch && number(step.watch.name, step.value!)}</td>
                    <td className="num whitespace-nowrap px-2 py-2 text-right">{step.watch && number(step.watch.name, read(results, step.watch))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="max-w-prose text-sm">{problem.note[language]}</p>
        </Card>
      )}
    </ToolLayout>
  );
}
