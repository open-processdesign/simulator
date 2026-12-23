import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, SafetyItem, SafetySection } from "@/engine/bootstrap";
import { printHtml } from "@/report/render";
import { resultName } from "@/results/UnitResults";
import { ALARMS, LIMITS, isoToday, reportRequest, riskClass, safetyOf } from "@/safety/record";
import { safetyHtml, type SafetyPrint } from "@/safety/print";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { quantityOf } from "./AlarmLimits";
import { useShow } from "./CostTools";
import { Badge, CheckMessages, DateField, SafetyNote, TextField, useCheck } from "./SafetyFields";
import { Card } from "./shared";

const SECTIONS: SafetySection[] = ["hazop", "risk_matrix", "alarms", "safety"];
const NOTES = ["assumptions", "documents", "reviewers"] as const;

/** Status of the safety record and its printed form (T270). */
export function SafetyReport() {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const show = useShow();
  const units = useUnits();
  const record = safetyOf(doc);
  const results = run.state === "done" && !stale ? run.results : null;
  const answer = useCheck("safety_report", { ...doc, safety: undefined, layout: undefined, results }, reportRequest(doc, isoToday()));
  const report = answer.result?.sections ? answer.result : undefined;
  const lines = (text: string) => text.split("\n").map((l) => l.trim()).filter(Boolean);

  const guide = (parameter: string, word: string) => `${t(`safety.parameters.${parameter}`, { defaultValue: parameter })}: ${t(`safety.guides.${word}`, { defaultValue: word })}`;
  const describe = (item: SafetyItem) => {
    if (item.kind === "outside_limits") {
      const row = record.alarms[item.row_index];
      return t("safety.report.item_limit", { node: item.node!.id, variable: row ? resultName(t, quantityOf(row)) : item.variable, state: t(`safety.alarms.state.${item.state}`) });
    }
    const row = record.hazop.rows[item.row_index];
    const where = row ? `${row.node.id}, ${guide(row.parameter, row.guide_word)}` : "";
    if (item.kind === "above_tolerance") return t("safety.report.item_risk", { where });
    const action = row?.actions.find((a) => a.id === item.action_id);
    return t(item.overdue ? "safety.report.item_overdue" : "safety.report.item_action", { where, action: action?.text ?? item.action_id, who: action?.responsible, due: item.due_date });
  };
  const reasons = (list: string[]) => list.map((r) => t(`safety.reasons.${r}`, { defaultValue: r }));
  const sized = (request: Record<string, unknown>) => `${t(`analysis.${request.type === "tank" ? "tank" : "relief"}.title`)}, ${String(request.stream)}`;
  const print = (r: AnalysisResult) => {
    const m = record.hazop.risk_matrix;
    const model: SafetyPrint = {
      title: t("safety.report.print_title", { name: doc.name }), lang: i18n.resolvedLanguage ?? "en",
      statement: t("safety.note"),
      facts: [[t("report.date"), new Date().toLocaleDateString(i18n.resolvedLanguage)], [t("report.status"), t(`safety.report.${r.status}`)],
        ...NOTES.map((n): [string, string] => [t(`safety.report.${n}`), record[n].join("; ") || "–"]),
        [t("safety.report.approver"), [record.approver.name, record.approver.date].filter(Boolean).join(", ") || "–"]],
      tables: [
        { title: t("safety.report.sections"), head: [t("safety.report.section"), t("report.status"), t("safety.report.open_points")],
          rows: SECTIONS.map((s) => [t(`safety.report.section_${s}`), t(`safety.report.${r.sections![s].status}`), r.sections![s].status === "not_supplied" ? "" : reasons(r.sections![s].reasons).join(" ")]) },
        { title: t("safety.report.items"), head: [t("safety.report.open_points")], rows: (r.items ?? []).map((i) => [describe(i)]) },
        { title: t("safety.hazop.worksheet"), head: [t("safety.hazop.node"), t("safety.hazop.deviation"), t("safety.hazop.causes"), t("safety.hazop.consequences"), t("safety.hazop.safeguards"), ...(m ? [t("safety.hazop.risk")] : []), t("safety.hazop.actions"), t("safety.hazop.status")],
          rows: record.hazop.rows.map((row) => [row.node.id, guide(row.parameter, row.guide_word), row.causes, row.consequences, row.safeguards,
            ...(m ? [`${riskClass(m, row.risk_rating?.before)?.label ?? "–"} → ${riskClass(m, row.risk_rating?.after)?.label ?? "–"}`] : []),
            row.actions.map((a) => `${a.id}: ${a.text} (${a.responsible}, ${a.due_date}${a.status === "done" ? `, ${t("safety.hazop.done")}` : ""})`).join("\n"),
            [t(`safety.hazop.status_${row.status}`), row.reviewer, row.review_date].filter(Boolean).join(", ")]) },
        { title: t("safety.alarms.table"), head: [t("safety.hazop.node"), t("safety.alarms.variable"), t("safety.alarms.limits"), t("safety.alarms.operator_action")],
          rows: record.alarms.map((row) => { const kind = quantityOf(row); return [row.node.id, `${resultName(t, kind)} [${units.unit(kind)}]`,
            LIMITS.filter((n) => row.limits[n] !== undefined).map((n) => { const l = row.limits[n]!; return `${t(`safety.alarms.short.${n}`)} ${show(kind, typeof l === "number" ? l : l.value)}`; }).join(", "),
            ALARMS.filter((n) => row.limits[n]?.operator_action).map((n) => `${t(`safety.alarms.short.${n}`)}: ${row.limits[n]!.operator_action}`).join("\n")]; }) },
        { title: t("safety.report.section_safety"), head: [t("safety.report.equipment")], rows: record.sizing.map((s) => [sized(s)]) },
      ],
    };
    printHtml(safetyHtml(model));
  };
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        {report && <Badge tone={report.status === "complete" ? "ok" : "warn"}>{t(`safety.report.${report.status}`)}</Badge>}
        {report && <span className="text-sm text-muted">{reasons(report.reasons ?? []).join(" ")}</span>}
        <Button type="button" className="ml-auto" disabled={!report} onClick={() => print(report!)}>{t("safety.report.print")}</Button>
      </div>
      <CheckMessages answer={answer} />
      {!results && (record.alarms.length > 0 || record.sizing.length > 0) && <p className="text-sm text-muted">{t("safety.report.need_run")}</p>}
      {report && (
        <Card title={t("safety.report.sections")}>
          <ul className="flex flex-col">
            {SECTIONS.map((s) => {
              const section = report.sections![s];
              return (
                <li key={s} className="flex flex-wrap items-baseline gap-x-3 border-b border-border py-1.5 text-sm last:border-b-0">
                  <span className="w-56 shrink-0 font-medium">{t(`safety.report.section_${s}`)}</span>
                  <span className="w-32 shrink-0"><Badge tone={section.status === "complete" ? "ok" : section.status === "incomplete" ? "warn" : "plain"}>{t(`safety.report.${section.status}`)}</Badge></span>
                  <span className="min-w-0 flex-1 text-muted">{section.status === "not_supplied" ? t(`safety.report.where_${s}`) : reasons(section.reasons).join(" ")}</span>
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      {!!report?.items?.length && (
        <Card title={t("safety.report.items")}>
          <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">{report.items.map((item, k) => <li key={k} className={item.overdue ? "text-error" : undefined}>{describe(item)}</li>)}</ul>
        </Card>
      )}
      {record.sizing.length > 0 && (
        <Card title={t("safety.report.section_safety")}>
          <ul className="flex flex-col gap-1 text-sm">
            {record.sizing.map((s, k) => (
              <li key={k} className="flex items-center gap-3"><span>{sized(s)}</span>
                <Button type="button" size="sm" variant="ghost" disabled={readOnly} onClick={() => dispatch({ type: "set_safety", input: { sizing: record.sizing.filter((_, i) => i !== k) } })}>{t("actions.remove")}</Button></li>
            ))}
          </ul>
        </Card>
      )}
      <Card title={t("safety.report.record")}>
        <div className="grid gap-3 md:grid-cols-3">
          {NOTES.map((n) => <TextField key={n} label={t(`safety.report.${n}`)} lines={4} value={record[n].join("\n")} disabled={readOnly} onCommit={(v) => dispatch({ type: "set_safety", input: { [n]: lines(v) } })} />)}
        </div>
        <p className="text-xs text-subtle">{t("safety.report.lines_help")}</p>
        <div className="flex flex-wrap items-end gap-3">
          <TextField label={t("safety.report.approver")} value={record.approver.name ?? ""} disabled={readOnly} onCommit={(name) => dispatch({ type: "set_safety", input: { approver: { ...record.approver, name } } })} />
          <DateField label={t("safety.report.approval_date")} value={record.approver.date ?? ""} disabled={readOnly} onChange={(date) => dispatch({ type: "set_safety", input: { approver: { ...record.approver, date } } })} />
        </div>
      </Card>
      <SafetyNote />
    </div>
  );
}

/** Keeps the sizing of a relief valve or tank for the safety report; the same request is kept once. */
export function KeepForReport({ request }: { request: Record<string, unknown> }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const sizing = safetyOf(doc).sizing;
  const clean = JSON.stringify(request);
  const kept = sizing.some((s) => JSON.stringify(s) === clean);
  return (
    <Button type="button" variant="secondary" className="self-start" disabled={kept || readOnly} onClick={() => dispatch({ type: "set_safety", input: { sizing: [...sizing, JSON.parse(clean) as Record<string, unknown>] } })}>
      {t(kept ? "safety.report.kept" : "safety.report.keep")}
    </Button>
  );
}
