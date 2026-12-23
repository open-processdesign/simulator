import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { DocumentTabs } from "@/state/Documents";
import { CommandBar } from "@/components/CommandBar";
import { StatusBar } from "@/components/StatusBar";
import { NavPane } from "@/components/NavPane";
import { TopBar } from "@/components/TopBar";
import { ComponentsPage } from "@/pages/ComponentsPage";
import { ThermoPage } from "@/pages/ThermoPage";
import { FlowsheetPage } from "@/flowsheet/FlowsheetPage";
import { AnalysisPage } from "@/analysis/AnalysisPage";
import { ResultsPage } from "@/results/ResultsPage";
import { stepFromHash } from "@/steps";
import { ShareBanner } from "@/components/ShareBanner";
import { AssignmentBanner } from "@/assignment/AssignmentViews";
import { Tour } from "@/tour/Tour";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useCanvas } from "@/state/canvas";
import { useCompact } from "@/lib/useCompact";
import { commandKey } from "@/lib/shortcuts";
export function App() {
    const [step, setStep] = useState(() => stepFromHash(window.location.hash));
    const { readOnly: shared, doc, undo, redo } = useFlowsheet();
    const compact = useCompact();
    const { focus } = useCanvas();
    const readOnly = shared || !!doc.assignment;
    useEffect(() => {
        const onHashChange = () => setStep(stepFromHash(window.location.hash));
        window.addEventListener("hashchange", onHashChange);
        return () => window.removeEventListener("hashchange", onHashChange);
    }, []);
    useEffect(() => {
        const onKey = (e) => {
            const key = commandKey(e);
            const step = key === "y" || (key === "z" && e.shiftKey) ? redo : key === "z" ? undo : null;
            if (!step)
                return;
            e.preventDefault();
            step();
        };
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [undo, redo]);
    return (_jsxs("div", { className: "app-shell flex h-full flex-col", "data-view": step, children: [_jsx(TopBar, {}), _jsx(CommandBar, { step: step, onStepChange: setStep }), _jsx(ShareBanner, {}), _jsx(AssignmentBanner, {}), _jsxs("div", { className: "flex min-h-0 flex-1", children: [!compact && !focus && _jsx(NavPane, { step: step, onStepChange: setStep }), _jsxs("div", { className: "flex min-w-0 flex-1 flex-col", children: [!focus && _jsx(DocumentTabs, {}), _jsx("main", { id: "process-editor", className: "min-h-0 flex-1 overflow-auto", children: step === "components" ? _jsx("fieldset", { disabled: readOnly, className: "m-0 min-w-0 border-0 p-0", children: _jsx(ComponentsPage, {}) })
                                    : step === "thermo" ? _jsx("fieldset", { disabled: readOnly, className: "m-0 min-w-0 border-0 p-0", children: _jsx(ThermoPage, {}) })
                                        : step === "results" ? _jsx(ResultsPage, {})
                                            : step === "analysis" ? _jsx(AnalysisPage, {})
                                                : _jsx(FlowsheetPage, {}) })] })] }), _jsx(Tour, {}), _jsx(StatusBar, {})] }));
}
