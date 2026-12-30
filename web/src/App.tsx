import { lazy, Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { DocumentTabs, useDocuments } from "@/state/Documents";
import { CommandBar } from "@/components/CommandBar";
import { StatusBar } from "@/components/StatusBar";
import { NavPane } from "@/components/NavPane";
import { PhoneBar } from "@/components/PhoneBar";
import { TopBar } from "@/components/TopBar";
import { ComponentsPage } from "@/pages/ComponentsPage";
import { FlowsheetPage } from "@/flowsheet/FlowsheetPage";
import { AnalysisPage, ChartEditor, loadViews, ResultsPage, SelectedRun, ThermoPage } from "@/views";
import { useEngine } from "@/engine/EngineProvider";
import { stepFromHash, type Step } from "@/steps";
import { ShareBanner } from "@/components/ShareBanner";
import { AssignmentBanner } from "@/assignment/AssignmentBanner";
import { FeedImport } from "@/feeds/FeedImport";
import { ReportWindow } from "@/reportIssue/ReportWindow";
import { Tour } from "@/tour/Tour";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useCanvas } from "@/state/canvas";
import { WorkflowNav } from "@/components/WorkflowNav";
import { useCompact, usePhone } from "@/lib/useCompact";
import { commands, executeCommand, OPEN_FIND, PREVIEW_UNIT, WORKSPACE_ACTION } from "@/lib/commands";
import { newFlowsheet } from "@/opd/types";
import { matchesCommandKey } from "@/lib/shortcuts";
import type { ScopeSelection } from "@/engine/protocol";
import { CommandStatus } from "@/components/CommandStatus";
import { ViewGuard } from "@/components/CrashScreen";
import { OPEN_CHART, type ChartRequest } from "@/results/chartSource";
import { retryAnalysisTexts } from "@/i18n/analysisTexts";

const WorkspaceCommands = lazy(() => import("@/flowsheet/WorkspaceCommands"));
const hasCommandPreferences = () => {
  try { return !!localStorage.getItem("opd.commands"); } catch { return false; }
};

export function App() {
  const { t, i18n } = useTranslation();
  const [step, setStep] = useState<Step>(() => stepFromHash(window.location.hash));
  const documentState = useFlowsheet();
  const { readOnly: shared, doc } = documentState;
  const desk = useDocuments();
  const [commandsLoaded, loadCommands] = useState(hasCommandPreferences);
  const [panel, setPanel] = useState<{ action: string; value?: unknown }>();
  const [selectedRun, setSelectedRun] = useState<{ selection: ScopeSelection & { command: string }; generation: number }>();
  const [chart, setChart] = useState<{ request?: ChartRequest; generation: number }>();
  useEffect(() => {
    const show = (event: Event) => setSelectedRun({ selection: (event as CustomEvent<ScopeSelection & { command: string }>).detail, generation: documentState.generation });
    const openChart = (event: Event) => setChart({ request: (event as CustomEvent<ChartRequest>).detail, generation: documentState.generation });
    window.addEventListener(PREVIEW_UNIT, show);
    window.addEventListener(OPEN_CHART, openChart);
    return () => {
      window.removeEventListener(PREVIEW_UNIT, show);
      window.removeEventListener(OPEN_CHART, openChart);
    };
  }, [documentState.generation]);
  const compact = useCompact();
  const phone = usePhone();
  const { focus } = useCanvas();
  const readOnly = shared || !!doc.assignment;
  // The engine is the largest download; the other views follow it.
  const { status } = useEngine();
  const settled = status.state !== "loading";
  useEffect(() => { if (settled) void loadViews(); }, [settled, i18n.language]);

  useEffect(() => {
    const onHashChange = () => setStep(stepFromHash(window.location.hash));
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    const show = () => { loadCommands(true); setPanel({ action: "find" }); };
    const act = (event: Event) => {
      const request = (event as CustomEvent<{ action: string; value?: unknown }>).detail;
      const active = desk?.book.sheets.find(sheet => sheet.id === desk.book.active);
      switch (request.action) {
        case "newFile":
          if (desk) desk.open([newFlowsheet(t("file.untitled"))]);
          else documentState.dispatch({ type: "replace", doc: newFlowsheet(t("file.untitled")) });
          break;
        case "closeFile": if (active) desk?.close(active); break;
        case "openFile": case "examples": case "saved": break;
        default: loadCommands(true); setPanel(request);
      }
    };
    window.addEventListener(OPEN_FIND, show);
    window.addEventListener(WORKSPACE_ACTION, act);
    return () => {
      window.removeEventListener(OPEN_FIND, show);
      window.removeEventListener(WORKSPACE_ACTION, act);
    };
  }, [desk, documentState.dispatch, t]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (matchesCommandKey(commands.find, e, true) && !(e.target instanceof Element && e.target.closest("dialog, [role=dialog]"))) {
        e.preventDefault();
        executeCommand(commands.search, undefined, undefined);
        return;
      }
      const command = [commands.undo, commands.redo].find((candidate) => matchesCommandKey(candidate, e));
      if (!command) return;
      e.preventDefault();
      executeCommand(command, documentState, undefined);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [documentState]);

  return (
    <div className="app-shell flex h-full flex-col" data-view={step} data-phone={phone}>
      {phone ? !focus && <PhoneBar step={step} /> : <><TopBar /><CommandBar step={step} onStepChange={setStep} /></>}
      <CommandStatus />
      {commandsLoaded && <Suspense fallback={null}>
        <WorkspaceCommands step={step} compact={compact} panel={panel} close={() => setPanel(undefined)} />
      </Suspense>}
      {selectedRun?.generation === documentState.generation && <Suspense fallback={null}>
        <SelectedRun key={JSON.stringify(selectedRun.selection)} initial={selectedRun.selection} close={() => setSelectedRun(undefined)} />
      </Suspense>}
      {chart?.generation === documentState.generation && <ChartEditor request={chart.request} close={() => setChart(undefined)} />}
      <ShareBanner />
      <AssignmentBanner />
      <div className="app-body flex min-h-0 flex-1">
      {!compact && !focus && <NavPane step={step} onStepChange={setStep} />}
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
      {!focus && <DocumentTabs />}
      <main id="process-editor" className="min-h-0 flex-1 overflow-auto">
        <ViewGuard name={step} onRetry={step === "analysis" ? retryAnalysisTexts : undefined}>
        <Suspense fallback={<p role="status" className="p-6 text-sm text-muted">{t("run.opening")}</p>}>
        {step === "components" ? <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0"><ComponentsPage /></fieldset>
          : step === "thermo" ? <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0"><ThermoPage /></fieldset>
          : step === "results" ? <ResultsPage />
          : step === "analysis" ? <AnalysisPage />
          : <FlowsheetPage />}
        </Suspense>
        </ViewGuard>
      </main>
      </div>
      {phone && !focus && <WorkflowNav current={step} onChange={setStep} layout="phone" />}
      </div>
      <Tour />
      <FeedImport />
      <ReportWindow />
      {!phone && <StatusBar />}
    </div>
  );
}
