import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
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
    return (_jsxs("div", { className: "mx-auto flex max-w-6xl flex-col gap-5 px-6 py-8", children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-4", children: [_jsx("h1", { className: "font-display text-2xl font-medium", children: t("pages.results.title") }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [run.state === "done" && run.results && !stale && (_jsxs(Button, { variant: "secondary", size: "sm", onClick: () => downloadCsv(doc, run.results, t, units, lang), children: [_jsx(Download, { "aria-hidden": true }), t("csv.export")] })), run.state === "done" && run.results && !stale && ["pdf", "docx"].map((kind) => (_jsxs(Button, { variant: "secondary", size: "sm", onClick: () => void exportReport(kind, doc, run.results, run.issues, t, units, lang), children: [_jsx(FileText, { "aria-hidden": true }), t(`report.${kind}`)] }, kind)))] })] }), run.state === "done" && run.results && (_jsx("nav", { "aria-label": t("pages.results.title"), className: "result-links", children: ["results.stream_table", "results.unit_results",
                    ...(run.results.profiles && Object.keys(run.results.profiles).length ? ["profiles.heading"] : []),
                    ...(run.issues.length ? ["results.messages"] : [])].map(key => _jsx("button", { onClick: () => {
                        const section = document.getElementById(key);
                        section?.focus({ preventScroll: true });
                        section?.scrollIntoView({ block: "start" });
                    }, children: t(key) }, key)) })), doc.assignment && _jsx(AssignmentCheck, { doc: doc, results: run.state === "done" && !stale ? run.results : null }), run.state === "idle" && _jsx("p", { className: "text-muted", children: t("pages.results.empty") }), run.state === "running" && _jsx("p", { className: "text-muted", children: t("run.running") }), run.state === "failed" && _jsx("p", { role: "alert", className: "text-error", children: t("results.engine_error", { error: run.error }) }), !doc.assignment && (_jsx(EconomicsSection, { unitResults: run.state === "done" && run.converged && !stale ? run.results?.units : undefined })), run.state === "done" && (_jsxs(_Fragment, { children: [_jsx("p", { role: "status", className: run.converged ? "text-sm text-ok" : "text-sm text-error", children: run.converged
                            ? t("results.converged", { ms: run.ms, engine: run.results?.engine_version ?? "" })
                            : t("results.not_converged") }), stale && _jsx("p", { className: "rounded-md border border-warn bg-surface px-3 py-2 text-sm text-warn", children: t("results.stale") }), run.results?.study && _jsx(StudyTables, { study: run.results.study }), run.issues.length > 0 && (_jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("h2", { tabIndex: -1, id: "results.messages", className: "text-base font-semibold", children: t("results.messages") }), _jsx(IssueList, { issues: run.issues })] })), run.results && (_jsxs(_Fragment, { children: [run.converged && !stale && _jsx(PinchSection, { loads: processHeatLoads(doc, run.results) }), _jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("h2", { tabIndex: -1, id: "results.stream_table", className: "text-base font-semibold", children: t("results.stream_table") }), _jsx(StreamRowChoice, { results: run.results, doc: doc }), _jsx("div", { className: "overflow-x-auto rounded-md border border-border bg-surface", children: _jsx(StreamTable, { results: run.results, doc: doc }) })] }), _jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("h2", { tabIndex: -1, id: "results.unit_results", className: "text-base font-semibold", children: t("results.unit_results") }), _jsx(UnitResultCards, { results: run.results, doc: doc })] }), run.results.balance && _jsx(BalanceSection, { balance: run.results.balance, doc: doc }), !doc.assignment && !stale && run.converged && _jsx(AssignmentBuilder, { doc: doc, results: run.results }), run.results.traces && Object.keys(run.results.traces).length > 0 && (_jsx(TraceSection, { traces: run.results.traces, doc: doc })), run.results.profiles && Object.keys(run.results.profiles).length > 0 && (_jsxs("section", { className: "flex flex-col gap-3", children: [_jsx("h2", { tabIndex: -1, id: "profiles.heading", className: "text-base font-semibold", children: t("profiles.heading") }), Object.entries(run.results.profiles).map(([id, profile]) => (_jsx(ProfileCharts, { unitId: id, profile: profile, doc: doc }, id)))] }))] }))] }))] }));
}
