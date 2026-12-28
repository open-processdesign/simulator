import { StudyDesigns, type Design } from "./StudyDesigns";
import { SampledResults, type SampleGrid } from "./SampledResults";
import { StudyCheck, StudyConflicts, type Conflict, type CheckedPoint } from "./StudyCheck";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { Quantity } from "@/opd/types";

type Step = AnalysisResult & { designs?: Design[]; sample_grid?: SampleGrid; reason?: string; conflicts?: Conflict[]; optimum?: CheckedPoint; solves: number; paused: boolean; best?: Quantity[]; accepted?: number; last?: Quantity[] };
type Props = { mode: "sample_grid" | "optimize" | "uncertainty" | "pareto"; doc: unknown; request: unknown };

const values = (list: Quantity[]) => list.map(q => `${q.value.toPrecision(6)} ${q.unit}`).join(", ");

export function StudyBudget(props: Props) {
  const { t } = useTranslation();
  const [starts, setStarts] = useState("1");
  const [compare, setCompare] = useState(false);
  const [seed, setSeed] = useState("0");
  if (props.mode !== "optimize") return <Preview key={JSON.stringify(props)} {...props} />;
  const valid = Number.isInteger(Number(starts)) && Number(starts) >= 1 && Number(starts) <= 32
    && seed !== "" && Number.isSafeInteger(Number(seed));
  const request = props.request && valid ? { ...props.request, compare_designs: compare, starts: Number(starts), seed: Number(seed) } : undefined;
  return <>
    <div className="space-y-1 text-xs text-muted">
      <p>{t("studyStarts.help")}</p>
      <label className="flex items-center justify-between">{t("studyStarts.count")}
        <input className="num w-20 border border-border-strong bg-surface text-right" type="number" min="1" max="32"
          value={starts} onChange={e => setStarts(e.target.value)} />
      </label>
      <label className="flex items-center justify-between">{t("studyStarts.seed")}
        <input className="num w-28 border border-border-strong bg-surface text-right" type="number"
          value={seed} onChange={e => setSeed(e.target.value)} />
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={compare} onChange={e => setCompare(e.target.checked)} />
        {t("studyDesigns.compare")}
      </label>
    </div>
    <Preview key={JSON.stringify([props, starts, seed, compare])} {...props} request={request} />
  </>;
}

function Preview({ mode, doc, request }: Props) {
  const { t } = useTranslation();
  const { client, status } = useEngine();
  const [limit, setLimit] = useState("10");
  const [step, setStep] = useState<Step>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const stop = useRef(false);
  useEffect(() => () => { stop.current = true; }, []);
  const resume = step?.paused && !failed;
  async function start() {
    if (!client || busy) return;
    let offset = resume ? step.solves : 0;
    if (!resume) setStep(undefined);
    stop.current = false;
    setBusy(true);
    setFailed(false);
    try {
      for (let i = 0; i < Number(limit) && !stop.current; i++) {
        const next = await client.calculate("study_step", doc, { mode, request, offset }) as Step;
        setStep(next);
        if (!next.paused) break;
        offset = next.solves;
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return <section className="space-y-2 rounded-sm border border-border p-2 text-xs text-muted">
    <p>{t("studyBudget.help")}</p>
    <label className="flex items-center justify-between">{t("studyBudget.limit")}
      <input className="num w-20 border border-border-strong bg-surface text-right" type="number" min="1"
        disabled={busy} value={limit} onChange={e => setLimit(e.target.value)} />
    </label>
    {busy ? <Button type="button" size="sm" variant="secondary" onClick={() => { stop.current = true; }}>{t("studyBudget.stop")}</Button>
      : <Button type="button" size="sm" variant="secondary" onClick={start}
          disabled={!request || status.state !== "ready" || !Number.isSafeInteger(Number(limit)) || Number(limit) < 1}>
          {t(resume ? "studyBudget.resume" : "studyBudget.start")}
        </Button>}
    {step && <p role="status">{t("studyBudget.progress")} {step.solves} {!busy && step.ok && !failed && t(step.paused ? "studyBudget.paused" : "studyBudget.done")}</p>}
    {step?.paused && !busy && !stop.current && !failed && <p>{t("studyCheck.budget")}</p>}
    {step?.paused && step.best && <p>{t("studyCheck.provisional")}</p>}
    {(failed || step?.ok === false) && <p role="alert">
      {t(`studyCheck.${step?.reason}`, { defaultValue: t("studyBudget.failed") })}
    </p>}
    {!!step?.conflicts?.length && <StudyConflicts conflicts={step.conflicts} />}
    {step?.optimum && <StudyCheck point={step.optimum} />}
    {step?.sample_grid && <SampledResults grid={step.sample_grid} paused={step.paused} />}
    {!failed && step?.best && <p>{t("studyStarts.best")}<br />{values(step.best.slice(0, -1))} → {values(step.best.slice(-1))}</p>}
    {step?.designs && <StudyDesigns rows={step.designs} />}
    {!!step?.points?.length && <details><summary>{t("studyBudget.front")} ({step.points.length})</summary>
      {step.points.map((p, i) => <p key={i}>{values(p.variables)} → {values(p.objectives)}</p>)}</details>}
    {step?.last && <p>{t("studyBudget.last")}<br />{step.accepted} · {values(step.last)}</p>}
    {step?.statistics && <p>{t("studyBudget.mean")}<br />{values(step.statistics.map(s => ({ value: s.mean, unit: s.unit })))}</p>}
  </section>;
}
