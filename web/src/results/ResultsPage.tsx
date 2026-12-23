import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { IssueList } from "./IssueList";
import { StreamRowChoice } from "./StreamRowChoice";
import { StreamTable } from "./StreamTable";
import { useUnits } from "@/units/UnitSetProvider";
import { Download, FileText } from "lucide-react";
import { exportReport } from "@/report/export";
import { Button } from "@/components/ui/button";
import { downloadCsv } from "./csv";
import { UnitResultCards } from "./UnitResults";
import { ProfileCharts } from "./ProfileChart";
import { BalanceSection } from "./BalanceSection";
import { StudyTables } from "./StudyTables";
import { PinchSection } from "./PinchSection";
import { EconomicsSection } from "./EconomicsSection";
import { processHeatLoads } from "./pinch";
import { TraceSection } from "./TraceView";
import { AssignmentBuilder, AssignmentCheck } from "@/assignment/AssignmentViews";

/** Step 5: stream table, unit results and messages of the last run. */
export function ResultsPage() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5 px-6 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-display text-2xl font-medium">{t("pages.results.title")}</h1>
        <div className="flex flex-wrap items-center gap-2">
          {run.state === "done" && run.results && !stale && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => downloadCsv(doc, run.results!, t, units, lang)}
            >
              <Download aria-hidden />
              {t("csv.export")}
            </Button>
          )}
          {run.state === "done" && run.results && !stale && (["pdf", "docx"] as const).map((kind) => (
            <Button key={kind} variant="secondary" size="sm"
              onClick={() => void exportReport(kind, doc, run.results!, run.issues, t, units, lang)}>
              <FileText aria-hidden />
              {t(`report.${kind}`)}
            </Button>
          ))}
        </div>
      </div>

      {run.state === "done" && run.results && (
        <nav aria-label={t("pages.results.title")} className="result-links">
          {["results.stream_table", "results.unit_results",
            ...(run.results.profiles && Object.keys(run.results.profiles).length ? ["profiles.heading"] : []),
            ...(run.issues.length ? ["results.messages"] : [])].map(key =>
            <button key={key} onClick={() => {
              const section = document.getElementById(key);
              section?.focus({ preventScroll: true });
              section?.scrollIntoView({ block: "start" });
            }}>{t(key)}</button>)}
        </nav>
      )}
      {doc.assignment && <AssignmentCheck doc={doc} results={run.state === "done" && !stale ? run.results : null} />}

      {run.state === "idle" && <p className="text-muted">{t("pages.results.empty")}</p>}
      {run.state === "running" && <p className="text-muted">{t("run.running")}</p>}
      {run.state === "failed" && <p role="alert" className="text-error">{t("results.engine_error", { error: run.error })}</p>}

      {!doc.assignment && (
        <EconomicsSection unitResults={run.state === "done" && run.converged && !stale ? run.results?.units : undefined} />
      )}

      {run.state === "done" && (
        <>
          <p role="status" className={run.converged ? "text-sm text-ok" : "text-sm text-error"}>
            {run.converged
              ? t("results.converged", { ms: run.ms, engine: run.results?.engine_version ?? "" })
              : t("results.not_converged")}
          </p>
          {stale && <p className="rounded-md border border-warn bg-surface px-3 py-2 text-sm text-warn">{t("results.stale")}</p>}

          {run.results?.study && <StudyTables study={run.results.study} />}

          {run.issues.length > 0 && (
            <section className="flex flex-col gap-2">
              <h2 tabIndex={-1} id="results.messages" className="text-base font-semibold">{t("results.messages")}</h2>
              <IssueList issues={run.issues} />
            </section>
          )}

          {run.results && (
            <>
              {run.converged && !stale && <PinchSection loads={processHeatLoads(doc, run.results)} />}

              <section className="flex flex-col gap-2">
                <h2 tabIndex={-1} id="results.stream_table" className="text-base font-semibold">{t("results.stream_table")}</h2>
                <StreamRowChoice results={run.results} doc={doc} />
                <div className="overflow-x-auto rounded-md border border-border bg-surface">
                  <StreamTable results={run.results} doc={doc} />
                </div>
              </section>

              <section className="flex flex-col gap-2">
                <h2 tabIndex={-1} id="results.unit_results" className="text-base font-semibold">{t("results.unit_results")}</h2>
                <UnitResultCards results={run.results} doc={doc} />
              </section>

              {run.results.balance && <BalanceSection balance={run.results.balance} doc={doc} />}

              {!doc.assignment && !stale && run.converged && <AssignmentBuilder doc={doc} results={run.results} />}

              {run.results.traces && Object.keys(run.results.traces).length > 0 && (
                <TraceSection traces={run.results.traces} doc={doc} />
              )}

              {run.results.profiles && Object.keys(run.results.profiles).length > 0 && (
                <section className="flex flex-col gap-3">
                  <h2 tabIndex={-1} id="profiles.heading" className="text-base font-semibold">{t("profiles.heading")}</h2>
                  {Object.entries(run.results.profiles).map(([id, profile]) => (
                    <ProfileCharts key={id} unitId={id} profile={profile} doc={doc} />
                  ))}
                </section>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
