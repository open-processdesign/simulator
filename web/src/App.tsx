import { useEffect, useState } from "react";
import { CommandBar } from "@/components/CommandBar";
import { StatusBar } from "@/components/StatusBar";
import { TopBar } from "@/components/TopBar";
import { ComponentsPage } from "@/pages/ComponentsPage";
import { ThermoPage } from "@/pages/ThermoPage";
import { FlowsheetPage } from "@/flowsheet/FlowsheetPage";
import { AnalysisPage } from "@/analysis/AnalysisPage";
import { ResultsPage } from "@/results/ResultsPage";
import { stepFromHash, type Step } from "@/steps";
import { ShareBanner } from "@/components/ShareBanner";
import { AssignmentBanner } from "@/assignment/AssignmentViews";
import { Tour } from "@/tour/Tour";
import { useFlowsheet } from "@/state/FlowsheetProvider";

export function App() {
  const [step, setStep] = useState<Step>(() => stepFromHash(window.location.hash));
  const { readOnly: shared, doc } = useFlowsheet();
  const readOnly = shared || !!doc.assignment;

  useEffect(() => {
    const onHashChange = () => setStep(stepFromHash(window.location.hash));
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  return (
    <div className="flex h-full flex-col">
      <TopBar step={step} onStepChange={setStep} />
      <CommandBar step={step} />
      <ShareBanner />
      <AssignmentBanner />
      <main className="min-h-0 flex-1 overflow-auto">
        {step === "components" ? <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0"><ComponentsPage /></fieldset>
          : step === "thermo" ? <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0"><ThermoPage /></fieldset>
          : step === "results" ? <ResultsPage />
          : step === "analysis" ? <AnalysisPage />
          : <FlowsheetPage />}
      </main>
      <Tour />
      <StatusBar />
    </div>
  );
}
