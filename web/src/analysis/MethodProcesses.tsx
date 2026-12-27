import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { FileText, Printer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { ThermoPackage } from "@/opd/types";
import { exportMethodReport } from "@/report/export";
import { IssueList } from "@/results/IssueList";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { METHODS } from "@/thermo/methods";
import { mixtureOf, searchMethods, stopSearch, useMethodSearch } from "@/thermo/methodSearch";
import { ASK, askOnce, processOf, solveMethods, stopSolving, useMethodSolutions, type CostRequest, type MethodAccuracy as Accuracy, type MethodCost, type MethodDecisions as Decisions, type MethodDifference } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import { useUnits } from "@/units/UnitSetProvider";
import { FlowsheetTables, MODELS, usualModels } from "./ModelComparison";
import { Grid } from "./CostTools";
import { MethodAccuracy } from "./MethodAccuracy";
import { MethodCosts } from "./MethodCosts";
import { MethodDecisions } from "./MethodDecisions";
import { MethodParting } from "./MethodParting";
import { Card } from "./shared";
import { MEASURED } from "./validationCases";

/** The whole flowsheet with several property methods: which ones, progress, and the answers side by side (T199, T1418). */
export function MethodProcesses({ children }: { /** The choice of what is compared. */ children: ReactNode }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { client, status } = useEngine();
  const units = useUnits();
  const { run, stale } = useRun();
  const process = useDocuments()?.book.active ?? "";
  const search = useMethodSearch(`${process}|`);
  const session = useMethodSolutions(process);
  const own = doc.thermo.package;
  const results = run.state === "done" && !stale ? run.results : null;
  const judged = search.state === "done" && search.mixture === mixtureOf(doc) ? search.judgement?.methods : undefined;
  const leftOut = new Set(judged?.filter((m) => m.verdict === "left_out").map((m) => m.method));
  const offered = judged ? METHODS.map((m) => m.id) : MODELS.includes(own) ? MODELS : [...MODELS, own];
  const [chosen, setChosen] = useState<ThermoPackage[] | null>(null);
  const [basis, setBasis] = useState<CostRequest>(() => ({ operating_hours: 8000, capital_charge: 0.2, cepci: doc.economics?.estimate_cepci ?? 397 }));
  const models = (chosen ?? (judged ? offered.filter((m) => m === own || !leftOut.has(m)) : usualModels(own))).filter((m) => offered.includes(m));
  const name = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const text = (key: string, o: Record<string, unknown> = {}) => t(`method_processes.${key}`, o);
  const blocked = !doc.units.length ? t("analysis.compare.no_units") : models.length < 2 ? t("analysis.compare.choose_two") : undefined;
  const searching = search.state === "running", solving = session.state === "running", ready = status.state === "ready" && !searching && !solving;

  const box = (m: ThermoPackage) => (
    <label key={m} className="flex items-start gap-2 text-sm">
      <input type="checkbox" className="mt-0.5 accent-[var(--opd-accent)]" checked={models.includes(m)}
        onChange={(e) => setChosen(offered.filter((x) => (x === m ? e.target.checked : models.includes(x))))} />
      <span>{name(m)}{m === own && <span className="text-xs text-muted"> {t("analysis.compare.own")}</span>}</span>
    </label>
  );
  const { failure: why } = methodTexts(t, units, i18n.resolvedLanguage, doc);
  const solved = session.solutions.filter((s) => s.results);
  const [exporting, setExporting] = useState(false);
  /** The report holds every card; what no card has asked yet is asked now. */
  const exported = async (kind: "pdf" | "docx") => {
    if (!client) return;
    setExporting(true);
    try {
      const [reference, ...others] = solved;
      const differences = [], costs = [];
      for (const s of reference.method === own ? others : []) differences.push(await askOnce<MethodDifference>(client, ASK.difference(doc, reference, s)));
      for (const s of solved) costs.push(await askOnce<MethodCost>(client, ASK.cost(doc, s, basis)));
      const decisions = others.length ? await askOnce<Decisions>(client, ASK.decisions(doc, session.solutions, basis)) : undefined;
      const accuracy = await askOnce<Accuracy>(client, ASK.accuracy(doc, solved, MEASURED));
      await exportMethodReport(kind, { doc, solutions: session.solutions, basis, differences, costs, decisions, accuracy }, t, units, i18n.resolvedLanguage);
    } finally {
      setExporting(false);
    }
  };
  const old = session.process !== undefined && session.process !== processOf(doc);
  return (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form className="flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[23rem]"
        onSubmit={(e) => { e.preventDefault(); if (client) void solveMethods(process, client, doc, models, results); }}>
        {children}
        <div className="flex flex-col items-start gap-1.5 text-sm">
          {searching ? <>
            <p role="status">{search.total ? t("method_search.progress", { done: search.done, total: search.total }) : t("method_search.starting")}</p>
            <Button type="button" size="sm" variant="secondary" disabled={search.stopping} onClick={() => stopSearch(`${process}|`)}>{t(`method_search.${search.stopping ? "stopping" : "stop"}`)}</Button>
          </> : judged ? <p className="text-muted">{text("judged", { count: leftOut.size })}{search.stopped && ` ${t("method_search.stopped", { done: search.done, total: search.total })}`}</p> : <>
            <Button type="button" size="sm" variant="secondary" disabled={!ready || !doc.components.length}
              onClick={() => { setChosen(null); if (client) void searchMethods(`${process}|`, client, { ...doc, results }); }}>{text("leave_out")}</Button>
            <p className="text-xs text-subtle">{text("leave_out_help")}</p>
          </>}
          {search.state === "failed" && (search.issues.length ? <IssueList issues={search.issues} /> : <p role="alert" className="text-error">{t("results.engine_error", { error: search.error })}</p>)}
        </div>
        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 text-sm font-medium">{t("analysis.compare.models")}</legend>
          {offered.filter((m) => m === own || !leftOut.has(m)).map(box)}
          {offered.some((m) => m !== own && leftOut.has(m)) && (
            <details>
              <summary className="cursor-pointer text-sm text-muted">{t("method_search.left_out", { count: offered.filter((m) => m !== own && leftOut.has(m)).length })}</summary>
              <div className="mt-1.5 flex flex-col gap-1.5">{offered.filter((m) => m !== own && leftOut.has(m)).map(box)}</div>
            </details>
          )}
        </fieldset>
        {blocked && <p className="text-sm text-muted">{blocked}</p>}
        {solving ? <Button type="button" variant="secondary" className="mt-1 self-end" disabled={session.stopping} onClick={() => stopSolving(process)}>{t(`method_search.${session.stopping ? "stopping" : "stop"}`)}</Button>
          : <Button type="submit" className="mt-1 self-end" disabled={!ready || !!blocked}>{t("analysis.compare.run")}</Button>}
      </form>
      <section aria-live="polite" className="flex w-full min-w-0 flex-1 flex-col gap-4">
        {session.state === "idle" && <p className="text-sm text-muted">{t("analysis.compare.idle")}</p>}
        {solving && <p role="status" className="text-sm text-muted">{text("progress", { done: session.solutions.length, total: session.asked.length })}{session.running && ` · ${t("analysis.compare.running", { name: name(session.running) })}`}</p>}
        {session.error && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: session.error })}</p>}
        {session.issues.length > 0 && <IssueList issues={session.issues} />}
        {old && <p className="border-l-2 border-accent pl-3 text-sm">{text("old")}</p>}
        {session.state === "done" && session.solutions.length < session.asked.length && <p className="border-l-2 border-accent pl-3 text-sm">{text("stopped", { done: session.solutions.length, total: session.asked.length, names: session.asked.slice(session.solutions.length).map(name).join(", ") })}</p>}
        {session.solutions.length > 0 && (
          <Card title={text("runs")}>
            <Grid headers={[t("analysis.compare.model"), text("outcome"), `${text("time")} [s]`]} rows={session.solutions.map((s) => ({ key: s.method, cells: [name(s.method),
              s.results ? text("solved") : <span className="text-error">{t("analysis.compare.failed", { name: name(s.method) })} {why(s)}</span>,
              s.ms === undefined ? "–" : formatNumber(s.ms / 1000, i18n.resolvedLanguage, 1)] }))} />
          </Card>
        )}
        {solved.length > 0 && <FlowsheetTables doc={doc} answers={solved.map((s) => [name(s.method), s.results!])} />}
        {session.state === "done" && !old && solved.length > 1 && doc.thermo.package === solved[0].method && <MethodParting doc={doc} solutions={solved} />}
        {session.state === "done" && !old && solved.length > 0 && <MethodCosts doc={doc} solutions={solved} basis={basis} setBasis={setBasis} />}
        {session.state === "done" && !old && solved.length > 1 && <MethodDecisions doc={doc} solutions={session.solutions} basis={basis} />}
        {session.state === "done" && !old && solved.length > 0 && <MethodAccuracy doc={doc} solutions={solved} />}
        {session.state === "done" && !old && solved.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" variant="secondary" disabled={exporting} onClick={() => void exported("pdf")}><Printer aria-hidden />{t("method_accuracy.export_pdf")}</Button>
            <Button type="button" size="sm" variant="secondary" disabled={exporting} onClick={() => void exported("docx")}><FileText aria-hidden />{t("method_accuracy.export_docx")}</Button>
          </div>
        )}
        {session.solutions.length > 0 && <p className="text-xs text-subtle">{t("analysis.compare.help")}</p>}
      </section>
    </div>
  );
}
