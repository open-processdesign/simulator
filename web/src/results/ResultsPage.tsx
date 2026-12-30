import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { AssignmentBuilder, AssignmentCheck } from "@/assignment/AssignmentViews";
import { SectionNav } from "@/components/SectionNav";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { sectionFromHash } from "@/steps";
import { PlantSection } from "@/plant3d/open";
import { BalanceSection } from "./BalanceSection";
import { DocumentsSection } from "./DocumentsSection";
import { EconomicsSection } from "./EconomicsSection";
import { InstrumentList } from "./InstrumentList";
import { PinchSection } from "./PinchSection";
import { processHeatLoads } from "./pinch";
import { ProfileCharts } from "./ProfileChart";
import { SelectedTable } from "./SelectedTable";
import { StreamRowChoice } from "./StreamRowChoice";
import { StreamTable } from "./StreamTable";
import { StudyTables } from "./StudyTables";
import { Summary } from "./Summary";
import { TraceSection } from "./TraceView";
import { UnitResultCards } from "./UnitResults";
import { RunHistory } from "./RunHistory";

const AdviceSection = lazy(() => import("@/advice/AdviceSection").then((m) => ({ default: m.AdviceSection })));
const DesignReport = lazy(() => import("./DesignReport").then((m) => ({ default: m.DesignReport })));
const EvidenceSection = lazy(() => import("@/evidence/EvidenceSection").then((m) => ({ default: m.EvidenceSection })));

/** Sections in the order of the list; a section without content is left out. */
const GROUPS = [
  { key: "results", sections: ["summary", "streams", "units", "tables", "profiles"] },
  { key: "check", sections: ["balance", "evidence", "steps"] },
  { key: "evaluation", sections: ["advice", "studies", "heat", "economics"] },
  { key: "documents", sections: ["plant", "report", "equipment", "lines", "instruments"] },
  { key: "course", sections: ["assignment"] },
] as const;
type Section = (typeof GROUPS)[number]["sections"][number];

function useSection() {
  const [section, setSection] = useState(() => sectionFromHash(window.location.hash));
  useEffect(() => {
    const onHashChange = () => setSection(sectionFromHash(window.location.hash));
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);
  const go = (next: string) => { setSection(next); window.location.hash = `#/results/${next}`; };
  return [section, go] as const;
}

/** Results of the last run, one section at a time (T166). */
export function ResultsPage() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, lastSuccess, snapshot, document, identity } = useRun();
  const [wanted, go] = useSection();

  const done = run.state === "done" ? run : null;
  const { display: results, displayDoc: resultDoc } = snapshot;
  const current = snapshot.full?.results ?? null;
  const loads = results && current ? processHeatLoads(doc, results) : [];
  const some = (record?: object) => !!record && Object.keys(record).length > 0;

  const views: Partial<Record<Section, ReactNode>> = { summary: <Summary go={go} /> };
  if (results) {
    views.tables = <SelectedTable key={lastSuccess?.identity.document} />;
    views.streams = (
      <div className="flex flex-col gap-2">
        <StreamRowChoice results={results} doc={resultDoc} />
        <div className="overflow-x-auto rounded-md border border-border bg-surface"><StreamTable results={results} doc={resultDoc} /></div>
      </div>
    );
    if (some(results.units)) views.units = <UnitResultCards results={results} doc={resultDoc} />;
    if (some(results.profiles)) views.profiles = Object.entries(results.profiles!).map(([id, profile]) => <ProfileCharts key={id} unitId={id} profile={profile} doc={resultDoc} />);
    if (current?.balance) views.balance = <BalanceSection balance={current.balance} doc={doc} />;
    if (some(results.traces) || some(lastSuccess?.traces)) views.steps = <TraceSection traces={results.traces ?? {}} streams={lastSuccess?.traces} doc={resultDoc} />;
    if (current?.study && (current.study.adjustments.length || current.study.sensitivity)) views.studies = <StudyTables study={current.study} />;
    if (loads.length) views.heat = <PinchSection loads={loads} />;
    if (current && doc.units.some((u) => u.type !== "feed" && u.type !== "product")) views.equipment = <DocumentsSection doc={doc} results={current} kind="equipment" />;
    if (current && some(current.streams)) views.lines = <DocumentsSection doc={doc} results={current} kind="lines" />;
  }
  if (!results && some(done?.traces)) views.steps = <TraceSection traces={done!.traces!} doc={doc} />;
  if (current && some(current.streams)) views.evidence = <Suspense fallback={null}><EvidenceSection doc={doc} results={current} go={go} /></Suspense>;
  if (doc.units.length) views.plant = <Suspense fallback={<p role="status" className="text-sm text-muted">{t("run.opening")}</p>}><PlantSection doc={doc} results={current} /></Suspense>;
  if (current || (snapshot.objects && identity && identity.scope !== "full") || wanted === "report") {
    views.report = <Suspense fallback={null}><DesignReport key={document} doc={doc} /></Suspense>;
  }
  if (doc.pid && doc.pid.instruments.length + doc.pid.valves.length > 0) views.instruments = <InstrumentList doc={doc} results={current} />;
  if (!doc.assignment) {
    views.economics = <EconomicsSection unitResults={current?.units} />;
    if (current && some(current.streams)) views.advice = <Suspense fallback={null}><AdviceSection doc={doc} results={current} /></Suspense>;
    if (current) views.assignment = <AssignmentBuilder doc={doc} results={current} />;
  }
  const active = (wanted in views ? wanted : "summary") as Section;
  const count = done?.issues.length ?? 0;
  const badge = (key: Section) => key === "summary" && count > 0 && (
    <span className="num rounded-full bg-accent-soft px-1.5 text-xs text-accent-strong" title={t("results.messages")}>{count}</span>
  );

  return (
    <div className="flex h-full min-h-0 flex-col md:flex-row">
      <SectionNav label={t("results.sections_label")} active={active} onSelect={go}
        groups={GROUPS.map((g) => ({ key: g.key, title: t(`results.groups.${g.key}`),
          items: g.sections.filter((s) => views[s]).map((s) => ({ key: s, label: t(`results.sections.${s}.title`), badge: badge(s) })) })).filter((g) => g.items.length)} />
      <div className="min-w-0 flex-1 overflow-auto px-6 py-6">
        <h1 className="font-display text-2xl font-medium">{t(`results.sections.${active}.title`)}</h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{t(`results.sections.${active}.intro`)}</p>
        <div className="mt-5 flex max-w-6xl flex-col gap-5">
          <RunHistory />
          {active === "summary" && doc.assignment && <AssignmentCheck doc={doc} results={current} />}
          {views[active]}
        </div>
      </div>
    </div>
  );
}
